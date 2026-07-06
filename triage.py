import os
import google.generativeai as genai
from dotenv import load_dotenv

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
    return os.environ.get("GEMINI_API_KEY")

genai.configure(api_key=_get_api_key())
model = genai.GenerativeModel("gemini-2.0-flash")


def triage_thread(sender: str, subject: str, snippet: str) -> dict:
    try:
        prompt = f"""
    You are an intelligent email assistant helping triage an inbox.

    Given this email thread metadata, classify it:

    Sender: {sender}
    Subject: {subject}
    Preview: {snippet}

    Respond in this exact format:
    Priority: <urgent | needs-reply | fyi | ignore>
    Category: <one short tag like: meeting-request, follow-up, newsletter, billing, job-app, social, admin, other>
    Reason: <one sentence explaining why>
    """
        response = model.generate_content(prompt)
        return parse_triage_response(response.text)
    except Exception:
        # Fallback: rule-based classification when API quota is exhausted
        return _fallback_triage(sender, subject, snippet)


def _fallback_triage(sender: str, subject: str, snippet: str) -> dict:
    """Rule-based fallback when the Gemini API quota is exceeded."""
    subj_lower = subject.lower()
    sender_lower = sender.lower()

    # Urgent keywords
    urgent_keywords = ["urgent", "asap", "deadline", "eod", "security alert",
                       "account", "password", "reset", "verify", "alert"]
    for kw in urgent_keywords:
        if kw in subj_lower or kw in sender_lower:
            return {"priority": "urgent", "category": "admin",
                    "reason": f"Contains keyword '{kw}' indicating urgency."}

    # Needs-reply keywords
    reply_keywords = ["meeting", "call", "interview", "reminder", "invitation",
                      "assignment", "submission", "question", "feedback"]
    for kw in reply_keywords:
        if kw in subj_lower:
            return {"priority": "needs-reply", "category": "follow-up",
                    "reason": f"Subject suggests a reply is expected ('{kw}')."}

    # Newsletter / marketing senders
    newsletter_domains = ["newsletter", "mail.", "marketing", "engage.", "no-reply"]
    for domain in newsletter_domains:
        if domain in sender_lower:
            return {"priority": "ignore", "category": "newsletter",
                    "reason": f"From a newsletter/marketing sender ('{domain}')."}

    # Social / promotional
    social_keywords = ["sale", "deal", "offer", "discount", "digest", "your weekly",
                       "top stories", "check out"]
    for kw in social_keywords:
        if kw in subj_lower:
            return {"priority": "ignore", "category": "social",
                    "reason": f"Social or promotional content ('{kw}')."}

    return {"priority": "fyi", "category": "other",
            "reason": "No urgency or action detected."}


def parse_triage_response(text: str) -> dict:
    result = {
        "priority": "unknown",
        "category": "other",
        "reason": ""
    }

    for line in text.strip().split("\n"):
        if line.startswith("Priority:"):
            result["priority"] = line.replace("Priority:", "").strip().lower()

        elif line.startswith("Category:"):
            result["category"] = line.replace("Category:", "").strip().lower()

        elif line.startswith("Reason:"):
            result["reason"] = line.replace("Reason:", "").strip()

    return result


def triage_inbox(threads: list) -> list:
    triaged = []

    for i, thread in enumerate(threads):
        # Small delay between calls to avoid hitting free-tier rate limits
        if i > 0 and i % 5 == 0:
            import time
            time.sleep(2)

        label = triage_thread(
            sender=thread["sender"],
            subject=thread["subject"],
            snippet=thread["snippet"]
        )

        triaged.append({**thread, **label})
    priority_order = {
        "urgent": 0,
        "needs-reply": 1,
        "fyi": 2,
        "ignore": 3,
        "unknown": 4
    }

    triaged.sort(key=lambda x: priority_order.get(x["priority"], 4))

    return triaged


if __name__ == "__main__":
    sample_threads = [
        {
            "sender": "boss@company.com",
            "subject": "Need your input by EOD",
            "snippet": "Can you review the attached proposal before 5pm?"
        },
        {
            "sender": "newsletter@medium.com",
            "subject": "Top stories for you this week",
            "snippet": "Here's what's trending in tech..."
        },
        {
            "sender": "recruiter@startup.io",
            "subject": "Quick call this week?",
            "snippet": "Hi, I came across your profile and wanted to connect..."
        }
    ]

    results = triage_inbox(sample_threads)

    for r in results:
        print(f"[{r['priority'].upper()}] [{r['category']}] {r['subject']} - {r['reason']}")