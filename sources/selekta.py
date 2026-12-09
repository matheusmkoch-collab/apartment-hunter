"""Tier 1 scraper for selektaproperties.com.

Each listing card on the rental list page is a <div data-elementor-type="loop-item">
whose class attribute carries WordPress taxonomy slugs we can read directly:
zona-<neighbourhood>, poblacion-<city>, tipo-<property type>. An "Alquilado"
label means already rented. Spanish number format: dot = thousands, comma = decimal
(e.g. "1.214" = 1214, "1651,37" = 1651.37) -- the opposite convention from
aProperties, so each source parses its own prices.
"""
import re
import time

import requests
from bs4 import BeautifulSoup

import config

LIST_URL = "https://selektaproperties.com/inmuebles-en-alquiler/"
SOURCE = "selekta"
REQUEST_PAUSE_SECONDS = 1.5


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=20)
    resp.raise_for_status()
    return resp.text


def _parse_price_es(text):
    m = re.search(r"([\d.]+(?:,\d+)?)\s*€", text)
    if not m:
        return None
    raw = m.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _class_value(classes, prefix):
    for c in classes:
        if c.startswith(prefix):
            return c[len(prefix):]
    return None


def _parse_card(card):
    classes = card.get("class", [])
    poblacion = _class_value(classes, "poblacion-")
    zona = _class_value(classes, "zona-")
    tipo = _class_value(classes, "tipo-")
    estado = _class_value(classes, "estado-")

    card_text = card.get_text(" ", strip=True)

    link = card.select_one("a[href*='/inmuebles/']")
    url = link["href"] if link else None
    title = link.get_text(strip=True) if link else None

    rented = "alquilado" in card_text.lower()

    price = _parse_price_es(card_text)

    bedrooms = None
    m = re.search(r"(\d+)\s*hab", card_text, re.IGNORECASE)
    if m:
        bedrooms = int(m.group(1))

    size_m2 = None
    m = re.search(r"(\d+)\s*m2", card_text, re.IGNORECASE)
    if m:
        size_m2 = float(m.group(1))

    return {
        "source": SOURCE,
        "id": url,
        "url": url,
        "title": title,
        "price": price,
        "size_m2": size_m2,
        "bedrooms": bedrooms,
        "neighbourhood_text": card_text,
        "zone_slug": zona,
        "city": poblacion,
        "rented": rented,
        "type_slug": tipo,
        "estado_slug": estado,
        "full_text": card_text,
    }


def _enrich_with_detail_page(listing):
    """Pulls the spec table from the listing's own page: heating, A/C, exact
    bedroom count. Only called for candidates that already look relevant, to
    keep the number of requests per run low.
    """
    if not listing["url"]:
        return listing
    time.sleep(REQUEST_PAUSE_SECONDS)
    html = _get(listing["url"])
    soup = BeautifulSoup(html, "html.parser")
    detail_text = soup.get_text(" ", strip=True)
    listing["full_text"] = f"{listing['full_text']} {detail_text}"
    return listing


def fetch_listings():
    html = _get(LIST_URL)
    soup = BeautifulSoup(html, "html.parser")
    cards = soup.select('div[data-elementor-type="loop-item"]')

    listings = []
    for card in cards:
        listing = _parse_card(card)
        if listing["city"] != "barcelona":
            continue
        if listing["rented"]:
            listings.append(listing)
            continue
        listing = _enrich_with_detail_page(listing)
        listings.append(listing)
    return listings
