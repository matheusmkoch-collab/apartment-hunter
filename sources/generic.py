"""Tier 2 "generic" scraper: follows an href_pattern on an agency's own
listing page and reads price/size/bedrooms/neighbourhood from the card text
around each matching link. Lower fidelity than a hand-written Tier 1
scraper, by design -- coverage over precision.
"""
import re

import requests

import config
from sources import heuristics


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=20)
    resp.raise_for_status()
    return resp.text


def fetch_listings(agency, soup_getter=None):
    """soup_getter is injectable for tests; defaults to a real HTTP GET + BeautifulSoup."""
    from bs4 import BeautifulSoup

    if soup_getter:
        soup = soup_getter(agency["list_url"])
    else:
        soup = BeautifulSoup(_get(agency["list_url"]), "html.parser")

    pattern = re.compile(agency["href_pattern"])
    seen_hrefs = set()
    listings = []

    for anchor in soup.select("a[href]"):
        href = anchor["href"]
        if not pattern.search(href) or href in seen_hrefs:
            continue
        seen_hrefs.add(href)

        if href.startswith("/"):
            base = re.match(r"https?://[^/]+", agency["list_url"]).group(0)
            href = base + href

        card_text = heuristics.find_card_text(anchor)
        title = anchor.get_text(" ", strip=True) or card_text[:80]

        listings.append({
            "source": f"tier2:{agency['slug']}",
            "id": href,
            "url": href,
            "title": title,
            "price": heuristics.parse_price(card_text),
            "size_m2": heuristics.parse_size_m2(card_text),
            "bedrooms": heuristics.parse_bedrooms(card_text),
            "neighbourhood_text": card_text,
            "zone_slug": None,
            "city": None,
            "rented": False,
            "type_slug": None,
            "full_text": card_text,
        })

    return listings
