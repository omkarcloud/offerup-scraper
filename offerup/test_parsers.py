"""Offline tests for the OfferUp parsers and the cursor / link helpers:
every parser against every fixture (happy path, sparse answer, not found).

    python -m pytest offerup/test_parsers.py -q
"""
import gzip
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from offerup import parsers, refs  # noqa: E402

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


def fixture(name):
    path = os.path.join(FX, name)
    opener = gzip.open if name.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def feed(name):
    return fixture(name)["data"]["modularFeed"]


def listing(name):
    return fixture(name)["data"]["listing"]


def profile(name):
    return fixture(name)["data"]["publicProfile"]


def _snake_keys(value, path=""):
    """Every dict key in a parsed answer is snake_case and none is `url`."""
    if isinstance(value, dict):
        for key, inner in value.items():
            assert key == key.lower() and " " not in key and key != "url" and not key.endswith("_url"), f"{path}.{key}"
            assert key != "__typename"
            _snake_keys(inner, f"{path}.{key}")
    elif isinstance(value, list):
        for inner in value:
            _snake_keys(inner, path + "[]")


ROW_KEYS = ["id", "title", "link", "price", "currency", "is_call_for_price", "has_price_drop", "is_sold",
            "is_local_pickup", "is_outside_search_area", "vehicle_miles", "location", "image", "video"]


# ---- search feed -----------------------------------------------------------------------

def test_search_page_is_fifty_organic_rows_and_the_next_offset():
    page = parsers.parse_feed(feed("search_page.json"))
    assert len(page["listings"]) == page["local_count"] == 50
    assert page["has_banner"] is False
    assert refs.cursor_offset(page["cursor"]) == 100
    row = page["listings"][0]
    assert list(row) == ROW_KEYS
    assert row["id"] == "15ec967a-3557-388b-9439-ee3e728dbe37"
    assert row["link"] == "https://offerup.com/item/detail/15ec967a-3557-388b-9439-ee3e728dbe37"
    assert isinstance(row["price"], (int, float)) and row["currency"] == "USD"
    assert row["image"]["link"].startswith("https://images.offerup.com/") and row["image"]["width"] > 0
    assert row["is_local_pickup"] is True and row["is_outside_search_area"] is False
    assert isinstance(row["location"], str) and ", " in row["location"]
    _snake_keys(page["listings"])


def test_natural_first_page_drops_promoted_listings_and_ad_tiles():
    raw = feed("search_first_page_natural.json")
    kinds = [t["tileType"] for t in raw["looseTiles"]]
    assert kinds.count("AD_1P") == 5 and kinds.count("AD_3P_GOOGLE_DISPLAY") == 1
    page = parsers.parse_feed(raw)
    assert len(page["listings"]) == kinds.count("LISTING") == 44
    promoted = {t["listing"]["listingId"] for t in raw["looseTiles"] if t["tileType"] == "AD_1P"}
    organic = {t["listing"]["listingId"] for t in raw["looseTiles"] if t["tileType"] == "LISTING"}
    assert {row["id"] for row in page["listings"]} == organic and (promoted - organic).isdisjoint(organic)


def test_vehicle_rows_miles_video_and_call_for_price():
    rows = parsers.parse_feed(feed("search_vehicles.json"))["listings"]
    assert any(isinstance(r["vehicle_miles"], int) and r["vehicle_miles"] > 0 for r in rows)
    called = [r for r in rows if r["is_call_for_price"]]
    assert called and all(r["price"] is None for r in called)
    priced = [r for r in rows if not r["is_call_for_price"]]
    assert priced and all(isinstance(r["price"], (int, float)) for r in priced)
    video = next(r["video"] for r in rows if r["video"])
    assert video["link"].endswith(".m3u8") and video["thumbnail"].startswith("https://") and video["width"] > 0


def test_decimal_price_text_is_a_number():
    assert parsers._price("439.99") == 439.99
    assert parsers._price("300") == 300 and isinstance(parsers._price("300"), int)
    assert parsers._price("00") == 0 and parsers._price("0.00") == 0
    assert parsers._price("") is None and parsers._price(None) is None


def test_last_local_page_has_a_wider_area_cursor():
    page = parsers.parse_feed(feed("search_last_local_page.json"))
    assert page["local_count"] == len(page["listings"]) == 7 and page["has_banner"] is False
    assert page["cursor"] and refs.cursor_offset(page["cursor"]) is None
    assert refs.read_cursor(page["cursor"])["fanoutStatus"] == "FIRST_PAGE"


def test_rows_after_the_banner_are_outside_the_search_area():
    page = parsers.parse_feed(feed("search_wider_area.json"))
    assert page["has_banner"] is True and page["local_count"] == 0
    assert len(page["listings"]) == 9 and all(r["is_outside_search_area"] for r in page["listings"])
    last = parsers.parse_feed(feed("search_wider_area_last.json"), outside=True)
    assert last["cursor"] is None and len(last["listings"]) == 4
    assert all(r["is_outside_search_area"] for r in last["listings"])
    # without the caller's word the continuation page cannot know: its banner was on the page before
    assert not any(r["is_outside_search_area"] for r in parsers.parse_feed(feed("search_wider_area_last.json"))["listings"])


def test_no_results_is_an_empty_page():
    page = parsers.parse_feed(feed("search_no_results.json"))
    assert page == {"listings": [], "local_count": 0, "has_banner": False, "cursor": None,
                    "suggested_query": None, "category_id": None}


@pytest.mark.parametrize("junk", [None, {}, {"looseTiles": None}, {"looseTiles": [None, {"tileType": "LISTING"}]}])
def test_feed_junk_is_an_empty_page(junk):
    assert parsers.parse_feed(junk)["listings"] == []


# ---- one listing -----------------------------------------------------------------------

LISTING_KEYS = ["id", "item_id", "title", "original_title", "link", "description", "price", "original_price",
                "currency", "is_call_for_price", "is_firm_price", "condition", "state", "is_sold", "is_removed",
                "quantity", "posted_at", "edited_at", "category", "attributes", "vehicle", "location",
                "fulfillment", "photos", "videos", "seller"]


def test_listing_of_a_private_seller():
    record = parsers.parse_listing(listing("listing.json"))
    assert list(record) == LISTING_KEYS
    assert record["id"] == "8820efa1-9302-330f-9cd8-c612c2b41d0e" and record["item_id"] == 1870844774
    assert record["title"] == "iPhone 16" and record["price"] == 300 and record["currency"] == "USD"
    assert record["original_price"] is None            # the same as the price: not a price drop
    assert record["condition"] == "used" and record["state"] == "listed" and record["is_sold"] is False
    assert record["posted_at"] == "2026-12-05T03:37:03Z"
    assert record["category"] == {
        "id": "1.2", "name": "Cell phones & Accessories", "slug": "cell-phones-and-accessories",
        "path": [{"id": "1", "name": "Electronics & Media", "slug": "electronics-and-media"},
                 {"id": "1.2", "name": "Cell phones & Accessories", "slug": "cell-phones-and-accessories"}]}
    assert record["location"] == {"name": "Newark, NJ", "latitude": 40.758, "longitude": -74.211}
    assert record["vehicle"] is None and record["attributes"] == [] and record["videos"] == []
    assert record["fulfillment"]["is_local_pickup"] is True and record["fulfillment"]["is_shipping_available"] is False
    photo = record["photos"][0]
    assert (photo["width"], photo["height"]) == (1440, 1920) and photo["thumbnail"] != photo["link"]
    seller = record["seller"]
    assert seller["id"] == 170881120 and seller["name"] == "James Wilson"
    assert seller["link"] == "https://offerup.com/p/170881120"
    assert seller["joined_at"] == "2026-08-08T16:29:15Z" and seller["items_sold"] == 3
    assert seller["rating"] is None and seller["ratings_count"] == 0       # no rating yet, not a rating of 0
    assert seller["phone"] is None and seller["website"] is None and seller["address"] is None
    assert seller["opening_hours"] == [] and seller["google_reviews"] is None
    assert seller["is_dealer"] is False and seller["badges"] == []
    _snake_keys(record)


def test_listing_of_a_dealer_carries_the_vehicle_and_the_contacts():
    record = parsers.parse_listing(listing("listing_vehicle_dealer.json"))
    assert record["is_call_for_price"] is True and record["price"] is None     # the stored 2.0 is a placeholder
    assert record["condition"] == "good"                                         # 40 under the vehicle labels
    vehicle = record["vehicle"]
    assert (vehicle["make"], vehicle["model"], vehicle["year"], vehicle["trim"]) == ("Chevrolet", "Equinox", 2026, "FWD LT")
    assert vehicle["miles"] == 17026 and vehicle["vin"] == "3GNAXHEG9TL310196"
    assert vehicle["city_mpg"] == 26 and vehicle["highway_mpg"] == 29 and vehicle["engine_cylinders"] == 4
    assert vehicle["transmission"] == "Automatic" and vehicle["drivetrain"] == "FWD"
    assert vehicle["history_report"]["provider"] == "VinAudit" and vehicle["history_report"]["price"] == 1.99
    names = [a["name"] for a in record["attributes"]]
    assert "reported_seller_type" in names and "engine_description" in names and len(names) == 19
    assert next(a for a in record["attributes"] if a["name"] == "options")["values"][0] == "Alloy Wheels"
    seller = record["seller"]
    assert seller["name"] == "Major World" and seller["is_dealer"] is True
    assert seller["is_buy_here_pay_here_dealer"] is True and seller["badges"] == ["motors"]
    assert seller["phone"] == "+19292191457" and seller["website"] == "https://www.majorworld.com"
    assert seller["address"]["formatted"] == "43-40 Northern Blvd, Long Island City, NY 11101, USA"
    assert seller["opening_hours"][0] == {"day": "Monday", "hours": ["9:00 AM – 9:00 PM"]}
    assert len(seller["opening_hours"]) == 7
    assert seller["google_reviews"]["rating"] == 4.5 and len(seller["google_reviews"]["reviews"]) == 5
    assert seller["google_reviews"]["link"].startswith("https://offerup.com/google_reviews/")
    assert len(record["photos"]) == 24
    _snake_keys(record)


def test_opening_hours_have_plain_spaces():
    raw = listing("listing_vehicle_dealer.json")["owner"]["profile"]["openingHours"][0]["hours"][0]
    assert " " in raw                               # the site writes narrow no-break spaces
    hours = parsers.parse_listing(listing("listing_vehicle_dealer.json"))["seller"]["opening_hours"][0]["hours"][0]
    assert " " not in hours and " " not in hours


def test_listing_of_a_private_car_seller():
    record = parsers.parse_listing(listing("listing_vehicle_private.json"))
    assert record["vehicle"]["make"] == "Ford" and record["vehicle"]["model"] == "Mustang"
    assert record["condition"] == "excellent"            # 80 under the vehicle labels
    assert record["is_call_for_price"] is False and isinstance(record["price"], (int, float))
    assert "\n" in record["description"]                 # line breaks are kept


def test_sold_listing_still_answers():
    record = parsers.parse_listing(listing("listing_sold.json"))
    assert record["state"] == "sold" and record["is_sold"] is True


def test_sparse_listing_has_every_key():
    record = parsers.parse_listing(listing("listing_sparse.json"))
    assert list(record) == LISTING_KEYS and record["description"] is None and record["title"]


def test_listing_with_a_video():
    record = parsers.parse_listing(listing("listing_with_video.json"))
    video = record["videos"][0]
    assert video["link"].endswith(".m3u8") and video["duration_seconds"] == 3
    assert (video["width"], video["height"]) == (1080, 1920) and video["thumbnail"].startswith("https://")


def test_empty_listing_does_not_raise():
    record = parsers.parse_listing({})
    assert list(record) == LISTING_KEYS and record["id"] is None and record["seller"] is None
    assert record["photos"] == [] and record["category"] is None


# ---- similar ---------------------------------------------------------------------------

def test_similar_rows():
    rows = parsers.parse_similar(fixture("similar.json")["data"]["search"])
    assert len(rows) == 46
    row = rows[0]
    assert list(row) == ["id", "title", "link", "price", "currency", "is_call_for_price", "state", "is_sold",
                         "location", "image"]                # no vehicle: the site sends none on these tiles
    assert row["link"] == f"https://offerup.com/item/detail/{row['id']}" and row["state"] == "listed"
    assert isinstance(row["price"], (int, float)) and row["image"]["link"].startswith("https://images.offerup.com/")
    assert "2020-01-01" not in json.dumps(rows)          # the placeholder post date is left out
    _snake_keys(rows)
    assert parsers.parse_similar({}) == [] and parsers.parse_similar(None) == []


# ---- sellers ---------------------------------------------------------------------------

SELLER_KEYS = ["id", "name", "link", "avatar", "bio", "location", "joined_at", "last_active", "response_time",
               "rating", "ratings_count", "compliments", "items_sold", "items_purchased", "followers_count",
               "following_count", "badges", "achievements", "is_truyou_verified", "is_business", "is_dealer",
               "is_buy_here_pay_here_dealer", "is_premium", "is_active", "business_account_id", "phone", "website",
               "address", "opening_hours", "google_reviews"]


def test_dealer_profile():
    seller = parsers.parse_seller(profile("seller_dealer.json"))
    assert list(seller) == SELLER_KEYS
    assert seller["id"] == 165411304 and seller["name"] == "Major World" and seller["is_dealer"] is True
    assert seller["link"] == "https://offerup.com/p/165411304"
    assert seller["phone"] == "+19292191457" and seller["website"] == "https://www.majorworld.com"
    assert seller["address"]["name"] == "Major World Chevrolet" and isinstance(seller["address"]["latitude"], float)
    assert len(seller["opening_hours"]) == 7 and seller["google_reviews"]["reviews"]
    assert list(seller).index("website") == list(seller).index("phone") + 1
    _snake_keys(seller)


def test_business_profile():
    seller = parsers.parse_seller(profile("seller_business.json"))
    assert seller["is_business"] is True and seller["is_premium"] is True and seller["is_truyou_verified"] is True
    assert seller["badges"] == ["business", "premium"] and seller["business_account_id"] == "acct-7gy3-hnbo"
    assert seller["rating"] == 5 and seller["ratings_count"] == 91
    assert seller["compliments"][0] == {"name": "Item as described", "count": 56}
    assert seller["items_sold"] == 2730 and seller["items_purchased"] == 11
    assert seller["followers_count"] == 1640 and seller["following_count"] == 226
    assert seller["achievements"] == ["Confirmed phone", "Confirmed Facebook", "Confirmed email"]
    assert seller["google_reviews"]["link"].startswith("https://search.google.com/local/reviews")
    assert seller["joined_at"] == "2015-05-24T05:05:05Z"


def test_rated_private_seller():
    seller = parsers.parse_seller(profile("seller_rated.json"))
    assert seller["rating"] == 4.5 and seller["ratings_count"] == 28 and len(seller["compliments"]) == 5
    assert seller["response_time"] == "Responds in a few minutes" and seller["last_active"] == "Active a few hours ago"
    assert seller["phone"] is None and seller["website"] is None and seller["opening_hours"] == []
    assert seller["achievements"] == ["85% reply rate", "Confirmed phone"]


def test_new_private_seller():
    seller = parsers.parse_seller(profile("seller.json"))
    assert list(seller) == SELLER_KEYS and seller["id"] == 170881120 and seller["rating"] is None


def test_unknown_seller_is_none():
    assert parsers.is_missing_seller(profile("seller_not_found.json")) is True
    assert parsers.parse_seller(profile("seller_not_found.json")) is None
    assert parsers.parse_seller({}) is None and parsers.parse_seller(None) is None
    assert parsers.is_missing_seller(profile("seller_dealer.json")) is False


def test_seller_listings_page():
    rows, cursor = parsers.parse_seller_listings(fixture("seller_listings.json.gz")["data"]["userListings"])
    assert len(rows) == 100 and cursor and ":" in cursor
    row = rows[0]
    assert list(row) == ["id", "item_id", "title", "link", "price", "currency", "is_call_for_price", "state",
                         "is_sold", "vehicle_miles", "location", "image", "photos"]
    assert row["id"] == "59b7d1d7-b456-366e-87a0-bf120504f01b" and row["item_id"] == 1870863555
    assert row["is_call_for_price"] is True and row["price"] is None and row["vehicle_miles"] == 17026
    assert len(row["photos"]) == 24 and row["image"] == row["photos"][0]
    assert {r["state"] for r in rows} <= {"listed", "sold"}
    _snake_keys(rows)


def test_seller_listings_last_and_empty_pages():
    rows, cursor = parsers.parse_seller_listings(fixture("seller_listings_last_page.json")["data"]["userListings"])
    assert rows and cursor is None and rows[0]["price"] == 300 and rows[0]["is_call_for_price"] is False
    assert parsers.parse_seller_listings(fixture("seller_listings_empty.json")["data"]["userListings"]) == ([], None)
    assert parsers.parse_seller_listings(None) == ([], None)


# ---- suggestions, categories, places ---------------------------------------------------

def test_suggestions():
    rows = parsers.parse_suggestions(fixture("suggestions.json")["data"]["suggestions"])
    assert len(rows) == 10 and rows[0] == {"query": "iphone", "link": "https://offerup.com/search/?q=iphone"}
    assert parsers.parse_suggestions(fixture("suggestions_none.json")["data"]["suggestions"]) == []
    assert parsers.parse_suggestions(None) == []
    assert parsers.parse_suggestions({"suggestions": [{"label": "iphone", "actionPath": None}]}) == [
        {"query": "iphone", "link": None}]


def test_categories_tree():
    tree = parsers.parse_categories(fixture("categories.json.gz")["data"]["getTaxonomy"])
    flat = parsers.flat_categories(tree)
    assert len(tree) == 14 and len(flat) == 1244
    assert [len([n for n in flat if n["level"] == level]) for level in (1, 2, 3)] == [14, 137, 1093]
    assert tree[0]["id"] == "1" and tree[0]["slug"] == "electronics-and-media"
    cars = next(n for n in flat if n["id"] == "5.1")
    assert cars == {"id": "5.1", "name": "Cars & Trucks", "slug": "cars-and-trucks",
                    "link": "https://offerup.com/c/vehicles/cars-and-trucks", "level": 2, "parent_id": "5"}
    assert len({n["slug"] for n in flat}) == len(flat)       # a slug names one category
    assert parsers.parse_categories({}) == [] and parsers.parse_categories(None) == []


def test_places():
    place = parsers.parse_place(fixture("geocode_zip.json")["data"]["geocodeLocation"]["location"])
    assert place == {"city": "New York", "state": "NY", "zip_code": "10001",
                     "latitude": 40.7528367, "longitude": -73.99616139999999}
    assert parsers.parse_place(fixture("geocode_zip_unknown.json")["data"]["geocodeLocation"]["location"]) is None
    paris = parsers.parse_place(fixture("geocode_point_outside_us.json")["data"]["geocodeLocation"]["location"])
    assert paris["city"] == "Paris" and paris["state"].upper() not in refs.US_STATES
    austin = parsers.parse_place(fixture("geocode_place_id.json")["data"]["geocodeLocation"]["location"])
    assert (austin["city"], austin["state"], austin["zip_code"]) == ("Austin", "TX", "78701")
    assert parsers.parse_place(None) is None and parsers.parse_place({}) is None


def test_place_suggestions():
    rows = parsers.parse_place_suggestions(fixture("places.json")["data"]["autocompleteLocation"]["suggestions"])
    assert rows[0]["name"] == "Austin, TX" and rows[0]["detail"] == "United States" and rows[0]["place_id"]
    assert parsers.parse_place_suggestions(fixture("places_none.json")["data"]["autocompleteLocation"]["suggestions"]) == []


# ---- refs ------------------------------------------------------------------------------

def test_search_cursor_round_trip():
    for offset in (0, 50, 9950):
        cursor = refs.search_cursor(offset)
        assert refs.cursor_offset(cursor) == offset
        inner = refs.read_cursor(cursor)
        assert inner["searchSessionId"].startswith("srch") and inner["previousPageListingIds"] == []
    assert refs.cursor_offset(None) is None and refs.cursor_offset("not a cursor") is None
    assert refs.read_cursor("") is None


def test_condition_names_cover_every_code():
    assert parsers._condition(100) == "new" and parsers._condition(0) == "other"
    assert parsers._condition(60) == "open_box" and parsers._condition(60, True) == "very_good"
    assert parsers._condition(None) is None and parsers._condition(True) is None and parsers._condition(55) is None
    assert set(refs.CONDITION_NAMES.values()) == set(refs.CONDITIONS)
    assert set(refs.VEHICLE_CONDITION_NAMES.values()) == set(refs.VEHICLE_CONDITIONS)


def test_phone_forms():
    assert parsers._phone("1", "9292191457") == "+19292191457"
    assert parsers._phone(None, "9292191457") == "+19292191457"
    assert parsers._phone(None, "(929) 219-1457") == "+19292191457"
    assert parsers._phone(None, None) is None and parsers._phone("1", "") is None


def test_links():
    assert refs.listing_link(None) is None and refs.seller_link(None) is None
    assert refs.site_link("/google_reviews/x/") == "https://offerup.com/google_reviews/x/"
    assert refs.site_link("https://search.google.com/x") == "https://search.google.com/x"
    assert refs.site_link(None) is None


def test_unshown_price_only_with_the_switch():
    raw = listing("listing_vehicle_dealer.json")
    assert "price_unshown" not in parsers.parse_listing(raw)
    shown = parsers.parse_listing(raw, unshown=True)
    assert list(shown)[list(shown).index("is_call_for_price") + 1] == "price_unshown"
    assert shown["price"] is None and shown["price_unshown"] is None          # 2.0 is a placeholder
    assert parsers.parse_listing({**raw, "price": "22750"}, unshown=True)["price_unshown"] == 22750
    private = parsers.parse_listing(listing("listing.json"), unshown=True)
    assert private["price"] == 300 and private["price_unshown"] is None       # a shown price is not repeated
    rows, _ = parsers.parse_seller_listings(fixture("seller_listings.json.gz")["data"]["userListings"], unshown=True)
    assert rows[0]["price_unshown"] is None and any(r["price_unshown"] for r in rows)
    assert all(r["price"] is None for r in rows if r["is_call_for_price"])
