"""OfferUp transport: plain curl_cffi on the GraphQL calls offerup.com's own
pages make. No browser, no login, no cookie, no token. Egress: one session
per thread, on the first exit of a ladder: config.OFFERUP_EXIT (in
production the server's own IP), then config.OFFERUP_FALLBACK_EXITS in
order (a sticky US datacenter exit, then a US residential one). The site
refused the server's own IP on every call in one probe and let it in on
every call in five later ones (pod probes 2026-12-05, tables in the config
notes), so a refusal on the first exit moves EVERY thread to the next exit
for config.OFFERUP_BLOCK_HOLD_S, and a call refused there too goes one exit
further for that call. A retryable failure drops the session, so the retry
rides a fresh connection (and, on a proxy exit, a fresh address).

The site (offerup.com, a Next.js app behind Cloudflare, United States only)
renders every page from ONE endpoint, open to a plain POST:

  POST /api/graphql   {operationName, variables, extensions, query}
      GetModularFeed               the search / category feed (50 tiles)
      GetListingDetailByListingId  one listing by uuid
      GetListingDetailByItemId     the same listing by its numeric id
      GetSearchFeed                a listing's "similar items" row
      PublicProfile                a seller's profile
      GetProfileUserItems          a seller's listings (up to 100 a call)
      GetSearchSuggestions         the search box completions
      GetCategories                the category tree (14 / 137 / 1,093 nodes)
      GeocodeLocation              ZIP / point / place id -> city, state, ZIP
      AutocompleteLocation         the location picker's completions

What the transport depends on (all measured 2026-12-05):
  * the header `x-ou-operation-name` must be there: without it the answer is
    HTTP 403 "Access blocked | OfferUp" (8,084 bytes). The session / device /
    request ids the page sends are not checked; each session sends its own,
    built the way the page builds them;
  * a visitor outside the United States gets 403 and the /unavailable/geo
    page, so every exit is a US one;
  * introspection is off; an input the schema does not know fails the
    operation with an error that names the field;
  * an unknown listing answers HTTP 200 with errors[0].extensions.code 404
    and data null; an unknown seller answers a shell profile and an empty
    listing list (parsers and api.py turn both into a 404);
  * the feed's cursor is url-safe base64 of gzipped JSON and the site honours
    one it did not issue (refs.search_cursor), so a search page is one call;
  * the seller-listings cursor is a position the SERVER keeps: the same
    cursor text returns the next page on every call, so a walk sends the
    cursor of its first answer again and again (fetch_seller_listings).

Failure taxonomy (scraper_errors, mapped to HTTP by route_glue):
  OfferupUpstreamError  transport failure / 5xx / unparseable / a GraphQL error  - retryable
  OfferupBlocked        403 / 429 / the block page / a Cloudflare challenge      - retryable
  OfferupBadRequest     the site refused an input                                - never retried
  OfferupNotFound       unknown listing                                          - never retried
"""
import json
import os
import secrets
import sys
import threading
import time
import uuid

# Allow direct execution (python offerup/fetch.py): flat imports resolve
# like under the server. Idempotent when imported normally.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config
import egress
from scraper_errors import BadRequest, Blocked, NotFound, UpstreamError
from scraper_utils import pages, retry, sessions
from scraper_utils.values import g
from offerup import queries
from offerup.refs import SITE, UUID_RE

IMPERSONATE = "chrome"
ENDPOINT = SITE + "/api/graphql"
# Answers take 0.1-3 s through a proxy exit; the seller-listings call carries ~1 MB.
API_TIMEOUT = 30

SELLER_LISTINGS_LIMIT = 100     # the largest `limit` GetProfileUserItems takes (101 answers an error)
SIMILAR_LIMIT = 50              # asked of the similar-items call; it answers up to 46 rows
PLACES_LIMIT = 10               # the location picker's own

# What the page's own GraphQL calls carry (samples/calls/p6-14-offerup_api_graphql.request.json).
# The session adds user-agent, the client hints, accept-language and accept-encoding;
# _visit_headers() adds the visit's ids, graphql() the operation name and a request id.
API_HEADERS = {
    "origin": SITE,
    "referer": SITE + "/",
    "sec-fetch-dest": "empty",
    "sec-fetch-mode": "cors",
    "sec-fetch-site": "same-origin",
    "accept": "application/graphql-response+json,application/json;q=0.9",
    "content-type": "application/json",
    "ou-experiment-data": '{"datamodel_id":"experimentmodel24"}',
}
APOLLO_CLIENT = {"clientLibrary": {"name": "@apollo/client", "version": "4.3.3"}}
EXPERIMENT_ID = "experimentmodel24"     # the feed param the page sends beside the header above


class OfferupUpstreamError(UpstreamError):
    """Transport failure, 5xx, an unparseable body or a GraphQL error - retryable."""


class OfferupBlocked(OfferupUpstreamError, Blocked):
    """403 / 429, the "Access blocked" page or a Cloudflare challenge - retryable."""


class OfferupBadRequest(BadRequest):
    """The site refused an input - never retried."""


class OfferupNotFound(NotFound):
    """The listing does not exist - never retried."""


# ---- sessions --------------------------------------------------------------------------

# One session per worker thread: a curl handle must not be shared across
# threads, and no call needs state from another.
_local = threading.local()


_hold_until = 0.0       # process-wide: until then every thread starts on the second exit of the ladder


def _ladder():
    """The exits in the order they are tried: the knob, then the fallbacks."""
    return (config.OFFERUP_EXIT,) + tuple(getattr(config, "OFFERUP_FALLBACK_EXITS", None) or ())


def _exit():
    """The exit this thread's next session rides: the first of the ladder, the
    second while the hold runs, and one further for each refusal this call met there."""
    ladder = _ladder()
    start = 1 if len(ladder) > 1 and _hold_until > time.monotonic() else 0
    return ladder[min(start + getattr(_local, "refused", 0), len(ladder) - 1)]


def _hold(refused_exit):
    """The site refused a call on `refused_exit`. On the first exit of the ladder: every
    thread starts on the second one for a while. Further down: this call moves one on."""
    global _hold_until
    ladder = _ladder()
    if len(ladder) < 2:
        return
    if refused_exit == ladder[0] and _hold_until <= time.monotonic():
        _hold_until = time.monotonic() + config.OFFERUP_BLOCK_HOLD_S
    elif refused_exit != ladder[0]:
        _local.refused = getattr(_local, "refused", 0) + 1


def _new_visit():
    """The ids one page visit sends with every call, built the way the site's script
    builds them: a device token ("web-" + 60 hex) and a session id (token@milliseconds)."""
    device = "web-" + secrets.token_hex(30)
    session_id = f"{device}@{int(time.time() * 1000)}"
    user_agent = sessions.chrome_user_agent()
    return {
        "ou-browser-user-agent": user_agent,
        "ou-session-id": session_id,
        "x-ou-d-token": device,
        "x-ou-session-id": session_id,
        "x-ou-usercontext": json.dumps({"device_id": device, "user_agent": user_agent, "device_platform": "web"},
                                       separators=(",", ":")),
    }


def _session():
    sess = getattr(_local, "session", None)
    exit = _exit()
    if sess is not None and getattr(_local, "session_exit", None) != exit:
        _drop_session()                  # a hold began or ended, or the call moved down the ladder: change exits
        sess = None
    if sess is None:
        sess = _local.session = egress.exit_session(exit, impersonate=IMPERSONATE)
        _local.session_exit = exit
        _local.visit = _new_visit()
    return sess


def _visit_headers():
    return getattr(_local, "visit", None) or {}


def _drop_session():
    """Close the thread's session so the retry rides a fresh exit (and a new visit)."""
    sessions.drop(_local)


def _on_failure(error):
    if isinstance(error, OfferupBlocked):
        _hold(getattr(_local, "session_exit", None))
    _drop_session()
    print(f"offerup: attempt failed: {error}")


def _retrying(fn):
    """fn() under the shared retry policy: OfferupUpstreamError only (Blocked
    included), each retry on a fresh session; BadRequest and NotFound surface at once."""
    _local.refused = 0
    try:
        return retry.run(fn, config, OfferupUpstreamError, _on_failure)
    finally:
        _local.refused = 0


# ---- GraphQL ---------------------------------------------------------------------------

def _error_of(errors, label):
    """The exception a GraphQL `errors` list stands for."""
    first = errors[0] if isinstance(errors[0], dict) else {}
    code = g(first, "extensions", "code")
    message = str(first.get("message") or "")[:200]
    if code in (404, "404", "NOT_FOUND"):
        return OfferupNotFound(f"{label} not found")
    if code in (400, "400", "BAD_USER_INPUT", "GRAPHQL_VALIDATION_FAILED"):
        return OfferupBadRequest(f"{label}: {message}")
    return OfferupUpstreamError(f"{label}: the site answered an error ({code}): {message}")


def read_answer(status, headers, text, label):
    """One /api/graphql answer -> its `data` dict, or the exception it stands
    for (raised). Pure, so the tests feed it saved answers."""
    if status in (403, 429) or pages.is_challenged(status, headers, text if status >= 400 else ""):
        raise OfferupBlocked(f"HTTP {status} for {label}")
    if status >= 500:
        raise OfferupUpstreamError(f"HTTP {status} for {label}")
    try:
        payload = json.loads(text)
    except Exception:
        # the block page and the geo page are HTML where JSON was expected
        raise OfferupBlocked(f"{label}: a page where JSON was expected (HTTP {status}): {pages.page_title(text)[:80]}")
    if not isinstance(payload, dict):
        raise OfferupUpstreamError(f"{label}: unexpected answer shape")
    errors = payload.get("errors")
    if isinstance(errors, list) and errors:
        raise _error_of(errors, label)
    data = payload.get("data")
    if not isinstance(data, dict):
        raise OfferupUpstreamError(f"{label}: an answer without data (HTTP {status})")
    return data


def graphql(operation, variables, label):
    """One operation -> its `data` dict, retried on a fresh exit."""
    body = json.dumps({"operationName": operation, "variables": variables, "extensions": APOLLO_CLIENT,
                       "query": queries.OPERATIONS[operation]})

    def once():
        sess = _session()
        headers = {**API_HEADERS, **_visit_headers(), "x-ou-operation-name": operation,
                   "x-request-id": str(uuid.uuid4())}
        try:
            resp = sess.post(ENDPOINT, data=body, headers=headers, timeout=API_TIMEOUT)
        except Exception as e:
            raise OfferupUpstreamError(f"{label}: request failed: {type(e).__name__}: {e}")
        return read_answer(resp.status_code, resp.headers, resp.text, label)
    return _retrying(once)


def _pairs(params):
    """{key: value} -> the [{key, value}] list the feed calls take (values as text, None left out)."""
    return [{"key": key, "value": str(value)} for key, value in params.items() if value is not None]


# ---- the calls -------------------------------------------------------------------------

def fetch_feed(params, cursor=None):
    """One page of the search / category feed -> the `modularFeed` dict.
    `params` are the site's own search params (q, lat, lon, zipcode, cid, SORT,
    DISTANCE, PRICE_MIN, CONDITION, VEH_*); `cursor` is a page cursor, the
    site's or one refs.search_cursor() built."""
    sent = {"platform": "web", "experiment_id": EXPERIMENT_ID, "limit": 50,
            "searchSessionId": str(uuid.uuid4()), **params, "page_cursor": cursor}
    data = graphql("GetModularFeed", {"debug": False, "searchParams": _pairs(sent)}, "search")
    feed = data.get("modularFeed")
    if not isinstance(feed, dict):
        raise OfferupUpstreamError("search: an answer without a feed")
    return feed


def fetch_listing(listing):
    """One listing by its uuid or its numeric id -> the `listing` dict.
    OfferupNotFound for an id the site does not have."""
    label = f"listing {listing}"
    if UUID_RE.match(listing):
        data = graphql("GetListingDetailByListingId", {"listingId": listing, "isLoggedIn": False}, label)
    else:
        data = graphql("GetListingDetailByItemId", {"itemId": int(listing), "isLoggedIn": False}, label)
    record = data.get("listing")
    if not isinstance(record, dict):
        raise OfferupNotFound(f"{label} not found")
    return record


def fetch_similar(listing_id, latitude, longitude):
    """The listings the site shows as similar to one listing (by its uuid),
    ranked around a point -> the `search` dict. No paging: one call, up to 46 rows."""
    params = {"explicit_route": "SIMILAR", "listingId": listing_id, "source": "similar_items",
              "s": "similar_items", "limit": SIMILAR_LIMIT, "lat": latitude, "lon": longitude,
              "similar_items_version": "v2"}
    data = graphql("GetSearchFeed", {"searchParams": _pairs(params)}, f"similar to {listing_id}")
    return data.get("search") or {}


def fetch_seller(seller_id):
    """A seller's public profile -> the `publicProfile` dict (a shell named
    "User account deactivated" for an id nobody has)."""
    data = graphql("PublicProfile", {"userId": int(seller_id)}, f"seller {seller_id}")
    return data.get("publicProfile") or {}


def fetch_seller_listings(seller_id, cursor=None):
    """One page (up to 100) of a seller's listings -> the `userListings` dict:
    {listings, pageCursor}. The cursor is a position the server keeps: send
    the cursor of the FIRST answer again for each following page; it is null
    on the last one."""
    variables = {"userId": str(seller_id), "limit": SELLER_LISTINGS_LIMIT}
    if cursor:
        variables["pageCursor"] = cursor
    data = graphql("GetProfileUserItems", variables, f"listings of seller {seller_id}")
    return data.get("userListings") or {}


def fetch_suggestions(prefix):
    """The search box completions for a prefix -> the `suggestions` dict."""
    return graphql("GetSearchSuggestions", {"prefix": prefix}, "suggestions").get("suggestions") or {}


def fetch_categories():
    """The whole category tree -> the `getTaxonomy` dict (~200 KB)."""
    return graphql("GetCategories", {}, "categories").get("getTaxonomy") or {}


def fetch_geocode(**place):
    """One place -> {city, state, zipCode, latitude, longitude}. `place` is one of
    zipcode=, latitude= + longitude=, placeId=. An unknown ZIP answers nulls and 0, 0."""
    return g(graphql("GeocodeLocation", {"input": place}, "location"), "geocodeLocation", "location") or {}


def fetch_places(query):
    """The location picker's completions for a text -> [{title, subtitle, placeId}]."""
    data = graphql("AutocompleteLocation", {"input": {"query": query, "limit": PLACES_LIMIT}}, "location")
    return g(data, "autocompleteLocation", "suggestions") or []
