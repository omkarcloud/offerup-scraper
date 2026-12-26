# 🚀 OfferUp Scraper

OfferUp Scraper is a **free and open-source** scraper that gets you **unlimited** detailed OfferUp data for free.

## ✨ What Can I Get?

- 🛒 **Full listings from a marketplace of 40M+ active users** — title, price, price drops, condition, description, every photo & video, location, shipping and the seller
- 🚗 **Cars and trucks from 61 makes, dealers and private sellers** — VIN, mileage, trim, drivetrain, MPG, color & Carfax report link, filtered by year, price, body style and more
- 🏪 **The sellers behind 30M+ sales a year** — rating, items sold, response time & ID-verified badge, plus a dealer's phone, website, address, opening hours & Google reviews
- 🔎 **10,000 results per search, 1,244 categories** — search near any US ZIP code or city, browse a whole category, and get OfferUp's own search suggestions

## 🚗 Example: A Full OfferUp Car Listing

```json
{
  "id": "c909badd-23c4-322c-b44d-3ddaf881f3b9",
  "title": "2024 Tesla Model S",
  "link": "https://offerup.com/item/detail/c909badd-23c4-322c-b44d-3ddaf881f3b9",
  "price": 67900,
  "currency": "USD",
  "condition": "good",
  "state": "listed",
  "posted_at": "2026-06-12T05:03:42Z",
  "category": { "id": "5.1", "name": "Cars & Trucks", "slug": "cars-and-trucks" },
  "vehicle": {
    "make": "Tesla", "model": "Model S", "year": 2024, "trim": "Standard Sedan 4D", "miles": 40789,
    "vin": "5YJSA1E59RF540946", "body": "Sedan", "color": "gray", "drivetrain": "AWD", "fuel_type": "Electric",
    "history_report": { "provider": "Carfax", "link": "https://www.carfax.com/vehiclehistory/ar20/Ry1XC87HpCwa2_XzwNrGFXKZICp9dPU-LWQK7px2af0bTU6E0mg5BQ3AWuqqO4tAJ4NsTk-HX0Gn-RZEA1JPKeu3GjpppH9uIV8" }
  },
  "location": { "name": "Laguna Hills, CA", "latitude": 33.6068921, "longitude": -117.7043375 },
  "photos": [{ "link": "https://images.offerup.com/9PiNBRJbZrmOWGL8vK5R6Jit_R8=/640x479/c026/c026603043d04af8a9018b54fdf867bd.jpg", "width": 640, "height": 479 }],
  "seller": {
    "id": 41817838,
    "name": "Paz Auto Group",
    "rating": 5,
    "items_sold": 43,
    "is_dealer": true,
    "is_truyou_verified": true,
    "phone": "+19498851818",
    "website": "https://www.pazautogroup.com/",
    "address": { "formatted": "23201 Del Lago Dr, Laguna Hills, CA 92653, USA" },
    "google_reviews": { "rating": 4.9 }
  }
}
```

*Trimmed for readability.*

## 🚀 Unlimited Free OfferUp Data — Get It in 60 Seconds

1️⃣ Clone and install:
```bash
git clone https://github.com/omkarcloud/offerup-scraper
cd offerup-scraper
python -m pip install -r requirements.txt
```

2️⃣ Start the API:
```bash
python run.py
```

OfferUp sits behind Cloudflare, but OfferUp Scraper reads the same JSON calls OfferUp's own pages make, so it needs no browser and no cookies.

OfferUp serves the United States only. From a US connection you need no proxy. From anywhere else, or if OfferUp ever turns your IP away, set `OFFERUP_PROXY=http://user:pass@host:port` to a US datacenter proxy and keep going.

3️⃣ Get your first data:
```bash
curl "http://localhost:8000/listings/details?listing=c909badd-23c4-322c-b44d-3ddaf881f3b9"
```

```json
{
  "id": "c909badd-23c4-322c-b44d-3ddaf881f3b9",
  "item_id": 1843350137,
  "title": "2024 Tesla Model S",
  "link": "https://offerup.com/item/detail/c909badd-23c4-322c-b44d-3ddaf881f3b9",
  "description": "Financing Available - Credit Union Members Welcome!We're a direct lender for many credit unions and auto finance companies…",
  "price": 67900,
  "currency": "USD",
  "condition": "good",
  "is_sold": false,
  "posted_at": "2026-06-12T05:03:42Z",
  "vehicle": { "make": "Tesla", "model": "Model S", "year": 2024, "miles": 40789, "vin": "5YJSA1E59RF540946", "drivetrain": "AWD" },
  "location": { "name": "Laguna Hills, CA", "latitude": 33.6068921, "longitude": -117.7043375 },
  "fulfillment": { "is_local_pickup": true, "is_shipping_available": false },
  "seller": { "id": 41817838, "name": "Paz Auto Group", "is_dealer": true, "phone": "+19498851818", "website": "https://www.pazautogroup.com/" }
}
```

All 8 endpoints are now live at `http://localhost:8000`.

## 📚 Endpoints

8 endpoints cover everything you need.

| Endpoint | Path | Returns |
|---|---|---|
| Listing Details | `/listings/details` | One listing in full, car specs and seller contacts included |
| Search Suggestions | `/search/suggestions` | The searches OfferUp suggests as people type |
| Search Listings | `/listings/search` | Up to 10,000 listings per search near any US place |
| Search Vehicles | `/vehicles/search` | Cars and trucks by make, year, mileage, price, body style and more |
| Similar Listings | `/listings/similar` | The listings OfferUp shows next to any listing |
| Seller Details / Seller Listings | `/sellers/details`, `/sellers/listings` | A seller's profile and contacts, and everything they list (website contacts: hosted API only) |
| Categories | `/categories/list` | All 1,244 categories with ids, slugs and links |

## 🔍 Exploring Parameters

The same API is hosted on Omkar Cloud, and its playground is the easiest place to try parameters and see raw responses. Once a request looks right, run it locally for **unlimited free** data.

1. [Try the endpoints in the playground](https://www.omkar.cloud/tools/offerup-scraper/playground?utm_source=github&utm_medium=readme&utm_campaign=offerup-scraper&utm_content=exploring-parameters). Every parameter is pre-filled, so you see real data in one click. No sign-up needed.
2. [Sign up free](https://www.omkar.cloud/auth/sign-up?redirect=/tools/offerup-scraper/playground&utm_source=github&utm_medium=readme&utm_campaign=offerup-scraper&utm_content=exploring-parameters-sign-up) for 1,000 calls every month, no credit card.
3. Open the **Code** tab, copy the code, replace `https://offerup-scraper.omkar.cloud` with `http://localhost:8000` and drop the `API-Key` header. It now runs against your local API.

```python
import requests

# copied from the playground, host swapped for the local API
response = requests.get(
    "http://localhost:8000/vehicles/search",
    params={"location": "Beverly Hills, CA", "make": "tesla"},
)
print(response.json())
```

## 💬 Have Questions? We Have Answers.

You're a developer — we know how hard completing a project can be. So we offer full support: just message us and we'll reply ✅ with a solution within 1 working day.

[![Message Us on WhatsApp about OfferUp Scraper](https://raw.githubusercontent.com/omkarcloud/assets/master/images/whatsapp-us.png)](https://www.omkar.cloud/l/offerup-scraper-github-whatsapp)

[![Ask Us by Email about OfferUp Scraper](https://raw.githubusercontent.com/omkarcloud/assets/master/images/ask-on-email.png)](mailto:happy.to.help@omkar.cloud?subject=Help%20with%20OfferUp%20Scraper%20API&body=I%20need%20help%20using%20the%20OfferUp%20Scraper%20API.)

## ⚡ Popular Scrapers by Omkar Cloud

- [**Google Maps Scraper (3,100+ GitHub Stars)**](https://github.com/omkarcloud/google-maps-scraper) — type "dentists in New York", get every business as a ready-to-call lead list: phones, emails, websites & reviews. Up to 100K free leads/month.
- [**G2 Scraper**](https://www.omkar.cloud/tools/g2-scraper) — G2 product details, ratings & AI-found contacts
- [**Website Email Contact Scraper**](https://www.omkar.cloud/tools/website-email-contact-scraper) — emails, phones & socials from any website
- [**AliExpress Scraper**](https://www.omkar.cloud/tools/aliexpress-scraper-api) — live product details, SKU variants, stock & shipping
- [**Booking Scraper**](https://www.omkar.cloud/tools/booking-scraper) — Booking.com hotels: prices, ratings, rooms & amenities
- [**Etsy Scraper**](https://www.omkar.cloud/tools/etsy-scraper) — Etsy products: prices, discounts, shops & variations

## ⭐ Love It? [Star It ⭐!](https://github.com/omkarcloud/offerup-scraper)

Star the repo ⭐ and become my star hero!

It's just 1 click, but it means the world to me.

[![Star us on GitHub](https://raw.githubusercontent.com/omkarcloud/google-maps-scraper/master/screenshots/star-us.png)](https://github.com/omkarcloud/offerup-scraper)
