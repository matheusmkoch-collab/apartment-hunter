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
MIN_PREFIX_DEPTH = 2  # non-empty path segments, e.g. "/en/barcelona/" = 2
# A pattern that matches far more links than the sample we actually verified
# is probably matching the whole site (nav, category pages), not just
# listings -- this is exactly how "monthly-rentals-in-barcelona" got added
# with an "/en/" pattern that matched 40 category/landing pages, zero of
# which were real listings, and all 40 got alerted on.
MAX_PATTERN_FANOUT = 3
MIN_SITEMAP_MATCHES = 2
MAX_NESTED_SITEMAPS = 6
SITEMAP_SAMPLE_SIZE = 5
MIN_VALIDATED_SITEMAP_LISTINGS = 2
# Deliberately specific to RENTAL, not just "is a property listing" (which
# "propiedad"/"property"/"inmueble" would also match on a sale listing) --
# the same trap we found testing Tier 2: a sitemap can be full of properties
# with zero current rentals.
RENTAL_KEYWORDS = ["alquiler", "lloguer", "-rent-", "/rent/"]
# "alquiler" alone doesn't mean residential -- a sitemap full of
# "oficina-en-alquiler"/"nave-en-alquiler" passed the first version of this
# probe and added an agency (Forcadell) that turned out to be 100% commercial.
NON_RESIDENTIAL_KEYWORDS = [
    "oficina", "office", "local-comercial", "nave", "warehouse",
    "trastero", "storage", "garaje", "parking", "aparcamiento",
]
# Yoast/WordPress's generic content sitemaps, as opposed to the actual
# property/listing one -- a blog post with "alquiler" in its slug (e.g. a
# "rental guide" article) shouldn't count as a rental listing either.
NON_PROPERTY_SITEMAP_PATTERNS = [
    "post-sitemap", "page-sitemap", "category-sitemap", "tag-sitemap", "author-sitemap",
]
REQUEST_TIMEOUT = 15


def domain_of(url):
    return urlparse(url).netloc.lower().removeprefix("www.")


def _get(url):
    resp = requests.get(url, headers={"User-Agent": config.USER_AGENT}, timeout=REQUEST_TIMEOUT)
    resp.raise_for_status()
    return resp.text


def robots_allows(url):
    # Not using RobotFileParser.read() here: it has no timeout of its own, so
    # one slow/unresponsive site could hang the whole run well past our
    # REQUEST_TIMEOUT (this is what made the first real run take 44 minutes).
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    parser = urllib.robotparser.RobotFileParser()
    try:
        text = _get(robots_url)
    except Exception:  # noqa: BLE001 - no robots.txt or unreadable: default to allowed
        return True
    parser.parse(text.splitlines())
    return parser.can_fetch(config.USER_AGENT, url)


def _common_prefix(paths):
    prefix = os.path.commonprefix(paths)
    return prefix[: prefix.rfind("/") + 1] if "/" in prefix else ""


def _page_text_for_content_check(soup):
    main = soup.find("main") or soup.find("article") or soup.body or soup
    return main.get_text(" ", strip=True)


def _looks_like_a_listing(url):
    try:
        soup = BeautifulSoup(_get(url), "html.parser")
    except Exception:  # noqa: BLE001
        return False
    text = _page_text_for_content_check(soup)
    if heuristics.parse_price(text) is None:
        return False
    return heuristics.parse_size_m2(text) is not None or heuristics.parse_bedrooms(text) is not None


def probe_generic(url):
    try:
        html = _get(url)
    except Exception as exc:  # noqa: BLE001
        return None, f"could not fetch page ({exc})"
    soup = BeautifulSoup(html, "html.parser")
    page_domain = urlparse(url).netloc

    qualifying_hrefs = set()
    all_hrefs = set()
    for anchor in soup.select("a[href]"):
        href = urljoin(url, anchor["href"])
        if urlparse(href).netloc != page_domain:
            continue
        all_hrefs.add(href)
        card_text = heuristics.find_card_text(anchor)
        if heuristics.parse_price(card_text) is None:
            continue
        if heuristics.parse_size_m2(card_text) is None and heuristics.parse_bedrooms(card_text) is None:
            continue
        qualifying_hrefs.add(href)

    if len(qualifying_hrefs) < MIN_GENERIC_CARDS:
        return None, f"only {len(qualifying_hrefs)} plausible listing card(s) found"

    paths = [urlparse(h).path for h in qualifying_hrefs]
    prefix = _common_prefix(paths)
    depth = len([s for s in prefix.split("/") if s])
    if depth < MIN_PREFIX_DEPTH:
        return None, f"listing links only share a shallow path ({prefix!r}), too generic to trust"

    pattern = re.escape(prefix)
    total_matching = sum(1 for h in all_hrefs if re.search(pattern, urlparse(h).path))
    if total_matching > len(qualifying_hrefs) * MAX_PATTERN_FANOUT:
        return None, (
            f"href_pattern {prefix!r} matches {total_matching} links on the page but only "
            f"{len(qualifying_hrefs)} looked like real listings -- too broad to trust "
            f"(this is how a site's whole /en/ section got added as '40 listings' once)"
        )

    name = None
    if soup.title and soup.title.string:
        name = re.split(r"\s*[|–-]\s*", soup.title.string.strip())[0]

    return {
        "scraper_type": "generic",
        "list_url": url,
        "href_pattern": pattern,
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
        nested_all = locs(xml_text)
        # Prioritize sitemaps that aren't obviously blog/page/category content,
        # so a property sitemap isn't crowded out of the cap by generic ones.
        likely_property = [u for u in nested_all if not any(p in u.lower() for p in NON_PROPERTY_SITEMAP_PATTERNS)]
        nested = (likely_property or nested_all)[:MAX_NESTED_SITEMAPS]
        for nested_url in nested:
            time.sleep(0.5)
            try:
                all_urls.extend(locs(_get(nested_url)))
            except Exception:  # noqa: BLE001
                continue
    else:
        all_urls = locs(xml_text)

    residential_urls = [
        u for u in all_urls
        if not any(bad in u.lower() for bad in NON_RESIDENTIAL_KEYWORDS)
    ]

    keyword_hits = {}
    for keyword in RENTAL_KEYWORDS:
        matches = [u for u in residential_urls if keyword in u.lower()]
        if matches:
            keyword_hits[keyword] = matches

    total_matched_urls = sorted({u for matches in keyword_hits.values() for u in matches})
    if len(total_matched_urls) < MIN_SITEMAP_MATCHES:
        return None, f"sitemap found but only {len(total_matched_urls)} rental-looking URL(s)"

    # URL keywords alone aren't enough -- a service page ("gestion-de-
    # alquileres"), a category/landing page, or a blog post can all contain
    # "alquiler" without being an individual listing. Fetch a sample and
    # check it actually looks like one (has a price and a size/bedroom count).
    sample = total_matched_urls[:SITEMAP_SAMPLE_SIZE]
    validated = 0
    for sample_url in sample:
        time.sleep(0.5)
        if _looks_like_a_listing(sample_url):
            validated += 1
    if validated < MIN_VALIDATED_SITEMAP_LISTINGS:
        return None, (
            f"{len(total_matched_urls)} URL(s) mentioned rental keywords, but only {validated}/"
            f"{len(sample)} sampled pages actually looked like a listing (price + size/bedrooms) -- "
            f"likely service/category/blog pages, not individual listings"
        )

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
