"""Start the OfferUp Scraper API.

    python run.py            # http://localhost:8000
    PORT=9000 python run.py  # another port

Then:  curl "http://localhost:8000/listings/details?listing=c909badd-23c4-322c-b44d-3ddaf881f3b9"
"""
import bottle
from cheroot import wsgi

import config
import routes  # noqa: F401  (mounts the routes on bottle's default app)


def main():
    app = bottle.default_app()
    print(f"OfferUp Scraper listening on http://localhost:{config.PORT}/")
    print(f"Try:  curl \"http://localhost:{config.PORT}/listings/details?listing=c909badd-23c4-322c-b44d-3ddaf881f3b9\"")
    server = wsgi.Server(("0.0.0.0", config.PORT), app, server_name="offerup-scraper", numthreads=16)
    try:
        server.start()
    except KeyboardInterrupt:
        server.stop()


if __name__ == "__main__":
    main()
