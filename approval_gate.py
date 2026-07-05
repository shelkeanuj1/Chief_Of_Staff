import os
import json
import sys
from datetime import datetime

import streamlit as st

# ---------------------------------------------------------------------------
# Imports from the existing project (same directory)
# ---------------------------------------------------------------------------
from context_builder import assemble_context, format_thread_history
from draft_machine import draft_reply_with_metadata

# ---------------------------------------------------------------------------
# SAMPLE_THREADS – 3 realistic email threads
# ---------------------------------------------------------------------------
SAMPLE_THREADS = {
    "Q3 Budget Review": {
        "subject": "Q3 Budget Review",
        "messages": [
            {
                "from": "Meera (Finance)",
                "date": "2026-06-17",
                "body": "Hi team, we need to finalise the Q3 budget allocations by Friday. "
                        "Current spend is tracking 12% over forecast. Please review the attached "
                        "spreadsheet and confirm your team's revised numbers for engineering, "
                        "product, and marketing by EOD Thursday.",
            },
            {
                "from": "Arjun (Engineering)",
                "date": "2026-06-17",
                "body": "Thanks Meera. Engineering can cut the infrastructure line by 8% — "
                        "we've negotiated a better rate with AWS. That should bring us back "
                        "in line. Will send the updated numbers shortly.",
            },
        ],
    },
    "Feature Request: Dark Mode": {
        "subject": "Feature request: Dark mode support",
        "messages": [
            {
                "from": "Priya Sharma (UX Designer)",
                "date": "2026-06-16",
                "body": "Hi all, I'd like to propose we add dark mode support to the dashboard. "
                        "Users have been requesting it in the feedback channel, and our main "
                        "competitor already ships it. I can have mockups ready by Friday.",
            },
            {
                "from": "Ankit Patel (Engineering Lead)",
                "date": "2026-06-17",
                "body": "Priya, that sounds good. Engineering wise it's doable — we already have "
                        "CSS variables in place. I'd estimate about 2 sprints for full implementation "
                        "including testing. We'd need to prioritise this over the export feature though.",
            },
        ],
    },
    "Vendor Onboarding — DataSync": {
        "subject": "Vendor Onboarding — DataSync Integration",
        "messages": [
            {
                "from": "Ravi (Procurement)",
                "date": "2026-06-18",
                "body": "Hey — the DataSync contract is signed. We need to kick off the "
                        "integration next week. Can you loop in the right people from engineering "
                        "and schedule the kickoff call? Also, do we have a point person for API keys?",
            },
            {
                "from": "Sneha (Engineering Manager)",
                "date": "2026-06-18",
                "body": "I've got two engineers who can pick this up starting Monday. "
                        "API keys will be handled by our DevOps team — I'll ask them to "
                        "generate a service account. Let's do the kickoff Wednesday at 10 AM?",
            },
        ],
    },
}

# ---------------------------------------------------------------------------
# Helper: load / save approved drafts
# ---------------------------------------------------------------------------
APPROVED_FILE = "approved_drafts.json"


def load_approved_drafts():
    """Return list of approved drafts from disk."""
    if not os.path.exists(APPROVED_FILE):
        return []
    with open(APPROVED_FILE, "r", encoding="utf-8") as f:
        return json.load(f)


def save_approved_draft(draft_data):
    """Append a single draft dict to the approved-drafts file."""
    drafts = load_approved_drafts()
    drafts.append(draft_data)
    with open(APPROVED_FILE, "w", encoding="utf-8") as f:
        json.dump(drafts, f, indent=2, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Helper: resolve API key
# ---------------------------------------------------------------------------
def resolve_api_key():
    """Return GROQ_API_KEY from st.secrets, os.environ, or None."""
    try:
        return st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY")
    except Exception:
        return os.environ.get("GEMINI_API_KEY")


# ---------------------------------------------------------------------------
# Styling
# ---------------------------------------------------------------------------
DARK_BG = "#1a1a2e"
CARD_BG = "#16213e"
ACCENT = "#0f3460"
TEXT_COLOR = "#e0e0e0"
GREEN = "#4caf50"
RED = "#f44336"

CUSTOM_CSS = f"""
<style>
    /* Force dark background on main containers */
    .stApp, .stApp > div {{
        background-color: {DARK_BG};
        color: {TEXT_COLOR};
    }}
    .stApp header {{ background-color: transparent; }}
    .stSidebar {{ background-color: {CARD_BG}; }}

    /* Card-like boxes for thread messages & draft */
    .thread-card {{
        background-color: {CARD_BG};
        border-left: 4px solid {ACCENT};
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-bottom: 1rem;
    }}
    .thread-card .meta {{
        font-size: 0.85rem;
        color: #a0a0b0;
        margin-bottom: 0.4rem;
    }}
    .thread-card .meta strong {{
        color: {TEXT_COLOR};
    }}
    .thread-card .body {{
        line-height: 1.6;
    }}

    .draft-box {{
        background-color: {CARD_BG};
        border: 1px solid {ACCENT};
        border-radius: 8px;
        padding: 1.2rem;
        line-height: 1.6;
        white-space: pre-wrap;
        font-family: 'Segoe UI', sans-serif;
    }}
    .draft-box .label {{
        font-size: 0.8rem;
        text-transform: uppercase;
        letter-spacing: 0.5px;
        color: #a0a0b0;
        margin-bottom: 0.6rem;
    }}

    /* Status badges */
    .status-badge {{
        display: inline-block;
        padding: 0.3rem 1rem;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.9rem;
    }}
    .status-approved {{
        background-color: {GREEN}22;
        color: {GREEN};
        border: 1px solid {GREEN};
    }}
    .status-rejected {{
        background-color: {RED}22;
        color: {RED};
        border: 1px solid {RED};
    }}

    /* Button overrides */
    .stButton button {{
        font-weight: 600;
    }}
</style>
"""


# ---------------------------------------------------------------------------
# Helper: render a single message card
# ---------------------------------------------------------------------------
def render_message(msg):
    st.markdown(
        f"""<div class="thread-card">
            <div class="meta"><strong>{msg['from']}</strong> &middot; {msg['date']}</div>
            <div class="body">{msg['body']}</div>
        </div>""",
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(page_title="AI Email Approval Gate", layout="wide")
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

st.title("✉️ AI Email Ghostwriter — Approval Gate")
st.markdown(
    "**Principle:** A draft is never sent without your explicit approval. "
    "This is the guardrail that makes AI assistants safe for real use."
)

# ---------------------------------------------------------------------------
# Sidebar — thread selection & draft generation
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("📋 Thread Selection")

    sel_label = "Choose a sample thread"
    selected_name = st.selectbox(sel_label, list(SAMPLE_THREADS.keys()), label_visibility="collapsed")

    st.markdown("---")
    st.caption("Or paste custom thread JSON below:")

    custom_json = st.text_area("Custom thread JSON", height=180, placeholder='{"subject": "...", "messages": [...]}')
    use_custom = st.checkbox("Use custom thread instead of sample", value=False)

    # Resolve the active thread dict
    if use_custom and custom_json.strip():
        try:
            active_thread = json.loads(custom_json.strip())
        except json.JSONDecodeError:
            st.error("Invalid JSON — falling back to sample thread.")
            active_thread = SAMPLE_THREADS[selected_name]
    else:
        active_thread = SAMPLE_THREADS[selected_name]

    st.markdown("---")

    # API key handling
    api_key = resolve_api_key()
    if not api_key:
        st.warning("GEMINI_API_KEY not found in secrets or environment.")
        api_key = st.text_input("Paste your Gemini API key:", type="password")
        if api_key:
            os.environ["GEMINI_API_KEY"] = api_key

    generate_clicked = st.button("🚀 Generate Draft", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Session state initialisation
# ---------------------------------------------------------------------------
if "draft" not in st.session_state:
    st.session_state.draft = None
if "draft_meta" not in st.session_state:
    st.session_state.draft_meta = None
if "status" not in st.session_state:
    st.session_state.status = "none"  # none | approved | editing | rejected
if "selected_thread" not in st.session_state:
    st.session_state.selected_thread = None
if "generation_count" not in st.session_state:
    st.session_state.generation_count = 0
if "edited_text" not in st.session_state:
    st.session_state.edited_text = ""

# ---------------------------------------------------------------------------
# Generate draft when button clicked
# ---------------------------------------------------------------------------
if generate_clicked:
    if not api_key:
        st.sidebar.error("Please provide a GEMINI_API_KEY to generate drafts.")
    else:
        with st.spinner("Generating draft reply…"):
            try:
                result = draft_reply_with_metadata(active_thread)
                st.session_state.draft = result["draft"]
                st.session_state.draft_meta = result
                st.session_state.status = "none"
                st.session_state.selected_thread = active_thread.get("subject", "")
                st.session_state.generation_count += 1
                st.session_state.edited_text = ""
            except Exception as e:
                st.error(f"Draft generation failed: {e}")

# ---------------------------------------------------------------------------
# Main two-column layout
# ---------------------------------------------------------------------------
col_left, col_right = st.columns(2)

# --- LEFT COLUMN: Thread history ---
with col_left:
    st.subheader("📎 Email Thread")
    st.caption(f"**Subject:** {active_thread.get('subject', '(no subject)')}")

    thread_msgs = active_thread.get("messages", [])
    if not thread_msgs:
        st.info("No messages in this thread.")
    else:
        for msg in thread_msgs:
            render_message(msg)

# --- RIGHT COLUMN: Draft reply ---
with col_right:
    st.subheader("✍️ Draft Reply")

    if st.session_state.draft is None:
        st.info("Select a thread and click **Generate Draft** in the sidebar to see a reply here.")
    else:
        meta = st.session_state.draft_meta or {}
        draft_text = st.session_state.draft

        # Show metadata line
        st.caption(
            f"Replying to: **{meta.get('replying_to', '—')}** "
            f"| Model: {meta.get('model', '—')} "
            f"| Generation #{st.session_state.generation_count}"
        )

        # Status badge
        status = st.session_state.status
        if status == "approved":
            st.markdown(
                '<span class="status-badge status-approved">✅ APPROVED — ready to send</span>',
                unsafe_allow_html=True,
            )
            st.success("Draft has been saved to `approved_drafts.json`.", icon="💾")
        elif status == "rejected":
            st.markdown(
                '<span class="status-badge status-rejected">❌ REJECTED — draft discarded</span>',
                unsafe_allow_html=True,
            )
            st.warning("Click **Generate Draft** again to create a new version.")
        elif status == "editing":
            st.info("✏️ Edit the draft below, then click **Approve Edited Version**.")

        # --- Display area ---
        if status == "editing":
            # Editable text area
            edited = st.text_area(
                "Edit draft",
                value=st.session_state.edited_text or draft_text,
                height=280,
                label_visibility="collapsed",
            )
            st.session_state.edited_text = edited

            # Approve edited version
            if st.button("✅ Approve Edited Version", type="primary", use_container_width=True):
                final_text = st.session_state.edited_text.strip()
                if not final_text:
                    st.error("Edited draft cannot be empty.")
                else:
                    st.session_state.draft = final_text
                    st.session_state.status = "approved"
                    save_approved_draft(
                        {
                            "draft": final_text,
                            "subject": meta.get("subject", "(no subject)"),
                            "replying_to": meta.get("replying_to", ""),
                            "model": meta.get("model", ""),
                            "timestamp": datetime.now().isoformat(),
                            "generation": st.session_state.generation_count,
                            "edited": True,
                        }
                    )
                    st.rerun()
        else:
            # Read-only draft display
            st.markdown(
                f'<div class="draft-box"><div class="label">Draft reply</div>{draft_text}</div>',
                unsafe_allow_html=True,
            )

        # --- Action buttons (only when NOT in editing mode) ---
        if status != "editing":
            st.markdown("**Actions**")
            btn_cols = st.columns(3)

            # APPROVE
            with btn_cols[0]:
                if st.button("✅ Approve", use_container_width=True):
                    st.session_state.status = "approved"
                    save_approved_draft(
                        {
                            "draft": draft_text,
                            "subject": meta.get("subject", "(no subject)"),
                            "replying_to": meta.get("replying_to", ""),
                            "model": meta.get("model", ""),
                            "timestamp": datetime.now().isoformat(),
                            "generation": st.session_state.generation_count,
                            "edited": False,
                        }
                    )
                    st.rerun()

            # EDIT
            with btn_cols[1]:
                if st.button("✏️ Edit", use_container_width=True):
                    st.session_state.status = "editing"
                    st.session_state.edited_text = draft_text
                    st.rerun()

            # REJECT
            with btn_cols[2]:
                if st.button("❌ Reject", use_container_width=True):
                    st.session_state.status = "rejected"
                    st.rerun()

# ---------------------------------------------------------------------------
# Footer — show count of approved drafts
# ---------------------------------------------------------------------------
st.markdown("---")
approved_count = len(load_approved_drafts())
st.caption(f"📦 Approved drafts archived: **{approved_count}**")