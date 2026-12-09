"""Tracks whether each source is actually working, in health.json. Alerts on
Telegram if a source has been erroring for 2 hours straight, or has returned
zero listings for 12 hours after having returned results before -- both are
signs the site changed and the scraper quietly broke.
"""
import json
import os
from datetime import datetime, timedelta, timezone

import notify

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health.json")

ERROR_ALERT_AFTER = timedelta(hours=2)
ZERO_RESULTS_ALERT_AFTER = timedelta(hours=12)


def load():
    if not os.path.exists(STATE_PATH):
        return {}
    with open(STATE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def _now():
    return datetime.now(timezone.utc)


def _parse(ts):
    return datetime.fromisoformat(ts) if ts else None


def record_success(state, source, result_count):
    now = _now()
    entry = state.setdefault(source, {})
    entry["error_since"] = None
    entry["last_success"] = now.isoformat()
    entry["last_result_count"] = result_count
    if result_count > 0:
        entry["zero_since"] = None
        entry["ever_had_results"] = True
    else:
        entry.setdefault("ever_had_results", False)
        if not entry.get("zero_since"):
            entry["zero_since"] = now.isoformat()
    entry["alerted_error"] = False
    if result_count > 0:
        entry["alerted_zero"] = False


def record_error(state, source, error_text):
    now = _now()
    entry = state.setdefault(source, {})
    if not entry.get("error_since"):
        entry["error_since"] = now.isoformat()
    entry["last_error"] = error_text
    entry["last_error_at"] = now.isoformat()


def check_and_alert(state):
    now = _now()
    for source, entry in state.items():
        error_since = _parse(entry.get("error_since"))
        if error_since and not entry.get("alerted_error") and now - error_since > ERROR_ALERT_AFTER:
            notify.notify_text(
                f"⚠️ Source '{source}' has been failing for over 2 hours.\n"
                f"Last error: {entry.get('last_error')}"
            )
            entry["alerted_error"] = True

        zero_since = _parse(entry.get("zero_since"))
        if (
            entry.get("ever_had_results")
            and zero_since
            and not entry.get("alerted_zero")
            and now - zero_since > ZERO_RESULTS_ALERT_AFTER
        ):
            notify.notify_text(
                f"⚠️ Source '{source}' has returned zero listings for over 12 hours, "
                f"after previously finding results. It may need a look."
            )
            entry["alerted_zero"] = True
