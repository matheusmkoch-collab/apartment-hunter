"""Thin wrapper around the Serper.dev Google-results search API (free tier:
2,500 queries total, no credit card -- comfortably covers Discovery's
~1,440/month). Reads SERPER_API_KEY from the environment (set as a
repository secret) -- never hardcode it here.
"""
import os

import requests

API_URL = "https://google.serper.dev/search"
RATE_LIMIT_PAUSE_SECONDS = 1.0


def search(query, count=8):
    api_key = os.environ.get("SERPER_API_KEY")
    if not api_key:
        raise RuntimeError("SERPER_API_KEY must be set as a repository secret.")

    resp = requests.post(
        API_URL,
        json={"q": query, "num": count},
        headers={"X-API-KEY": api_key, "Content-Type": "application/json"},
        timeout=15,
    )
    resp.raise_for_status()
    data = resp.json()
    return [item["link"] for item in data.get("organic", []) if item.get("link")]
