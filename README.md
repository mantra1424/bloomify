# Petal & Stem — Online Flower Bouquet Ordering & Delivery

_Formerly Bloomify. The shop's name is set in one place: `SITE_BRAND` in `bloomproject/settings/base.py`._

[![CI](https://github.com/mantra1424/bloomify/actions/workflows/ci.yml/badge.svg)](https://github.com/mantra1424/bloomify/actions/workflows/ci.yml)
![Python 3.14](https://img.shields.io/badge/python-3.14-blue)
![Django 6.1](https://img.shields.io/badge/django-6.1-0C4B33)
![Coverage 90%](https://img.shields.io/badge/coverage-90%25-brightgreen)

A full-stack Django e-commerce app for a florist: customers browse and order bouquets
(or design their own), pay online with Razorpay or cash on delivery, pick a delivery slot
and track their order. Staff and admins run the shop from a role-based admin panel with
stock alerts, order management, coupons and sales reports.

**Live demo:** [bloomify-x8kq.onrender.com](https://bloomify-x8kq.onrender.com) _(free hosting: the first visit after a quiet spell takes about a minute to wake up)_ · **Demo logins:** [below](#demo-accounts)

---

## Features

**Customers**
- Browse by occasion, search with autocomplete, filter by price, sort by popularity
- Product reviews, wishlist, "you may also like" recommendations
- **Custom bouquet builder** — pick flowers, stem count, wrapping and a message card; priced on the server
- Cart with live stock limits, coupon codes, delivery slots (7-day window)
- Delivery fee by city, distance and speed (normal / same-day / midnight), free above ₹1,000
- **Razorpay** online payments (UPI, cards, netbanking) or cash on delivery
- Order tracking, cancellation (stock, coupon use and slot are given back), email confirmations
- Account dashboard, saved addresses, password reset by email

**Staff & admins** (`/admin-panel/`)
- Dashboard with revenue, order counts, low-stock and out-of-stock alerts, charts
- Order management with status workflow (Placed → Packed → Out for delivery → Delivered)
- Product and coupon management (admins only — staff see orders but cannot change the catalogue)
- Sales report with filters, CSV export and a print/PDF view
- Contact messages inbox: staff reply by email from the panel, and see who answered and when
- Django admin at `/django-admin/` for superusers

**Engineering**
- Business rules in a tested `services/` layer; thin views; Django forms validate every input
- Payment safety: signature-verified Razorpay callbacks **and** a signed webhook, amount checks,
  idempotent confirmation, unpaid orders auto-expire and release stock
- Concurrency-safe stock, coupon and slot booking (conditional updates inside transactions)
- Security: Django auth with email login, brute-force lockout (django-axes), password strength rules,
  CSRF on every form, open-redirect protection, CSV formula-injection guard, HTTPS/HSTS in production
- 218 automated tests (90% coverage), Ruff lint/format, GitHub Actions CI on PostgreSQL
- Docker image, docker-compose, one-click Render blueprint

## Design

The storefront was redesigned as a modern florist boutique: warm ivory, deep wine and sage,
Fraunces headings with Inter body text, real photography and line icons instead of emoji.
It is built mobile-first with 44px touch targets, a slide-in cart, a 3-step checkout
and an accessible bouquet builder.

| Before | After |
| --- | --- |
| ![Home page before the redesign](docs/screenshots/before-home-desktop.jpg) | ![Home page after the redesign](docs/screenshots/after-home-desktop.jpg) |
| ![Shop page before](docs/screenshots/before-shop-desktop.jpg) | ![Shop page after](docs/screenshots/after-shop-desktop.jpg) |
| ![Product page before](docs/screenshots/before-product-desktop.jpg) | ![Product page after](docs/screenshots/after-product-desktop.jpg) |

<p>
  <img src="docs/screenshots/before-home-phone.jpg" alt="Home page on a phone, before" width="200"/>
  <img src="docs/screenshots/after-home-phone.jpg" alt="Home page on a phone, after" width="200"/>
  <img src="docs/screenshots/before-product-phone.jpg" alt="Product page on a phone, before" width="200"/>
  <img src="docs/screenshots/after-product-phone.jpg" alt="Product page on a phone, after" width="200"/>
</p>

**Lighthouse (mobile, production settings):**

| Page | Performance | Accessibility | Best practices | SEO |
| --- | --- | --- | --- | --- |
| Home | 99 | 100 | 96\* | 100 |
| Shop | 100 | 100 | 96\* | 100 |
| Product | 100 | 100 | 96\* | 100 |
| FAQs, contact, log in, sign up | 100 | 100 | 100 | 100 |

\* Measured locally, where a few product photos uploaded through the admin panel were not served (404s in the console).

Signed-in pages (cart, checkout, account, order tracking, bouquet builder) were checked with
axe-core against WCAG 2.1 AA with no violations.

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Python 3.14, Django 6.1 |
| Database | PostgreSQL 17 (SQLite for quick local dev) |
| Payments | Razorpay (Orders API, checkout.js, webhooks) |
| Frontend | Django templates, vanilla JS, Chart.js |
| Serving | gunicorn + WhiteNoise; optional S3-compatible storage for uploads |
| Quality | pytest, pytest-django, coverage, Ruff, pre-commit, GitHub Actions |
| Ops | Docker, docker-compose, Render, Sentry (optional) |

## Architecture

```mermaid
flowchart LR
    B[Browser] -->|HTTP| V[views/<br/>thin request handlers]
    V --> F[forms.py<br/>input validation]
    V --> S[services/<br/>pricing · orders · payments · emails]
    S --> M[(models<br/>PostgreSQL)]
    S -->|create order, verify signature| R[Razorpay]
    R -->|signed webhook| V
    S -->|order emails| E[SMTP]
```

More detail — request flow, payment lifecycle and data model — is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

```
bloomapp/
├── models.py            # data model (User, Product, Order, Payment, …)
├── forms.py             # every user input is validated here
├── services/            # business rules — pricing, orders, payments, emails
├── views/               # one module per area; admin_panel/ for the back office
├── permissions.py       # staff / admin access decorators
├── templates/ static/   # UI
├── management/commands/ # seed_data, warm_cache, release_unpaid_orders
├── tasks.py             # background tasks (order emails)
├── middleware.py        # request ID, timing, slow-request log
└── tests/               # pytest suite
bloomproject/settings/   # base · dev · prod · test
```

## How it scales

The rule: start simple and add a layer only when something breaks. Each layer fixes one
bottleneck and brings a new way to fail. Here is where Petal & Stem stands on each one.

| # | Layer | Problem it fixes | In Petal & Stem |
| --- | --- | --- | --- |
| 1 | Separate database | App and DB fight for CPU and RAM | ✅ PostgreSQL runs on its own service (Neon) |
| 2 | Load balancer + more app servers | One server maxes out or dies | ✅ Ready: app servers are stateless (sessions in the database, uploads can go to S3), so `WEB_CONCURRENCY` or more Render instances scale out |
| 3 | Cache | The same reads hit the DB on every visit | ✅ Menu and home page cached in Redis ([`services/cache.py`](bloomapp/services/cache.py)), cleared straight away when products, categories, reviews or stock change. If Redis goes down, pages are built from the database instead |
| 4 | CDN | Static files travel far | ✅ Ready: WhiteNoise serves hashed file names with long cache headers, so any CDN can sit in front |
| 5 | Read replicas | Too many reads for one DB | ⏳ Not needed yet. Pages run 1–5 queries. Next step: a database router sending catalog reads to a replica, with a user's own recent writes read from the primary |
| 6 | Message queue | Users wait on slow work | ✅ Order emails are [background tasks](bloomapp/tasks.py) (Django 6 tasks). They run in-process today; switch `TASKS` to a queue backend and add a worker to move them out of the request |
| 7 | Sharding | Data outgrows one DB | ⏳ Far off. The natural shard key would be the customer (orders, cart, addresses) |
| 8 | Monitoring | Outages with no clue why | ✅ Sentry for errors, a request ID and `Server-Timing` on every response, slow requests logged with their ID ([`middleware.py`](bloomapp/middleware.py)), `/healthz/` reports the database and cache |

**Cache stampede protection.** When a hot key expires or the cache restarts, many requests can
rebuild it at once and flood the database. `cached()` guards against that four ways:

- **TTL jitter:** expiry times are randomised by ±10%, so keys don't all expire together.
- **Serve stale:** stale data is served while it is being rebuilt.
- **Request coalescing:** a short lock lets only one request rebuild a key, and on a cold cache the
  others wait briefly for it instead of all querying.
- **Warming:** `manage.py warm_cache` runs before the server takes traffic.

**Background tasks are safe to retry:** they take plain IDs, and a payment confirmed twice (redirect
and webhook) sends one email.

## Getting started

### Option A — Docker (closest to production)

```bash
docker compose up --build
```

Open http://localhost:8000. This runs PostgreSQL, applies migrations and loads demo data.

### Option B — Python virtual environment

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # then edit values
python manage.py migrate
python manage.py seed_data      # demo users, products, coupons
python manage.py runserver
```

Emails are printed to the terminal unless SMTP settings are filled in `.env`.

### Demo accounts

Created by `python manage.py seed_data` (and on every Render deploy):

| Role | Email | Password | Can access |
| --- | --- | --- | --- |
| Customer | `demo@bloomify.com` | `demo123` | Shop, cart, checkout, dashboard |
| Staff | `staff@bloomify.com` | `staff123` | Admin panel: dashboard, orders, messages |
| Admin | `admin@bloomify.com` | `admin123` | Whole admin panel |

**Sample data.** `seed_data` also creates a month of made-up shop activity so every page has
something to show: 10 customers, about 40 orders at every stage (placed → delivered, plus a
few cancelled), reviews on each bouquet, contact messages, and a demo customer with past orders,
a saved address and a wishlist. On each later run it creates nothing new; it only moves the
sample orders forward so the dashboard's "last 7 days" charts stay filled. Sample customers use
`@example.com` addresses and can't log in. Skip it with `python manage.py seed_data --no-activity`.

The seeded admin can't open `/django-admin/`; create a private superuser for that with
`python manage.py createsuperuser`. Change or remove the demo accounts before real use.

### Test payments

With Razorpay **test** keys in `.env`, choose *Pay Online* at checkout and use Razorpay's
[test card](https://razorpay.com/docs/payments/payments/test-card-details/) — for example
Mastercard `5267 3181 8797 5449`, any future expiry, any CVV, any OTP. No real money moves.

To receive webhooks locally, expose your server (e.g. with a tunnel), add
`https://<host>/payments/webhook/` in Razorpay Dashboard → Webhooks with the events
`payment.captured` and `payment.failed`, and put the webhook secret in `RAZORPAY_WEBHOOK_SECRET`.

## Android app

The shop is also an installable app:

- **On any phone:** open the site in Chrome or Safari and choose *Add to Home Screen*. It is a
  PWA with a web app manifest, app icons and an offline page (`bloomapp/views/pwa.py`).
- **Android app:** [`android/`](android/) is a Trusted Web Activity built with Google's
  [Bubblewrap](https://github.com/GoogleChromeLabs/bubblewrap). It opens the live site
  full-screen, so the app always matches the website. Package `com.petalandstem.app`, Android 7.0+.
  The site proves it owns the app through `/.well-known/assetlinks.json`.

Build it (needs Java 17, the Android SDK and `npm i -g @bubblewrap/cli`):

```bash
cd android
bubblewrap build   # asks for the signing key password; makes app-release-signed.apk and app-release-bundle.aab
```

The signing key (`android/android.keystore`) and its passwords (`android/keystore.properties`) are
not in git. Keep a backup: every update to a published app must be signed with the same key.
To publish, upload `app-release-bundle.aab` in the Google Play Console. If Play App Signing is on,
add Play's *App signing key* SHA-256 fingerprint to `ANDROID_APP_SHA256_FINGERPRINTS` on Render.

## Tests and code quality

```bash
pytest                       # 218 tests
pytest --cov                 # with coverage report
ruff check . && ruff format --check .
pre-commit install           # run lint/format on every commit
```

CI (`.github/workflows/ci.yml`) runs lint, a missing-migration check, the tests on PostgreSQL
with an 80% coverage floor, and Django's production security check (`check --deploy`).

## Deploying to Render

1. Push this repository to GitHub.
2. Create a free PostgreSQL project on [Neon](https://neon.com) and copy its connection string
   with **Connection pooling off**. (Render's own free databases expire after 30 days.)
3. In Render: **New → Blueprint**, pick the repo. `render.yaml` creates the web service and
   cache; `DJANGO_SECRET_KEY` is generated for you. Paste the Neon string as `DATABASE_URL`.
4. Set `RAZORPAY_KEY_ID`, `RAZORPAY_SECRET_KEY` and (optionally) `RAZORPAY_WEBHOOK_SECRET`,
   `SENTRY_DSN`, `BLOOMIFY_EMAIL` / `BLOOMIFY_EMAIL_PASS` in the service's environment.
5. Deploy. Render checks `/livez/`, which doesn't query the database, so Neon can rest when
   nobody is shopping. `/healthz/` reports the database and cache.

Notes for the free tier: the instance sleeps when idle (first request takes ~1 minute), and
uploaded images disappear on redeploy unless you configure S3-compatible storage with the
`AWS_*` variables in `.env.example`. Without SMTP settings, emails (including password-reset
links) are written to the service logs.

## Configuration

All settings come from environment variables (or a local `.env`) — see [.env.example](.env.example).
Settings modules: `bloomproject.settings.dev` (default for `manage.py`), `.prod` (default for
gunicorn/WSGI) and `.test` (pytest).

## License and credits

Built as an internship project. Product data in `seed_data` is fictional.

The demo product photos are free-licensed images from Wikimedia Commons (CC0, CC BY and CC BY-SA),
credited on the site at `/photo-credits/` and in [docs/PHOTO_CREDITS.md](docs/PHOTO_CREDITS.md).
