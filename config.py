"""Configuration for the OfferUp Scraper. Everything can be set with an environment
variable; the defaults work out of the box.

    PORT            port the API listens on (default 8000)
    OFFERUP_PROXY   proxy URL for every request, e.g. http://user:pass@host:port
                    (default: none, requests go out from your own connection).
                    OfferUp serves the United States only: from a US connection
                    you need no proxy. From anywhere else, or if OfferUp turns
                    your IP away, set a US datacenter proxy here.
    CACHE           0 fetches anew on every call (default 1: an answer is kept in memory for
                    a while)

Everything else below is a plain constant with a working default.
"""
import os

PORT = int(os.environ.get("PORT", "8000"))

OFFERUP_PROXY = os.environ.get("OFFERUP_PROXY") or None


# ---- what the code reads off config: defaults for a direct run ----
CACHE_ENABLED = os.environ.get("CACHE", "1").lower() not in ("0", "false", "no", "off")   # answers kept in memory for a while (cache.py)
MAX_RETRIES = 3
OFFERUP_BLOCK_HOLD_S = 300
OFFERUP_EXIT = OFFERUP_PROXY      # the exit every session leaves through: your proxy, or direct
OFFERUP_FALLBACK_EXITS = ()
OFFERUP_MAX_SEARCH_PAGE = 200
OFFERUP_MAX_SELLER_LISTINGS_PAGE = 10
OFFERUP_SHOW_UNSHOWN_PRICE = False
OFFERUP_WIDER_AREA_CALLS = 3
RETRY_BACKOFF = 2
