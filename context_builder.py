import json
import os

# Directory that contains this file — used to resolve data files regardless
# of the working directory from which the app is launched.
_HERE = os.path.dirname(os.path.abspath(__file__))


def _resolve(path: str) -> str:
    """Return *path* as-is if absolute, otherwise resolve relative to this file."""
    if os.path.isabs(path):
        return path
    return os.path.join(_HERE, path)


def load_tone_profile(path="tone_profile.json"):
    """Reads and returns the tone profile dict from a JSON file."""
    with open(_resolve(path), "r", encoding="utf-8") as f:
        return json.load(f)


def load_past_replies(path="past_replies.json"):
    """Reads and returns a list of past reply examples from a JSON file."""
    with open(_resolve(path), "r", encoding="utf-8") as f:
        return json.load(f)


def format_thread_history(thread):
    """
    Takes a thread dict with "subject" and "messages" (list of {from, date, body})
    and formats it as a readable string showing who said what in order.
    """
    lines = [f"Subject: {thread['subject']}", ""]
    for msg in thread["messages"]:
        lines.append(f"From: {msg['from']}")
        lines.append(f"Date: {msg['date']}")
        lines.append(f"Body:\n{msg['body']}")
        lines.append("---")
    return "\n".join(lines)


def build_system_prompt(tone_profile, past_replies):
    """
    Builds the system prompt that includes:
    - The persona (name, role, tone, formality)
    - Writing rules from the quirks list
    - 2-3 past reply examples formatted as "Here's how {name} writes:"
    """
    name = tone_profile["name"]
    lines = [
        f"You are {name}, a {tone_profile['role']}.",
        f"You write in a {tone_profile['tone']} tone with {tone_profile['formality']} formality.",
        "",
        "=== Writing Rules ===",
    ]
    for i, quirk in enumerate(tone_profile["quirks"], 1):
        lines.append(f"{i}. {quirk}")

    lines.append("")
    lines.append("=== Past Writing Examples ===")
    lines.append(f"Here's how {name} writes:")
    lines.append("")

    # Show up to 3 examples
    for reply in past_replies[:3]:
        lines.append(f"Subject: {reply['subject']}")
        lines.append(reply["body"])
        lines.append("")

    return "\n".join(lines)


def build_user_prompt(thread_formatted):
    """Builds the user message asking for a reply draft."""
    return (
        "Draft a reply to the following email thread in my voice, "
        "following my writing rules and style from the past examples above.\n\n"
        f"{thread_formatted}"
    )


def assemble_context(thread, tone_path="tone_profile.json", replies_path="past_replies.json"):
    """
    The main function that loads everything and returns a dict:
    {"system": system_prompt, "user": user_prompt}
    """
    tone = load_tone_profile(_resolve(tone_path))
    replies = load_past_replies(_resolve(replies_path))
    system_prompt = build_system_prompt(tone, replies)
    thread_formatted = format_thread_history(thread)
    user_prompt = build_user_prompt(thread_formatted)
    return {"system": system_prompt, "user": user_prompt}


# --- Demo / test harness ---
if __name__ == "__main__":
    sample_thread = {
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
    }

    context = assemble_context(sample_thread)
    print("=" * 70)
    print("SYSTEM PROMPT:")
    print("=" * 70)
    print(context["system"])
    print()
    print("=" * 70)
    print("USER PROMPT:")
    print("=" * 70)
    print(context["user"])