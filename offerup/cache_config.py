"""Cache TTL per /offerup/* endpoint (cache.py, keyed on the validated
params). OfferUp is a local marketplace: listings appear and sell within
hours, so what changes fast is cached for minutes and only the reference
data for days.
"""
from datetime import timedelta

# One row per search page: new listings arrive all day and "newest" is only useful fresh.
SEARCH_CACHE = timedelta(minutes=15)
# A listing's price and state change a few times in its life; an hour hides a sale no longer than the site's own cached pages do.
LISTING_CACHE = timedelta(hours=1)
# The similar row follows what is on sale nearby right now.
SIMILAR_CACHE = timedelta(hours=1)
# A profile's ratings, counts and hours move slowly; "last active" is coarse text.
SELLER_CACHE = timedelta(hours=6)
# A seller's listings: a dealer adds and sells stock daily. One row per page of a walk.
SELLER_LISTINGS_CACHE = timedelta(hours=1)
# Completions follow what people search over weeks.
SUGGESTIONS_CACHE = timedelta(hours=24)
# The category tree changes with a site release.
CATEGORIES_CACHE = timedelta(days=7)
# A ZIP code, a point or a place name always geocodes to the same place.
PLACE_CACHE = timedelta(days=30)
