"""The pool of search queries Discovery rotates through, 24 per run, twice a
day (48/day = ~1440/month, comfortably under Brave's free 2,000/month cap).
Generated from our allowed districts so we keep searching areas we actually
care about, in both Spanish and Catalan since many agency sites are
Catalan-only.
"""
AREAS = [
    "Eixample", "Gràcia", "Sant Martí", "Poblenou", "El Clot",
    "Sarrià-Sant Gervasi", "Les Corts", "Horta-Guinardó",
    "Gòtic", "El Born", "Barceloneta",
]

TEMPLATES = [
    "inmobiliaria alquiler {area} barcelona",
    "agencia alquiler pisos {area} barcelona",
    "pisos alquiler agencia {area} barcelona",
    "immobiliaria lloguer {area} barcelona",
    "agència lloguer pisos {area} barcelona",
]

GENERIC_QUERIES = [
    "inmobiliaria alquiler larga duracion barcelona",
    "agencia alquiler pisos barcelona sin agencias grandes",
    "immobiliaria lloguer llarga durada barcelona",
    "small real estate agency apartment rental barcelona",
    "agencia inmobiliaria familiar alquiler barcelona",
]

QUERY_POOL = GENERIC_QUERIES + [
    template.format(area=area) for area in AREAS for template in TEMPLATES
]
