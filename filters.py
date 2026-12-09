"""Discard rules. Missing data is never a reason to reject (design principle #1):
we only reject on an explicit negative signal. Everything else passes through,
optionally with an informational flag shown in the Telegram alert.
"""
import config
from sources import zone_match


def _contains_phrase(text, phrases):
    if not text:
        return False
    normalized = zone_match.normalize(text)
    return any(zone_match.normalize(phrase) in normalized for phrase in phrases)


def evaluate(listing):
    """listing is a dict produced by a source module. See sources/selekta.py for the shape."""
    reasons = []
    flags = []

    full_text = listing.get("full_text") or listing.get("title") or ""

    if listing.get("rented") or _contains_phrase(full_text, config.ALREADY_RENTED_PHRASES):
        reasons.append("already rented")

    if _contains_phrase(full_text, config.SALE_PHRASES):
        reasons.append("for sale, not for rent")

    if not config.SEASONAL_OK and _contains_phrase(full_text, config.SEASONAL_PHRASES):
        reasons.append("seasonal/temporada, long-term only")

    type_slug = (listing.get("type_slug") or "").lower()
    if type_slug and any(bad in type_slug for bad in config.EXCLUDED_TYPE_SLUGS):
        reasons.append(f"excluded property type: {type_slug}")
    elif _contains_phrase(full_text, config.EXCLUDED_TYPE_PHRASES):
        reasons.append("excluded property type (office/commercial/garage/storage/room)")

    zone = zone_match.match(text=listing.get("neighbourhood_text"), zone_slug=listing.get("zone_slug"))
    if zone["status"] == "excluded":
        reasons.append("neighbourhood explicitly excluded (Raval)")
    elif zone["status"] == "out_of_area":
        reasons.append("neighbourhood outside the chosen areas")
    elif zone["status"] == "no_data":
        flags.append("check neighbourhood (not stated)")
    elif zone["status"] == "matched" and zone["ambiguous"]:
        flags.append("check neighbourhood (only district given, could be Raval)")

    price = listing.get("price")
    price_cap = config.MAX_PRICE_EUR
    if zone["status"] == "matched" and zone["ambiguous"]:
        # Guide's lesson: when the neighbourhood is ambiguous, use the highest cap
        # instead of discarding, so we don't lose a flat over missing precision.
        price_cap = config.MAX_PRICE_EUR
    if price is not None and price > price_cap:
        reasons.append(f"price {price:.0f}€ above cap {price_cap}€")
    elif price is None:
        flags.append("price: unknown")

    bedrooms = listing.get("bedrooms")
    if bedrooms is not None and bedrooms < config.MIN_BEDROOMS:
        reasons.append(f"{bedrooms} bedroom(s), need at least {config.MIN_BEDROOMS}")
    elif bedrooms is None:
        flags.append("bedrooms: unknown")

    if _contains_phrase(full_text, config.NO_HEATING_PHRASES):
        reasons.append("no heating")
    elif not _contains_phrase(full_text, ["calefaccion", "calefacció", "heating"]):
        flags.append("heating: unknown")

    if _contains_phrase(full_text, config.HAS_AC_PHRASES):
        flags.append("air conditioning ⭐")

    return {
        "accepted": len(reasons) == 0,
        "reject_reasons": reasons,
        "flags": flags,
        "district": zone["district"],
    }
