"""Search criteria for the apartment hunter. Edit this file to change filters."""

CITY = "Barcelona"

# Price cap as advertised (rent + community/bins when the listing states "all included").
# Electricity/gas are never part of this cap.
MAX_PRICE_EUR = 1250

MIN_BEDROOMS = 2

# Long-term rentals only. Reject explicit "seasonal"/"temporada"/"vacacional" listings.
SEASONAL_OK = False

# No pets, so a listing's pet policy is never a reason to reject it.
HAS_PETS = False

# Allowed districts, each with a canonical slug and every alias we've seen in the wild
# (Spanish, Catalan, English, and the taxonomy slugs agency sites use in their own HTML).
# A listing is accepted if its neighbourhood text or zone slug matches ANY alias below.
ALLOWED_DISTRICTS = {
    "eixample": [
        "eixample", "l'eixample", "dreta de l'eixample", "eixample dreta",
        "esquerra de l'eixample", "eixample esquerra", "antiga esquerra de l'eixample",
        "nova esquerra de l'eixample", "sant antoni", "fort pienc",
        "sagrada familia", "sagrada família", "la sagrada familia",
    ],
    "gracia": [
        "gracia", "gràcia", "vila de gracia", "vila de gràcia", "la vila de gràcia",
        "camp d'en grassot", "gracia nova", "el coll", "la salut",
        "vallcarca", "els penitents", "vallcarca i els penitents",
    ],
    "sant-marti": [
        "sant marti", "sant martí", "poblenou", "el poblenou",
        "el clot", "camp de l'arpa", "camp de l'arpa del clot",
        "vila olimpica", "vila olímpica", "la vila olimpica del poblenou",
        "parc i la llacuna", "el parc i la llacuna del poblenou",
        "la verneda", "la verneda i la pau",
        "sant marti de provencals", "sant martí de provençals",
        "diagonal mar", "diagonal mar i el front maritim del poblenou",
        "besos i el maresme", "besòs i el maresme", "el besos i el maresme",
        "provencals del poblenou", "provençals del poblenou",
    ],
    "sarria-sant-gervasi": [
        "sarria", "sarrià", "sarria-sant gervasi", "sarrià-sant gervasi",
        "sarria sant gervasi", "les tres torres", "tres torres",
        "sant gervasi", "sant gervasi galvany", "sant gervasi - galvany",
        "sant gervasi la bonanova", "sant gervasi - la bonanova",
        "el putget i farro", "el putget i farró", "putget i farro",
        "vallvidrera", "el tibidabo", "les planes",
    ],
    "les-corts": [
        "les corts", "la maternitat i sant ramon", "maternitat i sant ramon",
        "pedralbes",
    ],
    "horta-guinardo": [
        "horta guinardo", "horta-guinardó", "horta guinardó",
        "el guinardo", "el guinardó", "baix guinardo", "baix guinardó",
        "can baro", "can baró", "el carmel",
        "la font d'en fargues", "montbau", "horta",
        "la teixonera", "sant genis dels agudells", "sant genís dels agudells",
        "la vall d'hebron", "vall d'hebron",
    ],
    "ciutat-vella": [
        "ciutat vella", "el gotic", "el gòtic", "gotic", "gòtic", "barri gotic",
        "el born", "la ribera", "sant pere", "santa caterina",
        "sant pere, santa caterina i la ribera",
        "la barceloneta", "barceloneta",
    ],
}

# Explicit exclusion even though it sits inside Ciutat Vella.
EXCLUDED_NEIGHBOURHOODS = ["raval", "el raval"]

# Whole-unit types we never want, matched as phrases (never loose single words).
EXCLUDED_TYPE_PHRASES = [
    "office for rent", "oficina en alquiler", "oficina en lloguer",
    "commercial premises", "local comercial en alquiler", "local en alquiler",
    "garage for rent", "parking space for rent", "plaza de garaje en alquiler",
    "plaza de parking en alquiler", "garatge en lloguer",
    "storage room for rent", "trastero en alquiler", "traster en lloguer",
    "room for rent", "habitacion en alquiler", "habitación en alquiler",
    "habitacio en lloguer", "habitació en lloguer",
]

# Taxonomy-level type slugs to exclude outright (used by sources that expose a clean type field).
EXCLUDED_TYPE_SLUGS = ["oficina", "local", "garaje", "trastero", "habitacion"]

# For sale, not for rent. Tier 2 sitemap sources can mix both in one feed.
# Deliberately multi-word (not the bare word "venta", which also shows up
# inside unrelated words/phrases) -- same lesson as the "rented" trap below.
SALE_PHRASES = ["en venta", "piso venta", "casa venta", "en venda", "for sale"]

SEASONAL_PHRASES = [
    "seasonal rental", "temporada", "vacacional", "short-term rental", "short term let",
]

# Deliberately NOT the loose word "rented": real listings use phrases like
# "rented with appliances" (meaning furnished with appliances included), which
# would be wrongly rejected by a bare substring match.
ALREADY_RENTED_PHRASES = ["alquilado", "llogat", "already rented", "no longer available"]

NO_HEATING_PHRASES = ["sin calefaccion", "sin calefacción", "sense calefaccio", "sense calefacció", "no heating"]

HAS_AC_PHRASES = ["aire acondicionado", "aire condicionat", "air conditioning", " a/c ", "a/c,"]

NO_PETS_PHRASES = ["no pets", "no se admiten mascotas", "no mascotas", "sense animals", "no animals"]

USER_AGENT = (
    "Mozilla/5.0 (compatible; ApartmentHunterBot/1.0; "
    "+https://github.com/matheusmkoch-collab/apartment-hunter)"
)

# Discovery skips these outright: big portals (anti-bot protection, or simply
# out of scope -- Discovery looks for individual agencies, not aggregators),
# short-term/room marketplaces, and generic non-real-estate noise a search
# engine can still surface.
BLOCKED_DOMAINS = [
    "idealista.com", "fotocasa.es", "habitaclia.com", "yaencontre.com",
    "pisos.com", "indomio.es", "spainhouses.net", "milanuncios.com",
    "enalquiler.com", "housfy.com", "properstar.com", "trovimap.com",
    "wallapop.com", "badi.com", "spotahome.com", "housinganywhere.com",
    "uniplaces.com", "nestpick.com", "flatio.com", "airbnb.com", "airbnb.es",
    "barcelona-home.com",
    "google.com", "facebook.com", "instagram.com", "twitter.com", "x.com",
    "youtube.com", "linkedin.com", "pinterest.com", "tiktok.com",
    "wikipedia.org", "tripadvisor.com",
]

# Already covered by Tier 1 with hand-written scrapers; Discovery shouldn't
# add a second, lower-fidelity Tier 2 entry for the same site.
OWN_DOMAINS = ["selektaproperties.com", "aproperties.es"]
