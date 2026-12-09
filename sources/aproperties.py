"""Tier 1 scraper for aproperties.es.

The paginated "properties for rent in Barcelona" listing already carries
everything we need on the card itself (price, surface, bedrooms, location,
full description) -- no detail-page fetch required. Their robots.txt sets
Crawl-delay: 5 for User-agent: *, so we pause 5s between page requests.
English-style number format: comma = thousands, no decimals shown
(e.g. "2,800" = 2800) -- the opposite convention from Selekta.
"""
import re
import time

import requests
from bs4 import BeautifulSoup

import config

BASE_URL = "https://www.aproperties.es"
LIST_URL = BASE_URL + "/en/properties-for-rent-barcelona"
SOURCE = "aproperties"
REQUEST_PAUSE_SECONDS = 5
MAX_PAGES = 6


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=20)
    resp.raise_for_status()
    return resp.text


def _parse_price_en(text):
    m = re.search(r"([\d,]+)", text)
    if not m:
        return None
    raw = m.group(1).replace(",", "")
    try:
        return float(raw)
    except ValueError:
        return None


def _text(card, selector):
    node = card.select_one(selector)
    return node.get_text(" ", strip=True) if node else None


def _parse_card(card):
    url = None
    link = card.select_one("a[href]")
    if link and link.get("href"):
        href = link["href"]
        url = href if href.startswith("http") else BASE_URL + href

    price_text = _text(card, ".propertyBlock__price")
    price = _parse_price_en(price_text) if price_text else None

    surface_text = _text(card, ".propertyBlock__surface .propertyBlock__value")
    size_m2 = None
    if surface_text:
        m = re.search(r"(\d+)", surface_text)
        if m:
            size_m2 = float(m.group(1))

    bedrooms_text = _text(card, ".propertyBlock__bedrooms .propertyBlock__value")
    bedrooms = int(bedrooms_text) if bedrooms_text and bedrooms_text.isdigit() else None

    title = _text(card, ".propertyBlock__title")
    location = _text(card, ".propertyBlock__location")
    description = _text(card, ".propertyBlock__content")
    reference = _text(card, ".propertyBlock__reference")

    full_text = " ".join(filter(None, [title, location, description, url]))

    return {
        "source": SOURCE,
        "id": url or reference,
        "url": url,
        "title": title,
        "price": price,
        "size_m2": size_m2,
        "bedrooms": bedrooms,
        "neighbourhood_text": location,
        "zone_slug": None,
        "city": "barcelona",
        "rented": False,
        "type_slug": None,
        "full_text": full_text,
    }


def _last_page_number(soup, fallback):
    last_link = soup.select_one("li.pagination__last a[href]")
    if not last_link:
        return fallback
    m = re.search(r"[?&]p=(\d+)", last_link["href"])
    return int(m.group(1)) if m else fallback


def fetch_listings():
    listings = []
    total_pages = 1
    page = 1
    while page <= min(total_pages, MAX_PAGES):
        url = LIST_URL if page == 1 else f"{LIST_URL}?p={page}"
        html = _get(url)
        soup = BeautifulSoup(html, "html.parser")
        cards = soup.select("div.propertyBlock")
        if not cards:
            break
        for card in cards:
            listing = _parse_card(card)
            if listing["title"]:  # skips hidden JS template cards with no content
                listings.append(listing)
        if page == 1:
            total_pages = _last_page_number(soup, fallback=1)
        page += 1
        if page <= min(total_pages, MAX_PAGES):
            time.sleep(REQUEST_PAUSE_SECONDS)
    return listings
