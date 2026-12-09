"""Thin wrapper around the Brave Search API. Reads BRAVE_API_KEY from the
environment (set as a repository secret) -- never hardcode it here.
"""
import os

import requests

API_URL = "https://api.search.brave.com/res/v1/web/search"
RATE_LIMIT_PAUSE_SECONDS = 1.1  # free plan is limited to ~1 request/second


def search(query, count=8):
    api_key = os.environ.get("BRAVE_API_KEY")
    if not api_key:
        raise RuntimeError("BRAVE_API_KEY must be set as a repository secret.")

    resp = requests.get(
        API_URL,
        params={"q": query, "count": count},
        headers={"Accept": "application/json", "X-Subscription-Token": api_key},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    results = data.get("web", {}).get("results", [])
    return [r["url"] for r in results if r.get("url")]
