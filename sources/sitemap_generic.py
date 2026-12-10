"""Tier 2 "sitemap" scraper: reads property URLs straight from an agency's
own XML sitemap and fetches each new one's detail page. Detail pages tend to
be far cleaner than list-page card grids (often the only part of a site that
isn't JavaScript-rendered), at the cost of one request per new listing --
sitemap_seen.json makes sure we only ever fetch a URL once.
"""
import re
import time
from datetime import datetime, timezone
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

import config
from sources import heuristics

XML_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
MAX_NESTED_SITEMAPS = 5
MAX_NEW_LISTINGS_PER_RUN = 15


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=20)
    resp.raise_for_status()
    return resp.text


def _locs(xml_text):
    return [el.text.strip() for el in ElementTree.fromstring(xml_text).iter("{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]


def _collect_listing_urls(sitemap_url, url_pattern):
    xml_text = _get(sitemap_url)
    root_tag = ElementTree.fromstring(xml_text).tag
    urls = []

    if root_tag.endswith("sitemapindex"):
        for nested_url in _locs(xml_text)[:MAX_NESTED_SITEMAPS]:
            urls.extend(_locs(_get(nested_url)))
    else:
        urls.extend(_locs(xml_text))

    if url_pattern:
        pattern = re.compile(url_pattern)
        urls = [u for u in urls if pattern.search(u)]
    return urls


CONTENT_SELECTORS = ["main", "article", "[class*='property']", "[class*='content']", "[id*='content']"]


def _page_text(soup):
    """Best-effort: drop <nav>/<header>/<footer> (some WordPress themes nest
    the whole menu inside <main> for mobile-drawer CSS reasons, so skipping
    <main> alone isn't enough) so boilerplate menu text -- which can contain
    phrases like "temporada" rental as a menu item, not a description of
    this listing -- doesn't get read as a signal about it.
    """
    for tag in soup.find_all(["nav", "header", "footer"]):
        tag.decompose()

    for selector in CONTENT_SELECTORS:
        node = soup.select_one(selector)
        if node and len(node.get_text(strip=True)) > 200:
            return node.get_text(" ", strip=True)
    return (soup.body or soup).get_text(" ", strip=True)


def _title(soup):
    if soup.title and soup.title.string:
        return re.split(r"\s*[|–-]\s*", soup.title.string.strip())[0]
    h1 = soup.find("h1")
    return h1.get_text(strip=True) if h1 else None


def fetch_listings(agency, sitemap_seen):
    """Mutates sitemap_seen in place (url -> {"checked_at": iso}); caller saves it."""
    all_urls = _collect_listing_urls(agency["sitemap_url"], agency.get("url_pattern"))
    new_urls = [u for u in all_urls if u not in sitemap_seen][:MAX_NEW_LISTINGS_PER_RUN]

    listings = []
    for url in new_urls:
        time.sleep(agency["crawl_delay_seconds"])
        try:
            soup = BeautifulSoup(_get(url), "html.parser")
            text = _page_text(soup)
            price = heuristics.parse_price(text)
            size_m2 = heuristics.parse_size_m2(text)
            bedrooms = heuristics.parse_bedrooms(text)
            # A URL matching a rental keyword doesn't mean it's a listing --
            # a landing page ("rent long-term in Barcelona"), a blog post, or
            # a generic "contact us to rent" page can match too, and with no
            # price/size/bedrooms filters.py's "missing data never rejects"
            # policy would wrongly let them through as if they were real
            # flats. Only a page with a price AND a size or bedroom count is
            # trusted as an actual listing.
            if price is None or (size_m2 is None and bedrooms is None):
                continue
            listings.append({
                "source": f"tier2:{agency['slug']}",
                "id": url,
                "url": url,
                "title": _title(soup),
                "price": price,
                "size_m2": size_m2,
                "bedrooms": bedrooms,
                "neighbourhood_text": text,
                "zone_slug": None,
                "city": None,
                "rented": False,
                "type_slug": None,
                "full_text": text,
            })
        finally:
            sitemap_seen[url] = {"checked_at": datetime.now(timezone.utc).isoformat()}

    return listings
