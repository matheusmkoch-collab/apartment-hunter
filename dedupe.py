"""Tracks which listings we've already alerted on, per source, in seen_<source>.json.

These files are state the bot saves on its own in the repository. Never
regenerate or overwrite them from a local copy: the history would be lost and
every listing would be re-alerted.
"""
import json
import os
from datetime import datetime, timezone

STATE_DIR = os.path.dirname(os.path.abspath(__file__))


def _path(source):
    return os.path.join(STATE_DIR, f"seen_{source}.json")


def load(source):
    path = _path(source)
    if not os.path.exists(path):
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save(source, seen):
    with open(_path(source), "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def check(seen, listing_id, price):
    """Returns (is_new, price_drop_from). Does not mutate `seen` or save to disk;
    call record() once you've decided to notify, so a failed notification doesn't
    silently mark the listing as seen.
    """
    entry = seen.get(listing_id)
    if entry is None:
        return True, None
    old_price = entry.get("price")
    if price is not None and old_price is not None and price < old_price:
        return False, old_price
    return False, None


def record(seen, listing_id, price):
    now = datetime.now(timezone.utc).isoformat()
    entry = seen.get(listing_id)
    if entry is None:
        seen[listing_id] = {"price": price, "first_seen": now, "last_seen": now}
    else:
        entry["price"] = price
        entry["last_seen"] = now
