import asyncio
import base64
import json
import os
import re
from email.mime.text import MIMEText

from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build

# mcp is only needed for fetch_threads (the MCP stdio path).
# Import it lazily inside fetch_threads so that environments without Node.js
# or the mcp package (e.g. Streamlit Cloud) can still import engine.py and
# use send_reply / _get_gmail_service without crashing.
try:
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client
    _MCP_AVAILABLE = True
except ImportError:
    _MCP_AVAILABLE = False

# Path to the Gmail MCP server (from your Cline MCP settings)
GMAIL_SERVER_PATH = r"C:\Users\ANUJ\new_project\cheif_of_staff\gmail-mcp-server\dist\index.js"


# ------------------------------------------------------------------
# Response parsers (plain-text output from the Gmail MCP server)
# ------------------------------------------------------------------

def _parse_search_results(text: str) -> list[dict]:
    """Parse the plain-text output of search_emails into a list of
    dicts with keys: id, subject, from, date."""
    messages: list[dict] = []
    current: dict = {}
    for line in text.strip().splitlines():
        line = line.rstrip()
        if line.startswith("ID:"):
            if current:
                messages.append(current)
            current = {"id": line[3:].strip()}
        elif line.startswith("Subject:"):
            current["subject"] = line[8:].strip()
        elif line.startswith("From:"):
            current["from"] = line[5:].strip()
        elif line.startswith("Date:"):
            current["date"] = line[5:].strip()
    if current:
        messages.append(current)
    return messages


def _parse_read_email_result(text: str) -> dict:
    """Parse the plain-text output of read_email."""
    result: dict = {"thread_id": "", "subject": "", "from": "", "date": "", "body": ""}
    lines = text.strip().splitlines()
    body_start = None
    for i, line in enumerate(lines):
        if line.startswith("Thread ID:"):
            result["thread_id"] = line[10:].strip()
        elif line.startswith("Subject:"):
            result["subject"] = line[8:].strip()
        elif line.startswith("From:"):
            result["from"] = line[5:].strip()
        elif line.startswith("Date:"):
            result["date"] = line[5:].strip()
        if line.strip() == "" and body_start is None and i > 0:
            body_start = i + 1

    if body_start is not None:
        body = "\n".join(lines[body_start:]).strip()
        result["body"] = body
        clean = re.sub(r"\s+", " ", body)[:150].strip()
        result["snippet"] = clean
    else:
        result["snippet"] = ""
    return result


def _extract_text(resp) -> str:
    """Extract concatenated text from an MCP tool call response."""
    parts = []
    for item in (resp.content or []):
        if hasattr(item, "text"):
            parts.append(item.text)
        elif isinstance(item, dict) and item.get("type") == "text":
            parts.append(item.get("text", ""))
    return "".join(parts)


# ------------------------------------------------------------------
# Gmail API credentials (reuses the Gmail MCP server's OAuth flow)
# ------------------------------------------------------------------

GMAIL_USER_ID = "me"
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


def _get_gmail_service():
    """Build a Gmail API service reusing the Gmail MCP server's OAuth credentials.

    1. Reads ``gcp-oauth.keys.json`` for ``client_id`` / ``client_secret``.
    2. Reads ``credentials.json`` for the user's access/refresh tokens (created
       by running ``node dist/index.js auth`` in the ``gmail-mcp-server`` folder).
    3. Builds a valid ``Credentials`` object, refreshing the token if expired.
    4. Returns a ``googleapiclient.discovery.Resource`` for the Gmail API.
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
    # The token in credentials.json records the real granted scopes as a
    # space-separated string; splitting it avoids the "invalid_scope" error
    # that occurs when the Credentials object is built with a scope list that
    # doesn't exactly match what Google issued the token for.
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

    return build("gmail", "v1", credentials=creds)


def send_reply(
    thread_id: str,
    to: str,
    subject: str,
    body: str,
    message_id: str | None = None,
) -> dict:
    """
    Send a reply email within an existing Gmail thread.

    Parameters
    ----------
    thread_id : str
        The Gmail thread ID to reply within.
    to : str
        Recipient email address.
    subject : str
        Email subject line (``Re:`` is prepended if not already present).
    body : str
        Plain-text email body.
    message_id : str | None
        The Message-ID of the message being replied to. When provided,
        ``In-Reply-To`` and ``References`` threading headers are set so
        Gmail nests the reply correctly.

    Returns
    -------
    dict
        ``{"message_id": …, "thread_id": …, "status": "sent"}``
    """
    # Ensure "Re:" prefix
    if not subject.lower().startswith("re:"):
        subject = f"Re: {subject}"

    # Build MIMEText message with threading headers
    msg = MIMEText(body)
    msg["To"] = to
    msg["Subject"] = subject
    # Note: threadId is passed in the API request body below — no MIME header needed.

    if message_id:
        msg["In-Reply-To"] = message_id
        msg["References"] = message_id

    # Base64url-encode the raw message
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()

    # Build and send via Gmail API (direct, not via MCP)
    service = _get_gmail_service()
    sent = (
        service.users()
        .messages()
        .send(userId=GMAIL_USER_ID, body={"raw": raw, "threadId": thread_id})
        .execute()
    )

    return {
        "message_id": sent["id"],
        "thread_id": sent["threadId"],
        "status": "sent",
    }


# ------------------------------------------------------------------
# Public API (MCP-based)
# ------------------------------------------------------------------

def fetch_threads(max_results: int = 20) -> list[dict]:
    """Fetch the last *max_results* inbox threads via the Gmail MCP server.

    Returns a list of dictionaries, each containing:
        thread_id  – Gmail thread ID
        sender     – From address
        subject    – Email subject
        snippet    – Short preview (from body text, ~150 chars)
        date       – Date string

    This function is synchronous – just call it directly:

        from engine import fetch_threads
        threads = fetch_threads()
    """
    if not _MCP_AVAILABLE:
        raise RuntimeError(
            "The 'mcp' package is not installed and Node.js is not available in "
            "this environment. Gmail fetching via the MCP server requires a local "
            "setup. Use 'Sample threads for demo' mode instead, or run the app locally."
        )

    async def _fetch():
        server_params = StdioServerParameters(
            command="node",
            args=[GMAIL_SERVER_PATH],
        )

        async with stdio_client(server_params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()

                seen_threads: set[str] = set()
                threads: list[dict] = []

                # Fetch enough messages to get the desired number of unique
                # threads. We request more than needed because multiple messages
                # can belong to the same thread. A factor of 4x typically covers
                # the dedup ratio. Capped at 60 to avoid Gmail API rate limits.
                batch_size = min(max_results * 4, 60)

                resp = await session.call_tool("search_emails", {
                    "query": "in:inbox",
                    "maxResults": batch_size,
                })
                text = _extract_text(resp)
                messages = _parse_search_results(text)

                for msg in messages:
                    if len(threads) >= max_results:
                        break

                    msg_id = msg.get("id", "")
                    if not msg_id:
                        continue

                    try:
                        detail_resp = await session.call_tool("read_email", {
                            "messageId": msg_id,
                        })
                    except Exception:
                        continue

                    detail_text = _extract_text(detail_resp)
                    detail = _parse_read_email_result(detail_text)
                    tid = detail.get("thread_id", "") or msg_id

                    if tid in seen_threads:
                        continue
                    seen_threads.add(tid)

                    threads.append({
                        "thread_id": tid,
                        "sender": detail.get("from") or msg.get("from", ""),
                        "subject": detail.get("subject") or msg.get("subject", "(no subject)"),
                        "snippet": detail.get("snippet", ""),
                        "date": detail.get("date") or msg.get("date", ""),
                    })

                return threads

    return asyncio.run(_fetch())


# ------------------------------------------------------------------
# Digest formatter
# ------------------------------------------------------------------

def format_digest(results: list[dict]) -> None:
    """Print a clean, grouped digest of triaged inbox threads.

    Results are assumed to already be sorted by priority
    (urgent → needs-reply → fyi → ignore).
    Separator lines are drawn between priority groups.
    """
    import sys
    from datetime import date

    today = date.today().strftime("%B %d, %Y")
    header = f"  INBOX DIGEST  |  {today}  |  {len(results)} threads"
    sep = "=" * len(header)

    _w = lambda s: sys.stdout.buffer.write(s.encode('ascii', errors='replace') + b'\n')

    _w("")
    _w(sep)
    _w(header)
    _w(sep)
    _w("")

    prev_priority = None
    for r in results:
        current = r['priority'].lower()

        # Draw a group separator when priority changes (skipped for first item)
        if prev_priority is not None and current != prev_priority:
            _w(f"  {'─' * 40}")
            _w("")

        prev_priority = current

        line = f"  * [{r['priority'].upper()}] {r['sender']} | {r['subject']} \u2014 {r['reason']}"
        _w(line)

    _w("")
    _w(sep)
    _w("")
    sys.stdout.flush()


# ------------------------------------------------------------------
# Quick smoke-test when run directly
# ------------------------------------------------------------------
if __name__ == "__main__":
    import sys
    from triage import triage_inbox

    count = 2
    print(f"Fetching {count} threads from Gmail...", flush=True)
    sys.stdout.flush()

    threads = fetch_threads(count)
    print(f"Got {len(threads)} threads. Triaging with Gemini...", flush=True)
    sys.stdout.flush()

    results = triage_inbox(threads)
    print(f"Done. {len(results)} threads classified.", flush=True)

    format_digest(results)
