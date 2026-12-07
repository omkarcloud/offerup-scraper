"""The /offerup/* endpoint functions (route_glue's route_table calls them
with the schema's loaded kwargs). Caching happens here, so the routes
register without cache=.

What is cached once and shared:
  * a place (`location` -> city, state, ZIP, coordinates): every search of
    the same place geocodes it once in 30 days;
  * the category tree: categories/list serves it, a search checks its
    `category` against it;
  * a listing record: listings/details serves it, listings/similar reads the
    listing's own id and coordinates from it;
  * a seller profile: sellers/details serves it, sellers/listings checks the
    seller exists with it (the site answers an unknown seller an empty list).

Paging:
  * search: one call per page. The page's cursor is built here
    (refs.search_cursor), so any page up to config.OFFERUP_MAX_SEARCH_PAGE
    is a single stateless call. The end of a list is read from the cursor
    the site answers with (_feed_page).
  * seller listings: the site's cursor is a position IT keeps, so page N is
    a walk of N calls from the start; every page of a walk is stored, and a
    client reading the pages in order pays each walk once (_seller_pages).
"""
import config
from cache import cached_call
from offerup import cache_config as ttl
from offerup import parsers, refs
from offerup.fetch import (OfferupBadRequest, OfferupNotFound, SELLER_LISTINGS_LIMIT, fetch_categories, fetch_feed,
                           fetch_geocode, fetch_listing, fetch_places, fetch_seller, fetch_seller_listings,
                           fetch_similar, fetch_suggestions)

SEARCH_PAGE_SIZE = refs.SEARCH_PAGE_SIZE


# ---- places ----------------------------------------------------------------------------

def _lookup_place(location):
    """The `location` param -> {city, state, zip_code, latitude, longitude}, or None
    when the site cannot place it."""
    kind, value = refs.parse_location(location)
    if kind == "zip":
        return parsers.parse_place(fetch_geocode(zipcode=value))
    if kind == "point":
        place = parsers.parse_place(fetch_geocode(latitude=value[0], longitude=value[1]))
        # the search runs around the caller's own point; the geocoder only names it
        return {**place, "latitude": value[0], "longitude": value[1]} if place else None
    # A place name: the site's geocoder answers SOME US place for any text
    # ("Paris, France" came back as San Francisco, 2026-12-05), so the name
    # goes through the location picker first, as on the site, and only its
    # first completion is geocoded.
    found = parsers.parse_place_suggestions(fetch_places(value))
    if not found:
        return None
    return parsers.parse_place(fetch_geocode(placeId=found[0]["place_id"]))


def _place(location):
    """The place a `location` names (cached). 404 when the site does not know
    it, 400 when it is outside the United States."""
    place = cached_call("offerup.place", {"location": location}, _lookup_place, ttl.PLACE_CACHE)
    if not place:
        raise OfferupNotFound(f"location {location!r} not found: give a US ZIP code, latitude,longitude or a place name")
    if (place.get("state") or "").upper() not in refs.US_STATES:
        raise OfferupBadRequest(f"location {location!r} is outside the United States, where OfferUp does not sell")
    return place


# ---- categories ------------------------------------------------------------------------

def _fetch_category_tree():
    return parsers.parse_categories(fetch_categories())


def _category_tree():
    return cached_call("offerup.categories", {}, _fetch_category_tree, ttl.CATEGORIES_CACHE)


def _category(ref):
    """A category by id or slug -> {id, name, slug}. 404 for one the site does not have."""
    if not ref:
        return None
    for node in parsers.flat_categories(_category_tree()):
        if ref in (node["id"], node["slug"]):
            return {"id": node["id"], "name": node["name"], "slug": node["slug"]}
    raise OfferupNotFound(f"category {ref!r} not found (/offerup/categories/list has every category)")


def categories_list():
    """Every category, as a tree three levels deep."""
    tree = _category_tree()
    return {"count": len(parsers.flat_categories(tree)), "categories": tree}


# ---- search ----------------------------------------------------------------------------

def _wider_area_rows(feed_params, cursor, seen):
    """The rows the site lists "outside your search area" after the last local
    one: follow its own cursor for at most OFFERUP_WIDER_AREA_CALLS calls."""
    rows = []
    for _ in range(config.OFFERUP_WIDER_AREA_CALLS):
        if not cursor or refs.cursor_offset(cursor) is not None:
            break
        page = parsers.parse_feed(fetch_feed(feed_params, cursor), outside=True)
        fresh = [row for row in page["listings"] if row["id"] not in seen]
        if not fresh:
            break
        seen.update(row["id"] for row in fresh)
        rows += fresh
        cursor = page["cursor"]
    return rows


def _fetch_feed_page(feed_params, page):
    """One search page -> {"listings", "has_next", "suggested_query"}.

    The cursor sent is built for the page's offset. What the site answers
    tells where the list stands:
      * a cursor for offset + 50: a full page, more follow;
      * a cursor for another offset: the site started over (it does past
        offset 10,000): the page is past the end, so it is empty;
      * a cursor of the wider-area kind, or none: the local rows end on this
        page. The wider-area rows are added to it (flagged). The site then
        answers every later offset with those same wider-area rows, so a
        page that holds no local row is empty unless the page before it was
        full (then the list ended exactly on the page border and the
        wider-area rows belong here)."""
    offset = (page - 1) * SEARCH_PAGE_SIZE
    parsed = parsers.parse_feed(fetch_feed(feed_params, refs.search_cursor(offset)))
    result = {"listings": parsed["listings"], "has_next": False, "suggested_query": parsed["suggested_query"]}
    next_offset = refs.cursor_offset(parsed["cursor"])
    if next_offset is not None:
        if next_offset != offset + SEARCH_PAGE_SIZE:
            return {**result, "listings": []}
        return {**result, "has_next": page < config.OFFERUP_MAX_SEARCH_PAGE}
    if page > 1 and parsed["local_count"] == 0 and not _page_is_full(feed_params, page - 1):
        return {**result, "listings": []}
    seen = {row["id"] for row in result["listings"]}
    result["listings"] = result["listings"] + _wider_area_rows(feed_params, parsed["cursor"], seen)
    return result


def _feed_page(feed_params, page):
    return cached_call("offerup.feed", {"feed_params": feed_params, "page": page}, _fetch_feed_page, ttl.SEARCH_CACHE)


def _fetch_page_is_full(feed_params, page):
    """Whether search page `page` is a full page of local rows with more after it: the
    cursor of its own answer says so. One call: asking the page itself (_feed_page) would
    ask the page before it in turn, down to the last local page, so page 200 of a short
    list would cost 200 calls."""
    offset = (page - 1) * SEARCH_PAGE_SIZE
    cursor = parsers.parse_feed(fetch_feed(feed_params, refs.search_cursor(offset)))["cursor"]
    return refs.cursor_offset(cursor) == offset + SEARCH_PAGE_SIZE


def _page_is_full(feed_params, page):
    return cached_call("offerup.feed_full", {"feed_params": feed_params, "page": page}, _fetch_page_is_full,
                       ttl.SEARCH_CACHE)


def _joined(values):
    return ",".join(str(v) for v in values) if values else None


def _search(query, location, category, feed_filters, page):
    place = _place(location)
    feed_params = {key: value for key, value in {
        "q": query, "lat": place["latitude"], "lon": place["longitude"],
        "cid": category["id"] if category else None, **feed_filters,
    }.items() if value is not None}
    result = _feed_page(feed_params, page)
    return {
        "query": query,
        "suggested_query": result["suggested_query"],
        "location": place,
        "category": category,
        "listings": result["listings"],
        "pagination": {"page": page, "items_per_page": SEARCH_PAGE_SIZE, "has_next": result["has_next"],
                       "total_pages": None, "total_count": None},     # the site publishes no total
    }


def listings_search(query, location, category, min_price, max_price, condition, sort, radius, page):
    """Listings for a query and / or a category around a place."""
    return _search(query, location, _category(category), {
        "PRICE_MIN": min_price, "PRICE_MAX": max_price, "CONDITION": _joined(condition),
        "SORT": sort, "DISTANCE": radius,
    }, page)


def vehicles_search(query, location, make, min_year, max_year, max_mileage, min_price, max_price, seller_type,
                    body_style, transmission, drivetrain, min_mpg, condition, sort, radius, page):
    """Cars & Trucks around a place, with the filters only that category has."""
    return _search(query, location, _category(refs.CARS_AND_TRUCKS), {
        "VEH_MAKE": _joined(make), "VEH_YEAR_MIN": min_year, "VEH_YEAR_MAX": max_year,
        "VEH_MILEAGE": max_mileage, "PRICE_MIN": min_price, "PRICE_MAX": max_price,
        "SELLER_TYPE": seller_type, "VEH_STYLE": _joined(body_style),
        "VEH_TRANSMISSION": _joined(transmission), "VEH_DRIVETRAIN": _joined(drivetrain),
        "VEH_MPG": min_mpg, "CONDITION": _joined(condition), "SORT": sort, "DISTANCE": radius,
    }, page)


# ---- listings --------------------------------------------------------------------------

def _priced(namespace):
    """The cache namespace of rows that carry `price_unshown` while config.OFFERUP_SHOW_UNSHOWN_PRICE
    is on: they are stored apart, so a row stored with the amount is never served with the switch off."""
    return namespace + ".unshown" if config.OFFERUP_SHOW_UNSHOWN_PRICE else namespace


def _fetch_listing_record(listing):
    return parsers.parse_listing(fetch_listing(listing), unshown=config.OFFERUP_SHOW_UNSHOWN_PRICE)


def _listing(listing):
    return cached_call(_priced("offerup.listing"), {"listing": listing}, _fetch_listing_record, ttl.LISTING_CACHE)


def listing_details(listing):
    """Everything a listing page shows: text, price, photos, category
    attributes, the vehicle block, the seller with a business's contacts."""
    return _listing(listing)


def _fetch_similar(listing_id, latitude, longitude):
    return parsers.parse_similar(fetch_similar(listing_id, latitude, longitude))


def listings_similar(listing, location):
    """The listings the site shows as similar to one listing, ranked around
    the listing's own place or around `location`."""
    record = _listing(listing)
    if location:
        place = _place(location)
        latitude, longitude = place["latitude"], place["longitude"]
    else:
        place = None
        latitude, longitude = record["location"]["latitude"], record["location"]["longitude"]
    rows = cached_call("offerup.similar", {"listing_id": record["id"], "latitude": latitude, "longitude": longitude},
                       _fetch_similar, ttl.SIMILAR_CACHE)
    return {
        "listing": {"id": record["id"], "title": record["title"], "link": record["link"]},
        "location": place or record["location"],
        "count": len(rows),
        "listings": rows,
    }


# ---- sellers ---------------------------------------------------------------------------

def _fetch_seller_record(seller):
    return parsers.parse_seller(fetch_seller(seller))


def _seller(seller):
    record = cached_call("offerup.seller", {"seller": seller}, _fetch_seller_record, ttl.SELLER_CACHE)
    if not record:
        raise OfferupNotFound(f"seller {seller} not found")
    return record


def seller_details(seller):
    """A seller's public profile; a dealer's or a business's carries its
    phone, website, address, opening hours and Google reviews."""
    return _seller(seller)


def _walk_seller_pages(seller, upto):
    """Pages 1..upto of a seller's listings, read in one walk: [{"listings", "has_next"}],
    shorter than `upto` when the list ends before."""
    pages, cursor = [], None
    for _ in range(upto):
        rows, cursor = parsers.parse_seller_listings(fetch_seller_listings(seller, cursor),
                                                     unshown=config.OFFERUP_SHOW_UNSHOWN_PRICE)
        pages.append({"listings": rows, "has_next": bool(cursor) and bool(rows)})
        if not pages[-1]["has_next"]:
            break
    return pages


def _seller_page(seller, page):
    """Page `page` of a seller's listings (cached). A cold page is a walk
    from the start, and the walk stores every page it passed."""
    def build(seller, page):
        pages = _walk_seller_pages(seller, page)
        for number, passed in enumerate(pages[:page - 1], start=1):
            cached_call(_priced("offerup.seller_listings"), {"seller": seller, "page": number},
                        lambda passed=passed, **_: passed, ttl.SELLER_LISTINGS_CACHE, refresh=True)
        return pages[page - 1] if len(pages) >= page else {"listings": [], "has_next": False}
    return cached_call(_priced("offerup.seller_listings"), {"seller": seller, "page": page}, build,
                       ttl.SELLER_LISTINGS_CACHE)


def seller_listings(seller, page):
    """What a seller has listed, on sale and sold, 100 a page."""
    record = _seller(seller)
    result = _seller_page(seller, page)
    return {
        "seller": {"id": record["id"], "name": record["name"], "link": record["link"]},
        "listings": result["listings"],
        "pagination": {"page": page, "items_per_page": SELLER_LISTINGS_LIMIT,
                       "has_next": result["has_next"] and page < config.OFFERUP_MAX_SELLER_LISTINGS_PAGE,
                       "total_pages": None, "total_count": None},     # the site publishes no total
    }


# ---- suggestions -----------------------------------------------------------------------

def _fetch_suggestions(query):
    rows = parsers.parse_suggestions(fetch_suggestions(query))
    return {"query": query, "count": len(rows), "suggestions": rows}


def search_suggestions(**data):
    """What the site's search box completes a few letters to."""
    return cached_call("offerup.suggestions", data, _fetch_suggestions, ttl.SUGGESTIONS_CACHE)
