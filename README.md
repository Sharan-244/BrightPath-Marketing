# BrightPath Marketing — Digital Marketing Platform for Small Businesses

BrightPath Marketing is an approachable, server-rendered Django 5.2 application designed to help small business owners organize products and services, plan marketing campaigns, draft promotional copy without paid AI APIs, manage customer contacts with explicit consent/suppression rules, and track honest marketing performance.

---

## Core Design Principles & Assumptions

- **No fabricated data or fake integrations:** BrightPath does not invent analytics, customer contacts, or attribution, and never claims to auto-publish campaigns to external social, search, or email platforms.
- **Strict workspace isolation:** Every product, campaign, content draft, contact, audience segment, metric row, and audit log belongs to one authenticated user's `BusinessProfile` workspace and is enforced server-side on every query and endpoint.
- **Clear separation between real and demo data:** Sample/demo records are labelled `[Sample]` / `Sample / Demo Data` and are never mixed into real workspace metrics or marketing CSV exports.
- **No paid services required:** Content Studio works locally using deterministic writing templates. An optional external AI provider interface is included and disabled by default unless environment variables are configured.

---

## Implemented Features

1. **Authentication & Onboarding (`accounts/`, `workspace/`)**
   - Sign up, sign in (with cache-backed login throttling), POST-only sign out, password change, and password reset flow.
   - Guided onboarding collecting business name, business type, optional location, preferred currency, and primary goal, with an optional toggle to load sample demo data.
   - Business settings for profile info, website URL validation (`http`/`https`), currency, workspace timezone activation, sanitized logo upload, recent activity log, and full JSON workspace backup export.
2. **Product & Service Catalog (`catalog/`)**
   - Create, view, edit, search, filter, paginate, archive/restore, and confirm-delete products/services.
   - `Decimal` pricing with non-negative validation and database `CheckConstraint`.
   - Safe image uploads (checks max 2 MB size and `.jpg`/`.jpeg`/`.png`/`.webp` extension before Pillow verification and metadata-stripping re-encode with UUID filenames).
3. **Campaign Management (`campaigns/`)**
   - Create, view, edit, duplicate, archive/restore, and delete campaigns across `social_media`, `email`, `website`, `search`, and `offline` channels.
   - Validates `end_date >= start_date` and non-negative optional budget at both form and database levels.
   - Search, filter by channel/status, sort, paginate, and view linked content drafts and recorded metrics.
4. **Marketing Content Studio (`content_studio/`)**
   - Draft `social_post`, `email`, `product_description`, and `announcement` copy linked optionally to a campaign or product.
   - Uses deterministic writing templates locally when no AI key is configured (`Built-in Writing Template (No AI API used)`), plus an optional `OptionalExternalAIProvider` interface via environment variables.
   - Live character counter, copy-to-clipboard with accessible status announcement, save/edit drafts, plain-text `.txt` export, and explicit pre-publishing verification reminder.
5. **Contacts, Consent & Audience Segments (`customers/`)**
   - Stores authorized contacts (at least email or phone required) with `subscribed`, `pending`, `unsubscribed`, and `suppressed` consent tracking.
   - Avoids sensitive personal attributes and never infers protected traits.
   - Safe marketing CSV export strictly exports **subscribed real contacts only** (automatically excluding unsubscribed, suppressed, pending, and sample demo records) and neutralizes spreadsheet formula injection.
   - Transparent, rule-based `AudienceSegment` builder (`consent_filter`, `source_filter`, `tag_filter`, `active_within_days`).
6. **Honest Analytics, CSV Import & Suggestions (`analytics/`)**
   - Aggregates campaign counts, recorded spend, impressions, clicks, visits, leads, conversions, CTR, conversion rate, and cost per lead using `Decimal` math and division-by-zero guards (`No data yet` when missing).
   - Supports manual metric entry (`Manually Entered`) and validated CSV metric import (`Imported CSV`), strictly isolated from `Sample / Demo Data`.
   - Date-range, campaign, and channel filters; Chart.js charts paired with accessible HTML data tables; CSV report export; plain-language metric definitions; and rule-based **Suggestions** explaining the exact recorded metric or missing data that triggered each recommendation.
7. **Help, Privacy Notice Template & Error Pages (`core/`)**
   - Beginner walkthrough, metric glossary, draft Privacy Notice template and Terms placeholder clearly marked as non-legal-advice templates for owner review, plus custom `403`, `404`, and `500` pages.

---

## Prerequisites

- **Python 3.12** or newer (`3.12.10` verified)
- **pip** and **venv**
- Optional for production: **PostgreSQL** database

---

## Quick Start (Local Development)

1. **Open the workspace folder** in your terminal:
   ```powershell
   cd Digital-Marketing-Platform
   ```

2. **Create and activate a Python virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```
   *(On macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate`)*

3. **Install pinned dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```

4. **Create your local `.env` file** from `.env.example` (never commit `.env` to Git):
   ```powershell
   Copy-Item .env.example .env
   ```
   Generate a random secret key and set `DJANGO_SECRET_KEY` in `.env` (leave `DJANGO_DEBUG=True` for local development):
   ```powershell
   python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
   ```

5. **Run database migrations:**
   ```powershell
   python manage.py migrate
   ```

6. **Start the local development server:**
   ```powershell
   python manage.py runserver
   ```
   Visit `http://127.0.0.1:8000/` in your browser, create an account, and complete the quick onboarding form.

---

## Exploring Sample Demo Mode

You can explore BrightPath with sample data in two ways:

1. **In the browser:** During onboarding, check **Load clearly labelled sample demo data to explore immediately**, or click **Explore with Sample Demo Data** on the Dashboard / Business Settings page.
2. **Via CLI management command (idempotent):**
   ```powershell
   python manage.py seed_demo
   ```
   - Creates `demo_owner` (if not present) with a generated one-time password printed to stdout (or pass `--password` / set `DEMO_USER_PASSWORD` in your environment).
   - Safe to run repeatedly: existing demo records are not duplicated.
   - Sample records are marked `[Sample]` and can be removed anytime from **Business Settings -> Remove All Sample Demo Data** without affecting real records.

---

## Running Checks and Automated Tests

Run Django system checks:
```powershell
python manage.py check
```

Run the full automated test suite (Django `TestCase` framework, zero network dependencies):
```powershell
python manage.py test -v 2
```

---

## Environment Variables (`.env.example`)

| Variable | Purpose | Local Default / Notes |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | Cryptographic signing key | Required when `DJANGO_DEBUG=False` |
| `DJANGO_DEBUG` | Enable debug mode | Set `True` locally; **must be `False`** in production |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames | `localhost,127.0.0.1` in dev |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | Trusted HTTPS origins for CSRF | e.g. `https://marketing.example.com` |
| `DATABASE_URL` | PostgreSQL connection URL | Leave blank for SQLite (`db.sqlite3`) |
| `DJANGO_SECURE_SSL_REDIRECT` | Redirect HTTP to HTTPS | `False` locally; `True` in production |
| `DJANGO_SESSION_COOKIE_SECURE` | Secure flag on session cookies | `False` locally; `True` in production |
| `DJANGO_CSRF_COOKIE_SECURE` | Secure flag on CSRF cookies | `False` locally; `True` in production |
| `DJANGO_SECURE_HSTS_SECONDS` | HSTS max-age in seconds | `0` locally; e.g. `31536000` in production |
| `DJANGO_EMAIL_BACKEND` | Email delivery backend | Console backend in local dev |
| `DJANGO_DEFAULT_FROM_EMAIL` | Sender address for password resets | Dummy placeholder in `.env.example` |
| `AI_PROVIDER_API_KEY` | Optional external AI API key | Leave blank to use built-in free templates |
| `AI_PROVIDER_BASE_URL` | Optional HTTPS OpenAI-compatible base URL | Leave blank when unused |
| `AI_PROVIDER_MODEL` | Optional AI model identifier | Leave blank when unused |

---

## Security & Dependency Maintenance

- **Workspace Authorization & IDOR Prevention:** All querysets and object lookups (`catalog`, `campaigns`, `content_studio`, `customers`, `analytics`, `workspace`) filter explicitly on `workspace=request.workspace`. Cross-workspace foreign-key references in forms are rejected on the server.
- **CSRF & Headers:** CSRF middleware is enforced on all state-changing forms (including logout, archiving, duplicating, consent toggles, and demo seeding). `SecurityHeadersMiddleware` sets `Content-Security-Policy` (`script-src 'self'`, `frame-ancestors 'none'`) and `Permissions-Policy`, alongside `X_FRAME_OPTIONS = "DENY"` and `SECURE_CONTENT_TYPE_NOSNIFF = True`.
- **Login Throttling:** `ThrottledLoginView` limits repeated failed sign-in attempts per IP and normalized username (`LOGIN_RATE_LIMIT_ATTEMPTS = 5` per `300s`). In production across multiple workers, also enforce reverse-proxy rate limiting (e.g., Nginx `limit_req` or Caddy/Cloudflare rate rules) and use a shared cache backend such as Redis.
- **Dependency Versions (`requirements.txt`):**
  - `Django==5.2.20`
  - `pillow==12.3.0`
  - `python-dotenv==1.2.4`
  - `whitenoise==6.12.0`
  - `psycopg[binary]==3.3.9`
- **Safely Updating Dependencies:**
  1. Check outdated packages inside `.venv`: `pip list --outdated` (and run `pip-audit` if installed).
  2. Update `requirements.txt` in a feature branch, install in `.venv`, and re-run `python manage.py check`, `python manage.py makemigrations --check --dry-run`, and `python manage.py test`.

---

## Accessibility Practices & Checks Performed

BrightPath targets WCAG 2.2 AA design practices (no formal WCAG certification is claimed):
- Semantic `<header>`, `<nav aria-label="Primary navigation">`, `<main id="main-content">`, and `<footer>` landmarks with a keyboard skip link and logical `h1` -> `h2` -> `h3` heading hierarchy.
- Explicit `<label for="...">` associations on all form inputs, `aria-describedby` help/error associations, top-of-form error summaries (`role="alert"`), and visible `:focus-visible` outlines.
- High-contrast text/badge styling where status badges always combine descriptive text with color.
- Chart.js visualizations include `role="img"` descriptions and accessible HTML `<table>` breakdowns alongside charts.
- Reduced-motion media queries disable transitions and Chart.js animations when `prefers-reduced-motion: reduce` is enabled.
- Automated tests verify key rendered pages include language attribute, skip link, landmarks, `<h1>` tags, form labels, accessible chart alternatives, and button `aria-label`s.

---

## Production Deployment Notes

1. Set `DJANGO_DEBUG=False`, a unique 50+ character `DJANGO_SECRET_KEY`, explicit `DJANGO_ALLOWED_HOSTS`, and `DJANGO_CSRF_TRUSTED_ORIGINS`.
2. Provision PostgreSQL and set `DATABASE_URL=postgres://user:password@host:5432/dbname?sslmode=require`.
3. Enable HTTPS settings: `DJANGO_SECURE_SSL_REDIRECT=True`, `DJANGO_SESSION_COOKIE_SECURE=True`, `DJANGO_CSRF_COOKIE_SECURE=True`, and `DJANGO_SECURE_HSTS_SECONDS=31536000`.
4. Configure an SMTP email backend (`DJANGO_EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend`) for password reset emails.
5. Collect static files for WhiteNoise: `python manage.py collectstatic --noinput`.
6. Serve behind a WSGI/ASGI server (e.g., Gunicorn on Linux or Waitress on Windows) and configure persistent storage and strict non-executable serving headers for `MEDIA_ROOT`.

---

## Current Limitations & Optional External Integrations

- **External ad/email/social publishing & live sync:** Campaigns and Content Studio drafts do **not** publish directly to Meta, Google Ads, Mailchimp, or other external platforms; owners review, copy, or export drafts and import/enter metrics manually or via CSV.
- **Email sending:** Outgoing marketing emails are intentionally disabled in this MVP; the contact manager safely prepares consent-verified CSV exports.
- **External AI generation:** Disabled by default (`AI_PROVIDER_API_KEY` empty); requires supplying your own HTTPS OpenAI-compatible API endpoint and credentials via environment variables.
