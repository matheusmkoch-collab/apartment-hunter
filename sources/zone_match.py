"""Recognise an allowed neighbourhood/district in free text or a taxonomy slug.

Coverage over precision: a listing with no neighbourhood info at all is never
discarded (design principle #1). A listing that clearly names a different,
disallowed area IS discarded, because that is an explicit signal, not missing
data. Ciutat Vella is a special case: it contains both allowed neighbourhoods
(Gotic, Born, Barceloneta) and an excluded one (Raval), so a bare "Ciutat Vella"
mention with no specific neighbourhood is let through flagged for manual check,
with the highest price cap logic left to filters.py.
"""
import unicodedata

from config import ALLOWED_DISTRICTS, EXCLUDED_NEIGHBOURHOODS

GENERIC_DISTRICT_ALIAS = {
    "ciutat-vella": "ciutat vella",
}


def normalize(text):
    if not text:
        return ""
    text = text.replace("-", " ").replace("_", " ").replace("'", " ").replace("’", " ")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(text.lower().split())


_normalize = normalize


_NORMALIZED_ALIASES = {
    district: sorted((_normalize(a) for a in aliases), key=len, reverse=True)
    for district, aliases in ALLOWED_DISTRICTS.items()
}
_NORMALIZED_EXCLUDED = [_normalize(n) for n in EXCLUDED_NEIGHBOURHOODS]
_NORMALIZED_GENERIC = {d: _normalize(a) for d, a in GENERIC_DISTRICT_ALIAS.items()}


def match(text=None, zone_slug=None):
    """Returns a dict: {status, district, ambiguous}.

    status is one of:
      - "matched": an allowed district was recognised
      - "excluded": an explicitly disallowed neighbourhood (e.g. Raval) was named
      - "out_of_area": a specific neighbourhood was named and it is not in our list
      - "no_data": neither text nor zone_slug carried any usable information
    """
    norm_text = _normalize(text)
    norm_slug = _normalize(zone_slug)
    haystacks = [h for h in (norm_text, norm_slug) if h]

    if not haystacks:
        return {"status": "no_data", "district": None, "ambiguous": False}

    for haystack in haystacks:
        for excluded in _NORMALIZED_EXCLUDED:
            if excluded and excluded in haystack:
                return {"status": "excluded", "district": None, "ambiguous": False}

    for haystack in haystacks:
        for district, aliases in _NORMALIZED_ALIASES.items():
            for alias in aliases:
                if alias and alias in haystack:
                    is_generic = alias == _NORMALIZED_GENERIC.get(district)
                    return {"status": "matched", "district": district, "ambiguous": is_generic}

    return {"status": "out_of_area", "district": None, "ambiguous": False}
