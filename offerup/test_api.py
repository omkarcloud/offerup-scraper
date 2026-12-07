"""Offline tests for the transport's reading of the site's answers
(offerup/fetch.py) and the endpoint logic (offerup/api.py), with the network
and the cache replaced by fakes (the answers are the fixtures).

    python -m pytest offerup/test_api.py -q
"""
import gzip
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from offerup import api, fetch, parsers, queries, refs  # noqa: E402
from scraper_errors import BadRequest, Blocked, NotFound, UpstreamError  # noqa: E402

FX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
UUID = "8820efa1-9302-330f-9cd8-c612c2b41d0e"


def raw(name):
    opener = gzip.open if name.endswith(".gz") else open
    with opener(os.path.join(FX, name), "rt", encoding="utf-8") as f:
        return f.read()


def fixture(name):
    return json.loads(raw(name))


# ---- the transport ---------------------------------------------------------------------

class Answer:
    def __init__(self, status=200, body="", headers=None):
        self.status_code = status
        self.text = body if isinstance(body, str) else json.dumps(body)
        self.headers = headers or {}


class Wire:
    """A session whose answers are queued; it records what was sent."""

    def __init__(self, monkeypatch, *answers):
        self.answers = list(answers)
        self.sent = []
        self.exits = []              # the exit each call rode
        self.dropped = 0
        monkeypatch.setattr(config, "OFFERUP_EXIT", "direct")
        monkeypatch.setattr(config, "OFFERUP_FALLBACK_EXITS", ("datacenter", "us"))
        monkeypatch.setattr(fetch, "_session", self._session)
        monkeypatch.setattr(fetch, "_drop_session", self._drop)
        monkeypatch.setattr(fetch.retry.time, "sleep", lambda seconds: None)
        monkeypatch.setattr(fetch, "_hold_until", 0.0)
        monkeypatch.setattr(fetch._local, "refused", 0, raising=False)
        monkeypatch.setattr(fetch._local, "session_exit", None, raising=False)
        monkeypatch.setattr(fetch._local, "visit", fetch._new_visit(), raising=False)

    def _session(self):
        fetch._local.session_exit = fetch._exit()
        return self

    def _drop(self):
        self.dropped += 1

    def post(self, url, data=None, headers=None, timeout=None):
        self.sent.append({"url": url, "headers": headers, "body": json.loads(data)})
        self.exits.append(fetch._local.session_exit)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer


def test_a_call_goes_out_as_the_page_sends_it(monkeypatch):
    wire = Wire(monkeypatch, Answer(body=raw("listing.json")))
    record = fetch.fetch_listing(UUID)
    assert record["listingId"] == UUID
    sent = wire.sent[0]
    assert sent["url"] == "https://offerup.com/api/graphql"
    assert sent["body"]["operationName"] == "GetListingDetailByListingId"
    assert sent["body"]["variables"] == {"listingId": UUID, "isLoggedIn": False}
    assert sent["body"]["query"] == queries.LISTING
    assert sent["body"]["extensions"] == {"clientLibrary": {"name": "@apollo/client", "version": "4.3.3"}}
    headers = sent["headers"]
    assert headers["x-ou-operation-name"] == "GetListingDetailByListingId"      # the one header the site checks
    assert headers["accept"] == "application/graphql-response+json,application/json;q=0.9"
    assert headers["origin"] == "https://offerup.com" and headers["sec-fetch-site"] == "same-origin"
    device = headers["x-ou-d-token"]
    assert device.startswith("web-") and len(device) == 64
    assert headers["ou-session-id"] == headers["x-ou-session-id"] and headers["ou-session-id"].startswith(device + "@")
    assert json.loads(headers["x-ou-usercontext"])["device_id"] == device
    assert "accept-language" not in headers and "user-agent" not in headers and "cookie" not in headers   # the session's


def test_a_numeric_id_uses_the_item_id_operation(monkeypatch):
    wire = Wire(monkeypatch, Answer(body=raw("listing.json")))
    fetch.fetch_listing("1870844774")
    assert wire.sent[0]["body"]["operationName"] == "GetListingDetailByItemId"
    assert wire.sent[0]["body"]["variables"] == {"itemId": 1870844774, "isLoggedIn": False}


def test_feed_params_are_sent_as_key_value_text(monkeypatch):
    wire = Wire(monkeypatch, Answer(body=raw("search_page.json")))
    fetch.fetch_feed({"q": "iphone", "lat": 40.7128, "lon": -74.006, "PRICE_MIN": 100, "SORT": None}, "CURSOR")
    variables = wire.sent[0]["body"]["variables"]
    assert variables["debug"] is False
    params = {p["key"]: p["value"] for p in variables["searchParams"]}
    assert params["q"] == "iphone" and params["lat"] == "40.7128" and params["PRICE_MIN"] == "100"
    assert params["platform"] == "web" and params["limit"] == "50" and params["page_cursor"] == "CURSOR"
    assert "SORT" not in params and all(isinstance(v, str) for v in params.values())


def test_seller_listings_ask_for_the_largest_page(monkeypatch):
    wire = Wire(monkeypatch, Answer(body=raw("seller_listings_empty.json")), Answer(body=raw("seller_listings_empty.json")))
    fetch.fetch_seller_listings("165411304")
    fetch.fetch_seller_listings("165411304", "dev:cursor")
    assert wire.sent[0]["body"]["variables"] == {"userId": "165411304", "limit": 100}
    assert wire.sent[1]["body"]["variables"] == {"userId": "165411304", "limit": 100, "pageCursor": "dev:cursor"}


def test_unknown_listing_is_not_found_and_not_retried(monkeypatch):
    wire = Wire(monkeypatch, Answer(body=raw("listing_not_found.json")))
    with pytest.raises(NotFound) as e:
        fetch.fetch_listing(UUID)
    assert "not found" in str(e.value) and len(wire.sent) == 1 and wire.dropped == 0


@pytest.mark.parametrize("status", [403, 429])
def test_the_block_page_is_blocked_and_retried_on_the_next_exit(monkeypatch, status):
    wire = Wire(monkeypatch, Answer(status, raw("blocked.html")), Answer(body=raw("suggestions.json")))
    assert fetch.fetch_suggestions("iph")["prefix"] == "iph"
    assert len(wire.sent) == 2 and wire.dropped == 1
    assert wire.exits == ["direct", "datacenter"]
    assert fetch._hold_until > 0                  # every thread stays off the first exit for a while


def test_blocked_on_every_try_walks_the_ladder_and_surfaces_as_blocked(monkeypatch):
    wire = Wire(monkeypatch, *[Answer(429, raw("blocked.html"))] * config.MAX_RETRIES)
    with pytest.raises(Blocked):
        fetch.fetch_suggestions("iph")
    assert len(wire.sent) == config.MAX_RETRIES
    assert wire.exits == ["direct", "datacenter", "us"][:config.MAX_RETRIES]


def test_during_a_hold_calls_start_on_the_second_exit(monkeypatch):
    wire = Wire(monkeypatch, Answer(429, raw("blocked.html")), Answer(body=raw("suggestions.json")),
                Answer(body=raw("suggestions.json")),
                Answer(429, raw("blocked.html")), Answer(body=raw("suggestions.json")),
                Answer(body=raw("suggestions.json")))
    fetch.fetch_suggestions("iph")                # refused on the first exit: the hold begins
    fetch.fetch_suggestions("iph")                # the next call does not try the first exit
    fetch.fetch_suggestions("iph")                # refused on the second: this call alone goes one further
    fetch.fetch_suggestions("iph")                # ... and the call after it is back on the second
    assert wire.exits == ["direct", "datacenter", "datacenter", "datacenter", "us", "datacenter"]


def test_after_the_hold_the_first_exit_is_tried_again(monkeypatch):
    wire = Wire(monkeypatch, Answer(429, raw("blocked.html")), Answer(body=raw("suggestions.json")),
                Answer(body=raw("suggestions.json")))
    fetch.fetch_suggestions("iph")
    monkeypatch.setattr(fetch, "_hold_until", fetch.time.monotonic() - 1)
    fetch.fetch_suggestions("iph")
    assert wire.exits == ["direct", "datacenter", "direct"]


def test_without_fallbacks_every_try_rides_the_one_exit(monkeypatch):
    wire = Wire(monkeypatch, Answer(429, raw("blocked.html")), Answer(body=raw("suggestions.json")))
    monkeypatch.setattr(config, "OFFERUP_EXIT", "datacenter")
    monkeypatch.setattr(config, "OFFERUP_FALLBACK_EXITS", ())
    fetch.fetch_suggestions("iph")
    assert wire.exits == ["datacenter", "datacenter"] and fetch._hold_until == 0


def test_read_answer_taxonomy():
    assert fetch.read_answer(200, {}, raw("suggestions.json"), "x")["suggestions"]["prefix"] == "iph"
    with pytest.raises(Blocked):
        fetch.read_answer(200, {}, raw("blocked.html"), "x")                    # a page where JSON was expected
    with pytest.raises(Blocked):
        fetch.read_answer(403, {"cf-mitigated": "challenge"}, "<html>Just a moment...</html>", "x")
    with pytest.raises(UpstreamError) as e:
        fetch.read_answer(502, {}, "bad gateway", "x")
    assert not isinstance(e.value, Blocked)
    with pytest.raises(UpstreamError):
        fetch.read_answer(200, {}, '{"data": null}', "x")
    with pytest.raises(UpstreamError):
        fetch.read_answer(200, {}, '{"errors": [{"message": "boom", "extensions": {"code": "INTERNAL_SERVER_ERROR"}}], "data": null}', "x")
    with pytest.raises(BadRequest):
        fetch.read_answer(200, {}, '{"errors": [{"message": "Variable \\"$input\\" got invalid value", "extensions": {"code": "BAD_USER_INPUT"}}]}', "x")
    with pytest.raises(NotFound):
        fetch.read_answer(200, {}, raw("listing_not_found.json"), "listing x")


def test_a_transport_failure_is_retried(monkeypatch):
    wire = Wire(monkeypatch, ConnectionError("reset"), Answer(body=raw("suggestions.json")))
    assert fetch.fetch_suggestions("iph")["prefix"] == "iph"
    assert wire.dropped == 1 and fetch._hold_until == 0           # not a refusal: no hold
    assert wire.exits == ["direct", "direct"]


def test_every_operation_has_its_document():
    for name, text in queries.OPERATIONS.items():
        assert f"query {name}(" in text or f"query {name} " in text


# ---- the endpoints ---------------------------------------------------------------------

@pytest.fixture
def site(monkeypatch):
    """api.py on fakes: no cache (every cached_call runs its function), and the
    fetch functions answer from `site.answers` while recording their calls."""
    class Site:
        calls = []
        feeds = {}          # offset or cursor -> feed dict
        seller_pages = []

    def cached_call(namespace, data, fn, ttl, cache=True, refresh=False):
        return fn(**data)
    monkeypatch.setattr(api, "cached_call", cached_call)
    Site.calls, Site.feeds, Site.seller_pages = [], {}, []

    def fetch_geocode(**place):
        Site.calls.append(("geocode", place))
        if place.get("zipcode") == "00000":
            return fixture("geocode_zip_unknown.json")["data"]["geocodeLocation"]["location"]
        if place.get("latitude") == 48.8566:
            return fixture("geocode_point_outside_us.json")["data"]["geocodeLocation"]["location"]
        name = "geocode_place_id.json" if "placeId" in place else "geocode_zip.json"
        return fixture(name)["data"]["geocodeLocation"]["location"]

    def fetch_places(query):
        Site.calls.append(("places", query))
        name = "places_none.json" if query.startswith("zz") else "places.json"
        return fixture(name)["data"]["autocompleteLocation"]["suggestions"]

    def fetch_feed(params, cursor=None):
        offset = refs.cursor_offset(cursor)
        Site.calls.append(("feed", params, offset if offset is not None else "wider"))
        return Site.feeds[offset if offset is not None else "wider"]

    def fetch_categories():
        Site.calls.append(("categories",))
        return fixture("categories.json.gz")["data"]["getTaxonomy"]

    def fetch_listing(listing):
        Site.calls.append(("listing", listing))
        return fixture("listing.json")["data"]["listing"]

    def fetch_similar(listing_id, latitude, longitude):
        Site.calls.append(("similar", listing_id, latitude, longitude))
        return fixture("similar.json")["data"]["search"]

    def fetch_seller(seller):
        Site.calls.append(("seller", seller))
        name = "seller_not_found.json" if seller == "999999999" else "seller_dealer.json"
        return fixture(name)["data"]["publicProfile"]

    def fetch_seller_listings(seller, cursor=None):
        Site.calls.append(("seller_listings", seller, cursor))
        return Site.seller_pages.pop(0)

    for name, fake in list(locals().items()):
        if name.startswith("fetch_"):
            monkeypatch.setattr(api, name, fake)
    return Site


def _feed(name):
    return fixture(name)["data"]["modularFeed"]


def test_search_page_one(site):
    site.feeds[0] = _feed("search_page.json")
    # the fixture answers offset 50 with a cursor for 100; say it was asked for page 2
    site.feeds[50] = site.feeds[0]
    result = api.listings_search("iphone", "10001", None, 100, None, ["NEW", "USED"], "price", 10, 2)
    assert result["query"] == "iphone" and result["category"] is None
    assert result["location"] == {"city": "New York", "state": "NY", "zip_code": "10001",
                                  "latitude": 40.7528367, "longitude": -73.99616139999999}
    assert len(result["listings"]) == 50
    assert result["pagination"] == {"page": 2, "items_per_page": 50, "has_next": True,
                                    "total_pages": None, "total_count": None}
    feed_call = next(c for c in site.calls if c[0] == "feed")
    assert feed_call[1] == {"q": "iphone", "lat": 40.7528367, "lon": -73.99616139999999, "PRICE_MIN": 100,
                            "CONDITION": "NEW,USED", "SORT": "price", "DISTANCE": 10}
    assert feed_call[2] == 50                     # page 2 = offset 50, one call
    assert [c[0] for c in site.calls] == ["geocode", "feed"]


def test_a_cursor_for_another_offset_means_past_the_end(site):
    site.feeds[100] = _feed("search_page.json")       # asked for offset 100, the site answers a cursor for 100
    result = api.listings_search("iphone", "10001", None, None, None, None, None, None, 3)
    assert result["listings"] == [] and result["pagination"]["has_next"] is False


def test_the_last_page_is_capped(site, monkeypatch):
    monkeypatch.setattr(config, "OFFERUP_MAX_SEARCH_PAGE", 2)
    site.feeds[50] = _feed("search_page.json")
    result = api.listings_search("iphone", "10001", None, None, None, None, None, None, 2)
    assert len(result["listings"]) == 50 and result["pagination"]["has_next"] is False


def test_the_last_local_page_takes_the_wider_area_rows(site):
    site.feeds[0] = _feed("search_last_local_page.json")      # 7 local rows, a wider-area cursor
    site.feeds["wider"] = _feed("search_wider_area_last.json")  # 4 rows, no cursor
    result = api.listings_search("pixel 7a", "10001", None, None, None, None, None, 30, 1)
    flags = [row["is_outside_search_area"] for row in result["listings"]]
    assert flags == [False] * 7 + [True] * 4
    assert result["pagination"]["has_next"] is False
    assert [c[2] for c in site.calls if c[0] == "feed"] == [0, "wider"]


def test_wider_area_calls_are_capped(site, monkeypatch):
    monkeypatch.setattr(config, "OFFERUP_WIDER_AREA_CALLS", 1)
    site.feeds[0] = _feed("search_wider_area.json")           # banner first, 9 rows, a wider-area cursor
    site.feeds["wider"] = _feed("search_wider_area_last.json")
    result = api.listings_search("pixel 7a", "10001", None, None, None, None, None, 5, 1)
    assert len(result["listings"]) == 13 and all(row["is_outside_search_area"] for row in result["listings"])
    assert len([c for c in site.calls if c[0] == "feed"]) == 2


def test_a_page_of_wider_area_rows_after_a_short_page_is_empty(site):
    # the site answers every offset past the end with the same wider-area rows
    site.feeds[50] = _feed("search_wider_area.json")
    site.feeds[0] = _feed("search_last_local_page.json")      # page 1 was not full
    site.feeds["wider"] = _feed("search_wider_area_last.json")
    result = api.listings_search("pixel 7a", "10001", None, None, None, None, None, 30, 2)
    assert result["listings"] == [] and result["pagination"]["has_next"] is False


def test_a_page_far_past_the_end_asks_only_the_page_before_it(site):
    # page 5 of a list that ended on page 1: the site answers pages 5 and 4 with the wider-area rows
    site.feeds[200] = site.feeds[150] = _feed("search_wider_area.json")
    result = api.listings_search("pixel 7a", "10001", None, None, None, None, None, 30, 5)
    assert result["listings"] == [] and result["pagination"]["has_next"] is False
    assert [c[2] for c in site.calls if c[0] == "feed"] == [200, 150]       # not a walk back to page 1


def test_wider_area_rows_right_after_a_full_page_belong_to_the_next(site):
    site.feeds[50] = _feed("search_wider_area.json")
    site.feeds[0] = _feed("search_page.json")
    # make page 1 a full page whose cursor continues at 50
    site.feeds[0] = {**site.feeds[0], "pageCursor": _cursor_for(50)}
    site.feeds["wider"] = _feed("search_wider_area_last.json")
    result = api.listings_search("pixel 7a", "10001", None, None, None, None, None, 30, 2)
    assert len(result["listings"]) == 13 and all(row["is_outside_search_area"] for row in result["listings"])


def _cursor_for(offset):
    import base64
    payload = {"searchSessionId": "srchx", "searchFeedCursor": json.dumps({"offset": offset}), "feedStart": 1050}
    return base64.urlsafe_b64encode(gzip.compress(json.dumps(payload).encode())).decode()


def test_no_results_is_an_empty_page(site):
    site.feeds[0] = _feed("search_no_results.json")
    result = api.listings_search("zxqvbnmkjhgf", "10001", None, None, None, None, None, None, 1)
    assert result["listings"] == [] and result["pagination"]["has_next"] is False


def test_search_by_category_slug_sends_its_id(site):
    site.feeds[0] = _feed("search_page.json")
    site.feeds[0] = {**site.feeds[0], "pageCursor": _cursor_for(50)}
    result = api.listings_search(None, "10001", "cell-phones-and-accessories", None, None, None, None, None, 1)
    assert result["category"] == {"id": "1.2", "name": "Cell phones & Accessories", "slug": "cell-phones-and-accessories"}
    feed_call = next(c for c in site.calls if c[0] == "feed")
    assert feed_call[1]["cid"] == "1.2" and "q" not in feed_call[1]


def test_unknown_category_is_a_404(site):
    with pytest.raises(NotFound) as e:
        api.listings_search("x", "10001", "no-such-category", None, None, None, None, None, 1)
    assert "categories/list" in str(e.value)
    assert not [c for c in site.calls if c[0] == "feed"]


def test_unknown_zip_is_a_404(site):
    with pytest.raises(NotFound) as e:
        api.listings_search("x", "00000", None, None, None, None, None, None, 1)
    assert "00000" in str(e.value) and not [c for c in site.calls if c[0] == "feed"]


def test_a_place_name_goes_through_the_location_picker(site):
    site.feeds[0] = _feed("search_no_results.json")
    result = api.listings_search("x", "austin, tx", None, None, None, None, None, None, 1)
    assert result["location"]["city"] == "Austin" and result["location"]["state"] == "TX"
    assert [c[0] for c in site.calls][:2] == ["places", "geocode"] and "placeId" in site.calls[1][1]


def test_an_unknown_place_name_is_a_404(site):
    with pytest.raises(NotFound):
        api.listings_search("x", "zzqxjv kkkq", None, None, None, None, None, None, 1)
    assert [c[0] for c in site.calls] == ["places"]


def test_a_point_outside_the_united_states_is_a_400(site):
    with pytest.raises(BadRequest) as e:
        api.listings_search("x", "48.8566,2.3522", None, None, None, None, None, None, 1)
    assert "outside the United States" in str(e.value)


def test_a_point_is_searched_where_the_caller_put_it(site):
    site.feeds[0] = _feed("search_no_results.json")
    result = api.listings_search("x", "40.7,-74.1", None, None, None, None, None, None, 1)
    assert (result["location"]["latitude"], result["location"]["longitude"]) == (40.7, -74.1)
    assert result["location"]["city"] == "New York"            # named by the geocoder
    feed_call = next(c for c in site.calls if c[0] == "feed")
    assert (feed_call[1]["lat"], feed_call[1]["lon"]) == (40.7, -74.1)


def test_vehicles_search_sends_the_vehicle_filters(site):
    site.feeds[0] = _feed("search_vehicles.json")
    site.feeds[0] = {**site.feeds[0], "pageCursor": _cursor_for(50)}
    result = api.vehicles_search("civic", "10001", ["hb", "fe"], 2015, 2021, 100000, 5000, 20000, "C2C", ["s"],
                                 ["m"], ["a", "r"], 30, ["NEW"], "vehicle_miles", 200, 1)
    assert result["category"]["id"] == "5.1" and result["listings"]
    params = next(c for c in site.calls if c[0] == "feed")[1]
    assert params == {"q": "civic", "lat": 40.7528367, "lon": -73.99616139999999, "cid": "5.1",
                      "VEH_MAKE": "hb,fe", "VEH_YEAR_MIN": 2015, "VEH_YEAR_MAX": 2021, "VEH_MILEAGE": 100000,
                      "PRICE_MIN": 5000, "PRICE_MAX": 20000, "SELLER_TYPE": "C2C", "VEH_STYLE": "s",
                      "VEH_TRANSMISSION": "m", "VEH_DRIVETRAIN": "a,r", "VEH_MPG": 30, "CONDITION": "NEW",
                      "SORT": "vehicle_miles", "DISTANCE": 200}


def test_listing_details_and_similar(site):
    record = api.listing_details(UUID)
    assert record["id"] == UUID and record["seller"]["id"] == 170881120
    similar = api.listings_similar("1870844774", None)
    assert similar["listing"] == {"id": UUID, "title": "iPhone 16", "link": f"https://offerup.com/item/detail/{UUID}"}
    assert similar["count"] == 46 == len(similar["listings"])
    assert similar["location"] == {"name": "Newark, NJ", "latitude": 40.758, "longitude": -74.211}
    assert ("similar", UUID, 40.758, -74.211) in site.calls      # the listing's own uuid and place
    around = api.listings_similar(UUID, "10001")
    assert around["location"]["zip_code"] == "10001"
    assert ("similar", UUID, 40.7528367, -73.99616139999999) in site.calls


def test_seller_details_and_unknown_seller(site):
    assert api.seller_details("165411304")["website"] == "https://www.majorworld.com"
    with pytest.raises(NotFound) as e:
        api.seller_details("999999999")
    assert "seller 999999999 not found" in str(e.value)
    with pytest.raises(NotFound):
        api.seller_listings("999999999", 1)
    assert not [c for c in site.calls if c[0] == "seller_listings"]


def test_seller_listings_page_three_is_a_walk_of_three_calls(site):
    full = fixture("seller_listings.json.gz")["data"]["userListings"]
    last = fixture("seller_listings_last_page.json")["data"]["userListings"]
    site.seller_pages = [full, full, last]
    result = api.seller_listings("165411304", 3)
    walk = [c for c in site.calls if c[0] == "seller_listings"]
    assert [c[2] for c in walk] == [None, full["pageCursor"], full["pageCursor"]]
    assert result["seller"] == {"id": 165411304, "name": "Major World", "link": "https://offerup.com/p/165411304"}
    assert len(result["listings"]) == len(last["listings"])
    assert result["pagination"] == {"page": 3, "items_per_page": 100, "has_next": False,
                                    "total_pages": None, "total_count": None}


def test_seller_listings_first_page_and_past_the_end(site):
    full = fixture("seller_listings.json.gz")["data"]["userListings"]
    last = fixture("seller_listings_last_page.json")["data"]["userListings"]
    site.seller_pages = [full]
    first = api.seller_listings("165411304", 1)
    assert len(first["listings"]) == 100 and first["pagination"]["has_next"] is True
    site.seller_pages = [full, last]
    past = api.seller_listings("165411304", 5)       # the list ends on page 2
    assert past["listings"] == [] and past["pagination"]["has_next"] is False


def test_a_walk_stores_the_pages_it_passed(site, monkeypatch):
    stored = {}

    def cached_call(namespace, data, fn, ttl, cache=True, refresh=False):
        key = (namespace, json.dumps(data, sort_keys=True))
        if key not in stored or refresh:
            stored[key] = fn(**data)
        return stored[key]
    monkeypatch.setattr(api, "cached_call", cached_call)
    full = fixture("seller_listings.json.gz")["data"]["userListings"]
    last = fixture("seller_listings_last_page.json")["data"]["userListings"]
    site.seller_pages = [full, full, last]
    api.seller_listings("165411304", 3)
    assert len(api.seller_listings("165411304", 1)["listings"]) == 100     # no further upstream call
    assert api.seller_listings("165411304", 2)["pagination"]["has_next"] is True
    assert len([c for c in site.calls if c[0] == "seller_listings"]) == 3


def test_rows_with_the_unshown_price_are_cached_apart(site, monkeypatch):
    seen = []

    def cached_call(namespace, data, fn, ttl, cache=True, refresh=False):
        seen.append(namespace)
        return fn(**data)
    monkeypatch.setattr(api, "cached_call", cached_call)
    last = fixture("seller_listings_last_page.json")["data"]["userListings"]
    for switch in (False, True):
        monkeypatch.setattr(config, "OFFERUP_SHOW_UNSHOWN_PRICE", switch)
        site.seller_pages = [last]
        assert ("price_unshown" in api.listing_details(UUID)) is switch
        assert ("price_unshown" in api.seller_listings("165411304", 1)["listings"][0]) is switch
    off, on = seen[:len(seen) // 2], seen[len(seen) // 2:]
    assert "offerup.listing" in off and "offerup.seller_listings" in off
    assert "offerup.listing.unshown" in on and "offerup.seller_listings.unshown" in on
    assert "offerup.listing" not in on and "offerup.seller_listings" not in on     # a row of one is never served by the other


def test_suggestions_and_categories(site, monkeypatch):
    monkeypatch.setattr(api, "fetch_suggestions", lambda prefix: fixture("suggestions.json")["data"]["suggestions"])
    answer = api.search_suggestions(query="iph")
    assert answer["query"] == "iph" and answer["count"] == 10 and answer["suggestions"][0]["query"] == "iphone"
    listed = api.categories_list()
    assert listed["count"] == 1244 and len(listed["categories"]) == 14
