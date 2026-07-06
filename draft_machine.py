import os
import sys
from dotenv import load_dotenv
import google.generativeai as genai

from context_builder import assemble_context

load_dotenv()

def _get_api_key() -> str | None:
    """Return GEMINI_API_KEY from st.secrets (Streamlit Cloud) or env/.env."""
    try:
        import streamlit as st
        key = st.secrets.get("GEMINI_API_KEY")
        if key:
            return key
    except Exception:
        pass
    return os.getenv("GEMINI_API_KEY")

API_KEY = _get_api_key()

MODEL_NAME = "gemini-2.5-flash"


def _build_prompt_with_drafting_rules(system_prompt, user_prompt):
    """Append drafting constraints to the prompt."""
    rules = (
        "\n\n"
        "=== Drafting Rules (CRITICAL — follow every rule) ===\n"
        "1. ONE-ASK RULE: Every email has exactly ONE clear question or ONE clear response. "
        "Do not ask multiple questions or make multiple requests.\n"
        "2. LENGTH CONTROL: Match the thread's energy. Max 5 sentences. "
        "Use numbered points if that fits the style.\n"
        "3. NO AI FILLER: Never say 'I hope this finds you well', "
        "'Thank you for reaching out', 'I appreciate your patience' etc. "
        "Stay direct and human.\n"
        "4. STRUCTURE: Acknowledge briefly -> deliver your response -> "
        "ONE clear next step or call to action.\n"
    )
    combined = f"{system_prompt}\n\n{user_prompt}{rules}"
    return combined


def _extract_last_sender(thread):
    """Get the name of the last person who wrote in the thread."""
    if not thread.get("messages"):
        return "the team"
    return thread["messages"][-1]["from"]


def draft_reply(thread):
    """
    Takes a thread dict, calls assemble_context() + Gemini,
    and returns ONLY the draft reply text.
    """
    if not API_KEY:
        raise ValueError(
            "GEMINI_API_KEY not found in .env file. "
            "Make sure you have .env with: GEMINI_API_KEY=your_key_here"
        )

    # Configure Gemini
    genai.configure(api_key=API_KEY)
    model = genai.GenerativeModel(MODEL_NAME)

    # Assemble base context from context_builder
    context = assemble_context(thread)
    full_prompt = _build_prompt_with_drafting_rules(
        context["system"], context["user"]
    )

    response = model.generate_content(full_prompt)
    draft = response.text.strip()
    return draft


def draft_reply_with_metadata(thread):
    """
    Like draft_reply() but returns a dict with:
    - draft: the generated text
    - model: model name
    - subject: thread subject
    - replying_to: last message sender
    """
    if not API_KEY:
        raise ValueError(
            "GEMINI_API_KEY not found in .env file. "
            "Make sure you have .env with: GEMINI_API_KEY=your_key_here"
        )

    genai.configure(api_key=API_KEY)
    model = genai.GenerativeModel(MODEL_NAME)

    context = assemble_context(thread)
    full_prompt = _build_prompt_with_drafting_rules(
        context["system"], context["user"]
    )

    response = model.generate_content(full_prompt)
    draft = response.text.strip()

    return {
        "draft": draft,
        "model": MODEL_NAME,
        "subject": thread.get("subject", "(no subject)"),
        "replying_to": _extract_last_sender(thread),
    }


# --- Demo / test harness ---
if __name__ == "__main__":
    sample_thread = {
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
    }

    print("=" * 70)
    print("DRAFT MACHINE")
    print("=" * 70)

    if not API_KEY:
        print("\n[ERROR] GEMINI_API_KEY not found in .env file.")
        print("Make sure your .env contains: GEMINI_API_KEY=your_key_here")
        sys.exit(1)

    print(f"\nModel: {MODEL_NAME}")
    print(f"Thread: {sample_thread['subject']}")
    print(f"Replying to: {sample_thread['messages'][-1]['from']}")
    print("\nGenerating draft...\n")

    result = draft_reply_with_metadata(sample_thread)

    print("-" * 70)
    print("GENERATED DRAFT:")
    print("-" * 70)
    print(result["draft"])
    print()
    print("-" * 70)
    print("METADATA:")
    print(f"  Model:       {result['model']}")
    print(f"  Subject:     {result['subject']}")
    print(f"  Replying to: {result['replying_to']}")
    print("=" * 70)