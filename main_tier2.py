"""Tier 2 orchestrator: runs every agency listed in agencies.json through the
generic or sitemap scraper (no custom code per agency), then the same
filter -> dedupe -> notify pipeline as Tier 1.

Usage: python main_tier2.py [--silent]
"""
import argparse
import json
import os
import sys

import agencies_registry
import dedupe
import git_sync
import health
import pipeline
from sources import generic, sitemap_generic

SITEMAP_SEEN_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sitemap_seen.json")


def load_sitemap_seen():
    if not os.path.exists(SITEMAP_SEEN_PATH):
        return {}
    with open(SITEMAP_SEEN_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_sitemap_seen(seen):
    with open(SITEMAP_SEEN_PATH, "w", encoding="utf-8") as f:
        json.dump(seen, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def run(silent=False):
    agencies = agencies_registry.load_agencies()
    health_state = health.load()
    sitemap_seen = load_sitemap_seen()
    any_new = False
    state_files = {"health.json", "sitemap_seen.json"}

    for agency in agencies:
        slug = agency["slug"]
        state_files.add(f"seen_{slug}.json")
        seen = dedupe.load(slug)

        try:
            if agency["scraper_type"] == "generic":
                listings = generic.fetch_listings(agency)
            else:
                listings = sitemap_generic.fetch_listings(agency, sitemap_seen)
        except Exception as exc:  # noqa: BLE001 - a broken agency must not stop the others
            print(f"[{slug}] fetch failed: {exc}", file=sys.stderr)
            health.record_error(health_state, slug, str(exc))
            continue

        health.record_success(health_state, slug, len(listings))
        print(f"[{slug}] fetched {len(listings)} listing(s)")

        any_new |= pipeline.process_source(slug, listings, seen, silent)
        dedupe.save(slug, seen)

    health.check_and_alert(health_state)
    health.save(health_state)
    save_sitemap_seen(sitemap_seen)

    message = "silent first run (backlog recorded, no alerts sent)" if silent else (
        "sent new alert(s)" if any_new else "ran clean, nothing new"
    )
    git_sync.commit_and_push(sorted(state_files), f"Tier 2 run: {message} [skip ci]")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true")
    args = parser.parse_args()
    run(silent=args.silent)
