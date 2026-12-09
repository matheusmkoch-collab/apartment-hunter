"""Discovery: looks for new Barcelona rental agencies via the Google Custom
Search JSON API, tests each one found (plain HTML, then sitemap), adds what
works to agencies.json, and tells me on Telegram what it added and what it
discarded.

Runs 24 queries per call (rotating through discovery_queries.QUERY_POOL),
twice a day, to stay comfortably under Google's free ~100 queries/day cap.

Usage: python main_discovery.py [--silent]
"""
import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone

import agencies_registry
import config
import discovery_probe
import git_sync
import google_search
import health
import notify
from discovery_queries import QUERY_POOL

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "discovery_state.json")
QUERIES_PER_RUN = 24
PROBE_PAUSE_SECONDS = 2
SOURCE = "discovery"


def load_state():
    if not os.path.exists(STATE_PATH):
        return {"query_index": 0, "known_domains": {}}
    with open(STATE_PATH, encoding="utf-8") as f:
        return json.load(f)


def save_state(state):
    with open(STATE_PATH, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def _now():
    return datetime.now(timezone.utc).isoformat()


def next_queries(state):
    start = state["query_index"]
    pool = QUERY_POOL
    picked = [pool[(start + i) % len(pool)] for i in range(QUERIES_PER_RUN)]
    state["query_index"] = (start + QUERIES_PER_RUN) % len(pool)
    return picked


def gather_candidates(queries):
    """One representative URL per unique new domain, in the order first seen."""
    seen_domains = set()
    candidates = []
    for query in queries:
        try:
            urls = google_search.search(query)
        except Exception as exc:  # noqa: BLE001
            print(f"[discovery] search failed for {query!r}: {exc}", file=sys.stderr)
            continue
        for url in urls:
            domain = discovery_probe.domain_of(url)
            if domain in seen_domains:
                continue
            seen_domains.add(domain)
            candidates.append((domain, url))
        time.sleep(google_search.RATE_LIMIT_PAUSE_SECONDS)
    return candidates


def run(silent=False):
    if not os.environ.get("GOOGLE_SEARCH_API_KEY") or not os.environ.get("GOOGLE_SEARCH_ENGINE_ID"):
        print("[discovery] GOOGLE_SEARCH_API_KEY/GOOGLE_SEARCH_ENGINE_ID not set, skipping this run.", file=sys.stderr)
        return

    state = load_state()
    health_state = health.load()
    agencies = agencies_registry.load_agencies()

    registry_domains = {
        discovery_probe.domain_of(a.get("list_url") or a.get("sitemap_url") or "")
        for a in agencies
    }

    queries = next_queries(state)
    candidates = gather_candidates(queries)

    blocked = blocked_or_own_domains()
    added, discarded = [], []
    for domain, url in candidates:
        if not domain or domain in blocked:
            continue
        if domain in registry_domains or domain in state["known_domains"]:
            continue

        time.sleep(PROBE_PAUSE_SECONDS)
        try:
            result, reason = discovery_probe.probe(url)
        except Exception as exc:  # noqa: BLE001 - one bad site must not stop the run
            result, reason = None, f"probe crashed: {exc}"

        if result:
            name = result.pop("name", None) or domain.replace("-", " ").title()
            slug = agencies_registry.slug(name) or agencies_registry.slug(domain)
            agency_entry = {"name": name, **result, "crawl_delay_seconds": 2, "slug": slug}
            agencies.append(agency_entry)
            state["known_domains"][domain] = {
                "status": "added", "agency_slug": slug, "checked_at": _now(),
            }
            added.append((name, domain, result["scraper_type"]))
        else:
            state["known_domains"][domain] = {
                "status": "rejected", "reason": reason, "checked_at": _now(),
            }
            discarded.append((domain, reason))

    if added:
        agencies_registry.save_agencies(agencies)

    health.record_success(health_state, SOURCE, len(candidates))
    health.check_and_alert(health_state)
    health.save(health_state)
    save_state(state)

    if (added or discarded) and not silent:
        notify.notify_text(_format_summary(added, discarded))

    git_sync.commit_and_push(
        ["agencies.json", "discovery_state.json", "health.json"],
        f"Discovery run: +{len(added)} agencies, {len(discarded)} discarded [skip ci]",
    )


def blocked_or_own_domains():
    return set(config.BLOCKED_DOMAINS) | set(config.OWN_DOMAINS)


def _format_summary(added, discarded, max_lines=8):
    lines = ["🔎 Discovery run"]
    if added:
        lines.append(f"Added {len(added)}:")
        for name, domain, scraper_type in added[:max_lines]:
            lines.append(f"  + {name} ({domain}, {scraper_type})")
        if len(added) > max_lines:
            lines.append(f"  … and {len(added) - max_lines} more")
    if discarded:
        lines.append(f"Discarded {len(discarded)}:")
        for domain, reason in discarded[:max_lines]:
            lines.append(f"  - {domain}: {reason}")
        if len(discarded) > max_lines:
            lines.append(f"  … and {len(discarded) - max_lines} more")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--silent", action="store_true")
    args = parser.parse_args()
    run(silent=args.silent)
