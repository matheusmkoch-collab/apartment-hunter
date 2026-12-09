"""Thin wrapper around the Google Custom Search JSON API (free tier: ~100
queries/day, ~3,000/month -- comfortably covers Discovery's ~48/day).
Reads GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_ENGINE_ID from the environment
(set as repository secrets) -- never hardcode them here.
"""
import os

import requests

API_URL = "https://www.googleapis.com/customsearch/v1"
RATE_LIMIT_PAUSE_SECONDS = 1.0
MAX_RESULTS_PER_REQUEST = 10  # Google's hard cap per call


def search(query, count=8):
    api_key = os.environ.get("GOOGLE_SEARCH_API_KEY")
    engine_id = os.environ.get("GOOGLE_SEARCH_ENGINE_ID")
    if not api_key or not engine_id:
        raise RuntimeError(
            "GOOGLE_SEARCH_API_KEY and GOOGLE_SEARCH_ENGINE_ID must be set as repository secrets."
        )

    resp = requests.get(
        API_URL,
        params={
            "key": api_key,
            "cx": engine_id,
            "q": query,
            "num": min(count, MAX_RESULTS_PER_REQUEST),
        },
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    return [item["link"] for item in data.get("items", []) if item.get("link")]
