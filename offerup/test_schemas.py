"""Offline tests for the /offerup/* request schemas and the resolvers behind them:
accepted forms, rejected forms, the error message.

    python -m pytest offerup/test_schemas.py -q
"""
import os
import sys

import pytest
from marshmallow import ValidationError

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import config  # noqa: E402
from offerup import refs, schemas  # noqa: E402
from schema_fields import load_query  # noqa: E402

UUID = "8820efa1-9302-330f-9cd8-c612c2b41d0e"


def _errors(schema, params):
    with pytest.raises(ValidationError) as e:
        schema().load(params)
    return e.value.normalized_messages()


# ---- listing ---------------------------------------------------------------------------

@pytest.mark.parametrize("value, expected", [
    (UUID, UUID),
    (f" {UUID.upper()} ", UUID),
    ("1870844774", "1870844774"),
    (f"https://offerup.com/item/detail/{UUID}", UUID),
    (f"https://offerup.com/item/detail/{UUID}?q=iphone&cid=1.2", UUID),
    (f"HTTPS://WWW.OFFERUP.COM/item/detail/{UUID}/", UUID),
    (f"offerup.com/item/detail/{UUID}#photos", UUID),
    ("https://offerup.com/item/detail/1870844774", "1870844774"),
])
def test_listing_accepts_an_id_or_a_link(value, expected):
    assert schemas.ListingSchema().load({"listing": value}) == {"listing": expected}


@pytest.mark.parametrize("value, message", [
    ("abc", "Must be a listing id"),
    ("8820efa1-9302-330f", "Must be a listing id"),
    ("123", "Must be a listing id"),
    ("https://www.ebay.com/itm/1870844774", "Not an offerup.com listing link"),
    ("https://offerup.com/p/165411304", "Not an offerup.com listing link"),
    (f"https://offerup.com.evil.io/item/detail/{UUID}", "Not an offerup.com listing link"),
])
def test_listing_rejects(value, message):
    assert message in _errors(schemas.ListingSchema, {"listing": value})["listing"][0]


def test_listing_is_required_and_unknown_params_are_refused():
    assert "listing" in _errors(schemas.ListingSchema, {})
    assert "listing" in _errors(schemas.ListingSchema, {"listing": " "})
    assert "url" in _errors(schemas.ListingSchema, {"listing": UUID, "url": "x"})


# ---- seller ----------------------------------------------------------------------------

@pytest.mark.parametrize("value", [
    "165411304", " 165411304 ", "https://offerup.com/p/165411304", "https://offerup.com/p/165411304/",
    "offerup.com/p/165411304?tab=reviews", "https://www.offerup.com/p/165411304#items",
])
def test_seller_accepts_an_id_or_a_link(value):
    assert schemas.SellerSchema().load({"seller": value}) == {"seller": "165411304"}
    assert schemas.SellerListingsSchema().load({"seller": value}) == {"seller": "165411304", "page": 1}


@pytest.mark.parametrize("value, message", [
    ("major-world", "Must be a numeric seller id"),
    ("0", "Must be a numeric seller id"),
    ("https://offerup.com/p/major-world", "Must be a numeric seller id"),
    (f"https://offerup.com/item/detail/{UUID}", "Not an offerup.com seller link"),
    ("https://facebook.com/p/165411304", "Not an offerup.com seller link"),
])
def test_seller_rejects(value, message):
    assert message in _errors(schemas.SellerSchema, {"seller": value})["seller"][0]


def test_seller_listings_page_cap():
    top = config.OFFERUP_MAX_SELLER_LISTINGS_PAGE
    assert schemas.SellerListingsSchema().load({"seller": "1", "page": str(top)})["page"] == top
    assert "page" in _errors(schemas.SellerListingsSchema, {"seller": "1", "page": str(top + 1)})
    assert "page" in _errors(schemas.SellerListingsSchema, {"seller": "1", "page": "0"})


# ---- location --------------------------------------------------------------------------

@pytest.mark.parametrize("value, expected", [
    ("10001", "10001"),
    (" 90001 ", "90001"),
    ("40.7128,-74.0060", "40.7128,-74.006"),
    ("40.7128 , -74.006", "40.7128,-74.006"),
    ("47.606209,-122.332069", "47.606209,-122.332069"),       # the point as given, not six digits of it
    ("40,-74", "40,-74"),
    ("0.00001,-74.0", "0.00001,-74"),
    ("Austin, TX", "austin, tx"),
    ("  New   York ", "new york"),
])
def test_location_forms(value, expected):
    data = schemas.ListingsSearchSchema().load({"query": "iphone", "location": value})
    assert data["location"] == expected


@pytest.mark.parametrize("value, message", [
    ("1000", "5-digit US ZIP code"),
    ("100011", "5-digit US ZIP code"),
    ("95.0,-74.0", "latitude,longitude in degrees"),
    ("40.7,-190", "latitude,longitude in degrees"),
    ("40.7128", "5-digit US ZIP code"),
    ("x", "2 to 100 characters"),
    ("a" * 101, "2 to 100 characters"),
])
def test_location_rejects(value, message):
    assert message in _errors(schemas.ListingsSearchSchema, {"query": "iphone", "location": value})["location"][0]


def test_parse_location_kinds():
    assert refs.parse_location("10001") == ("zip", "10001")
    assert refs.parse_location("40.7128,-74.006") == ("point", (40.7128, -74.006))
    assert refs.parse_location("Austin, TX") == ("place", "Austin, TX")
    # the one spelling the schema hands on parses to the same thing
    for value in ("10001", "40.7128, -74.0060", "0.00001,-74", "Austin, TX"):
        assert refs.parse_location(refs.resolve_location(value))[0] == refs.parse_location(value)[0]


# ---- listings/search -------------------------------------------------------------------

def test_listings_search_defaults():
    assert schemas.ListingsSearchSchema().load({"query": " iphone  15 ", "location": "10001"}) == {
        "query": "iphone 15", "location": "10001", "category": None, "min_price": None, "max_price": None,
        "condition": None, "sort": None, "radius": None, "page": 1}


def test_listings_search_filters_map_to_the_site_values():
    data = schemas.ListingsSearchSchema().load({
        "query": "iphone", "location": "10001", "category": "Cell-Phones-And-Accessories", "min_price": "100",
        "max_price": "500", "condition": "New, open box,USED", "sort": "Price_Low_To_High", "radius": "50",
        "page": "3"})
    assert data["category"] == "cell-phones-and-accessories"
    assert (data["min_price"], data["max_price"], data["radius"], data["page"]) == (100, 500, 50, 3)
    assert data["condition"] == ["NEW", "OPEN_BOX", "USED"] and data["sort"] == "price"


@pytest.mark.parametrize("sort, token", list(refs.SORTS.items()))
def test_every_sort(sort, token):
    assert schemas.ListingsSearchSchema().load({"query": "x", "location": "10001", "sort": sort})["sort"] == token


@pytest.mark.parametrize("name, token", list(refs.CONDITIONS.items()))
def test_every_condition(name, token):
    data = schemas.ListingsSearchSchema().load({"query": "x", "location": "10001", "condition": name})
    assert data["condition"] == [token]


@pytest.mark.parametrize("radius", refs.RADII)
def test_every_radius(radius):
    assert schemas.ListingsSearchSchema().load({"query": "x", "location": "10001", "radius": str(radius)})["radius"] == radius


def test_category_forms():
    load = schemas.ListingsSearchSchema().load
    assert load({"location": "10001", "category": "1.2"})["category"] == "1.2"
    assert load({"location": "10001", "category": "5"})["category"] == "5"
    assert load({"location": "10001", "category": "1.2.3"})["category"] == "1.2.3"
    assert load({"location": "10001", "category": "https://offerup.com/c/electronics-and-media/cell-phones-and-accessories"}
                )["category"] == "cell-phones-and-accessories"
    assert "category id" in _errors(schemas.ListingsSearchSchema, {"location": "10001", "category": "Cell phones"})["category"][0]
    assert "category id" in _errors(schemas.ListingsSearchSchema, {"location": "10001", "category": "1.2.3.4"})["category"][0]


@pytest.mark.parametrize("params, field, message", [
    ({"location": "10001"}, "query", "Give a query, a category, or both."),
    ({"query": "iphone"}, "location", "Missing data"),
    ({"query": "x", "location": "10001", "sort": "cheapest"}, "sort", "Must be one of: best_match, newest"),
    ({"query": "x", "location": "10001", "sort": "newest_model_year"}, "sort", "Must be one of"),
    ({"query": "x", "location": "10001", "condition": "mint"}, "condition", "'mint' is not one of"),
    ({"query": "x", "location": "10001", "radius": "25"}, "radius", "Must be one of: 5, 10, 20, 30, 50, 80."),
    ({"query": "x", "location": "10001", "radius": "far"}, "radius", "Not a valid integer"),
    ({"query": "x", "location": "10001", "min_price": "-1"}, "min_price", "Must be between 0 and 1000000."),
    ({"query": "x", "location": "10001", "max_price": "1000001"}, "max_price", "Must be between 0 and 1000000."),
    ({"query": "x", "location": "10001", "min_price": "500", "max_price": "100"}, "max_price",
     "max_price must not be below min_price."),
    ({"query": "x", "location": "10001", "page": "0"}, "page", "Must be"),
    ({"query": "x", "location": "10001", "page": str(config.OFFERUP_MAX_SEARCH_PAGE + 1)}, "page", "Must be"),
    ({"query": "x" * 101, "location": "10001"}, "query", "Length"),
    ({"query": "x", "location": "10001", "make": "honda"}, "make", "Unknown"),
    ({"query": "x", "location": "10001", "limit": "10"}, "limit", "Unknown"),
])
def test_listings_search_rejects(params, field, message):
    assert message in str(_errors(schemas.ListingsSearchSchema, params)[field])


def test_the_400_body_names_the_field():
    data, body = load_query(schemas.ListingsSearchSchema, {"query": "x", "location": "10001", "sort": "cheapest"})
    assert data is None and "sort" in body["errors"] and body["error"].startswith("Invalid parameters")


# ---- vehicles/search -------------------------------------------------------------------

def test_vehicles_search_defaults():
    assert schemas.VehiclesSearchSchema().load({"location": "10001"}) == {
        "query": None, "location": "10001", "make": None, "min_year": None, "max_year": None, "max_mileage": None,
        "min_price": None, "max_price": None, "seller_type": None, "body_style": None, "transmission": None,
        "drivetrain": None, "min_mpg": None, "condition": None, "sort": None, "radius": None, "page": 1}


def test_vehicles_search_filters_map_to_the_site_values():
    data = schemas.VehiclesSearchSchema().load({
        "location": "austin, tx", "make": "Honda, Mercedes Benz,land_rover", "min_year": "2015", "max_year": "2021",
        "max_mileage": "100000", "seller_type": "Private", "body_style": "SUV,truck", "transmission": "manual",
        "drivetrain": "AWD,rwd", "min_mpg": "30", "condition": "Very Good,for_parts", "sort": "lowest_mileage",
        "radius": "1500", "query": "civic"})
    assert data["make"] == ["hb", "mh", "ld"]
    assert (data["min_year"], data["max_year"], data["max_mileage"], data["min_mpg"], data["radius"]) == (2015, 2021, 100000, 30, 1500)
    assert data["seller_type"] == "C2C" and data["body_style"] == ["s", "t"] and data["transmission"] == ["m"]
    assert data["drivetrain"] == ["a", "r"] and data["condition"] == ["OPEN_BOX", "OTHER"]
    assert data["sort"] == "vehicle_miles" and data["query"] == "civic"


@pytest.mark.parametrize("make, code", list(refs.MAKES.items()))
def test_every_make(make, code):
    assert schemas.VehiclesSearchSchema().load({"location": "10001", "make": make})["make"] == [code]


def test_all_makes_at_once_and_codes_are_unique():
    data = schemas.VehiclesSearchSchema().load({"location": "10001", "make": ",".join(refs.MAKES)})
    assert len(data["make"]) == len(refs.MAKES) == 61 == len(set(refs.MAKES.values()))


@pytest.mark.parametrize("sort, token", list(refs.VEHICLE_SORTS.items()))
def test_every_vehicle_sort(sort, token):
    assert schemas.VehiclesSearchSchema().load({"location": "10001", "sort": sort})["sort"] == token


@pytest.mark.parametrize("field, values", [
    ("radius", refs.VEHICLE_RADII), ("max_mileage", refs.VEHICLE_MILEAGES), ("min_mpg", refs.VEHICLE_MPGS)])
def test_every_vehicle_number_choice(field, values):
    for value in values:
        assert schemas.VehiclesSearchSchema().load({"location": "10001", field: str(value)})[field] == value


@pytest.mark.parametrize("params, field, message", [
    ({}, "location", "Missing data"),
    ({"location": "10001", "make": "honda,delorean"}, "make", "'delorean' is not one of"),
    ({"location": "10001", "make": "hb"}, "make", "'hb' is not one of"),
    ({"location": "10001", "min_year": "1900"}, "min_year", "Must be between 1936 and"),
    ({"location": "10001", "max_year": "2100"}, "max_year", "Must be between 1936 and"),
    ({"location": "10001", "min_year": "2020", "max_year": "2010"}, "max_year", "max_year must not be below min_year."),
    ({"location": "10001", "max_mileage": "30000"}, "max_mileage", "Must be one of: 0, 25000"),
    ({"location": "10001", "min_mpg": "25"}, "min_mpg", "Must be one of: 10, 20, 30, 40."),
    ({"location": "10001", "seller_type": "company"}, "seller_type", "Must be one of: dealer, private."),
    ({"location": "10001", "body_style": "coupe"}, "body_style", "'coupe' is not one of"),
    ({"location": "10001", "transmission": "cvt"}, "transmission", "'cvt' is not one of"),
    ({"location": "10001", "drivetrain": "4wd"}, "drivetrain", "'4wd' is not one of"),
    ({"location": "10001", "condition": "used"}, "condition", "'used' is not one of"),
    ({"location": "10001", "sort": "best_match"}, "sort", "Must be one of: newest, closest"),
    ({"location": "10001", "radius": "30"}, "radius", "Must be one of: 5, 25, 80, 100, 200, 1500."),
    ({"location": "10001", "category": "5.1"}, "category", "Unknown"),
])
def test_vehicles_search_rejects(params, field, message):
    assert message in str(_errors(schemas.VehiclesSearchSchema, params)[field])


def test_empty_values_mean_not_given():
    data = schemas.VehiclesSearchSchema().load({"location": "10001", "radius": "", "min_year": " ", "make": "",
                                                "sort": "", "min_price": ""})
    assert data["radius"] is None and data["min_year"] is None and data["make"] is None
    assert data["sort"] is None and data["min_price"] is None


# ---- similar, suggestions, categories --------------------------------------------------

def test_similar_location_is_optional():
    assert schemas.SimilarListingsSchema().load({"listing": UUID}) == {"listing": UUID, "location": None}
    assert schemas.SimilarListingsSchema().load({"listing": UUID, "location": "10001"})["location"] == "10001"
    assert "location" in _errors(schemas.SimilarListingsSchema, {"listing": UUID, "location": "1"})


def test_suggestions_query():
    assert schemas.SuggestionsSchema().load({"query": " iph "}) == {"query": "iph"}
    assert "query" in _errors(schemas.SuggestionsSchema, {})
    assert "query" in _errors(schemas.SuggestionsSchema, {"query": "x" * 61})


def test_categories_list_takes_no_params():
    assert schemas.CategoriesListSchema().load({}) == {}
    assert "level" in _errors(schemas.CategoriesListSchema, {"level": "1"})


def test_every_field_has_a_description():
    for schema in (schemas.ListingsSearchSchema, schemas.VehiclesSearchSchema, schemas.ListingSchema,
                   schemas.SimilarListingsSchema, schemas.SellerSchema, schemas.SellerListingsSchema,
                   schemas.SuggestionsSchema):
        for name, field in schema().fields.items():
            assert field.metadata.get("description"), f"{schema.__name__}.{name}"


# ---- empty params (a form or an automation that sends every field) -------------------

from marshmallow import Schema as _Schema  # noqa: E402
from schema_fields import load_query as _load_query  # noqa: E402

_REQUIRED = {"listing": "1234567890", "location": "10001", "seller": "12345678", "query": "bike"}
# what a schema needs besides the values above before it loads at all
_ALSO = {"ListingsSearchSchema": {"query": "bike"}}
_EVERY_SCHEMA = [value for value in vars(schemas).values()
                 if isinstance(value, type) and issubclass(value, _Schema) and value.__module__ == schemas.__name__
                 and value is not schemas.BaseSchema and not value.__name__.startswith("_")]


@pytest.mark.parametrize("schema", _EVERY_SCHEMA, ids=lambda s: s.__name__)
def test_an_empty_optional_param_is_the_absent_param(schema):
    # `page=` was refused as not a valid integer, `sort=` lost its default, a text with a length check was a 500
    fields = {field.data_key or name: field for name, field in schema().fields.items()}
    also = _ALSO.get(schema.__name__, {})
    base = {**{key: _REQUIRED[key] for key, field in fields.items() if field.required}, **also}
    expected, error = _load_query(schema, base)
    assert error is None, error
    for key, field in fields.items():
        for empty in ("", "  "):
            data, error = _load_query(schema, dict(base, **{key: empty}))
            if field.required:
                assert data is None and key in error["errors"], key
            elif key not in also:
                assert error is None and data == expected, key
    everything = {key: "" for key in fields if key not in base}
    assert _load_query(schema, dict(base, **everything)) == (expected, None)
