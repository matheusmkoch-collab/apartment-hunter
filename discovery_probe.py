"""The cascade Discovery runs on each new candidate site: plain HTML first,
then sitemap. (Playwright/browser is not built yet -- a site that needs
JavaScript to show its listings is discarded with that reason, not silently
dropped, so it's visible in the Telegram summary and could be revisited
once Tier 2 with a browser exists.)

Only decides whether a site is technically scrapable at all. Whether its
*current* listings match price/area/bedrooms is Tier 2's job on every run
afterward, not Discovery's.
"""
import os
import re
import time
import urllib.robotparser
from urllib.parse import urljoin, urlparse
from xml.etree import ElementTree

import requests
from bs4 import BeautifulSoup

import config
from sources import heuristics

MIN_GENERIC_CARDS = 3
MIN_SITEMAP_MATCHES = 2
MAX_NESTED_SITEMAPS = 6
# Deliberately specific to RENTAL, not just "is a property listing" (which
# "propiedad"/"property"/"inmueble" would also match on a sale listing) --
# the same trap we found testing Tier 2: a sitemap can be full of properties
# with zero current rentals.
RENTAL_KEYWORDS = ["alquiler", "lloguer", "-rent-", "/rent/"]
REQUEST_TIMEOUT = 15


def domain_of(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.text


def robots_allows(url):
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    try:
        parser.set_url(robots_url)
        parser.read()
    except Exception:  # noqa: BLE001 - no robots.txt or unreadable: default to allowed
        return True
    return parser.can_fetch(config.USER_AGENT, url)


def _common_prefix(paths):
    prefix = os.path.commonprefix(paths)
    return prefix[: prefix.rfind("/") + 1] if "/" in prefix else ""


def probe_generic(url):
    try:
        soup = BeautifulSoup(_get(url), "html.parser")
    except Exception as exc:  # noqa: BLE001
        return None, f"could not fetch page ({exc})"

    qualifying_hrefs = []
    for anchor in soup.select("a[href]"):
        card_text = heuristics.find_card_text(anchor)
        price = heuristics.parse_price(card_text)
        if price is None:
            continue
        if heuristics.parse_size_m2(card_text) is None and heuristics.parse_bedrooms(card_text) is None:
            continue
        qualifying_hrefs.append(urljoin(url, anchor["href"]))

    if len(qualifying_hrefs) < MIN_GENERIC_CARDS:
        return None, f"only {len(qualifying_hrefs)} plausible listing card(s) found"

    paths = [urlparse(h).path for h in qualifying_hrefs]
    prefix = _common_prefix(paths)
    if len(prefix) < 2:
        return None, "listing links share no common path to build a pattern from"

    name = None
    if soup.title and soup.title.string:
        name = re.split(r"\s*[|–-]\s*", soup.title.string.strip())[0]

    return {
        "scraper_type": "generic",
        "list_url": url,
        "href_pattern": re.escape(prefix),
        "name": name,
    }, None


def probe_sitemap(url):
    root = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    xml_text = None
    sitemap_url = None
    for candidate in (f"{root}/sitemap_index.xml", f"{root}/sitemap.xml"):
        try:
            xml_text = _get(candidate)
            sitemap_url = candidate
            break
        except Exception:  # noqa: BLE001
            continue
    if xml_text is None:
        return None, "no sitemap.xml or sitemap_index.xml found"

    try:
        root_el = ElementTree.fromstring(xml_text)
    except ElementTree.ParseError:
        return None, "sitemap did not parse as XML"

    def locs(text):
        return [el.text.strip() for el in ElementTree.fromstring(text).iter(
            "{http://www.sitemaps.org/schemas/sitemap/0.9}loc")]

    all_urls = []
    if root_el.tag.endswith("sitemapindex"):
        nested = locs(xml_text)[:MAX_NESTED_SITEMAPS]
        for nested_url in nested:
            time.sleep(0.5)
            try:
                all_urls.extend(locs(_get(nested_url)))
            except Exception:  # noqa: BLE001
                continue
    else:
        all_urls = locs(xml_text)

    keyword_hits = {}
    for keyword in RENTAL_KEYWORDS:
        matches = [u for u in all_urls if keyword in u.lower()]
        if matches:
            keyword_hits[keyword] = matches

    total_matched = len({u for matches in keyword_hits.values() for u in matches})
    if total_matched < MIN_SITEMAP_MATCHES:
        return None, f"sitemap found but only {total_matched} rental-looking URL(s)"

    best_keyword = max(keyword_hits, key=lambda k: len(keyword_hits[k]))
    return {
        "scraper_type": "sitemap",
        "sitemap_url": sitemap_url,
        "url_pattern": best_keyword,
    }, None


def probe(url):
    """Returns (agency_fields_dict_or_None, reason_if_rejected)."""
    if not robots_allows(url):
        return None, "robots.txt disallows this page"

    result, reason = probe_generic(url)
    if result:
        return result, None

    generic_reason = reason
    time.sleep(1)
    result, reason = probe_sitemap(url)
    if result:
        return result, None

    return None, f"generic: {generic_reason}; sitemap: {reason}; needs a browser (not supported yet) or has no current rental inventory"
