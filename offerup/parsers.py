"""offerup.com GraphQL answers -> clean dicts for every /offerup/* endpoint.

Pure functions, no I/O. Every parser takes the part of the answer fetch.py
hands over (the feed, the listing, the profile) and tolerates a missing or
null field: a partial answer gives a partial result.

Fixtures (offerup/fixtures/, captured 2026-12-05 through a US exit):
  search_page.json                  a full search page (50 listings, the next cursor)
  search_first_page_natural.json    the page as the site's own first call returns it:
                                    promoted listings and an ad tile between the rows
  search_vehicles.json              a Cars & Trucks page: miles, videos, call-for-price rows
  search_last_local_page.json       the last page of local rows; its cursor leads to the wider area
  search_wider_area.json            a page that opens with the "Found outside your search area" banner
  search_wider_area_last.json       the last wider-area page (no cursor)
  search_no_results.json            a search with no result
  listing.json                      a private seller's listing
  listing_vehicle_dealer.json       a dealer's car: vehicle block, attributes, phone, hours, Google reviews
  listing_vehicle_private.json      a private seller's car
  listing_sold.json                 a sold listing
  listing_sparse.json               a listing without a description
  listing_with_video.json           a listing with a video
  listing_not_found.json            an unknown listing (HTTP 200, errors[0].extensions.code 404)
  similar.json                      a listing's similar listings
  seller_dealer.json                a car dealer's profile
  seller_business.json              a business profile with ratings, badges, hours, Google reviews
  seller_rated.json                 a private seller with ratings and compliments
  seller.json                       a new private seller
  seller_not_found.json             the shell the site answers for an id nobody has
  seller_listings.json.gz           100 listings of a dealer, with the cursor
  seller_listings_last_page.json    a seller's only page (no cursor)
  seller_listings_empty.json        the empty list of an unknown seller
  suggestions.json                  search box completions
  suggestions_none.json             no completion
  categories.json.gz                the whole category tree
  geocode_zip.json                  a ZIP code geocoded
  geocode_zip_unknown.json          a ZIP code the site does not know (nulls, 0 / 0)
  geocode_point_outside_us.json     a point in Paris
  geocode_place_id.json             a place id of the location picker geocoded
  places.json                       the location picker's completions
  places_none.json                  no completion
  blocked.html                      the "Access blocked" page (HTTP 403 / 429)
"""
import re

from scraper_utils.dates import iso_datetime
from scraper_utils.links import with_params
from scraper_utils.text import clean, lower_snake, multiline
from scraper_utils.values import as_dict, as_list, bool_or_none, g, number, to_int_round as to_int
from offerup import refs

CURRENCY = "USD"            # the site sells in the United States only
OUTSIDE_AREA_TILE = "BANNER"     # the tile "Found outside your search area": every row after it is outside the radius


# ---- small readers ---------------------------------------------------------------------

def _price(value):
    """'439.99' / '300' / '00' -> a number; '' and None -> None."""
    return number(value)


def _flag(value):
    """A real bool as it is; anything else -> None."""
    return bool_or_none(value)


def _float(value):
    """A coordinate written as a number or as text -> float; 0 stays 0, junk -> None."""
    found = number(value)
    return float(found) if found is not None else None


def _text(value):
    """Clean one-line text; a narrow or plain no-break space becomes a space."""
    if isinstance(value, str):
        value = value.replace(" ", " ").replace(" ", " ")
    return clean(value)


def _snake(name):
    """The site's attribute names -> snake_case: 'reportedSellerType' -> 'reported_seller_type'."""
    return lower_snake(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", name)) if isinstance(name, str) else None


def insert_after(record, key, **added):
    """`record` with the `added` keys placed right after `key`."""
    out = {}
    for name, value in record.items():
        out[name] = value
        if name == key:
            out.update(added)
    return out


def _image(image):
    """{url, width, height} -> {link, width, height}; None without a link."""
    link = g(image, "url")
    if not link:
        return None
    return {"link": link, "width": to_int(g(image, "width")), "height": to_int(g(image, "height"))}


def _condition(code, is_vehicle=False):
    """The condition code a listing carries (100, 80, ... 0) -> its name."""
    names = refs.VEHICLE_CONDITION_NAMES if is_vehicle else refs.CONDITION_NAMES
    return names.get(code) if isinstance(code, int) and not isinstance(code, bool) else None


def _phone(country_code, national):
    """('1', '9292191457') -> '+19292191457'; None without a number."""
    national = _text(national)
    if not national:
        return None
    digits = "".join(ch for ch in national if ch.isdigit())
    code = "".join(ch for ch in str(country_code or "") if ch.isdigit())
    if national.startswith("+"):
        return "+" + digits
    if not code and len(digits) == 10:
        code = "1"              # a US number written without its country code
    return f"+{code}{digits}" if code else digits


# ---- search / category feed ------------------------------------------------------------

def parse_search_row(listing, is_outside_search_area=False):
    """One feed listing -> a search row. `conditionText` and `isFirmPrice` are null on
    every row the site sends (3,322 seen), and `approximateLocation` is filled only in the
    home feed, which no endpoint serves: the three are left out (listings/details has them)."""
    flags = set(as_list(listing.get("flags")))
    video = as_dict(listing.get("video"))
    is_call_for_price = "CALL_FOR_PRICE" in flags
    listing_id = listing.get("listingId")
    return {
        "id": listing_id,
        "title": _text(listing.get("title")),
        "link": refs.listing_link(listing_id),
        "price": None if is_call_for_price else _price(listing.get("price")),
        "currency": CURRENCY,
        "is_call_for_price": is_call_for_price,
        "has_price_drop": "PRICE_DROP" in flags,
        "is_sold": "SOLD_OUT" in flags,
        "is_local_pickup": "LOCAL_PICKUP" in flags,
        "is_outside_search_area": bool(is_outside_search_area),
        "vehicle_miles": to_int(listing.get("vehicleMiles")),
        "location": _text(listing.get("locationName")),
        "image": _image(listing.get("image")),
        "video": ({"link": video.get("url"), "thumbnail": video.get("thumbnailUrl"),
                   "width": to_int(video.get("width")), "height": to_int(video.get("height"))}
                  if video.get("url") else None),
    }


def parse_feed(feed, outside=False):
    """One feed page -> {"listings", "local_count", "has_banner", "cursor",
    "suggested_query", "category_id"}.

    Only organic listing tiles become rows: promoted listings (AD_1P), ad
    tiles and the search-alert tile are left out. Rows after the "Found
    outside your search area" banner are flagged is_outside_search_area;
    `outside=True` flags every row (a page that continues such a list).
    `local_count` counts the rows before the banner."""
    rows, local_count, has_banner = [], 0, False
    for tile in as_list(g(feed, "looseTiles")):
        if not isinstance(tile, dict):
            continue
        kind = tile.get("tileType")
        if kind == OUTSIDE_AREA_TILE:
            outside = has_banner = True
        elif kind == "LISTING" and isinstance(tile.get("listing"), dict):
            rows.append(parse_search_row(tile["listing"], outside))
            local_count += 0 if outside else 1
    return {
        "listings": rows,
        "local_count": local_count,
        "has_banner": has_banner,
        "cursor": g(feed, "pageCursor") or None,
        "suggested_query": _text(g(feed, "query", "suggestedQuery")),
        "category_id": _text(g(feed, "categoryInfo", "categoryId")),
    }


# ---- one listing -----------------------------------------------------------------------

def _photos(listing):
    """The listing's photos, largest rendition first: [{link, width, height, thumbnail}]."""
    photos = []
    for photo in as_list(listing.get("photos")):
        full = _image(g(photo, "detailFull")) or _image(g(photo, "detail"))
        if not full:
            continue
        small = g(photo, "list", "url") or g(photo, "detail", "url")
        photos.append({**full, "thumbnail": small if small != full["link"] else None})
    return photos


def _videos(listing):
    videos = []
    for item in as_list(listing.get("media")):
        video = as_dict(g(item, "video"))
        if g(item, "type") != "VIDEO" or not video.get("url"):
            continue
        videos.append({"link": video["url"], "thumbnail": g(item, "thumbnail", "url"),
                       "width": to_int(video.get("width")), "height": to_int(video.get("height")),
                       "duration_seconds": number(video.get("durationSeconds"))})
    return videos


def _category(listing):
    """The listing's category with its path from the top: {id, name, slug, path: [{id, name, slug}]}."""
    category = as_dict(g(listing, "listingCategory", "categoryV2"))
    node = as_dict(category.get("category"))
    if not (category.get("id") or node.get("id")):
        return None
    names = {category.get(f"l{level}Id"): category.get(f"l{level}Name") for level in (1, 2, 3)}
    path = [{"id": a.get("id"), "name": _text(a.get("label") or names.get(a.get("id"))), "slug": a.get("slug")}
            for a in as_list(node.get("ancestors")) if isinstance(a, dict)]
    own = {"id": category.get("id") or node.get("id"),
           "name": _text(category.get("name") or node.get("label")), "slug": node.get("slug")}
    return {**own, "path": path + [dict(own)]}


def _attributes(listing):
    """What the seller filled in for the category: [{name, label, values}], in the page's order."""
    rows = [a for a in as_list(g(listing, "listingCategory", "categoryAttributeMap")) if isinstance(a, dict)]
    rows.sort(key=lambda a: a.get("attributePriority") if isinstance(a.get("attributePriority"), int) else 999)
    return [{"name": _snake(a.get("attributeName")), "label": _text(a.get("attributeUILabel")),
             "values": [v for v in (_text(x) for x in as_list(a.get("attributeValue"))) if v]}
            for a in rows if a.get("attributeName")]


def _vehicle(listing):
    v = as_dict(listing.get("vehicleAttributes"))
    if not any(value not in (None, "", []) for key, value in v.items() if key != "__typename"):
        return None
    report = as_dict(v.get("vehicleExternalHistoryReport"))
    price_micro = number(g(report, "price", "microUnits"))
    return {
        "make": _text(v.get("vehicleMake")),
        "model": _text(v.get("vehicleModel")),
        "year": to_int(v.get("vehicleYear")),
        "trim": _text(v.get("vehicleTrim")),
        "miles": to_int(v.get("vehicleMiles")),
        "vin": _text(v.get("vehicleVin")),
        "body": _text(v.get("vehicleBody")),
        "style": _text(v.get("vehicleStyleDisplay")),
        "color": _text(v.get("vehicleColor")),
        "drivetrain": _text(v.get("vehicleDriveTrainClean") or v.get("vehicleDriveTrain")),
        "transmission": _text(v.get("vehicleTransmissionClean") or v.get("vehicleTransmission")),
        "fuel_type": _text(v.get("vehicleFuelType")),
        "engine_cylinders": to_int(v.get("vehicleEngineCylinders")),
        "city_mpg": to_int(v.get("vehicleEpaCity") or v.get("vehicleCityMpg")),
        "highway_mpg": to_int(v.get("vehicleEpaHighway") or v.get("vehicleHighwayMpg")),
        "title_status": _text(v.get("vehicleTitleStatus")),
        "features": [f for f in (_text(x) for x in as_list(v.get("vehicleFundamentals"))) if f],
        "history_report": ({
            "provider": _text(report.get("providerName")),
            "link": report.get("reportUrl"),
            "price": round(price_micro / 1_000_000, 2) if price_micro is not None else None,
            "issues": [i for i in (_text(x) for x in as_list(report.get("issues"))) if i],
        } if report.get("reportUrl") or report.get("providerName") else None),
    }


def _fulfillment(listing):
    f = as_dict(listing.get("fulfillmentDetails"))
    return {
        "is_local_pickup": _flag(f.get("localPickupEnabled")),
        "is_shipping_available": _flag(f.get("shippingEnabled")),
        "is_buy_now": _flag(f.get("buyItNowEnabled")),
        "can_ship_to_buyer": _flag(f.get("canShipToBuyer")),
        "has_free_shipping": _flag(f.get("sellerPaysShipping")),      # the seller pays for it
        "shipping_price": _price(f.get("shippingPrice")),
        "estimated_delivery_start": iso_datetime(f.get("estimatedDeliveryDateStart")),
        "estimated_delivery_end": iso_datetime(f.get("estimatedDeliveryDateEnd")),
    }


def _google_reviews(reviews):
    """The Google reviews block a business profile shows: {rating, link, reviews: [{text, author_photo}]}."""
    block = next((r for r in as_list(reviews) if isinstance(r, dict)), None)
    if not block:
        return None
    return {
        "rating": number(block.get("average")),
        "link": refs.site_link(block.get("googleReviewsReadMoreUrl") or block.get("readMoreUrl")),
        "reviews": [{"text": multiline(r.get("text")), "author_photo": r.get("profilePhotoUrl") or None}
                    for r in as_list(block.get("userReviews")) if isinstance(r, dict) and r.get("text")],
    }


def _address(place):
    """A business's public location: {name, formatted, latitude, longitude}."""
    place = as_dict(place)
    if not (place.get("formattedAddress") or place.get("name")):
        return None
    return {"name": _text(place.get("name")), "formatted": _text(place.get("formattedAddress")),
            "latitude": _float(place.get("latitude")), "longitude": _float(place.get("longitude"))}


def _opening_hours(hours):
    return [{"day": _text(h.get("day")), "hours": [x for x in (_text(v) for v in as_list(h.get("hours"))) if x]}
            for h in as_list(hours) if isinstance(h, dict) and h.get("day")]


def _badges(avatar_badges):
    """The badges on a seller's picture: ['motors'], ['business', 'premium'], ['truyou']."""
    badges = as_dict(avatar_badges)
    return [b.lower() for b in (badges.get("primaryBadge"), badges.get("secondaryBadge")) if isinstance(b, str) and b]


def _seller_contacts(profile):
    """phone, website, address, opening_hours, google_reviews of a profile (a business's; null for a private seller)."""
    return {
        "phone": (_phone(g(profile, "c2cPhoneNumber", "countryCode"), g(profile, "c2cPhoneNumber", "nationalNumber"))
                  or _phone(None, profile.get("phoneNumber"))),
        "website": profile.get("websiteLink") or None,
        "address": _address(profile.get("publicLocation")),
        "opening_hours": _opening_hours(profile.get("openingHours")),
        "google_reviews": _google_reviews(profile.get("reviews")),
    }


def _listing_seller(listing):
    profile = as_dict(g(listing, "owner", "profile"))
    seller_id = g(listing, "owner", "id") or listing.get("ownerId")
    seller_id = to_int(seller_id)
    if seller_id is None and not profile:
        return None
    rating_count = to_int(g(profile, "ratingSummary", "count"))
    return {
        "id": seller_id,
        "name": _text(profile.get("name")),
        "link": refs.seller_link(seller_id),
        "avatar": g(profile, "avatars", "squareImage") or None,
        "joined_at": iso_datetime(profile.get("dateJoined")),
        "last_active": _text(profile.get("lastActive")),
        "response_time": _text(profile.get("responseTime")),
        "location": _text(profile.get("publicLocationName")),
        "rating": number(g(profile, "ratingSummary", "average")) if rating_count else None,
        "ratings_count": rating_count,
        "items_sold": to_int(profile.get("itemsSold")),
        "items_purchased": to_int(profile.get("itemsPurchased")),
        "badges": _badges(profile.get("avatarBadges")),
        "is_truyou_verified": bool(profile.get("isTruyouVerified")),
        "is_business": bool(profile.get("isBusinessAccount")),
        "is_dealer": bool(profile.get("isAutosDealer")),
        "is_buy_here_pay_here_dealer": bool(profile.get("isSubPrimeDealer")),
        "is_premium": bool(profile.get("isPremium")),
        "is_active": not profile.get("notActive") if profile.get("notActive") is not None else None,
        **_seller_contacts(profile),
    }


PLACEHOLDER_PRICE_BELOW = 100    # a call-for-price car "for 2.0" carries a placeholder, not an amount


def _unshown_price(value):
    """The amount a call-for-price listing carries although the page prints "Call for
    price": the number, or None for the placeholder most of them hold (2.0)."""
    amount = _price(value)
    return amount if amount is not None and amount >= PLACEHOLDER_PRICE_BELOW else None


def parse_listing(listing, unshown=False):
    """One listing -> the details record. `unshown=True` adds `price_unshown`: the
    amount a call-for-price listing carries and the site prints on no page."""
    listing_id = listing.get("listingId")
    is_vehicle = bool(_vehicle(listing))
    # A buy-here-pay-here dealer's listing shows "Call for price" on the page; the
    # price it carries (2.0) is a placeholder.
    is_call_for_price = bool(g(listing, "owner", "profile", "isSubPrimeDealer"))
    price, original_price = _price(listing.get("price")), _price(listing.get("originalPrice"))
    title, original_title = _text(listing.get("title")), _text(listing.get("originalTitle"))
    state = listing.get("state")
    record = {
        "id": listing_id,
        "item_id": to_int(listing.get("id")),
        "title": title,
        "original_title": original_title if original_title != title else None,
        "link": refs.listing_link(listing_id),
        "description": multiline(listing.get("description")),
        "price": None if is_call_for_price else price,
        "original_price": None if is_call_for_price or original_price == price else original_price,
        "currency": CURRENCY,
        "is_call_for_price": is_call_for_price,
        "is_firm_price": _flag(listing.get("isFirmOnPrice")),
        "condition": _condition(listing.get("condition"), is_vehicle),
        "state": state.lower() if isinstance(state, str) and state else None,
        "is_sold": state == "SOLD" if isinstance(state, str) else None,
        "is_removed": _flag(listing.get("isRemoved")),
        "quantity": to_int(listing.get("quantity")),
        "posted_at": iso_datetime(listing.get("postDate")),
        "edited_at": iso_datetime(listing.get("lastEdited")),
        "category": _category(listing),
        "attributes": _attributes(listing),
        "vehicle": _vehicle(listing),
        "location": {
            "name": _text(g(listing, "locationDetails", "locationName")),
            "latitude": _float(g(listing, "locationDetails", "latitude")),
            "longitude": _float(g(listing, "locationDetails", "longitude")),
        },
        "fulfillment": _fulfillment(listing),
        "photos": _photos(listing),
        "videos": _videos(listing),
        "seller": _listing_seller(listing),
    }
    if unshown:
        record = insert_after(record, "is_call_for_price",
                              price_unshown=_unshown_price(listing.get("price")) if is_call_for_price else None)
    return record


# ---- similar listings ------------------------------------------------------------------

def parse_similar(search):
    """A listing's similar-items answer -> rows. The tile's postDate is a
    placeholder (2020-01-01 on every row) and its vehicleAttributes is null on
    every tile, a car's too (0 of 96 tiles, 2026-12-05 and 2026-12-07): both
    are left out; listings/details has the full vehicle block."""
    rows = []
    for item in as_list(g(search, "feedItems")):
        tile = g(item, "tile")
        if not isinstance(tile, dict) or not tile.get("id"):
            continue
        is_call_for_price = bool(tile.get("showCallForPrice"))
        state = tile.get("state")
        photo = next((p for p in as_list(tile.get("photos")) if isinstance(p, dict)), {})
        rows.append({
            "id": tile["id"],
            "title": _text(tile.get("title")),
            "link": refs.listing_link(tile["id"]),
            "price": None if is_call_for_price else _price(tile.get("price")),
            "currency": CURRENCY,
            "is_call_for_price": is_call_for_price,
            "state": state.lower() if isinstance(state, str) and state else None,
            "is_sold": state == "SOLD" if isinstance(state, str) else None,
            "location": _text(g(tile, "locationDetails", "locationName")),
            "image": (_image(photo.get("detail")) or _image(photo.get("list")) or _image(photo.get("square"))
                      or _image(photo.get("small")) or _image(photo.get("squareSmall"))),
        })
    return rows


# ---- sellers ---------------------------------------------------------------------------

DEACTIVATED_NAME = "User account deactivated"


def is_missing_seller(profile):
    """True for the shell the site answers for an id nobody has: no join date,
    the name "User account deactivated", flagged not active."""
    if not isinstance(profile, dict) or not profile.get("userId"):
        return True
    return (profile.get("dateJoined") is None and bool(profile.get("notActive"))
            and (profile.get("name") in (None, "", DEACTIVATED_NAME)))


def parse_seller(profile):
    """A public profile -> the seller record (None for the shell of an unknown id)."""
    if is_missing_seller(profile):
        return None
    seller_id = to_int(profile.get("userId"))
    rating_count = to_int(g(profile, "ratingSummary", "count"))
    avatars = as_dict(profile.get("avatars"))
    return {
        "id": seller_id,
        "name": _text(profile.get("name")),
        "link": refs.seller_link(seller_id),
        "avatar": avatars.get("xlImage") or avatars.get("squareImage") or None,
        "bio": multiline(profile.get("bio")),
        "location": _text(profile.get("publicLocationName")),
        "joined_at": iso_datetime(profile.get("dateJoined")),
        "last_active": _text(profile.get("lastActive")),
        "response_time": _text(profile.get("responseTime")),
        "rating": number(g(profile, "ratingSummary", "average")) if rating_count else None,
        "ratings_count": rating_count,
        "compliments": [{"name": _text(a.get("value")), "count": to_int(a.get("count"))}
                        for a in as_list(profile.get("ratingAttributes")) if isinstance(a, dict) and a.get("value")],
        "items_sold": to_int(profile.get("itemsSold")),
        "items_purchased": to_int(profile.get("itemsPurchased")),
        "followers_count": to_int(profile.get("followers")),
        "following_count": to_int(profile.get("following")),
        "badges": _badges(profile.get("avatarBadges")),
        "achievements": [label for label in (_text(b.get("label")) for b in as_list(profile.get("badges"))
                                             if isinstance(b, dict)) if label],
        "is_truyou_verified": bool(profile.get("isTruyouVerified")),
        "is_business": bool(profile.get("isBusinessAccount")),
        "is_dealer": bool(profile.get("isAutosDealer")),
        "is_buy_here_pay_here_dealer": bool(profile.get("isSubPrimeDealer")),
        "is_premium": bool(profile.get("isPremium")),
        "is_active": not profile.get("notActive") if profile.get("notActive") is not None else None,
        "business_account_id": _text(profile.get("businessAccountId")),
        **_seller_contacts(profile),
    }


def parse_seller_listing(listing, unshown=False):
    """One row of a seller's listings (`unshown` as in parse_listing)."""
    listing_id = listing.get("listingId")
    is_call_for_price = bool(g(listing, "owner", "profile", "isSubPrimeDealer"))
    state = listing.get("state")
    photos = [link for link in (g(p, "detail", "url") or g(p, "list", "url") for p in as_list(listing.get("photos"))) if link]
    row = {
        "id": listing_id,
        "item_id": to_int(listing.get("id")),
        "title": _text(listing.get("title")),
        "link": refs.listing_link(listing_id),
        "price": None if is_call_for_price else _price(listing.get("price")),
        "currency": CURRENCY,
        "is_call_for_price": is_call_for_price,
        "state": state.lower() if isinstance(state, str) and state else None,
        "is_sold": state == "SOLD" if isinstance(state, str) else None,
        "vehicle_miles": to_int(g(listing, "vehicleAttributes", "vehicleMiles")),
        "location": _text(g(listing, "locationDetails", "locationName")),
        "image": photos[0] if photos else None,
        "photos": photos,
    }
    if unshown:
        row = insert_after(row, "is_call_for_price",
                           price_unshown=_unshown_price(listing.get("price")) if is_call_for_price else None)
    return row


def parse_seller_listings(page, unshown=False):
    """One seller-listings answer -> (rows, cursor or None)."""
    rows = [parse_seller_listing(l, unshown) for l in as_list(g(page, "listings"))
            if isinstance(l, dict) and l.get("listingId")]
    return rows, (g(page, "pageCursor") or None)


# ---- suggestions, categories, places ---------------------------------------------------

def parse_suggestions(answer):
    """Search box completions -> [{query, link}]."""
    return [{"query": _text(s.get("label")), "link": with_params(link, source=None) if link else None}
            for s in as_list(g(answer, "suggestions")) if isinstance(s, dict) and s.get("label")
            for link in [refs.site_link(s.get("actionPath"))]]


def parse_categories(taxonomy):
    """The category tree -> [{id, name, slug, link, level, children: [...]}], in the site's order."""
    def node(raw, parents):
        slugs = parents + [raw.get("slug")]
        children = sorted((c for c in as_list(raw.get("children")) if isinstance(c, dict) and c.get("id")),
                          key=lambda c: c.get("order") if isinstance(c.get("order"), int) else 0)
        return {"id": raw.get("id"), "name": _text(raw.get("label")), "slug": raw.get("slug"),
                "link": f"{refs.SITE}/c/" + "/".join(s for s in slugs if s),
                "level": to_int(raw.get("level")),
                "children": [node(c, slugs) for c in children]}
    top = sorted((c for c in as_list(g(taxonomy, "children")) if isinstance(c, dict) and c.get("id")),
                 key=lambda c: c.get("order") if isinstance(c.get("order"), int) else 0)
    return [node(c, []) for c in top]


def flat_categories(tree):
    """The parsed tree as one list, parents before children, each without its children
    and with its `parent_id`."""
    rows = []

    def walk(nodes, parent_id):
        for n in nodes:
            rows.append({**{k: v for k, v in n.items() if k != "children"}, "parent_id": parent_id})
            walk(n["children"], n["id"])
    walk(tree, None)
    return rows


def parse_place(location):
    """A geocoded place -> {city, state, zip_code, latitude, longitude}; None when
    the site did not place it (an unknown ZIP answers nulls and 0 / 0)."""
    location = as_dict(location)
    latitude, longitude = _float(location.get("latitude")), _float(location.get("longitude"))
    if latitude is None or longitude is None or (latitude == 0 and longitude == 0):
        return None
    return {"city": _text(location.get("city")), "state": _text(location.get("state")),
            "zip_code": _text(location.get("zipCode")), "latitude": latitude, "longitude": longitude}


def parse_place_suggestions(suggestions):
    """The location picker's completions -> [{name, detail, place_id}]."""
    return [{"name": _text(s.get("title")), "detail": _text(s.get("subtitle")), "place_id": s.get("placeId")}
            for s in as_list(suggestions) if isinstance(s, dict) and s.get("placeId")]
