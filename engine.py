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
# Gmail API credentials
# Supports two environments:
#   Local:            reads token files from ~/.gmail-mcp/
#   Streamlit Cloud:  reads token fields from st.secrets
# ------------------------------------------------------------------

GMAIL_USER_ID = "me"
SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/gmail.settings.basic",
    "https://www.googleapis.com/auth/calendar",
]

# Local file paths (used when running locally)
_GMAIL_MCP_CONFIG      = os.path.join(os.path.expanduser("~"), ".gmail-mcp")
_GMAIL_CREDENTIALS_PATH = os.environ.get(
    "GMAIL_CREDENTIALS_PATH",
    os.path.join(_GMAIL_MCP_CONFIG, "credentials.json"),
)
_GMAIL_OAUTH_KEYS_PATH = os.environ.get(
    "GMAIL_OAUTH_PATH",
    os.path.join(_GMAIL_MCP_CONFIG, "gcp-oauth.keys.json"),
)


def _get_gmail_service():
    """Build an authenticated Gmail API service.

    Credential resolution order
    ---------------------------
    1. Streamlit secrets  (``st.secrets`` — used on Streamlit Cloud)
       Expected keys:
           GMAIL_CLIENT_ID, GMAIL_CLIENT_SECRET,
           GMAIL_ACCESS_TOKEN, GMAIL_REFRESH_TOKEN
    2. Local files  (``~/.gmail-mcp/`` — used when running locally)
       Reads ``gcp-oauth.keys.json`` + ``credentials.json``.
    """
    client_id     = None
    client_secret = None
    access_token  = None
    refresh_token = None
    granted_scopes = SCOPES

    # ── Try Streamlit secrets first ──────────────────────────────────────
    try:
        import streamlit as st
        s = st.secrets
        if s.get("GMAIL_CLIENT_ID") and s.get("GMAIL_REFRESH_TOKEN"):
            client_id     = s["GMAIL_CLIENT_ID"]
            client_secret = s["GMAIL_CLIENT_SECRET"]
            access_token  = s.get("GMAIL_ACCESS_TOKEN", "")
            refresh_token = s["GMAIL_REFRESH_TOKEN"]
            scope_str     = s.get("GMAIL_SCOPE", "")
            if scope_str:
                granted_scopes = scope_str.split()
    except Exception:
        pass

    # ── Fall back to local files ─────────────────────────────────────────
    if client_id is None:
        if not os.path.exists(_GMAIL_OAUTH_KEYS_PATH):
            raise RuntimeError(
                "Gmail OAuth keys not found.\n"
                "Local: place gcp-oauth.keys.json in ~/.gmail-mcp/\n"
                "Cloud: set GMAIL_CLIENT_ID / GMAIL_CLIENT_SECRET in st.secrets"
            )
        with open(_GMAIL_OAUTH_KEYS_PATH) as f:
            keys_data = json.load(f)
        keys          = keys_data.get("installed") or keys_data.get("web")
        client_id     = keys["client_id"]
        client_secret = keys["client_secret"]

        if not os.path.exists(_GMAIL_CREDENTIALS_PATH):
            raise RuntimeError(
                "Gmail credentials not found.\n"
                "Run:  cd gmail-mcp-server && node dist/index.js auth\n"
                "Or set GMAIL_REFRESH_TOKEN in st.secrets for cloud deployment."
            )
        with open(_GMAIL_CREDENTIALS_PATH) as f:
            token_data = json.load(f)

        access_token  = token_data.get("access_token", "")
        refresh_token = token_data.get("refresh_token", "")
        scope_str     = token_data.get("scope", "")
        if scope_str:
            granted_scopes = scope_str.split()

    # ── Build Credentials object ─────────────────────────────────────────
    creds = Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id,
        client_secret=client_secret,
        scopes=granted_scopes,
    )

    # Refresh if expired
    if not creds.valid:
        creds.refresh(GoogleRequest())
        # Persist refreshed token back to local file (no-op on cloud)
        if os.path.exists(_GMAIL_CREDENTIALS_PATH):
            try:
                with open(_GMAIL_CREDENTIALS_PATH) as f:
                    token_data = json.load(f)
                token_data["access_token"] = creds.token
                token_data["expiry_date"]  = (
                    creds.expiry.timestamp() * 1000 if creds.expiry else None
                )
                with open(_GMAIL_CREDENTIALS_PATH, "w") as f:
                    json.dump(token_data, f, indent=2)
            except Exception:
                pass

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
# Public API  (direct Gmail REST — no Node.js / MCP server required)
# ------------------------------------------------------------------

def fetch_threads(max_results: int = 20) -> list[dict]:
    """Fetch the last *max_results* inbox threads via the Gmail REST API.

    Works in every environment — local, Docker, Streamlit Cloud — as long
    as valid credentials are available (local files or st.secrets).

    Returns a list of dicts:
        thread_id, sender, subject, snippet, date
    """
    service      = _get_gmail_service()
    seen_threads: set[str] = set()
    results:      list[dict] = []

    # List message IDs from inbox (fetch 4× so dedup still yields max_results)
    batch_size = min(max_results * 4, 100)
    list_resp  = (
        service.users()
        .messages()
        .list(userId=GMAIL_USER_ID, labelIds=["INBOX"], maxResults=batch_size)
        .execute()
    )
    items = list_resp.get("messages", [])

    for item in items:
        if len(results) >= max_results:
            break

        msg_id = item["id"]
        try:
            msg = (
                service.users()
                .messages()
                .get(
                    userId=GMAIL_USER_ID,
                    id=msg_id,
                    format="metadata",
                    metadataHeaders=["Subject", "From", "Date"],
                )
                .execute()
            )
        except Exception:
            continue

        thread_id = msg.get("threadId", msg_id)
        if thread_id in seen_threads:
            continue
        seen_threads.add(thread_id)

        # Parse headers
        headers = {
            h["name"]: h["value"]
            for h in msg.get("payload", {}).get("headers", [])
        }

        # Use the Gmail-provided snippet (already plain text, ~100 chars)
        snippet = msg.get("snippet", "")
        clean   = re.sub(r"\s+", " ", snippet).strip()

        results.append({
            "thread_id": thread_id,
            "sender":    headers.get("From",    ""),
            "subject":   headers.get("Subject", "(no subject)"),
            "snippet":   clean,
            "date":      headers.get("Date",    ""),
        })

    return results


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
