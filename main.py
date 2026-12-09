"""Tier 1 orchestrator: runs each hand-picked agency scraper, filters, dedupes,
and sends Telegram alerts for new (or newly cheaper) matching listings.

Usage: python main.py [--silent]
  --silent  records every current listing as already seen, without sending
            any Telegram alert. Use this for the very first run, so the
            existing backlog doesn't arrive as one big burst of messages.
"""
import argparse
import sys

import dedupe
import filters
import git_sync
import health
import notify
from sources import aproperties, selekta

SOURCE_MODULES = [selekta, aproperties]

STATE_FILES = ["health.json"] + [f"seen_{m.SOURCE}.json" for m in SOURCE_MODULES]


def run(silent=False):
    if not silent:
        notify.notify_text("✅ Test message - Telegram wiring confirmed. Remove this line after seeing it arrive.")

    health_state = health.load()
    any_new = False

    for module in SOURCE_MODULES:
        source = module.SOURCE
        seen = dedupe.load(source)

        try:
            listings = module.fetch_listings()
        except Exception as exc:  # noqa: BLE001 - a broken source must not stop the others
            print(f"[{source}] fetch failed: {exc}", file=sys.stderr)
            health.record_error(health_state, source, str(exc))
            continue

        health.record_success(health_state, source, len(listings))
        print(f"[{source}] fetched {len(listings)} listing(s)")

        for listing in listings:
            result = filters.evaluate(listing)
            if not result["accepted"]:
                continue
            listing["district"] = result["district"]

            is_new, price_drop_from = dedupe.check(seen, listing["id"], listing["price"])
            should_notify = (is_new or price_drop_from is not None) and not silent

            if is_new or price_drop_from is not None:
                if should_notify:
                    try:
                        notify.notify_listing(listing, result["flags"], price_drop_from=price_drop_from)
                        any_new = True
                    except Exception as exc:  # noqa: BLE001
                        print(f"[{source}] notify failed: {exc}", file=sys.stderr)
                        continue  # don't mark as seen if we couldn't tell the user
                dedupe.record(seen, listing["id"], listing["price"])

        dedupe.save(source, seen)

    health.check_and_alert(health_state)
    health.save(health_state)

    message = "silent first run (backlog recorded, no alerts sent)" if silent else (
        "sent new alert(s)" if any_new else "ran clean, nothing new"
    )
    git_sync.commit_and_push(STATE_FILES, f"Tier 1 run: {message} [skip ci]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true")
    args = parser.parse_args()
    run(silent=args.silent)
