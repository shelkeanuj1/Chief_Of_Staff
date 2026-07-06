"""
Calendar Engine — Google Calendar API integration for The Draft Desk.

Shares OAuth credentials with the Gmail MCP server
(``~/.gmail-mcp/credentials.json`` and ``~/.gmail-mcp/gcp-oauth.keys.json``).

Exports
-------
_build_calendar_service() -> googleapiclient.discovery.Resource
    Authenticated Calendar v3 service object.
"""

import json
import os
import socket

from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# ------------------------------------------------------------------
# IPv4 monkey-patch
# Force IPv4 to avoid DNS / IPv6 resolution issues on some Windows
# machines when talking to the Google APIs.
# ------------------------------------------------------------------
_original_create_connection = socket.create_connection


def _ipv4_create_connection(
    address,
    timeout=socket._GLOBAL_DEFAULT_TIMEOUT,
    source_address=None,
    **kwargs,
):
    """Replace the original socket.create_connection to force IPv4."""
    return _original_create_connection(
        (address[0], address[1]), timeout, source_address, **kwargs
    )


socket.create_connection = _ipv4_create_connection

# ------------------------------------------------------------------
# OAuth configuration  (reuses the Gmail MCP server's auth flow)
# ------------------------------------------------------------------

SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar",
]

# Same config directory as the Gmail MCP server
_GMAIL_MCP_CONFIG = os.path.join(os.path.expanduser("~"), ".gmail-mcp")
_GMAIL_CREDENTIALS_PATH = os.environ.get(
    "GMAIL_CREDENTIALS_PATH",
    os.path.join(_GMAIL_MCP_CONFIG, "credentials.json"),
)
_GMAIL_OAUTH_KEYS_PATH = os.environ.get(
    "GMAIL_OAUTH_PATH",
    os.path.join(_GMAIL_MCP_CONFIG, "gcp-oauth.keys.json"),
)


def _build_calendar_service():
    """Build an authenticated Google Calendar v3 API service.

    1. Reads ``gcp-oauth.keys.json`` for ``client_id`` / ``client_secret``.
    2. Reads ``credentials.json`` for the user's access/refresh tokens
       (created by running ``node dist/index.js auth`` in the
       ``gmail-mcp-server`` folder).
    3. Builds a valid ``Credentials`` object, refreshing the token if
       expired.
    4. Returns a ``googleapiclient.discovery.Resource`` for the Calendar
       v3 API.

    Returns
    -------
    googleapiclient.discovery.Resource
        A Calendar API service instance ready to call.

    Raises
    ------
    RuntimeError
        If the OAuth keys file or credentials file are missing.
    """
    # -- Load OAuth client keys (needed for client_id / client_secret) ----------
    if not os.path.exists(_GMAIL_OAUTH_KEYS_PATH):
        raise RuntimeError(
            "Gmail OAuth keys not found. Please place gcp-oauth.keys.json "
            f"in {_GMAIL_MCP_CONFIG}.\n\n"
            "1. Go to https://console.cloud.google.com/apis/credentials\n"
            "2. Create an OAuth 2.0 Client ID (Desktop app)\n"
            "3. Download the JSON and save it as:\n"
            f"   {_GMAIL_OAUTH_KEYS_PATH}"
        )

    with open(_GMAIL_OAUTH_KEYS_PATH) as f:
        keys_data = json.load(f)
    keys = keys_data.get("installed") or keys_data.get("web")
    client_id = keys["client_id"]
    client_secret = keys["client_secret"]

    # -- Load user tokens (created by the MCP server auth flow) -----------------
    if not os.path.exists(_GMAIL_CREDENTIALS_PATH):
        raise RuntimeError(
            "Gmail credentials not found. Please authenticate first:\n\n"
            f"  cd gmail-mcp-server\n"
            f"  node dist/index.js auth\n\n"
            "This will open your browser to grant access. "
            f"Tokens will be saved to {_GMAIL_CREDENTIALS_PATH}."
        )

    with open(_GMAIL_CREDENTIALS_PATH) as f:
        token_data = json.load(f)

    # Use the scopes that were actually granted during the OAuth flow.
    # Passing a different scope list to Credentials() causes Google to reject
    # the refresh with "invalid_scope: Bad Request".
    granted_scopes = token_data.get("scope", "").split()
    if not granted_scopes:
        granted_scopes = SCOPES  # fallback if field is absent

    creds = Credentials(
        token=token_data.get("access_token"),
        refresh_token=token_data.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=granted_scopes,
    )

    # Refresh if expired
    if not creds.valid:
        creds.refresh(GoogleRequest())
        # Save refreshed tokens back to the MCP credentials file
        token_data["access_token"] = creds.token
        token_data["expiry_date"] = (
            creds.expiry.timestamp() * 1000 if creds.expiry else None
        )
        with open(_GMAIL_CREDENTIALS_PATH, "w") as f:
            json.dump(token_data, f, indent=2)

    return build("calendar", "v3", credentials=creds)


# ------------------------------------------------------------------
# Meeting-request parser (Gemini-based)
# ------------------------------------------------------------------

import re as _re
from datetime import date as _date

import google.generativeai as genai

_MODEL_NAME = "gemini-2.5-flash"


def parse_meeting_request(thread: dict) -> dict:
    """Use Gemini to extract structured meeting details from an email thread.

    Parameters
    ----------
    thread : dict
        A thread dict with ``"subject"`` and ``"messages"`` keys.
        Each message is a dict with ``"from"``, ``"date"``, and ``"body"``.

    Returns
    -------
    dict
        On success:
        ``{"proposed_times": […], "attendees": […], "topic": "…", "duration_minutes": 30}``

        On failure:
        ``{"parsing_error": "…"}``  (never raises an exception).
    """
    api_key = os.environ.get("GEMINI_API_KEY")
    # Also check st.secrets for Streamlit Cloud deployments
    if not api_key:
        try:
            import streamlit as st
            api_key = st.secrets.get("GEMINI_API_KEY")
        except Exception:
            pass
    if not api_key:
        return {"parsing_error": "GEMINI_API_KEY not set in environment."}

    # -- Concatenate the full thread into a single transcript -------------------
    subject = thread.get("subject", "(no subject)")
    messages = thread.get("messages", [])

    transcript_lines = [f"Subject: {subject}", ""]
    for msg in messages:
        sender = msg.get("from", "?")
        msg_date = msg.get("date", "")
        body = msg.get("body", "")
        transcript_lines.append(f"From: {sender}  ({msg_date})")
        transcript_lines.append(body)
        transcript_lines.append("---")

    transcript = "\n".join(transcript_lines)
    today_str = _date.today().isoformat()

    # -- Build the prompt -------------------------------------------------------
    system_instruction = (
        "You are a precise meeting-detail extractor. "
        "Return ONLY valid JSON — no markdown, no commentary, no code fences. "
        "The JSON must have these keys:\n"
        '  "proposed_times": list of ISO-8601 datetime strings found in the thread '
        "(resolve relative day names like 'tomorrow', 'next Monday' using today's date)\n"
        '  "attendees": list of email addresses of people involved\n'
        '  "topic": one-line summary of what the meeting is about\n'
        '  "duration_minutes": integer (default 30 if not mentioned)\n\n'
        "If no meeting request is detected, return:\n"
        '  {"proposed_times": [], "attendees": [], "topic": "", "duration_minutes": 30}'
    )

    user_prompt = (
        f"Today's date is {today_str}.\n\n"
        f"Extract meeting details from this email thread:\n\n{transcript}"
    )

    # -- Call Gemini ------------------------------------------------------------
    try:
        genai.configure(api_key=api_key)
        model = genai.GenerativeModel(_MODEL_NAME, system_instruction=system_instruction)
        response = model.generate_content(user_prompt)
        raw = response.text.strip()
    except Exception as exc:
        return {"parsing_error": f"Gemini API call failed: {exc}"}

    # -- Strip markdown code fences if present ----------------------------------
    raw = _re.sub(r"^```(?:json)?\s*", "", raw, flags=_re.MULTILINE)
    raw = _re.sub(r"\s*```$", "", raw, flags=_re.MULTILINE)
    raw = raw.strip()

    # -- Parse JSON -------------------------------------------------------------
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as exc:
        return {"parsing_error": f"Failed to parse Gemini output as JSON: {exc}\n\nRaw output:\n{raw}"}

    # -- Validate / normalise fields --------------------------------------------
    if not isinstance(result, dict):
        return {"parsing_error": f"Gemini returned a {type(result).__name__}, expected dict."}

    result.setdefault("proposed_times", [])
    result.setdefault("attendees", [])
    result.setdefault("topic", "")
    result.setdefault("duration_minutes", 30)

    if not isinstance(result["proposed_times"], list):
        result["proposed_times"] = []
    if not isinstance(result["attendees"], list):
        result["attendees"] = []
    if not isinstance(result["topic"], str):
        result["topic"] = str(result["topic"])
    if not isinstance(result["duration_minutes"], int):
        try:
            result["duration_minutes"] = int(result["duration_minutes"])
        except (ValueError, TypeError):
            result["duration_minutes"] = 30

    return result


# ------------------------------------------------------------------
# Calendar availability helpers
# ------------------------------------------------------------------

from datetime import datetime, timedelta, timezone


def _ensure_z(time_str: str) -> str:
    """Normalise *time_str* to a UTC ISO-8601 string ending in ``Z``.

    Handles three common formats:
    - Already ends in ``Z``              → returned as-is
    - Has a ``+HH:MM`` / ``-HH:MM`` tz  → converted to UTC and ``Z`` appended
    - Bare datetime with no tz info      → ``Z`` appended (assumed UTC)
    """
    stripped = time_str.strip()
    if not stripped or "T" not in stripped:
        return stripped
    if stripped.endswith("Z") or stripped.endswith("z"):
        return stripped
    # Try full ISO-8601 parse so we can convert properly
    try:
        dt = datetime.fromisoformat(stripped)
        if dt.tzinfo is not None:
            # Convert to UTC then strip tzinfo for the Z suffix form
            utc_dt = dt.astimezone(timezone.utc)
            return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        # No tz info — assume UTC
        return stripped + "Z"
    except ValueError:
        # Fallback: just append Z
        return stripped + "Z"


def check_availability(time_min: str, time_max: str) -> bool:
    """Check whether the user's primary calendar is free in a given window.

    Parameters
    ----------
    time_min : str
        ISO-8601 start of the window (e.g. ``"2026-06-25T14:00:00"``).
    time_max : str
        ISO-8601 end of the window.

    Returns
    -------
    bool
        ``True`` if the calendar shows no busy periods in the window,
        ``False`` if the slot is busy.

    Raises
    ------
    Exception
        Re-raises any API / auth error so callers can distinguish a genuine
        "slot busy" result from a credential or network failure.
    """
    service = _build_calendar_service()
    body = {
        "timeMin": _ensure_z(time_min),
        "timeMax": _ensure_z(time_max),
        "items": [{"id": "primary"}],
    }
    resp = service.freebusy().query(body=body).execute()
    busy = resp.get("calendars", {}).get("primary", {}).get("busy", [])
    return len(busy) == 0


def find_free_slot(
    proposed_times: list[str],
    duration_minutes: int,
) -> str | None:
    """Return the first proposed time slot that is free on the primary calendar.

    Parameters
    ----------
    proposed_times : list of str
        ISO-8601 datetime strings for proposed meeting start times.
    duration_minutes : int
        Meeting duration in minutes.

    Returns
    -------
    str | None
        The first free ISO-8601 start time, or ``None`` if none are free
        or all times are malformed.
    """
    for time_str in proposed_times:
        try:
            start = _ensure_z(time_str)
            start_dt = datetime.fromisoformat(start.replace("Z", "+00:00"))
            end_dt = start_dt + timedelta(minutes=duration_minutes)
            end = end_dt.isoformat().replace("+00:00", "Z")
        except (ValueError, TypeError):
            # Skip malformed time strings gracefully
            continue

        try:
            if check_availability(start, end):
                return time_str.strip()
        except Exception:
            # Auth or network error — propagate so the UI can show a real error
            # rather than silently pretending every slot is busy.
            raise

    return None


def create_event(
    summary: str,
    start_time: str,
    duration_minutes: int,
    attendees: list[str] | None = None,
    description: str = "",
) -> dict:
    """Create a Google Calendar event and send invitation emails to attendees.

    Parameters
    ----------
    summary : str
        Event title (meeting subject / topic).
    start_time : str
        ISO-8601 start datetime (e.g. ``"2026-06-25T14:00:00Z"``).
    duration_minutes : int
        Meeting duration in minutes.
    attendees : list of str, optional
        Email addresses of invitees. Only entries containing ``@`` are
        included as attendees.
    description : str, optional
        Event description / agenda body.

    Returns
    -------
    dict
        The created event resource as returned by the Google Calendar API.
    """
    # -- Calculate end time -----------------------------------------------------
    normalized_start = _ensure_z(start_time)
    start_dt = datetime.fromisoformat(normalized_start.replace("Z", "+00:00"))
    end_dt = start_dt + timedelta(minutes=duration_minutes)
    end_iso = end_dt.isoformat().replace("+00:00", "Z")

    # -- Build event body -------------------------------------------------------
    event_body: dict = {
        "summary": summary,
        "description": description,
        "start": {
            "dateTime": normalized_start,
            "timeZone": "UTC",
        },
        "end": {
            "dateTime": end_iso,
            "timeZone": "UTC",
        },
    }

    # Only include attendees that look like valid email addresses
    if attendees:
        valid_attendees = [
            {"email": a.strip()}
            for a in attendees
            if isinstance(a, str) and "@" in a
        ]
        if valid_attendees:
            event_body["attendees"] = valid_attendees

    # -- Create the event via the Calendar API ----------------------------------
    service = _build_calendar_service()
    created = (
        service.events()
        .insert(
            calendarId="primary",
            body=event_body,
            sendUpdates="all",
        )
        .execute()
    )

    return created
