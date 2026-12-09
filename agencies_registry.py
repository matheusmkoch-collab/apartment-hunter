"""Loads and validates agencies.json, the Tier 2 registry.

Each entry describes one agency with no custom code of its own: either a
"generic" listing page (we follow an href_pattern and read price/m2/zone from
the surrounding card text) or a "sitemap" (we read property URLs straight
from the site's own XML sitemap). Discovery adds entries here automatically;
you can also add one by hand.

Schema per entry:
  name                 str, required
  scraper_type         "generic" | "sitemap", required
  list_url             str, required for "generic"
  href_pattern         str (regex), required for "generic"
  sitemap_url          str, required for "sitemap"
  url_pattern          str (regex), optional for "sitemap" -- filters which
                        <loc> entries are actual listing pages
  crawl_delay_seconds  number, optional, default 2

Generic card text rarely states a city explicitly, so there's no separate
city filter here -- scope href_pattern/url_pattern/list_url/sitemap_url to a
Barcelona-specific section of the site (e.g. a URL containing "/barcelona/")
when adding an entry, agencies that also cover other cities.
"""
import json
import os
import re

REGISTRY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "agencies.json")
DEFAULT_CRAWL_DELAY = 2


def slug(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def save_agencies(agencies):
    with open(REGISTRY_PATH, "w", encoding="utf-8") as f:
        json.dump(agencies, f, indent=2, sort_keys=False, ensure_ascii=False)
        f.write("\n")


def load_agencies():
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        agencies = json.load(f)

    for agency in agencies:
        if "name" not in agency:
            raise ValueError("agencies.json entry missing 'name'")
        agency.setdefault("crawl_delay_seconds", DEFAULT_CRAWL_DELAY)
        agency.setdefault("slug", slug(agency["name"]))

        scraper_type = agency.get("scraper_type")
        if scraper_type == "generic":
            if not agency.get("list_url") or not agency.get("href_pattern"):
                raise ValueError(f"{agency['name']}: generic entries need list_url and href_pattern")
        elif scraper_type == "sitemap":
            if not agency.get("sitemap_url"):
                raise ValueError(f"{agency['name']}: sitemap entries need sitemap_url")
        else:
            raise ValueError(f"{agency['name']}: scraper_type must be 'generic' or 'sitemap'")

    return agencies
