"""Reference resolvers, links and the filter tables for /offerup/*.

ONE param per input:

    listing    a listing's uuid (8820efa1-9302-330f-9cd8-c612c2b41d0e), its
               numeric id (1870844774) OR any offerup.com listing link
    seller     a seller's numeric id (165411304) OR an offerup.com/p/<id> link
    location   a US ZIP code (10001), a point ("40.7128,-74.006") OR a place
               name ("Austin, TX")
    category   a category id ("5", "1.2", "1.2.3") OR its slug
               ("cell-phones-and-accessories"); categories/list has them all

The filter tables are the options of offerup.com's own filter panel, read
from its search answers on 2026-12-05 (the general panel is the same in 150
of the 151 top and second level categories; Cars & Trucks has its own).
"""
import base64
import gzip
import json
import re
import uuid
from urllib.parse import urlparse

SITE = "https://offerup.com"
SITE_HOSTS = {"offerup.com", "www.offerup.com"}

UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
ITEM_ID_RE = re.compile(r"^[0-9]{5,12}$")
SELLER_ID_RE = re.compile(r"^[0-9]{1,12}$")
ZIP_RE = re.compile(r"^[0-9]{5}$")
POINT_RE = re.compile(r"^(-?[0-9]{1,3}(?:\.[0-9]+)?)\s*,\s*(-?[0-9]{1,3}(?:\.[0-9]+)?)$")
CATEGORY_ID_RE = re.compile(r"^[0-9]{1,3}(?:\.[0-9]{1,3}){0,2}$")
CATEGORY_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

LOCATION_MAX = 100

# The site serves the United States only: a place it geocodes anywhere else is refused here.
US_STATES = frozenset("""AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY
NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY PR""".split())


# ---- links ---------------------------------------------------------------------------

def listing_link(listing_id):
    return f"{SITE}/item/detail/{listing_id}" if listing_id else None


def seller_link(seller_id):
    return f"{SITE}/p/{seller_id}" if seller_id else None


def site_link(path):
    """A path the site writes ('/search/?q=iphone') -> the full link; a full link as it is."""
    if not path or not isinstance(path, str):
        return None
    return path if path.startswith("http") else SITE + (path if path.startswith("/") else "/" + path)


# ---- resolvers (schema RefFields) ------------------------------------------------------

def _site_path(value, what):
    """The path of an offerup.com link; ValueError for another site's link."""
    parsed = urlparse(value if "://" in value else "https://" + value)
    if (parsed.hostname or "").lower() not in SITE_HOSTS:
        raise ValueError(f"Not an offerup.com {what} link.")
    return parsed.path


def resolve_listing(value):
    """A listing uuid, a numeric listing id or a listing link -> the uuid (lower case) or the numeric id."""
    value = (value or "").strip()
    ref = value.lower()
    if "/" in value or "offerup.com" in ref:
        found = re.search(r"/item/detail/([^/?#]+)", _site_path(value, "listing"))
        if not found:
            raise ValueError("Not an offerup.com listing link (https://offerup.com/item/detail/<id>).")
        ref = found.group(1).lower()
    if UUID_RE.match(ref) or ITEM_ID_RE.match(ref):
        return ref
    raise ValueError("Must be a listing id (8820efa1-9302-330f-9cd8-c612c2b41d0e or 1870844774) "
                     "or an offerup.com listing link.")


def resolve_seller(value):
    """A numeric seller id or an offerup.com/p/<id> link -> the id as text."""
    value = (value or "").strip()
    ref = value
    if "/" in value or "offerup.com" in value.lower():
        found = re.search(r"^/p/([^/?#]+)", _site_path(value, "seller"))
        if not found:
            raise ValueError("Not an offerup.com seller link (https://offerup.com/p/<id>).")
        ref = found.group(1)
    if SELLER_ID_RE.match(ref) and int(ref) > 0:
        return str(int(ref))
    raise ValueError("Must be a numeric seller id (165411304) or an offerup.com/p/<id> link.")


def parse_location(value):
    """The `location` param -> ("zip", "10001"), ("point", (40.7128, -74.006)) or ("place", "Austin, TX").
    ValueError with the caller's message for anything else."""
    value = " ".join((value or "").split())
    if ZIP_RE.match(value):
        return "zip", value
    point = POINT_RE.match(value)
    if point:
        latitude, longitude = float(point.group(1)), float(point.group(2))
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("Coordinates must be latitude,longitude in degrees (40.7128,-74.006).")
        return "point", (latitude, longitude)
    if re.fullmatch(r"[0-9 ,.\-]+", value):
        raise ValueError("Must be a 5-digit US ZIP code (10001), latitude,longitude (40.7128,-74.006) "
                         "or a place name (Austin, TX).")
    if not 2 <= len(value) <= LOCATION_MAX:
        raise ValueError(f"A place name must be 2 to {LOCATION_MAX} characters.")
    return "place", value


def resolve_location(value):
    """The `location` param in one spelling: '10001', '40.7128,-74.006' or the place name, lower case."""
    kind, parsed = parse_location(value)
    if kind == "point":
        # six decimals (0.1 m), trailing zeros dropped: "%g" kept six DIGITS, so a longitude
        # past 100 degrees lost its fourth decimal, and wrote a tiny value as "1e-05"
        return ",".join(f"{degrees:.6f}".rstrip("0").rstrip(".") for degrees in parsed)
    return parsed.lower() if kind == "place" else parsed


def resolve_category(value):
    """A category id or slug, spelled as the site spells it. Whether it exists is checked
    against the site's category tree when the search runs (404 when it does not)."""
    value = (value or "").strip().lower()
    if "/" in value:        # a category link: https://offerup.com/c/<top>/<second>/<third>
        parts = [p for p in _site_path(value, "category").split("/") if p]
        if len(parts) < 2 or parts[0] != "c":
            raise ValueError("Not an offerup.com category link (https://offerup.com/c/<category>).")
        value = parts[-1]
    if CATEGORY_ID_RE.match(value) or CATEGORY_SLUG_RE.match(value):
        return value
    raise ValueError("Must be a category id (1.2) or slug (cell-phones-and-accessories); "
                     "/offerup/categories/list has every category.")


# ---- the filter panel ------------------------------------------------------------------

CARS_AND_TRUCKS = "5.1"     # the one category with its own filter panel

# condition: the public name -> the filter value; CONDITION_NAMES reads the code a listing carries.
CONDITIONS = {"new": "NEW", "open_box": "OPEN_BOX", "reconditioned": "REFURBISHED", "used": "USED",
              "for_parts": "BROKEN", "other": "OTHER"}
CONDITION_NAMES = {100: "new", 80: "reconditioned", 60: "open_box", 40: "used", 20: "for_parts", 0: "other"}
# The same six values under the labels the Cars & Trucks panel gives them.
VEHICLE_CONDITIONS = {"new": "NEW", "excellent": "REFURBISHED", "very_good": "OPEN_BOX", "good": "USED",
                      "fair": "BROKEN", "for_parts": "OTHER"}
VEHICLE_CONDITION_NAMES = {100: "new", 80: "excellent", 60: "very_good", 40: "good", 20: "fair", 0: "for_parts"}

SORTS = {"best_match": "best_match", "newest": "-posted", "closest": "distance",
         "price_low_to_high": "price", "price_high_to_low": "-price"}
VEHICLE_SORTS = {"newest": "-posted", "closest": "distance", "price_low_to_high": "price",
                 "price_high_to_low": "-price", "newest_model_year": "-vehicle_year",
                 "lowest_mileage": "vehicle_miles"}

RADII = (5, 10, 20, 30, 50, 80)                # miles; the site's default is 30
VEHICLE_RADII = (5, 25, 80, 100, 200, 1500)    # miles; the site's default is 80, 1500 is its "Maximum"
PRICE_LIMIT = 1_000_000                        # the panel's own upper bound
VEHICLE_YEAR_MIN, VEHICLE_YEAR_MAX = 1936, 2027
VEHICLE_MILEAGES = (0, 25000, 50000, 75000, 100000, 125000, 150000, 175000, 200000)    # "up to"
VEHICLE_MPGS = (10, 20, 30, 40)                # "or higher"

SELLER_TYPES = {"dealer": "DEALER", "private": "C2C"}
BODY_STYLES = {"car": "c", "suv": "s", "truck": "t", "van": "v"}
TRANSMISSIONS = {"automatic": "a", "manual": "m"}
DRIVETRAINS = {"awd": "a", "fwd": "f", "rwd": "r"}

# make: the name as the panel writes it (lower case, a dash for a space) -> the panel's code.
# One unknown code voids the whole filter upstream, so the schema takes names only.
MAKES = {
    "abarth": "ab", "acura": "ac", "alfa-romeo": "ad", "am-general": "aj", "aston-martin": "an", "audi": "ap",
    "bentley": "bb", "bmw": "bf", "bugatti": "bi", "buick": "bj", "cadillac": "c", "chevrolet": "cc",
    "chrysler": "cd", "daewoo": "d", "daihatsu": "dc", "datsun": "de", "dodge": "dh", "eagle": "e",
    "ferrari": "fb", "fiat": "fc", "fisker": "fd", "ford": "fe", "genesis": "ga", "gmc": "ge", "honda": "hb",
    "hummer": "he", "hyundai": "hf", "infiniti": "i", "isuzu": "ic", "jaguar": "j", "jeep": "jb", "kia": "k",
    "lamborghini": "lb", "land-rover": "ld", "lexus": "lf", "lincoln": "lg", "lotus": "lh", "maserati": "mb",
    "mazda": "me", "mclaren": "mf", "mercedes-benz": "mh", "mercury": "mi", "mini": "mk", "mitsubishi": "ml",
    "nissan": "n", "oldsmobile": "o", "plymouth": "pe", "pontiac": "pf", "porsche": "pg", "ram": "r",
    "rolls-royce": "re", "saab": "s", "saturn": "sb", "scion": "sc", "smart": "sh", "subaru": "sl",
    "suzuki": "sn", "tesla": "tc", "toyota": "td", "volkswagen": "vb", "volvo": "vc",
}


# ---- the search cursor -----------------------------------------------------------------

SEARCH_PAGE_SIZE = 50          # listings per search page (the site's own; its `limit` param is ignored)
# A feed position past the rows the site mixes its promoted listings and ad tiles into: with it
# a page is 50 organic listings and nothing else.
_FEED_START_PAST_ADS = 1000


def search_cursor(offset):
    """The `page_cursor` that opens the search at `offset`: the site's cursor is url-safe base64
    of gzipped JSON, and it honours one it did not issue (measured to offset 10,000, 2026-12-05)."""
    payload = {"searchSessionId": "srch" + str(uuid.uuid4()),
               "searchFeedCursor": json.dumps({"offset": int(offset)}, separators=(",", ":")),
               "feedStart": _FEED_START_PAST_ADS, "previousPageListingIds": []}
    packed = gzip.compress(json.dumps(payload, separators=(",", ":")).encode(), mtime=0)
    return base64.urlsafe_b64encode(packed).decode()


def read_cursor(cursor):
    """A page cursor the site issued -> the dict inside it; None for None and for one that does not decode."""
    if not cursor or not isinstance(cursor, str):
        return None
    try:
        value = json.loads(gzip.decompress(base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))))
    except Exception:
        return None
    return value if isinstance(value, dict) else None


def cursor_offset(cursor):
    """The search offset a site cursor continues from; None for a cursor of another kind
    (the wider-area rows that follow the last local one) and for no cursor."""
    inner = (read_cursor(cursor) or {}).get("searchFeedCursor")
    try:
        offset = json.loads(inner).get("offset") if isinstance(inner, str) else None
    except Exception:
        return None
    return offset if isinstance(offset, int) else None
