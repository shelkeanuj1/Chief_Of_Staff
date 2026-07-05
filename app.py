import json
import streamlit as st
from task_logger import log_action, get_action_log

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="The Draft Desk",
    page_icon="✍️",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Global CSS — design system
# ---------------------------------------------------------------------------
st.markdown("""
<style>
/* ── Google Font ─────────────────────────────────────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

/* ── Base ────────────────────────────────────────────────────────────────── */
html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}

/* ── Sidebar ─────────────────────────────────────────────────────────────── */
[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #0d1117 0%, #161b22 100%);
    border-right: 1px solid #21262d;
}
[data-testid="stSidebar"] * { color: #c9d1d9 !important; }
[data-testid="stSidebar"] .stButton button {
    background: transparent !important;
    border: 1px solid #30363d !important;
    color: #c9d1d9 !important;
    border-radius: 8px !important;
    font-size: 0.85rem !important;
    font-weight: 500 !important;
    transition: all 0.2s ease !important;
    text-align: left !important;
}
[data-testid="stSidebar"] .stButton button:hover {
    background: #21262d !important;
    border-color: #58a6ff !important;
    color: #58a6ff !important;
    transform: translateX(2px) !important;
}

/* ── Main content area ────────────────────────────────────────────────────── */
.main .block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    max-width: 1200px;
}

/* ── Page header strip ───────────────────────────────────────────────────── */
.page-hero {
    background: linear-gradient(135deg, #0d1117 0%, #1a1f2e 50%, #0d1117 100%);
    border: 1px solid #21262d;
    border-radius: 16px;
    padding: 2rem 2.5rem;
    margin-bottom: 2rem;
    position: relative;
    overflow: hidden;
}
.page-hero::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
    background: linear-gradient(90deg, #58a6ff, #bc8cff, #ff7b72);
    border-radius: 16px 16px 0 0;
}
.page-hero h1 {
    margin: 0 0 0.4rem 0;
    font-size: 1.75rem;
    font-weight: 700;
    color: #e6edf3;
    letter-spacing: -0.02em;
}
.page-hero p {
    margin: 0;
    font-size: 0.95rem;
    color: #7d8590;
    line-height: 1.5;
}

/* ── Stat cards (metrics) ────────────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: #161b22;
    border: 1px solid #21262d;
    border-radius: 12px;
    padding: 1rem 1.25rem !important;
    transition: border-color 0.2s;
}
[data-testid="stMetric"]:hover { border-color: #30363d; }
[data-testid="stMetricLabel"] { font-size: 0.78rem !important; color: #7d8590 !important; text-transform: uppercase; letter-spacing: 0.5px; }
[data-testid="stMetricValue"] { font-size: 2rem !important; font-weight: 700 !important; color: #e6edf3 !important; }

/* ── Thread / draft cards ────────────────────────────────────────────────── */
.thread-card {
    background: #161b22;
    border: 1px solid #21262d;
    border-radius: 12px;
    padding: 1.25rem 1.5rem;
    margin-bottom: 0.75rem;
    transition: border-color 0.2s, box-shadow 0.2s;
}
.thread-card:hover {
    border-color: #30363d;
    box-shadow: 0 4px 24px rgba(0,0,0,0.3);
}

/* ── Priority badges ─────────────────────────────────────────────────────── */
.badge {
    display: inline-block;
    padding: 0.2rem 0.65rem;
    border-radius: 20px;
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.4px;
    text-transform: uppercase;
}
.badge-urgent   { background:#3d1414; color:#ff7b72; border:1px solid #6e2020; }
.badge-reply    { background:#2d2708; color:#e3b341; border:1px solid #4d3e0a; }
.badge-fyi      { background:#0c2540; color:#58a6ff; border:1px solid #1255a0; }
.badge-ignore   { background:#1c2128; color:#7d8590; border:1px solid #30363d; }

/* ── Column labels ───────────────────────────────────────────────────────── */
.col-header {
    font-size: 0.73rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.6px;
    color: #7d8590;
    margin-bottom: 0.75rem;
    padding-bottom: 0.5rem;
    border-bottom: 1px solid #21262d;
}

/* ── Message bubble ──────────────────────────────────────────────────────── */
.msg-bubble {
    background: #0d1117;
    border: 1px solid #21262d;
    border-radius: 10px;
    padding: 0.9rem 1.1rem;
    margin-bottom: 0.6rem;
}
.msg-meta {
    font-size: 0.8rem;
    color: #7d8590;
    margin-bottom: 0.4rem;
    display: flex;
    gap: 0.5rem;
    align-items: center;
}
.msg-sender { font-weight: 600; color: #c9d1d9; }
.msg-body   { font-size: 0.9rem; line-height: 1.65; color: #c9d1d9; white-space: pre-wrap; }

/* ── Draft box ───────────────────────────────────────────────────────────── */
.draft-box {
    background: #0c2540;
    border: 1px solid #1f4a7a;
    border-left: 4px solid #58a6ff;
    border-radius: 10px;
    padding: 1rem 1.25rem;
    line-height: 1.7;
    font-size: 0.91rem;
    color: #c9d1d9;
    white-space: pre-wrap;
}
.draft-box-approved {
    background: #0c2218;
    border: 1px solid #1f5a3a;
    border-left: 4px solid #3fb950;
    border-radius: 10px;
    padding: 1rem 1.25rem;
    line-height: 1.7;
    font-size: 0.91rem;
    color: #c9d1d9;
    white-space: pre-wrap;
}
.draft-box-rejected {
    background: #1a0c0c;
    border: 1px solid #5a1f1f;
    border-left: 4px solid #ff4444;
    border-radius: 10px;
    padding: 1rem 1.25rem;
    line-height: 1.7;
    font-size: 0.91rem;
    color: #7d8590;
    white-space: pre-wrap;
    opacity: 0.7;
}

/* ── Info / warning / success strip ─────────────────────────────────────── */
.status-strip {
    display: flex;
    align-items: center;
    gap: 0.6rem;
    padding: 0.75rem 1rem;
    border-radius: 8px;
    font-size: 0.88rem;
    font-weight: 500;
    margin-bottom: 0.6rem;
}
.strip-success { background:#0c2218; border:1px solid #1f5a3a; color:#3fb950; }
.strip-info    { background:#0c1c2e; border:1px solid #1255a0; color:#58a6ff; }
.strip-warn    { background:#2a1f00; border:1px solid #5a4000; color:#e3b341; }
.strip-sent    { background:#1a0a2e; border:1px solid #4a2a7a; color:#bc8cff; }

/* ── Expander overrides ──────────────────────────────────────────────────── */
[data-testid="stExpander"] {
    background: #161b22 !important;
    border: 1px solid #21262d !important;
    border-radius: 12px !important;
    margin-bottom: 0.75rem !important;
    overflow: hidden;
}
[data-testid="stExpander"]:hover { border-color: #30363d !important; }
details summary {
    padding: 0.9rem 1.25rem !important;
    font-weight: 500 !important;
    font-size: 0.92rem !important;
}

/* ── Primary buttons ─────────────────────────────────────────────────────── */
.stButton button[kind="primary"] {
    background: linear-gradient(135deg, #238636, #2ea043) !important;
    border: none !important;
    color: #ffffff !important;
    border-radius: 8px !important;
    font-weight: 600 !important;
    letter-spacing: 0.2px !important;
    box-shadow: 0 2px 8px rgba(35,134,54,0.35) !important;
    transition: all 0.2s ease !important;
}
.stButton button[kind="primary"]:hover {
    background: linear-gradient(135deg, #2ea043, #3cbf55) !important;
    box-shadow: 0 4px 16px rgba(35,134,54,0.5) !important;
    transform: translateY(-1px) !important;
}

/* ── Pipeline button (sidebar override) ─────────────────────────────────── */
[data-testid="stSidebar"] .stButton button[kind="primary"] {
    background: linear-gradient(135deg, #1f4b8c, #2460b3) !important;
    box-shadow: 0 2px 8px rgba(31,75,140,0.4) !important;
    color: #ffffff !important;
    border: none !important;
    text-align: center !important;
}
[data-testid="stSidebar"] .stButton button[kind="primary"]:hover {
    background: linear-gradient(135deg, #2460b3, #3070c9) !important;
    box-shadow: 0 4px 16px rgba(31,75,140,0.55) !important;
    transform: translateY(-1px) translateX(0) !important;
}

/* ── Text area ───────────────────────────────────────────────────────────── */
.stTextArea textarea {
    background: #0d1117 !important;
    border: 1px solid #30363d !important;
    border-radius: 10px !important;
    color: #c9d1d9 !important;
    font-size: 0.9rem !important;
    line-height: 1.65 !important;
    font-family: 'Inter', monospace !important;
}
.stTextArea textarea:focus {
    border-color: #58a6ff !important;
    box-shadow: 0 0 0 3px rgba(88,166,255,0.15) !important;
}

/* ── Dividers ────────────────────────────────────────────────────────────── */
hr { border-color: #21262d !important; margin: 1.5rem 0 !important; }

/* ── Progress bar ────────────────────────────────────────────────────────── */
[data-testid="stProgressBar"] > div > div {
    background: linear-gradient(90deg, #238636, #58a6ff) !important;
    border-radius: 4px !important;
}

/* ── Scrollbar ───────────────────────────────────────────────────────────── */
::-webkit-scrollbar { width: 6px; height: 6px; }
::-webkit-scrollbar-track { background: #0d1117; }
::-webkit-scrollbar-thumb { background: #30363d; border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: #484f58; }

/* ── Section subheader ───────────────────────────────────────────────────── */
.section-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    color: #7d8590;
    margin: 1.5rem 0 0.75rem 0;
}
</style>
""", unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
PRIORITY_EMOJI = {
    "urgent": "🔴",
    "needs-reply": "🟡",
    "fyi": "🔵",
    "ignore": "⚪",
}

PRIORITY_ORDER = ["urgent", "needs-reply", "fyi", "ignore"]


def load_sample_threads(path="sample_threads.json"):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def convert_engine_thread(thread: dict) -> dict:
    """Convert engine.py format → pipeline format.

    engine.py returns:  {thread_id, sender, subject, snippet, date}
    pipeline expects:   {id, subject, messages: [{from, date, body}]}
    """
    return {
        "id": thread.get("thread_id", ""),
        "subject": thread.get("subject", "(no subject)"),
        "messages": [
            {
                "from": thread.get("sender", ""),
                "date": thread.get("date", ""),
                "body": thread.get("snippet", ""),
            }
        ],
    }


def get_triage_snippet(thread: dict) -> str:
    """Return the first few words from the first message body for preview."""
    msgs = thread.get("messages", [])
    if not msgs:
        return ""
    body = msgs[0].get("body", "")
    words = body.split()
    return " ".join(words[:20]) + ("…" if len(words) > 20 else "")


def run_triage_pipeline(threads: list[dict], source: str) -> list[dict]:
    """Import engine/triage lazily, run the pipeline, return merged results."""
    from triage import triage_inbox

    triage_input = []
    for t in threads:
        msgs = t.get("messages", [])
        triage_input.append(
            {
                "sender": msgs[0]["from"] if msgs else ("unknown" if source == "Sample threads for demo" else ""),
                "subject": t.get("subject", ""),
                "snippet": msgs[0]["body"] if msgs else "",
            }
        )

    triaged_results = triage_inbox(triage_input)

    merged = []
    for i, t in enumerate(threads):
        label = triaged_results[i] if i < len(triaged_results) else {}
        merged.append({**t, **label})
    return merged


import re


def _extract_email_address(raw_from: str) -> str:
    """Extract an email address from a ``"Name <email>"`` formatted string.

    Falls back to the raw string if no angle-bracket pattern is found.
    """
    match = re.search(r"<([^>]+)>", raw_from)
    return match.group(1) if match else raw_from


def _get_send_reply():
    """Import and return ``send_reply`` from ``engine``."""
    from engine import send_reply
    return send_reply


def _get_calendar_engine():
    """Import and return ``parse_meeting_request``, ``find_free_slot``, ``create_event``."""
    from calendar_engine import parse_meeting_request, find_free_slot, create_event
    return parse_meeting_request, find_free_slot, create_event


def fetch_from_gmail(max_results: int = 10) -> list[dict]:
    """Import engine lazily and fetch threads from Gmail."""
    from engine import fetch_threads

    raw = fetch_threads(max_results=max_results)
    return [convert_engine_thread(t) for t in raw]


def generate_proof_markdown(
    approved_dict: dict,
    triaged_list: list[dict],
) -> str:
    """Generate a Markdown proof document from approved drafts.

    Returns a string with the full Markdown content ready for download.
    """
    from datetime import date

    today = date.today().strftime("%B %d, %Y")
    lines = [
        "# ✍️ The Draft Desk — Proof of Work",
        f"**Date:** {today}",
        "",
        f"**Total approved:** {len(approved_dict)}",
        "",
        "---",
        "",
    ]

    for thread_id, draft_text in approved_dict.items():
        # Find the matching thread
        thread = None
        for t in triaged_list:
            tid = t.get("id", t.get("thread_id", ""))
            if tid == thread_id:
                thread = t
                break

        subject = thread.get("subject", "(no subject)") if thread else "(unknown thread)"
        priority = thread.get("priority", "") if thread else ""

        lines.append(f"## {subject}")
        lines.append(f"**Priority:** {priority}")
        lines.append("")
        lines.append("### Original Thread")

        if thread:
            for msg in thread.get("messages", []):
                lines.append("> **{0}** ({1})".format(msg.get("from", "?"), msg.get("date", "")))
                for body_line in msg.get("body", "").split("\n"):
                    lines.append(f"> {body_line}")
                lines.append(">")
            lines.append("")

        lines.append("### AI Draft Reply")
        lines.append("")
        lines.append("```")
        lines.append(draft_text)
        lines.append("```")
        lines.append("")
        lines.append("---")
        lines.append("")

    return "\n".join(lines)


def generate_proof_html(
    approved_dict: dict,
    triaged_list: list[dict],
) -> str:
    """Generate a styled HTML proof document from approved drafts.

    Dark theme with a CSS grid layout: original thread on the left (orange border),
    approved draft on the right (green border). Includes an Action Log section
    at the bottom. Professional enough to share.
    """
    from datetime import date, datetime
    from html import escape

    today = date.today().strftime("%B %d, %Y")
    total = len(approved_dict)

    cards_html = ""

    for idx, (thread_id, draft_text) in enumerate(approved_dict.items()):
        # Find the matching thread
        thread = None
        for t in triaged_list:
            tid = t.get("id", t.get("thread_id", ""))
            if tid == thread_id:
                thread = t
                break

        raw_subject = thread.get("subject", "(no subject)") if thread else "(unknown thread)"
        raw_priority = thread.get("priority", "") if thread else ""

        # Build original thread messages HTML
        msgs_html = ""
        if thread:
            for msg in thread.get("messages", []):
                sender = escape(msg.get("from", "?"))
                date_str = escape(msg.get("date", ""))
                body = escape(msg.get("body", ""))
                msgs_html += f"""
                    <div class="msg">
                        <div class="msg-meta"><strong>{sender}</strong> · {date_str}</div>
                        <div class="msg-body">{body}</div>
                    </div>"""

        draft_escaped = escape(draft_text)

        cards_html += f"""
        <div class="card">
            <div class="card-header">{escape(raw_subject)} <span class="badge">{escape(raw_priority)}</span></div>
            <div class="card-grid">
                <div class="thread-col">
                    <div class="col-label">📎 Original Thread</div>
                    {msgs_html}
                </div>
                <div class="draft-col">
                    <div class="col-label">✍️ AI Draft Reply</div>
                    <div class="draft-content">{draft_escaped}</div>
                </div>
            </div>
        </div>"""

    # ------------------------------------------------------------------
    # Action log section
    # ------------------------------------------------------------------
    try:
        from task_logger import get_action_log
        action_entries = get_action_log()
    except Exception:
        action_entries = []

    if action_entries:
        log_rows = ""
        for entry in action_entries:
            atype = entry.get("action_type", "")
            icon  = "📨" if atype == "sent" else "📅"
            badge_class = "badge-sent" if atype == "sent" else "badge-booked"

            try:
                ts = datetime.fromisoformat(entry.get("timestamp", ""))
                ts_str = ts.astimezone().strftime("%b %d, %Y · %I:%M %p")
            except (ValueError, TypeError):
                ts_str = entry.get("timestamp", "")

            log_rows += f"""
            <tr>
                <td><span class="log-badge {badge_class}">{icon} {escape(atype.upper())}</span></td>
                <td class="log-subject">{escape(entry.get("thread_subject", ""))}</td>
                <td class="log-detail"><code>{escape(entry.get("detail", ""))}</code></td>
                <td class="log-ts">{escape(ts_str)}</td>
            </tr>"""

        log_section = f"""
    <div class="log-section">
        <div class="log-header">📋 Action Log <span class="log-count">{len(action_entries)} action(s)</span></div>
        <table class="log-table">
            <thead>
                <tr>
                    <th>Type</th>
                    <th>Thread Subject</th>
                    <th>Detail</th>
                    <th>Timestamp</th>
                </tr>
            </thead>
            <tbody>
                {log_rows}
            </tbody>
        </table>
    </div>"""
    else:
        log_section = """
    <div class="log-section">
        <div class="log-header">📋 Action Log</div>
        <p class="log-empty">No actions logged for this session.</p>
    </div>"""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>The Draft Desk — Proof of Work</title>
<style>
    * {{ margin: 0; padding: 0; box-sizing: border-box; }}
    body {{
        font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, sans-serif;
        background-color: #1a1a2e;
        color: #e0e0e0;
        padding: 2rem 1.5rem;
        max-width: 1100px;
        margin: 0 auto;
    }}
    .header {{
        text-align: center;
        margin-bottom: 2rem;
        padding-bottom: 1.5rem;
        border-bottom: 1px solid #2a2a4e;
    }}
    .header h1 {{ font-size: 1.8rem; margin-bottom: 0.3rem; }}
    .header .meta {{ color: #8888aa; font-size: 0.9rem; }}
    .header .meta strong {{ color: #e0e0e0; }}
    .summary {{ text-align: center; margin-bottom: 2rem; font-size: 1.05rem; }}

    .card {{
        background-color: #16213e;
        border-radius: 10px;
        margin-bottom: 1.8rem;
        overflow: hidden;
    }}
    .card-header {{
        padding: 0.8rem 1.2rem;
        background-color: #0f3460;
        font-weight: 600;
        font-size: 1.05rem;
        display: flex;
        justify-content: space-between;
        align-items: center;
    }}
    .badge {{
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        background-color: #1a1a2e;
        padding: 0.2rem 0.8rem;
        border-radius: 12px;
        color: #aaaacc;
    }}
    .card-grid {{
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 0;
    }}
    @media (max-width: 700px) {{
        .card-grid {{ grid-template-columns: 1fr; }}
    }}
    .thread-col {{
        padding: 1.2rem;
        border-right: 1px solid #2a2a4e;
        border-left: 4px solid #e67e22;
    }}
    @media (max-width: 700px) {{
        .thread-col {{ border-right: none; }}
    }}
    .draft-col {{
        padding: 1.2rem;
        border-left: 4px solid #4caf50;
    }}
    .col-label {{
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #8888aa;
        margin-bottom: 1rem;
    }}
    .msg {{
        margin-bottom: 1rem;
        padding-bottom: 1rem;
        border-bottom: 1px solid #2a2a4e;
    }}
    .msg:last-child {{ border-bottom: none; margin-bottom: 0; padding-bottom: 0; }}
    .msg-meta {{ font-size: 0.85rem; color: #8888aa; margin-bottom: 0.3rem; }}
    .msg-meta strong {{ color: #e0e0e0; }}
    .msg-body {{ line-height: 1.6; white-space: pre-wrap; font-size: 0.93rem; }}
    .draft-content {{
        line-height: 1.6;
        white-space: pre-wrap;
        font-size: 0.95rem;
        padding: 0.3rem 0;
    }}

    /* ── Action log ────────────────────────────────────────────── */
    .log-section {{
        background-color: #16213e;
        border-radius: 10px;
        margin-top: 2.5rem;
        margin-bottom: 1.8rem;
        overflow: hidden;
    }}
    .log-header {{
        padding: 0.8rem 1.2rem;
        background-color: #0f3460;
        font-weight: 600;
        font-size: 1.05rem;
        display: flex;
        align-items: center;
        gap: 0.6rem;
    }}
    .log-count {{
        font-size: 0.75rem;
        font-weight: 400;
        background-color: #1a1a2e;
        padding: 0.2rem 0.8rem;
        border-radius: 12px;
        color: #aaaacc;
        margin-left: auto;
    }}
    .log-table {{
        width: 100%;
        border-collapse: collapse;
        font-size: 0.9rem;
    }}
    .log-table thead tr {{
        background-color: #1a1a2e;
    }}
    .log-table th {{
        padding: 0.6rem 1.2rem;
        text-align: left;
        font-size: 0.75rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #8888aa;
        font-weight: 500;
    }}
    .log-table td {{
        padding: 0.75rem 1.2rem;
        border-top: 1px solid #2a2a4e;
        vertical-align: middle;
    }}
    .log-table tbody tr:hover {{ background-color: #1e2a3a; }}
    .log-badge {{
        display: inline-block;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 0.2rem 0.7rem;
        border-radius: 12px;
        letter-spacing: 0.5px;
    }}
    .badge-sent   {{ background-color: #1a3a5c; color: #64b5f6; }}
    .badge-booked {{ background-color: #1a3a2a; color: #81c784; }}
    .log-subject  {{ font-weight: 500; }}
    .log-detail code {{
        background-color: #0f1a2e;
        padding: 0.15rem 0.5rem;
        border-radius: 4px;
        font-size: 0.85rem;
        color: #ce93d8;
    }}
    .log-ts {{ color: #8888aa; font-size: 0.82rem; white-space: nowrap; }}
    .log-empty {{
        padding: 1.2rem;
        color: #8888aa;
        font-size: 0.9rem;
    }}

    .footer {{
        text-align: center;
        padding-top: 2rem;
        color: #666688;
        font-size: 0.85rem;
    }}
</style>
</head>
<body>
    <div class="header">
        <h1>✍️ The Draft Desk — Proof of Work</h1>
        <div class="meta"><strong>{today}</strong> · {total} approved draft(s)</div>
    </div>
    <div class="summary">
        This document contains AI-assisted email drafts generated via The Draft Desk.
        Each entry shows the original thread alongside the approved draft reply.
    </div>
    {cards_html}
    {log_section}
    <div class="footer">
        Generated by The Draft Desk · {today}
    </div>
</body>
</html>"""
    return html


# ---------------------------------------------------------------------------
# Pipeline helpers
# ---------------------------------------------------------------------------

def fetch_threads_via_engine(max_results: int = 10) -> list[dict]:
    """Fetch live threads from Gmail via engine.py and convert to pipeline format."""
    from engine import fetch_threads

    raw = fetch_threads(max_results=max_results)
    return [convert_engine_thread(t) for t in raw]


def triage_threads(threads: list[dict]) -> list[dict]:
    """Run triage on *threads* and return the merged, labelled list.

    Thin wrapper around run_triage_pipeline so that run_full_pipeline
    has a single named function to call.
    """
    return run_triage_pipeline(threads, st.session_state.get("source", "Sample threads for demo"))


def _get_draft_reply():
    """Import and return ``draft_reply`` from ``draft_machine``."""
    from draft_machine import draft_reply
    return draft_reply


def run_full_pipeline() -> list[str]:
    """Run the complete inbox → triage → draft pipeline without touching the UI.

    Steps
    -----
    1. Read ``st.session_state.source`` to decide where to fetch threads from.
    2. Fetch threads (sample JSON or live Gmail).
    3. Triage the fetched threads and store results in session state.
    4. Reset all downstream state (drafts, approved, rejected, sent, booked).
    5. Draft replies for every urgent + needs-reply thread.
    6. Set ``current_phase`` to ``"Approval Gate"``.

    Returns
    -------
    list[str]
        A log of what happened (one entry per step / per thread).
        Errors are logged but never re-raised — if one draft fails the
        loop continues to the next thread.
    """
    log: list[str] = []
    source = st.session_state.get("source", "Sample threads for demo")
    log.append(f"[pipeline] source = {source!r}")

    # ------------------------------------------------------------------
    # Step 1 — Fetch threads
    # ------------------------------------------------------------------
    threads: list[dict] = []
    try:
        if source == "Gmail (via engine.py)":
            threads = fetch_threads_via_engine(max_results=10)
            log.append(f"[fetch] fetched {len(threads)} thread(s) from Gmail")
        else:
            threads = load_sample_threads()
            log.append(f"[fetch] loaded {len(threads)} sample thread(s)")
        st.session_state.threads = threads
    except Exception as exc:
        log.append(f"[fetch] ERROR — {exc}")
        # Nothing fetched; carry on so later steps log gracefully.

    if not threads:
        log.append("[fetch] no threads available — aborting pipeline")
        return log

    # ------------------------------------------------------------------
    # Step 2 — Triage
    # ------------------------------------------------------------------
    try:
        triaged = triage_threads(threads)
        st.session_state.triaged = triaged
        urgent_count = sum(1 for t in triaged if t.get("priority") == "urgent")
        reply_count = sum(1 for t in triaged if t.get("priority") == "needs-reply")
        log.append(
            f"[triage] {len(triaged)} thread(s) classified — "
            f"{urgent_count} urgent, {reply_count} needs-reply"
        )
    except Exception as exc:
        log.append(f"[triage] ERROR — {exc}")
        # Can't continue without triage results.
        return log

    # ------------------------------------------------------------------
    # Step 3 — Reset downstream state
    # ------------------------------------------------------------------
    st.session_state.drafts = {}
    st.session_state.approved = {}
    st.session_state.rejected = set()
    st.session_state.sent = set()
    st.session_state.booked = {}
    log.append("[reset] cleared drafts, approved, rejected, sent, booked")

    # ------------------------------------------------------------------
    # Step 4 — Draft replies for actionable threads
    # ------------------------------------------------------------------
    actionable = [
        t for t in st.session_state.triaged
        if t.get("priority") in ("urgent", "needs-reply")
    ]
    log.append(f"[draft] {len(actionable)} actionable thread(s) to draft")

    try:
        draft_reply_fn = _get_draft_reply()
    except Exception as exc:
        log.append(f"[draft] ERROR loading draft_reply — {exc}")
        draft_reply_fn = None

    if draft_reply_fn is not None:
        for idx, thread in enumerate(actionable):
            thread_id = thread.get("id", thread.get("thread_id", f"idx_{idx}"))
            subject = thread.get("subject", "(no subject)")
            try:
                draft = draft_reply_fn(thread)
                st.session_state.drafts[thread_id] = draft
                log.append(f"[draft] ✅ drafted thread {idx + 1}/{len(actionable)}: {subject!r}")
            except Exception as exc:
                error_placeholder = f"*[Draft generation failed: {exc}]*"
                st.session_state.drafts[thread_id] = error_placeholder
                log.append(f"[draft] ❌ failed thread {idx + 1}/{len(actionable)}: {subject!r} — {exc}")
                # Continue to next thread — do not crash.

    # ------------------------------------------------------------------
    # Step 5 — Advance phase
    # ------------------------------------------------------------------
    st.session_state.current_phase = "Approval Gate"
    log.append("[pipeline] current_phase → 'Approval Gate'")
    log.append(
        f"[pipeline] done — {len(st.session_state.drafts)} draft(s) ready"
    )

    return log


def _render_pipeline_execution() -> None:
    """Execute the full pipeline with live progress UI.

    Runs the same logic as ``run_full_pipeline()`` inline so the
    ``st.status`` container can be updated at every step.  No UI is
    rendered outside of this function until after ``st.rerun()`` fires.

    Session-state side-effects (same as run_full_pipeline):
      - threads, triaged, drafts, approved, rejected, sent, booked
      - pipeline_log
      - current_phase  → "Approval Gate"
      - pipeline_running → False
    """
    source = st.session_state.get("source", "Sample threads for demo")
    pipeline_log: list[str] = []
    pipeline_log.append(f"[pipeline] source = {source!r}")

    with st.status("Running full pipeline…", expanded=True) as status:

        # ------------------------------------------------------------------
        # Step 1 — Fetch threads
        # ------------------------------------------------------------------
        status.update(label="📡 Fetching threads…")
        threads: list[dict] = []
        try:
            if source == "Gmail (via engine.py)":
                threads = fetch_threads_via_engine(max_results=10)
                msg = f"Fetched {len(threads)} thread(s) from Gmail"
            else:
                threads = load_sample_threads()
                msg = f"Loaded {len(threads)} sample thread(s)"
            st.session_state.threads = threads
            st.write(f"✅ {msg}")
            pipeline_log.append(f"[fetch] {msg}")
        except Exception as exc:
            err = f"Fetch failed: {exc}"
            st.write(f"❌ {err}")
            pipeline_log.append(f"[fetch] ERROR — {exc}")
            status.update(label="❌ Pipeline failed at fetch step", state="error")
            st.session_state.pipeline_log = pipeline_log
            st.session_state.pipeline_running = False
            return

        if not threads:
            msg = "No threads available — aborting pipeline"
            st.write(f"❌ {msg}")
            pipeline_log.append(f"[fetch] {msg}")
            status.update(label="❌ No threads to process", state="error")
            st.session_state.pipeline_log = pipeline_log
            st.session_state.pipeline_running = False
            return

        # ------------------------------------------------------------------
        # Step 2 — Triage
        # ------------------------------------------------------------------
        status.update(label="🔍 Triaging threads…")
        try:
            triaged = triage_threads(threads)
            st.session_state.triaged = triaged
            urgent_count = sum(1 for t in triaged if t.get("priority") == "urgent")
            reply_count  = sum(1 for t in triaged if t.get("priority") == "needs-reply")
            msg = (
                f"Triaged {len(triaged)} thread(s) — "
                f"{urgent_count} urgent, {reply_count} needs-reply"
            )
            st.write(f"✅ {msg}")
            pipeline_log.append(f"[triage] {msg}")
        except Exception as exc:
            err = f"Triage failed: {exc}"
            st.write(f"❌ {err}")
            pipeline_log.append(f"[triage] ERROR — {exc}")
            status.update(label="❌ Pipeline failed at triage step", state="error")
            st.session_state.pipeline_log = pipeline_log
            st.session_state.pipeline_running = False
            return

        # Reset downstream state now that we have fresh triage results
        st.session_state.drafts   = {}
        st.session_state.approved = {}
        st.session_state.rejected = set()
        st.session_state.sent     = set()
        st.session_state.booked   = {}
        pipeline_log.append("[reset] cleared drafts, approved, rejected, sent, booked")

        # ------------------------------------------------------------------
        # Step 3 — Draft loop
        # ------------------------------------------------------------------
        actionable = [
            t for t in st.session_state.triaged
            if t.get("priority") in ("urgent", "needs-reply")
        ]
        pipeline_log.append(f"[draft] {len(actionable)} actionable thread(s) to draft")

        if not actionable:
            st.write("✅ No actionable threads — nothing to draft")
        else:
            status.update(label=f"✍️ Drafting {len(actionable)} reply/replies…")

            # Load draft_reply once; treat import failure as non-fatal per thread
            try:
                draft_reply_fn = _get_draft_reply()
            except Exception as exc:
                err = f"Could not load draft_reply: {exc}"
                st.write(f"❌ {err}")
                pipeline_log.append(f"[draft] ERROR loading draft_reply — {exc}")
                status.update(label="❌ Pipeline failed loading draft machine", state="error")
                st.session_state.pipeline_log = pipeline_log
                st.session_state.pipeline_running = False
                return

            failed = 0
            for idx, thread in enumerate(actionable):
                thread_id = thread.get("id", thread.get("thread_id", f"idx_{idx}"))
                subject   = thread.get("subject", "(no subject)")
                status.update(
                    label=f"✍️ Drafting {idx + 1}/{len(actionable)}: {subject[:60]}"
                )
                try:
                    draft = draft_reply_fn(thread)
                    st.session_state.drafts[thread_id] = draft
                    st.write(f"✅ Draft {idx + 1}/{len(actionable)}: {subject[:60]}")
                    pipeline_log.append(
                        f"[draft] ✅ thread {idx + 1}/{len(actionable)}: {subject!r}"
                    )
                except Exception as exc:
                    failed += 1
                    placeholder = f"*[Draft generation failed: {exc}]*"
                    st.session_state.drafts[thread_id] = placeholder
                    st.write(f"❌ Draft {idx + 1}/{len(actionable)} failed: {subject[:60]} — {exc}")
                    pipeline_log.append(
                        f"[draft] ❌ thread {idx + 1}/{len(actionable)}: {subject!r} — {exc}"
                    )
                    # One failure must not stop the remaining drafts.

            summary = (
                f"Drafts complete — "
                f"{len(actionable) - failed} succeeded, {failed} failed"
            )
            pipeline_log.append(f"[draft] {summary}")

        pipeline_log.append("[pipeline] current_phase → 'Approval Gate'")
        pipeline_log.append(
            f"[pipeline] done — {len(st.session_state.drafts)} draft(s) ready"
        )
        status.update(label="✅ Pipeline complete", state="complete")

    # Outside the status block — commit final state and trigger re-render.
    st.session_state.pipeline_log     = pipeline_log
    st.session_state.current_phase    = "Approval Gate"
    st.session_state.pipeline_running = False
    st.rerun()


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------

# (UI rendering utilities live below; run_full_pipeline above is pure logic.)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------

def _init_session_state() -> None:
    """Initialise all session-state keys with their default values.

    Safe to call on every rerun — only sets a key when it is absent.
    """
    defaults: dict = {
        "threads":          [],               # raw threads (pipeline format)
        "triaged":          [],               # triage results (merged dicts)
        "drafts":           {},               # thread_id -> draft text
        "approved":         {},               # thread_id -> approved draft
        "rejected":         set(),            # set of thread_ids
        "sent":             set(),            # set of thread_ids
        "booked":           {},               # thread_id -> created event dict
        "current_phase":    "Inbox & Triage",
        "pipeline_running": False,
        "pipeline_log":     [],
        "source":           "Gmail (via engine.py)",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


_init_session_state()

# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

def render_sidebar() -> None:
    """Render the sidebar: title, pipeline button, source selector, nav."""
    with st.sidebar:
        # Brand
        st.markdown("""
        <div style="padding:1.25rem 0.5rem 0.75rem; text-align:center;">
            <div style="font-size:2rem; margin-bottom:0.3rem;">✍️</div>
            <div style="font-size:1.05rem; font-weight:700; color:#e6edf3; letter-spacing:-0.01em;">The Draft Desk</div>
            <div style="font-size:0.75rem; color:#7d8590; margin-top:0.2rem;">AI-powered email assistant</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<hr style='margin:0.75rem 0;'>", unsafe_allow_html=True)

        # Run Full Pipeline CTA
        if st.button(
            "⚡  Run Full Pipeline",
            type="primary",
            use_container_width=True,
            key="btn_run_pipeline",
        ):
            st.session_state.pipeline_running = True
            st.rerun()
        st.markdown(
            "<div style='font-size:0.72rem;color:#7d8590;text-align:center;margin-top:0.3rem;margin-bottom:0.75rem;'>"
            "Fetch · Triage · Draft → Approval Gate"
            "</div>",
            unsafe_allow_html=True,
        )

        st.markdown("<hr style='margin:0.5rem 0;'>", unsafe_allow_html=True)

        # Source selector
        st.markdown("<div class='section-title' style='padding:0 0.25rem;'>📡 Email Source</div>", unsafe_allow_html=True)
        _source_options = ["Gmail (via engine.py)", "Sample threads for demo"]
        st.radio(
            "source",
            _source_options,
            index=_source_options.index(st.session_state.get("source", "Gmail (via engine.py)")),
            label_visibility="collapsed",
            key="source",
        )

        st.markdown("<hr style='margin:0.5rem 0;'>", unsafe_allow_html=True)

        # Workflow nav
        st.markdown("<div class='section-title' style='padding:0 0.25rem;'>📂 Workflow</div>", unsafe_allow_html=True)

        phases = ["Inbox & Triage", "Draft Generation", "Approval Gate", "Export Proof"]
        icon_map = {
            "Inbox & Triage":   "📥",
            "Draft Generation": "✍️",
            "Approval Gate":    "✅",
            "Export Proof":     "📤",
        }

        for phase in phases:
            is_active = st.session_state.current_phase == phase
            if is_active:
                st.markdown(
                    f"<div style='background:#21262d;border:1px solid #30363d;border-left:3px solid #58a6ff;"
                    f"border-radius:8px;padding:0.55rem 0.9rem;font-size:0.85rem;font-weight:600;"
                    f"color:#58a6ff;margin-bottom:4px;'>{icon_map[phase]} {phase}</div>",
                    unsafe_allow_html=True,
                )
            else:
                if st.button(
                    f"{icon_map[phase]}  {phase}",
                    use_container_width=True,
                    key=f"nav_{phase}",
                ):
                    st.session_state.current_phase = phase
                    st.rerun()

        st.markdown("<hr style='margin:0.75rem 0;'>", unsafe_allow_html=True)

        # Status footer
        triaged = st.session_state.get("triaged", [])
        drafts  = st.session_state.get("drafts", {})
        approved = st.session_state.get("approved", {})
        st.markdown(f"""
        <div style="font-size:0.75rem; color:#7d8590; padding:0 0.25rem;">
            <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
                <span>Threads</span><span style="color:#c9d1d9;font-weight:500;">{len(triaged)}</span>
            </div>
            <div style="display:flex;justify-content:space-between;margin-bottom:4px;">
                <span>Drafts</span><span style="color:#c9d1d9;font-weight:500;">{len(drafts)}</span>
            </div>
            <div style="display:flex;justify-content:space-between;">
                <span>Approved</span><span style="color:#3fb950;font-weight:500;">{len(approved)}</span>
            </div>
        </div>
        """, unsafe_allow_html=True)


render_sidebar()

# ---------------------------------------------------------------------------
# Phase rendering
# ---------------------------------------------------------------------------

def render_phase() -> None:
    """Render the UI for whichever phase is currently active."""
    # ---------------------------------------------------------------------------
    # Phase 1 — Inbox & Triage
    # ---------------------------------------------------------------------------
    if st.session_state.current_phase == "Inbox & Triage":
        st.markdown("""
        <div class="page-hero">
            <h1>📥 Inbox &amp; Triage</h1>
            <p>Pull threads from your inbox and let AI classify them by priority — urgent, needs-reply, FYI, or ignore.</p>
        </div>
        """, unsafe_allow_html=True)

        col_pull, col_space = st.columns([1, 3])
        with col_pull:
            pull_clicked = st.button(
                "🔍  Pull & Triage Threads", type="primary", use_container_width=True
            )

        if pull_clicked:
            with st.spinner("Fetching and triaging threads…"):
                if st.session_state.source == "Gmail (via engine.py)":
                    try:
                        st.session_state.threads = fetch_from_gmail(max_results=10)
                    except Exception as e:
                        st.error(f"Failed to fetch from Gmail: {e}")
                        st.session_state.threads = []
                else:
                    st.session_state.threads = load_sample_threads()

                if st.session_state.threads:
                    st.session_state.triaged = run_triage_pipeline(
                        st.session_state.threads, st.session_state.source
                    )
                else:
                    st.warning("No threads found.")

        triaged = st.session_state.triaged

        if not triaged:
            st.markdown("""
            <div class="status-strip strip-info" style="margin-top:1.5rem;">
                💡 Click <strong>Pull &amp; Triage Threads</strong> to fetch and classify your inbox.
            </div>
            """, unsafe_allow_html=True)
        else:
            actionable_count = sum(1 for t in triaged if t.get("priority") in ("urgent", "needs-reply"))
            fyi_count        = sum(1 for t in triaged if t.get("priority") == "fyi")
            ignore_count     = sum(1 for t in triaged if t.get("priority") == "ignore")

            # Summary stat row
            st.markdown("<div style='height:1.25rem;'></div>", unsafe_allow_html=True)
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total Threads",  len(triaged))
            c2.metric("🔴🟡 Actionable", actionable_count)
            c3.metric("🔵 FYI",         fyi_count)
            c4.metric("⚪ Ignore",       ignore_count)

            st.markdown("<hr>", unsafe_allow_html=True)

            _priority_labels = {
                "urgent":      ("🔴", "Urgent",      "badge-urgent"),
                "needs-reply": ("🟡", "Needs Reply",  "badge-reply"),
                "fyi":         ("🔵", "FYI",          "badge-fyi"),
                "ignore":      ("⚪", "Ignore",        "badge-ignore"),
            }

            for priority in PRIORITY_ORDER:
                group = [t for t in triaged if t.get("priority") == priority]
                if not group:
                    continue

                emoji, label, badge_cls = _priority_labels.get(priority, ("⚪", priority.title(), "badge-ignore"))
                st.markdown(f"<div class='section-title'>{emoji} {label} &nbsp;·&nbsp; {len(group)} thread{'s' if len(group)!=1 else ''}</div>", unsafe_allow_html=True)

                for thread in group:
                    subject = thread.get("subject", "(no subject)")
                    reason  = thread.get("reason", "")
                    category = thread.get("category", "")

                    with st.expander(f"{subject}"):
                        meta_col, _ = st.columns([3, 1])
                        with meta_col:
                            st.markdown(
                                f"<span class='badge {badge_cls}'>{priority.replace('-',' ').upper()}</span>"
                                f"&nbsp;<span style='font-size:0.8rem;color:#7d8590;'>{category}</span>",
                                unsafe_allow_html=True,
                            )
                            st.markdown(f"<div style='font-size:0.88rem;color:#c9d1d9;margin-top:0.6rem;'>{reason}</div>", unsafe_allow_html=True)

                        st.markdown("<hr style='margin:0.75rem 0;'>", unsafe_allow_html=True)
                        msgs = thread.get("messages", [])
                        for msg in msgs:
                            st.markdown(
                                f"<div class='msg-bubble'>"
                                f"<div class='msg-meta'><span class='msg-sender'>{msg.get('from','?')}</span>"
                                f"<span>·</span><span>{msg.get('date','')}</span></div>"
                                f"<div class='msg-body'>{msg.get('body','')}</div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

                st.markdown("<div style='margin-bottom:0.5rem;'></div>", unsafe_allow_html=True)

    # ---------------------------------------------------------------------------
    # Phase 2 — Draft Generation
    # ---------------------------------------------------------------------------
    elif st.session_state.current_phase == "Draft Generation":
        st.markdown("""
        <div class="page-hero">
            <h1>✍️ Draft Generation</h1>
            <p>Generate AI-powered reply drafts for all urgent and needs-reply threads in one shot.</p>
        </div>
        """, unsafe_allow_html=True)

        triaged = st.session_state.triaged
        actionable = [t for t in triaged if t.get("priority") in ("urgent", "needs-reply")]

        if not triaged:
            st.markdown("""<div class="status-strip strip-info">
                💡 Go to <strong>Inbox &amp; Triage</strong> first to pull and classify threads.
            </div>""", unsafe_allow_html=True)
        elif not actionable:
            st.markdown("""<div class="status-strip strip-success">
                ✅ No actionable threads — all threads are FYI or ignore. Head to <strong>Approval Gate</strong>.
            </div>""", unsafe_allow_html=True)
        else:
            existing_ids   = set(st.session_state.drafts.keys())
            actionable_ids = {t.get("id", t.get("thread_id", f"idx_{i}")) for i, t in enumerate(actionable)}
            all_generated  = actionable_ids.issubset(existing_ids) and bool(existing_ids)

            col_btn, col_info = st.columns([1, 3])
            with col_btn:
                generate_clicked = st.button(
                    "🚀  Generate All Drafts",
                    type="primary",
                    use_container_width=True,
                    disabled=all_generated,
                )
            with col_info:
                if all_generated:
                    st.markdown(f"<div class='status-strip strip-success' style='margin:0;'>✅ All {len(actionable)} drafts generated</div>", unsafe_allow_html=True)
                else:
                    st.markdown(f"<div class='status-strip strip-info' style='margin:0;'>⚡ {len(actionable)} thread(s) ready to draft</div>", unsafe_allow_html=True)

            if generate_clicked:
                from draft_machine import draft_reply
                progress_bar = st.progress(0, text="Starting…")
                status_text  = st.empty()
                for idx, thread in enumerate(actionable):
                    thread_id = thread.get("id", thread.get("thread_id", f"idx_{idx}"))
                    subject   = thread.get("subject", "(no subject)")
                    status_text.markdown(f"<div class='status-strip strip-info'>✍️ Drafting: <strong>{subject}</strong></div>", unsafe_allow_html=True)
                    try:
                        draft = draft_reply(thread)
                        st.session_state.drafts[thread_id] = draft
                    except Exception as e:
                        st.session_state.drafts[thread_id] = f"*[Draft generation failed: {e}]*"
                    progress_bar.progress((idx + 1) / len(actionable), text=f"{idx+1} of {len(actionable)} drafts")
                status_text.markdown(f"<div class='status-strip strip-success'>✅ All {len(actionable)} drafts generated!</div>", unsafe_allow_html=True)
                all_generated = True

            st.markdown("<hr>", unsafe_allow_html=True)

            for idx, thread in enumerate(actionable):
                thread_id  = thread.get("id", thread.get("thread_id", f"idx_{idx}"))
                subject    = thread.get("subject", "(no subject)")
                priority   = thread.get("priority", "")
                draft_text = st.session_state.drafts.get(thread_id)
                has_draft  = draft_text is not None

                _priority_labels = {"urgent":"badge-urgent","needs-reply":"badge-reply"}
                badge_cls = _priority_labels.get(priority, "badge-ignore")
                status_dot = "✅" if has_draft else "⏳"

                with st.expander(f"{status_dot}  {subject}", expanded=has_draft):
                    left_col, right_col = st.columns(2)

                    with left_col:
                        st.markdown("<div class='col-header'>📎 Original Thread</div>", unsafe_allow_html=True)
                        msgs = thread.get("messages", [])
                        if msgs:
                            latest = msgs[-1]
                            st.markdown(
                                f"<div class='msg-bubble'>"
                                f"<div class='msg-meta'><span class='msg-sender'>{latest.get('from','?')}</span>"
                                f"<span>·</span><span>{latest.get('date','')}</span></div>"
                                f"<div class='msg-body'>{latest.get('body','')}</div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )
                        else:
                            st.caption("No messages in this thread.")

                        if len(msgs) > 1:
                            with st.expander("Show full thread history"):
                                for msg in msgs[:-1]:
                                    st.markdown(
                                        f"<div class='msg-bubble'>"
                                        f"<div class='msg-meta'><span class='msg-sender'>{msg.get('from','?')}</span>"
                                        f"<span>·</span><span>{msg.get('date','')}</span></div>"
                                        f"<div class='msg-body'>{msg.get('body','')}</div>"
                                        f"</div>",
                                        unsafe_allow_html=True,
                                    )

                    with right_col:
                        st.markdown("<div class='col-header'>✍️ AI Draft Reply</div>", unsafe_allow_html=True)
                        if has_draft:
                            st.markdown(f"<div class='draft-box'>{draft_text}</div>", unsafe_allow_html=True)
                        else:
                            st.markdown("<div class='status-strip strip-warn'>⏳ Click Generate All Drafts to create this draft.</div>", unsafe_allow_html=True)

            if all_generated:
                st.markdown("<hr>", unsafe_allow_html=True)
                st.markdown("""<div class="status-strip strip-success">
                    🎉 All drafts are ready! Head to <strong>Approval Gate</strong> to review and send.
                </div>""", unsafe_allow_html=True)

    # ---------------------------------------------------------------------------
    # Phase 3 — Approval Gate
    # ---------------------------------------------------------------------------
    elif st.session_state.current_phase == "Approval Gate":
        st.markdown("""
        <div class="page-hero">
            <h1>✅ Approval Gate</h1>
            <p>Review, edit, approve, or reject each AI-generated draft. Approved drafts can be sent directly from here.</p>
        </div>
        """, unsafe_allow_html=True)

        # ------------------------------------------------------------------
        # Pipeline execution log
        # ------------------------------------------------------------------
        _pipeline_log: list = st.session_state.get("pipeline_log", [])
        if _pipeline_log:
            with st.expander("🗒️ Pipeline Execution Log", expanded=False):
                for _entry in _pipeline_log:
                    _upper = _entry.upper()
                    if "ERROR" in _upper or "FAILED" in _upper:
                        st.markdown(f"<div style='font-size:0.83rem;color:#ff7b72;padding:2px 0;'>❌ {_entry}</div>", unsafe_allow_html=True)
                    else:
                        st.markdown(f"<div style='font-size:0.83rem;color:#7d8590;padding:2px 0;'>✅ {_entry}</div>", unsafe_allow_html=True)
                st.markdown("<hr style='margin:0.75rem 0;'>", unsafe_allow_html=True)
                if st.button("🗑️ Clear log", key="btn_clear_pipeline_log"):
                    st.session_state.pipeline_log = []
                    st.rerun()
            st.markdown("<div style='margin-bottom:1rem;'></div>", unsafe_allow_html=True)

        # Gather threads that have drafts
        triaged = st.session_state.triaged
        actionable = [
            t for t in triaged
            if t.get("priority") in ("urgent", "needs-reply")
        ]

        # Filter threads with actual draft text (skip those without drafts yet)
        pending = []
        for t in actionable:
            tid = t.get("id", t.get("thread_id", ""))
            if tid in st.session_state.drafts and st.session_state.drafts.get(tid):
                pending.append(t)

        if not pending:
            st.info(
                "No drafts to review. Go to **Draft Generation** first to "
                "generate AI replies for your actionable threads."
            )
        else:
            # Count statuses
            approved_ids = set(st.session_state.approved.keys())
            rejected_ids = st.session_state.rejected
            total = len(pending)
            approved_count = sum(1 for t in pending if (t.get("id", t.get("thread_id", ""))) in approved_ids)
            rejected_count = sum(1 for t in pending if (t.get("id", t.get("thread_id", ""))) in rejected_ids)
            pending_count = total - approved_count - rejected_count

            # Status bar
            col_a, col_b, col_c = st.columns(3)
            with col_a:
                st.metric("✅ Approved", approved_count)
            with col_b:
                st.metric("❌ Rejected", rejected_count)
            with col_c:
                st.metric("⏳ Pending", pending_count)

            st.markdown("---")

            all_reviewed = pending_count == 0 and total > 0

            for thread in pending:
                thread_id = thread.get("id", thread.get("thread_id", ""))
                subject = thread.get("subject", "(no subject)")
                priority = thread.get("priority", "")
                priority_emoji = PRIORITY_EMOJI.get(priority, "⚪")
                draft_text = st.session_state.drafts.get(thread_id, "")
                is_approved = thread_id in approved_ids
                is_rejected = thread_id in rejected_ids

                # Derive a unique text_area key per render
                edit_key = f"edit_{thread_id}"
                stored_edit = st.session_state.get(edit_key, "")

                if is_approved:
                    status_tag = "✅ Approved"
                elif is_rejected:
                    status_tag = "❌ Rejected"
                else:
                    status_tag = "⏳ Pending"

                with st.expander(
                    f"{priority_emoji} **{subject}** — *{status_tag}*",
                    expanded=not (is_approved or is_rejected),
                ):
                    left_col, right_col = st.columns(2)

                    # --- LEFT: Full original thread ---
                    with left_col:
                        st.markdown("<div class='col-header'>📎 Original Thread</div>", unsafe_allow_html=True)
                        msgs = thread.get("messages", [])
                        for msg in msgs:
                            st.markdown(
                                f"<div class='msg-bubble'>"
                                f"<div class='msg-meta'><span class='msg-sender'>{msg.get('from','?')}</span>"
                                f"<span>·</span><span>{msg.get('date','')}</span></div>"
                                f"<div class='msg-body'>{msg.get('body','')}</div>"
                                f"</div>",
                                unsafe_allow_html=True,
                            )

                    # --- RIGHT: Editable draft + actions ---
                    with right_col:
                        st.markdown("<div class='col-header'>✍️ Draft Reply</div>", unsafe_allow_html=True)

                        is_sent = thread_id in st.session_state.sent

                        if is_approved:
                            if is_sent:
                                st.markdown("<div class='status-strip strip-sent'>📤 Sent — this reply has been dispatched.</div>", unsafe_allow_html=True)
                                st.markdown(f"<div class='draft-box-approved'>{st.session_state.approved.get(thread_id, draft_text)}</div>", unsafe_allow_html=True)
                            else:
                                st.markdown("<div class='status-strip strip-success'>✅ Approved and ready to send.</div>", unsafe_allow_html=True)
                                st.markdown(f"<div class='draft-box-approved'>{st.session_state.approved.get(thread_id, draft_text)}</div>", unsafe_allow_html=True)

                                # --------------------------------------------------
                                # Resolve the reply recipient.
                                # Use the FIRST message's sender (thread originator).
                                # This avoids sending back to yourself when you've
                                # already replied mid-thread and msgs[-1] is you.
                                # --------------------------------------------------
                                msgs = thread.get("messages", [])
                                recipient_raw = msgs[0].get("from", "") if msgs else ""
                                recipient = _extract_email_address(recipient_raw)

                                # Detect sample-thread IDs (e.g. "thread-001") which
                                # are not valid Gmail thread IDs — sending would 404.
                                _is_sample_thread = not thread_id.startswith("1") or len(thread_id) < 10

                                if _is_sample_thread:
                                    st.markdown("""<div class="status-strip strip-info">
                                        ℹ️ <strong>Demo thread</strong> — switch source to <strong>Gmail (via engine.py)</strong> to send real emails.
                                    </div>""", unsafe_allow_html=True)
                                else:
                                    # Determine if this is a meeting-request thread
                                    _cat = thread.get("category", "").lower()
                                    _combined_text = f"{subject} {' '.join(m.get('body', '') for m in msgs)}".lower()
                                    _meeting_keywords = [
                                        "meeting", "schedule", "slot", "walkthrough",
                                        "30-minute", "30 min", "call", "sync",
                                        "let's hop on", "jump on a", "book",
                                    ]
                                    is_meeting_req = (
                                        _cat == "meeting-request"
                                        or any(kw in _combined_text for kw in _meeting_keywords)
                                    )
                                    is_booked = thread_id in st.session_state.booked

                                    if is_meeting_req and is_booked:
                                        # Already booked – show calendar link
                                        event = st.session_state.booked[thread_id]
                                        html_link = event.get("htmlLink", "")
                                        if html_link:
                                            st.markdown(
                                                f'📅 **Meeting booked:** [View in Calendar]({html_link})'
                                            )
                                        else:
                                            st.info("📅 **Meeting booked** — event created.")
                                    elif is_meeting_req:
                                        # Two-column layout: Send + Book Meeting
                                        action_cols = st.columns(2)
                                        with action_cols[0]:
                                            if st.button(
                                                "📤 Send",
                                                key=f"send_{thread_id}",
                                                type="primary",
                                                use_container_width=True,
                                            ):
                                                send_reply_fn = _get_send_reply()
                                                try:
                                                    result = send_reply_fn(
                                                        thread_id=thread_id,
                                                        to=recipient,
                                                        subject=subject,
                                                        body=st.session_state.approved.get(thread_id, draft_text),
                                                    )
                                                    st.session_state.sent.add(thread_id)
                                                    st.success(f"✅ Reply sent to {recipient}!")
                                                    if result.get("message_id"):
                                                        log_action(
                                                            action_type="sent",
                                                            thread_subject=thread.get("subject", ""),
                                                            detail=recipient,
                                                            action_id=result["message_id"],
                                                        )
                                                    st.rerun()
                                                except Exception as e:
                                                    st.error(f"Failed to send reply: {e}")

                                        with action_cols[1]:
                                            if st.button(
                                                "📅 Book Meeting",
                                                key=f"book_{thread_id}",
                                                type="primary",
                                                use_container_width=True,
                                            ):
                                                parse_req, find_slot, create_evt = _get_calendar_engine()
                                                with st.spinner("Parsing meeting request…"):
                                                    details = parse_req(thread)
                                                if "parsing_error" in details:
                                                    st.error(f"Could not parse meeting: {details['parsing_error']}")
                                                else:
                                                    st.info(
                                                        f"**Topic:** {details['topic']}  \n"
                                                        f"**Proposed times:** {details['proposed_times']}  \n"
                                                        f"**Attendees:** {details['attendees']}  \n"
                                                        f"**Duration:** {details['duration_minutes']} min"
                                                    )
                                                    with st.spinner("Checking availability…"):
                                                        try:
                                                            free_slot = find_slot(
                                                                details["proposed_times"],
                                                                details["duration_minutes"],
                                                            )
                                                        except Exception as e:
                                                            st.error(f"Calendar availability check failed: {e}")
                                                            free_slot = None
                                                    if free_slot:
                                                        with st.spinner("Creating calendar event…"):
                                                            try:
                                                                event = create_evt(
                                                                    summary=details["topic"],
                                                                    start_time=free_slot,
                                                                    duration_minutes=details["duration_minutes"],
                                                                    attendees=details["attendees"],
                                                                    description=f"Auto-created from: {subject}",
                                                                )
                                                                st.session_state.booked[thread_id] = event
                                                                html_link = event.get("htmlLink", "")
                                                                if html_link:
                                                                    st.success(
                                                                        f"✅ Meeting created! [View in Calendar]({html_link})"
                                                                    )
                                                                else:
                                                                    st.success("✅ Meeting created!")
                                                                if event.get("id"):
                                                                    log_action(
                                                                        action_type="booked",
                                                                        thread_subject=thread.get("subject", ""),
                                                                        detail=details.get("topic", thread.get("subject", "")),
                                                                        action_id=event["id"],
                                                                    )
                                                                st.rerun()
                                                            except Exception as e:
                                                                st.error(f"Failed to create event: {e}")
                                                    elif free_slot is None and "Calendar availability" not in str(st.session_state.get("_last_error", "")):
                                                        st.warning(
                                                            "None of the proposed times are free on your calendar."
                                                        )
                                    else:
                                        # Regular (non-meeting) thread – single Send button
                                        if st.button(
                                            "📤 Send",
                                            key=f"send_{thread_id}",
                                            type="primary",
                                            use_container_width=True,
                                        ):
                                            send_reply_fn = _get_send_reply()
                                            try:
                                                result = send_reply_fn(
                                                    thread_id=thread_id,
                                                    to=recipient,
                                                    subject=subject,
                                                    body=st.session_state.approved.get(thread_id, draft_text),
                                                )
                                                st.session_state.sent.add(thread_id)
                                                st.success(f"✅ Reply sent to {recipient}!")
                                                if result.get("message_id"):
                                                    log_action(
                                                        action_type="sent",
                                                        thread_subject=thread.get("subject", ""),
                                                        detail=recipient,
                                                        action_id=result["message_id"],
                                                    )
                                                st.rerun()
                                            except Exception as e:
                                                st.error(f"Failed to send reply: {e}")
                        elif is_rejected:
                            st.markdown("<div class='status-strip strip-warn'>❌ This draft was rejected.</div>", unsafe_allow_html=True)
                            st.markdown(f"<div class='draft-box-rejected'>{draft_text}</div>", unsafe_allow_html=True)
                        else:
                            # Editable text area
                            edited = st.text_area(
                                "Edit draft",
                                value=stored_edit if stored_edit else draft_text,
                                height=250,
                                key=edit_key,
                                label_visibility="collapsed",
                            )

                            # Action buttons
                            btn_cols = st.columns(3)

                            with btn_cols[0]:
                                if st.button(
                                    "✅ Approve",
                                    key=f"approve_{thread_id}",
                                    use_container_width=True,
                                ):
                                    # Save the edited content (or the original if unchanged)
                                    final = st.session_state[edit_key].strip() or draft_text.strip()
                                    st.session_state.approved[thread_id] = final
                                    st.session_state.drafts[thread_id] = final
                                    st.rerun()

                            with btn_cols[1]:
                                if st.button(
                                    "🔄 Regenerate",
                                    key=f"regenerate_{thread_id}",
                                    use_container_width=True,
                                ):
                                    from draft_machine import draft_reply

                                    try:
                                        new_draft = draft_reply(thread)
                                        st.session_state.drafts[thread_id] = new_draft
                                        st.session_state[edit_key] = new_draft
                                    except Exception as e:
                                        st.error(f"Regeneration failed: {e}")
                                    st.rerun()

                            with btn_cols[2]:
                                if st.button(
                                    "❌ Reject",
                                    key=f"reject_{thread_id}",
                                    use_container_width=True,
                                ):
                                    st.session_state.rejected.add(thread_id)
                                    st.rerun()

            # All reviewed celebration
            if all_reviewed:
                st.markdown("<hr>", unsafe_allow_html=True)
                st.balloons()
                st.markdown(
                    f"<div class='status-strip strip-success' style='font-size:1rem;padding:1rem 1.25rem;'>"
                    f"🎉 All <strong>{total}</strong> drafts reviewed — "
                    f"<strong>{approved_count}</strong> approved, <strong>{rejected_count}</strong> rejected. "
                    f"Head to <strong>Export Proof</strong> to download."
                    f"</div>",
                    unsafe_allow_html=True,
                )

    # ---------------------------------------------------------------------------
    # Phase 4 — Export Proof
    # ---------------------------------------------------------------------------
    elif st.session_state.current_phase == "Export Proof":
        st.markdown("""
        <div class="page-hero">
            <h1>📤 Export Proof</h1>
            <p>Preview approved drafts and download a shareable proof document with the full action log.</p>
        </div>
        """, unsafe_allow_html=True)

        approved_dict = st.session_state.approved
        triaged_list  = st.session_state.triaged

        if not approved_dict:
            st.markdown("""<div class="status-strip strip-info">
                💡 No approved drafts yet. Go to <strong>Approval Gate</strong> to review and approve your drafts.
            </div>""", unsafe_allow_html=True)
        else:
            st.markdown(
                f"<div class='status-strip strip-success'>✅ <strong>{len(approved_dict)}</strong> approved draft(s) ready for export.</div>",
                unsafe_allow_html=True,
            )

            st.markdown("<hr>", unsafe_allow_html=True)

            for thread_id, draft_text in approved_dict.items():
                thread = None
                for t in triaged_list:
                    tid = t.get("id", t.get("thread_id", ""))
                    if tid == thread_id:
                        thread = t
                        break

                subject  = thread.get("subject", "(no subject)") if thread else "(unknown)"
                priority = thread.get("priority", "") if thread else ""
                _priority_labels = {"urgent":"badge-urgent","needs-reply":"badge-reply","fyi":"badge-fyi","ignore":"badge-ignore"}
                badge_cls = _priority_labels.get(priority, "badge-ignore")

                with st.expander(f"✅  {subject}", expanded=True):
                    left_col, right_col = st.columns(2)

                    with left_col:
                        st.markdown("<div class='col-header'>📎 Original Thread</div>", unsafe_allow_html=True)
                        if thread:
                            for msg in thread.get("messages", []):
                                st.markdown(
                                    f"<div class='msg-bubble'>"
                                    f"<div class='msg-meta'><span class='msg-sender'>{msg.get('from','?')}</span>"
                                    f"<span>·</span><span>{msg.get('date','')}</span></div>"
                                    f"<div class='msg-body'>{msg.get('body','')}</div>"
                                    f"</div>",
                                    unsafe_allow_html=True,
                                )

                    with right_col:
                        st.markdown(
                            f"<div class='col-header'>✍️ Approved Draft &nbsp;"
                            f"<span class='badge {badge_cls}'>{priority.replace('-',' ').upper() if priority else ''}</span></div>",
                            unsafe_allow_html=True,
                        )
                        st.markdown(f"<div class='draft-box-approved'>{draft_text}</div>", unsafe_allow_html=True)

            st.markdown("<hr>", unsafe_allow_html=True)

            # Download buttons
            md_content   = generate_proof_markdown(approved_dict, triaged_list)
            html_content = generate_proof_html(approved_dict, triaged_list)

            col_md, col_html = st.columns(2)
            with col_md:
                st.download_button(
                    label="📄  Download Proof (Markdown)",
                    data=md_content,
                    file_name="draft-desk-proof.md",
                    mime="text/markdown",
                    use_container_width=True,
                    type="primary",
                )
            with col_html:
                st.download_button(
                    label="🌐  Download Proof (HTML)",
                    data=html_content,
                    file_name="draft-desk-proof.html",
                    mime="text/html",
                    use_container_width=True,
                    type="primary",
                )

            st.markdown(
                "<div style='font-size:0.78rem;color:#7d8590;margin-top:0.6rem;text-align:center;'>"
                "Markdown is great for archiving · HTML is a styled, shareable document with the full action log"
                "</div>",
                unsafe_allow_html=True,
            )

            # ------------------------------------------------------------------
            # Action Log
            # ------------------------------------------------------------------
            st.markdown("<hr>", unsafe_allow_html=True)
            st.markdown("<div class='section-title'>📋 Action Log</div>", unsafe_allow_html=True)

            _action_log = get_action_log()
            if not _action_log:
                st.markdown("""<div class="status-strip strip-info">No actions logged yet.</div>""", unsafe_allow_html=True)
            else:
                _header_cols = st.columns([1, 2, 2, 2])
                for col, label in zip(_header_cols, ["Type", "Thread Subject", "Detail", "Time"]):
                    col.markdown(f"<div style='font-size:0.72rem;font-weight:600;text-transform:uppercase;letter-spacing:0.5px;color:#7d8590;padding-bottom:0.3rem;border-bottom:1px solid #21262d;'>{label}</div>", unsafe_allow_html=True)

                for _entry in _action_log:
                    _atype = _entry.get("action_type", "")
                    _icon  = "📨" if _atype == "sent" else "📅"
                    _badge_cls = "badge-fyi" if _atype == "sent" else "badge-reply"
                    try:
                        from datetime import datetime
                        _ts = datetime.fromisoformat(_entry.get("timestamp", ""))
                        _ts_str = _ts.astimezone().strftime("%b %d · %I:%M %p")
                    except (ValueError, TypeError):
                        _ts_str = _entry.get("timestamp", "")

                    _c1, _c2, _c3, _c4 = st.columns([1, 2, 2, 2])
                    with _c1:
                        st.markdown(f"<span class='badge {_badge_cls}'>{_icon} {_atype.upper()}</span>", unsafe_allow_html=True)
                    with _c2:
                        st.markdown(f"<div style='font-size:0.88rem;font-weight:500;color:#c9d1d9;padding:0.4rem 0;'>{_entry.get('thread_subject','')}</div>", unsafe_allow_html=True)
                    with _c3:
                        st.markdown(f"<div style='font-size:0.83rem;color:#8b949e;padding:0.4rem 0;font-family:monospace;'>{_entry.get('detail','')}</div>", unsafe_allow_html=True)
                    with _c4:
                        st.markdown(f"<div style='font-size:0.8rem;color:#7d8590;padding:0.4rem 0;'>{_ts_str}</div>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    """Route the main content area: pipeline UI or normal phase view."""
    if st.session_state.get("pipeline_running", False):
        _render_pipeline_execution()
    else:
        render_phase()


main()
