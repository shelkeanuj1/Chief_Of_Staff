"""
task_logger.py — Persistent action log for The Draft Desk.

Records every email sent or meeting booked during a session so there
is a durable audit trail outside of Streamlit session state.

Log file: action_log.json (same directory as this module)
"""

import json
import os
from datetime import datetime, timezone

_HERE = os.path.dirname(os.path.abspath(__file__))
_LOG_PATH = os.path.join(_HERE, "action_log.json")


def _read_raw() -> list:
    """Return the parsed list from action_log.json, or [] on any read error."""
    if not os.path.exists(_LOG_PATH):
        return []
    try:
        with open(_LOG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except (json.JSONDecodeError, OSError):
        return []


def _write_raw(records: list) -> None:
    """Atomically write *records* to action_log.json."""
    tmp = _LOG_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2, ensure_ascii=False)
    os.replace(tmp, _LOG_PATH)


def log_action(
    action_type: str,
    thread_subject: str,
    detail: str,
    action_id: str,
) -> dict:
    """Append one action record to action_log.json and return it.

    Parameters
    ----------
    action_type : str
        ``"sent"`` for an email reply, ``"booked"`` for a calendar event.
    thread_subject : str
        Subject line of the email thread the action relates to.
    detail : str
        Recipient email address for ``"sent"``; meeting title for ``"booked"``.
    action_id : str
        Gmail ``message_id`` for ``"sent"``; Google Calendar ``event_id`` for
        ``"booked"``.

    Returns
    -------
    dict
        The record that was appended.

    Raises
    ------
    ValueError
        If *action_type* is not ``"sent"`` or ``"booked"``.
    """
    if action_type not in ("sent", "booked"):
        raise ValueError(
            f"action_type must be 'sent' or 'booked', got {action_type!r}"
        )

    record = {
        "id":             action_id,
        "timestamp":      datetime.now(timezone.utc).isoformat(),
        "action_type":    action_type,
        "thread_subject": thread_subject,
        "detail":         detail,
    }

    records = _read_raw()
    records.append(record)
    _write_raw(records)
    return record


def get_action_log() -> list:
    """Return all records from action_log.json.

    Returns
    -------
    list
        Full list of action records (oldest first), or ``[]`` if the file
        does not exist or is empty.
    """
    return _read_raw()


def clear_log() -> None:
    """Overwrite action_log.json with an empty list."""
    _write_raw([])
