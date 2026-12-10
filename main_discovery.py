"""Discovery: looks for new Barcelona rental agencies via the Serper.dev
search API, tests each one found (plain HTML, then sitemap), adds what works
to agencies.json, and tells me on Telegram what it added and what it
discarded.

Runs 24 queries per call (rotating through discovery_queries.QUERY_POOL),
twice a day, to stay comfortably under Serper's free 2,500-query cap.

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
import health
import notify
import serper_search
from discovery_queries import QUERY_POOL

STATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "discovery_state.json")
QUERIES_PER_RUN = 24
PROBE_PAUSE_SECONDS = 2
# Bounds worst-case runtime: the first real run probed every new domain found
# with no cap and took 44 minutes. Candidates beyond this per run just aren't
# marked known yet, so they're fair game again whenever they resurface.
MAX_CANDIDATES_PER_RUN = 20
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
            urls = serper_search.search(query)
        except Exception as exc:  # noqa: BLE001
            print(f"[discovery] search failed for {query!r}: {exc}", file=sys.stderr)
            continue
        for url in urls:
            domain = discovery_probe.domain_of(url)
            if domain in seen_domains:
                continue
            seen_domains.add(domain)
            candidates.append((domain, url))
        time.sleep(serper_search.RATE_LIMIT_PAUSE_SECONDS)
    return candidates


def run(silent=False):
    if not os.environ.get("SERPER_API_KEY"):
        print("[discovery] SERPER_API_KEY not set, skipping this run.", file=sys.stderr)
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
    new_candidates = [
        (domain, url) for domain, url in candidates
        if domain and not is_blocked(domain, blocked)
        and domain not in registry_domains and domain not in state["known_domains"]
    ][:MAX_CANDIDATES_PER_RUN]

    added, discarded = [], []
    for domain, url in new_candidates:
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


def is_blocked(domain, blocked):
    """Exact match or subdomain of a blocked domain -- "english.habitaclia.com"
    must be caught by a blocklist entry of "habitaclia.com" too. This is how
    Habitaclia (a big portal, explicitly blocked) got into the registry
    anyway on the first real run.
    """
    return any(domain == b or domain.endswith("." + b) for b in blocked)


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
