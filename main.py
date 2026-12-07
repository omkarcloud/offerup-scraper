"""Use the scraper straight from Python, no server needed.

    python main.py

Each call validates its params with the same schema the API uses (so the
defaults apply) and returns the same JSON the API does, except that a list
keeps its `pagination` block instead of next / previous links. The results
are written to output/*.json.
"""
import json
import os

from offerup import api, schemas
from schema_fields import load_query

os.makedirs("output", exist_ok=True)


def run(schema_cls, impl, **params):
    data, error = load_query(schema_cls, {k: str(v) for k, v in params.items()})
    if error:
        raise ValueError(error)
    return impl(**data)


def save(name, data):
    path = os.path.join("output", name)
    with open(path, "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"saved {path}")


if __name__ == "__main__":
    # One listing in full: price, condition, description, photos, car specs with VIN and Carfax link, and the seller
    save("listings_details.json", run(schemas.ListingSchema, api.listing_details, listing='c909badd-23c4-322c-b44d-3ddaf881f3b9'))

    # The searches OfferUp suggests as someone types tesla
    save("search_suggestions.json", run(schemas.SuggestionsSchema, api.search_suggestions, query='tesla'))

    # The first 50 MacBook Pro listings around Beverly Hills, CA: title, price, location and photo
    save("listings_search.json", run(schemas.ListingsSearchSchema, api.listings_search, query='macbook pro', location='Beverly Hills, CA'))
