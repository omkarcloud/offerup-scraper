"""Marshmallow request schemas for every /offerup/* route.

ONE param per input (never a sibling `url` / `id` pair):

    listing    a listing uuid, its numeric id OR an offerup.com listing link
    seller     a numeric seller id OR an offerup.com/p/<id> link
    location   a US ZIP code, "latitude,longitude" OR a place name
    category   a category id OR its slug (categories/list has them all)

Every filter value is one of the options offerup.com's own filter panel
offers (offerup/refs.py, read 2026-12-05). The site answers a value it does
not know with the unfiltered list, so anything else is a 400 here.
"""
from datetime import date

from marshmallow import ValidationError, fields, pre_load, validate, validates_schema

from schema_fields import BaseSchema as _SharedBaseSchema
from schema_fields import ChoiceField, CommaListField, PageField, QueryField, RefField
import config
from offerup import refs

QUERY_MAX = 100             # the site's search box takes more; nobody searches a longer text
SUGGEST_MAX = 60


class ListingRefField(RefField):
    resolver = staticmethod(refs.resolve_listing)


class SellerRefField(RefField):
    resolver = staticmethod(refs.resolve_seller)


class LocationField(RefField):
    resolver = staticmethod(refs.resolve_location)


class CategoryRefField(RefField):
    resolver = staticmethod(refs.resolve_category)


class IntChoice(fields.Integer):
    """An optional whole number that must be one of `choices`."""

    def __init__(self, choices, **kwargs):
        kwargs.setdefault("load_default", None)
        self.choices = tuple(choices)
        super().__init__(strict=False, **kwargs)

    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, str) and not value.strip():
            return None
        number = super()._deserialize(value, attr, data, **kwargs)
        if number not in self.choices:
            raise ValidationError(f"Must be one of: {', '.join(str(c) for c in self.choices)}.")
        return number


class IntRange(fields.Integer):
    """An optional whole number between `low` and `high` (`high` may be a function, read at each request)."""

    def __init__(self, low, high, **kwargs):
        kwargs.setdefault("load_default", None)
        self.low, self.high = low, high
        super().__init__(strict=False, **kwargs)

    def _deserialize(self, value, attr, data, **kwargs):
        if isinstance(value, str) and not value.strip():
            return None
        number = super()._deserialize(value, attr, data, **kwargs)
        high = self.high() if callable(self.high) else self.high
        if not self.low <= number <= high:
            raise ValidationError(f"Must be between {self.low} and {high}.")
        return number


class NamesField(CommaListField):
    """A comma list of names from `value_map`, any case, a space or an underscore
    read as the dash the names are written with ("Land Rover" = land-rover)."""

    def __init__(self, value_map, joiner="-", **kwargs):
        self.joiner = joiner
        super().__init__(value_map=value_map, upper=False, max_items=len(value_map), **kwargs)

    def _deserialize(self, value, attr, data, **kwargs):
        other = "_" if self.joiner == "-" else "-"
        spelled = ",".join(self.joiner.join(part.strip().replace(other, " ").split()) for part in str(value).split(","))
        return super()._deserialize(spelled, attr, data, **kwargs)


def _newest_model_year():
    return max(refs.VEHICLE_YEAR_MAX, date.today().year + 1)


def _check_ranges(data, pairs):
    for low, high in pairs:
        if data.get(low) is not None and data.get(high) is not None and data[low] > data[high]:
            raise ValidationError(f"{high} must not be below {low}.", high)


_QUERY = {"description": "what to search for (\"iphone 15\", \"honda civic\")"}
_LOCATION = {"description": "where to search: a US ZIP code (10001), latitude,longitude (40.7128,-74.006) "
                            "or a place name (Austin, TX)"}
_PAGE = {"description": f"page number, {refs.SEARCH_PAGE_SIZE} listings per page"}


class BaseSchema(_SharedBaseSchema):
    """The base of every /offerup/* schema."""

    @pre_load
    def empty_is_absent(self, data, **kwargs):
        """An optional param sent empty (`page=`, `sort=`: a form or an
        automation that sends every field) is the absent param. Left in, it
        lost its default, a number or a flag was refused as not valid, and a
        text with a length check was a 500 (the check got None). A required
        param sent empty is still refused."""
        required = {field.data_key or name for name, field in self.fields.items() if field.required}
        return {key: value for key, value in data.items()
                if key in required or not (isinstance(value, str) and not value.strip())}


class ListingsSearchSchema(BaseSchema):
    query = QueryField(max_length=QUERY_MAX, required=False, load_default=None, metadata={
        "description": _QUERY["description"] + "; required unless `category` is given"})
    location = LocationField(metadata=_LOCATION)
    category = CategoryRefField(required=False, load_default=None, metadata={
        "description": "category id (1.2) or slug (cell-phones-and-accessories) from categories/list; "
                       "alone it lists the category"})
    min_price = IntRange(0, refs.PRICE_LIMIT, metadata={"description": "lowest price in US dollars"})
    max_price = IntRange(0, refs.PRICE_LIMIT, metadata={"description": "highest price in US dollars"})
    condition = NamesField(refs.CONDITIONS, joiner="_", metadata={
        "description": "one or more, comma separated: " + ", ".join(refs.CONDITIONS)})
    sort = ChoiceField(refs.SORTS, metadata={
        "description": "order of the listings: " + ", ".join(refs.SORTS)
                       + " (default: best_match with a query, newest without)"})
    radius = IntChoice(refs.RADII, metadata={
        "description": "miles around the location: " + ", ".join(str(r) for r in refs.RADII) + " (default 30)"})
    page = PageField(max_page=config.OFFERUP_MAX_SEARCH_PAGE, metadata=_PAGE)

    @validates_schema
    def _check(self, data, **kwargs):
        if not data.get("query") and not data.get("category"):
            raise ValidationError("Give a query, a category, or both.", "query")
        _check_ranges(data, [("min_price", "max_price")])


class VehiclesSearchSchema(BaseSchema):
    query = QueryField(max_length=QUERY_MAX, required=False, load_default=None, metadata={
        "description": "words to look for, such as a model (\"civic\"); optional"})
    location = LocationField(metadata=_LOCATION)
    make = NamesField(refs.MAKES, metadata={
        "description": "one or more makes, comma separated (honda, ford, mercedes-benz, land-rover, ...)"})
    min_year = IntRange(refs.VEHICLE_YEAR_MIN, _newest_model_year, metadata={"description": "oldest model year"})
    max_year = IntRange(refs.VEHICLE_YEAR_MIN, _newest_model_year, metadata={"description": "newest model year"})
    max_mileage = IntChoice(refs.VEHICLE_MILEAGES, metadata={
        "description": "most miles on the odometer: " + ", ".join(str(m) for m in refs.VEHICLE_MILEAGES)})
    min_price = IntRange(0, refs.PRICE_LIMIT, metadata={"description": "lowest price in US dollars"})
    max_price = IntRange(0, refs.PRICE_LIMIT, metadata={"description": "highest price in US dollars"})
    seller_type = ChoiceField(refs.SELLER_TYPES, metadata={
        "description": "dealer (verified dealers) or private (private sellers); default both"})
    body_style = NamesField(refs.BODY_STYLES, metadata={
        "description": "one or more, comma separated: " + ", ".join(refs.BODY_STYLES)})
    transmission = NamesField(refs.TRANSMISSIONS, metadata={
        "description": "one or more, comma separated: " + ", ".join(refs.TRANSMISSIONS)})
    drivetrain = NamesField(refs.DRIVETRAINS, metadata={
        "description": "one or more, comma separated: " + ", ".join(refs.DRIVETRAINS) + " (awd includes 4WD)"})
    min_mpg = IntChoice(refs.VEHICLE_MPGS, metadata={
        "description": "fuel economy of at least this many miles per gallon: "
                       + ", ".join(str(m) for m in refs.VEHICLE_MPGS)})
    condition = NamesField(refs.VEHICLE_CONDITIONS, joiner="_", metadata={
        "description": "one or more, comma separated: " + ", ".join(refs.VEHICLE_CONDITIONS)})
    sort = ChoiceField(refs.VEHICLE_SORTS, metadata={
        "description": "order of the listings: " + ", ".join(refs.VEHICLE_SORTS) + " (default newest)"})
    radius = IntChoice(refs.VEHICLE_RADII, metadata={
        "description": "miles around the location: " + ", ".join(str(r) for r in refs.VEHICLE_RADII)
                       + " (default 80; 1500 is the site's maximum)"})
    page = PageField(max_page=config.OFFERUP_MAX_SEARCH_PAGE, metadata=_PAGE)

    @validates_schema
    def _check(self, data, **kwargs):
        _check_ranges(data, [("min_price", "max_price"), ("min_year", "max_year")])


class ListingSchema(BaseSchema):
    listing = ListingRefField(metadata={
        "description": "listing id (8820efa1-9302-330f-9cd8-c612c2b41d0e or the numeric 1870844774) "
                       "or an offerup.com listing link"})


class SimilarListingsSchema(BaseSchema):
    listing = ListingRefField(metadata={
        "description": "listing id (uuid or numeric) or an offerup.com listing link"})
    location = LocationField(required=False, load_default=None, metadata={
        "description": "rank the similar listings around this place (ZIP code, latitude,longitude or a place "
                       "name); default: where the listing is"})


class SellerSchema(BaseSchema):
    seller = SellerRefField(metadata={
        "description": "numeric seller id (165411304) or an offerup.com/p/<id> link"})


class SellerListingsSchema(BaseSchema):
    seller = SellerRefField(metadata={
        "description": "numeric seller id (165411304) or an offerup.com/p/<id> link"})
    page = PageField(max_page=config.OFFERUP_MAX_SELLER_LISTINGS_PAGE, metadata={
        "description": "page number, 100 listings per page"})


class SuggestionsSchema(BaseSchema):
    query = QueryField(max_length=SUGGEST_MAX, metadata={
        "description": "the first letters of a search (\"iph\")"})


class CategoriesListSchema(BaseSchema):
    pass
