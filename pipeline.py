"""Shared filter -> dedupe -> notify logic, used by every tier's orchestrator
so a listing is judged the same way no matter which scraper found it.
"""
import sys

import dedupe
import filters
import notify


def process_source(source_key, listings, seen, silent):
    """Returns True if at least one Telegram alert was actually sent."""
    any_new = False
    for listing in listings:
        result = filters.evaluate(listing)
        if not result["accepted"]:
            continue
        listing["district"] = result["district"]

        is_new, price_drop_from = dedupe.check(seen, listing["id"], listing["price"])
        if not (is_new or price_drop_from is not None):
            continue

        if not silent:
            try:
                notify.notify_listing(listing, result["flags"], price_drop_from=price_drop_from)
                any_new = True
            except Exception as exc:  # noqa: BLE001
                print(f"[{source_key}] notify failed: {exc}", file=sys.stderr)
                continue  # don't mark as seen if we couldn't tell the user

        dedupe.record(seen, listing["id"], listing["price"])

    return any_new
