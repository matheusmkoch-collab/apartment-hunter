"""Loose, best-effort extraction used by the Tier 2 generic/sitemap scrapers.

Tier 1 sources get a hand-written parser per agency because we know their
exact markup. Tier 2 sources are unknown WordPress/CMS sites we've never
seen before, so extraction here is necessarily heuristic -- coverage over
precision, same as everywhere else in this project.
"""
import re

MAX_CARD_CHARS = 2000  # guide's lesson: footer/social links inherit the whole
MIN_CARD_CHARS = 10    # page's price if we search upwards with no limit
MAX_ANCESTOR_LEVELS = 6


MIN_PLAUSIBLE_PRICE = 100  # floor just to reject noise like a reference code or floor
                           # number sitting next to a stray "€" -- well under any real cap


def _to_float(raw):
    if re.search(r"[.,]\d{2}$", raw):
        integer_part, frac = re.split(r"[.,](?=\d{2}$)", raw)
        integer_part = re.sub(r"[.,]", "", integer_part)
        try:
            return float(f"{integer_part}.{frac}")
        except ValueError:
            return None
    digits = re.sub(r"[.,]", "", raw)
    try:
        return float(digits)
    except ValueError:
        return None


def parse_price(text):
    """Handles both Spanish (1.214,09 = 1214.09) and English (2,800 = 2800)
    number formats, plus plain numbers with no separator at all (1200 = 1200).

    Scans every "<number> €" / "€ <number>" occurrence in the text rather than
    just the first one: a reference code or floor number sitting right next to
    a stray "€" (e.g. "AB2612010-1 € 1,473") can otherwise look like a price
    before the real one is reached.
    """
    # The negative lookbehind keeps a reference code like "AB2612010-1 €"
    # (digits glued to a letter/hyphen right before the currency sign) from
    # being read as a price.
    pattern = re.compile(r"(?<![A-Za-z0-9-])(\d[\d.,]*)\s*€|€\s*(\d[\d.,]*)")
    for match in pattern.finditer(text):
        raw = match.group(1) or match.group(2)
        value = _to_float(raw)
        if value is not None and value >= MIN_PLAUSIBLE_PRICE:
            return value
    return None


def parse_size_m2(text):
    m = re.search(r"(\d+)\s*m[²2]", text, re.IGNORECASE)
    return float(m.group(1)) if m else None


def parse_bedrooms(text):
    m = re.search(r"(\d+)\s*(?:hab|dormitor|bedroom|habitaci)", text, re.IGNORECASE)
    return int(m.group(1)) if m else None


def find_card_text(anchor):
    """Walks up from a matched <a> tag looking for its listing-card container.

    Stops at the FIRST ancestor that already contains a price (so we don't
    keep climbing past one card into its siblings, which would blend two
    listings' numbers together). Stops ascending altogether once the
    container text gets too big (a footer, a whole page) rather than
    returning that oversized blob as the "card".
    """
    node = anchor
    best = anchor.get_text(" ", strip=True)
    for _ in range(MAX_ANCESTOR_LEVELS):
        node = node.parent
        if node is None:
            break
        text = node.get_text(" ", strip=True)
        if len(text) > MAX_CARD_CHARS:
            break
        if len(text) >= MIN_CARD_CHARS:
            best = text
        if "€" in text:
            return best
    return best
