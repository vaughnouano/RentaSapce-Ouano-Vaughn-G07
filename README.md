<div align="center">

# RentaSpace

### The marketplace built specifically for rentals

**IT317 – IT Project Management · Section G9**
Cebu Institute of Technology – University · College of Computer Studies

**Project Manager / Product Owner:** Vaughn Ouano  ·  **Project Sponsor:** Instructor Jomarie Amparo

</div>

---

## About

Rental business owners today juggle Google Calendar, Facebook Marketplace and Messenger just to reach customers, and Marketplace keeps asking if their rental item has been "sold." **RentaSpace** replaces that fragmented workflow with one web platform made for renting: branded storefronts, live availability, and secure bookings for local rental businesses and their customers.

> **This repository covers Phase 1, Phase 2 & Phase 3:**
> - **Phase 1:** Project setup and the **Account Feature** (registration, login/logout, role-based dashboards, profile, and business owner verification).
> - **Phase 2 (Core Feature Vertical Slice):** **Rental Listings & Booking System with Live Availability** — branded storefronts, rental item CRUD, keyword/category/location search & browse, date-based reservations, live availability checking, and automated double-booking prevention.
> - **Phase 3 (Hardening & UI/UX Polish):** Server-side form & image byte validation, atomic row-locked booking transactions, `ProtectedError` delete guards, custom 403/404/500 error pages, strict `.env` secret & debug controls, database `CheckConstraint`s, 38 automated tests, plus a complete frontend redesign using shadcn/ui components, Apple HIG principles, a warm off-white Oatside-inspired theme with retro 6-color Apple rainbow accents, warm pastel buttons (zero blue buttons), semi-retro bold `Fraunces` display typography paired with `DM Sans`, custom Doodle Rental Person mascot & category vector art, a bottom 20–30% semi-doodle rental mural with people, and smooth spring animations.

---

## Required Technology Stack

| Requirement | Used | Status |
|---|---|---|
| Full-stack **Django** (backend **and** frontend via Django templates) | Django 5.x + server-rendered templates | Met |
| Database: **Supabase** (PostgreSQL) | Supabase Session Pooler via `psycopg2` | Met |
| **Do not use SQLite** for the final setup | App refuses to start without `DATABASE_URL` | Met |

---

## Account Feature: Requirement Checklist

### 1. Account Registration  ·  `/register/`

| Requirement | How it is met |
|---|---|
| Registration form | Django form with role selection (Customer or Business Owner) |
| Required fields | Username, first name, last name, email, password are required |
| Valid email format | Django `EmailField` validation |
| Unique username / email | Username unique; email unique and checked **case-insensitively** |
| Password confirmation matches | `password1` / `password2` comparison |
| Passwords hashed (Django built-in auth) | PBKDF2 via Django auth; plain text is never stored |
| Clear success & error messages | Django messages framework + inline field errors |

### 2. Login / Logout  ·  `/login/` · `/logout/`

| Requirement | How it is met |
|---|---|
| Log in with credentials | Username **or** email + password |
| Error on invalid credentials | "Invalid username/email or password." |
| Logout ends the session | POST-only logout, session flushed, redirected to login |
| Protect pages (`@login_required`) | Every dashboard/profile view is protected; logged-out users are sent to `/login/` |

### 3. Role-Based User Dashboard  ·  `/dashboard/`

Three roles that fit the RentaSpace charter:

| Role | Who they are | Dashboard | Navigation / content |
|---|---|---|---|
|  **Admin** | Platform administrator | `/dashboard/admin/` | User stats, business **verification queue** (approve/reject, view ID + proof) |
|  **Business Owner** | Rental business | `/dashboard/owner/` | Verification status, storefront / listings / bookings / payments tiles |
|  **Customer** | Renter | `/dashboard/customer/` | Browse rentals, bookings, rental assistant tiles |

| Requirement | How it is met |
|---|---|
| At least two roles | Three roles: Admin, Business Owner, Customer |
| Redirect to the role's dashboard after login | `/dashboard/` routes by `user.role` |
| Role-specific content and navigation | Separate template per role; navbar changes per role |
| **Cannot open another role's dashboard by URL** | `@role_required` returns **403 Forbidden** on a role mismatch |

### 4. User Profile  ·  `/profile/`

| Requirement | How it is met |
|---|---|
| View profile information | Profile page: name, username, email, contact number, role, photo |
| Update profile details | Edit name, email, contact number, profile photo (business name for owners) |
| **Only view/edit their own profile** | No user ID in the URLs; views always use `request.user` |
| Bonus | Change-password page |

### Charter-aligned addition

Per the project charter (*Business owners register with a valid ID and proof of inventory ownership before approval*), owners upload both documents at sign-up. They start as **Pending**, are stored **privately** (never publicly served), and an **Admin** approves or rejects them.

---

## Quick Start

> **Prerequisites:** Python 3.10+, Git, and a Supabase connection string ([see Database setup](#database-setup-supabase)).

**1. Clone**
```bash
git clone <YOUR-REPO-URL>
cd rentaspace
```

**2. Create & activate a virtual environment**

| OS | Commands |
|---|---|
| Windows (CMD) | `python -m venv venv` then `venv\Scripts\activate` |
| Windows (PowerShell) | `python -m venv venv` then `venv\Scripts\Activate.ps1` |
| macOS / Linux | `python3 -m venv venv` then `source venv/bin/activate` |

**3. Install dependencies**
```bash
pip install -r requirements.txt
```

**4. Configure the environment**
```bash
# Windows: copy .env.example .env      macOS/Linux: cp .env.example .env
```
Edit `.env` (only `NAME=value` lines, no quotes, no commands):
```dotenv
DJANGO_SECRET_KEY=any-long-random-string
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DATABASE_URL=postgresql://postgres.<PROJECT_REF>:<PASSWORD>@<REGION>.pooler.supabase.com:5432/postgres
```

**5. Create the database tables, add demo users, run**
```bash
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

**6. Open** http://127.0.0.1:8000

---

## Demo Accounts

Created by `seed_demo`. Log in with the username **or** the email.

| Role | Username | Email | Password |
|---|---|---|---|
| Admin | `admin` | admin@rentaspace.test | `RentaSpace123!` |
| Business Owner | `owner` | owner@rentaspace.test | `RentaSpace123!` |
| Customer | `customer` | customer@rentaspace.test | `RentaSpace123!` |

---

## Database Setup (Supabase)

The app **requires** `DATABASE_URL` (no SQLite fallback).

<details>
<summary><b>Option A: Use the student's Supabase project</b></summary>

The connection string is given to the instructor **privately** (it is never committed to this repository). Paste it into `.env` as `DATABASE_URL`.
</details>

<details>
<summary><b>Option B: Use your own free Supabase project (about 2 minutes)</b></summary>

1. Create a project at [supabase.com](https://supabase.com) and set a database password (letters and numbers only avoids encoding issues).
2. Click **Connect** → **Session pooler** → copy the URI.
3. Replace the password placeholder and set it as `DATABASE_URL` in `.env`.
4. Run `python manage.py migrate`; all tables are created automatically, no manual SQL needed.
5. Check Supabase **Table Editor** for `accounts_user`, `django_session`, etc.

**URL-encode special characters** in the password: `@`→`%40` `%`→`%25` `?`→`%3F` `*`→`%2A` `#`→`%23` `/`→`%2F` `:`→`%3A`.

> Use the **Session pooler** (port 5432). The direct host `db.<ref>.supabase.co` is IPv6-only and often fails on IPv4 networks.
</details>

---

## How to Test

### Manual test checklist

| # | Feature | Steps | Expected result |
|---|---|---|---|
| 1 | Registration | `/register/` → submit valid customer details | Success message → login page |
| 2 | Validation | Duplicate email · mismatched passwords · bad email · empty fields | Clear errors, no account created |
| 3 | Owner registration | Choose *Business Owner*, upload ID + proof | Account created, status **Pending** |
| 4 | Admin approval | Login `admin` → verification queue → **Approve** | Owner becomes **Approved** |
| 5 | Invalid login | Wrong password | "Invalid username/email or password." |
| 6 | Logout | Click **Log out** | Session ended → login page |
| 7 | Protected pages | Logged out, open `/dashboard/` or `/profile/` | Redirected to `/login/` |
| 8 | Role routing | Login as each demo user | Lands on the matching dashboard |
| 9 | Role isolation | As `customer`, open `/dashboard/admin/` | **403 Access denied** |
| 10 | Profile view/edit | `/profile/` → **Edit profile** → save | Changes saved and shown |
| 11 | Own profile only | Inspect profile URLs | No user ID; shows only your data |

### Automated tests

Run the full automated test suite from the project root with your virtual environment activated:

```bash
python manage.py test
```

For verbose output showing every test case:

```bash
python manage.py test -v 2
```

**38 tests** (13 in `accounts/tests.py` and 25 in `rentals/tests.py`) verify registration, validation, image/PDF file inspection, role isolation, cross-user record protection, double-booking prevention, atomic/status guards, `ProtectedError` handling, CSRF/POST-only mutations, and custom 404/500 error pages.

> During `manage.py test`, `settings.py` automatically uses an isolated in-memory SQLite test database (because Supabase Session Pooler does not permit `CREATE DATABASE`). The running web application always uses Supabase PostgreSQL.

---

## URL Map

| URL | Access | Purpose |
|---|---|---|
| `/` | Public | Landing page |
| `/register/` | Public | Registration |
| `/login/` · `/logout/` | Public · POST | Authentication |
| `/dashboard/` | Logged in | Redirects to the role's dashboard |
| `/dashboard/admin/` | Admin | Stats + verification queue |
| `/dashboard/owner/` | Business Owner | Business dashboard |
| `/dashboard/customer/` | Customer | Customer dashboard |
| `/profile/` · `/profile/edit/` · `/profile/password/` | Logged in | Own profile only |
| `/rentals/browse/` | Logged in | Search & filter active rental listings |
| `/rentals/items/<id>/` | Logged in | Item details, live availability check & booking form |
| `/rentals/storefront/<owner_id>/` | Logged in | Branded business storefront & listings |
| `/rentals/storefront/edit/` | Business Owner | Create / update own storefront |
| `/rentals/my-items/` · `/rentals/items/new/` | Business Owner | Manage own rental items (Create/Read/Update/Delete) |
| `/rentals/bookings/` · `/rentals/bookings/<id>/` | Customer | Create, view, edit & cancel own reservations |
| `/rentals/owner/bookings/` | Business Owner | Confirm, complete or reject incoming reservations |
| `/django-admin/` | Superuser | Django admin site |

---

## Project Structure

```
rentaspace/
├── manage.py
├── requirements.txt
├── .env.example               # copy to .env (never commit .env)
├── rentaspace/                # settings, root URLs, WSGI
├── accounts/                  # Account feature app
│   ├── models.py              #   custom User: role, phone, photo, verification
│   ├── forms.py · validators.py
│   ├── views.py · decorators.py · backends.py
│   ├── admin.py · tests.py
│   └── management/commands/seed_demo.py
├── rentals/                   # Core rental listings, storefronts & booking app
│   ├── models.py · forms.py · views.py · urls.py
│   └── admin.py · tests.py · migrations/
├── docs/                      # PD2 & PD3 completion/hardening reports
├── templates/                 # base, home, 403, 404, 500, accounts/, rentals/
│   └── components/            #   shadcn field/AlertDialog partials & SVG vectors/ (mascot, categories, bg_doodle_scene)
└── static/
    ├── css/style.css          # Warm off-white Oatside × Retro Apple × Pastel × Fraunces/DM Sans × shadcn/ui styles
    ├── js/ui.js               # AlertDialog, parallax, card tilt, KPI count-up & price preview
    └── img/favicon.svg        # Custom RentaSpace retro-rainbow house-key icon
```

---

## Frontend UI/UX Design System (Phase 3 Appended)

- **shadcn/ui Component Primitives:** Consistent Cards, Buttons, Status Dot Badges, Tables, Avatars, Empty States, iOS Switches, Apple Segmented Controls, Dismissible Alerts, and accessible `AlertDialog` modals across all 25 server-rendered templates.
- **Warm Off-White × Retro Apple × Pastel Palette:** Signature warm off-white canvas (`#F6F2EA`) with warm porcelain cards (`#FFFDFA`), frosted-glass sticky navigation, 1977 six-color Apple rainbow accents (`#61BB46`, `#FDB827`, `#F5821F`, `#E03A3E`, `#963D97`, `#009DDC`), and warm theme-matched pastel buttons (Honey-Butter `#FDE19B` brand CTA, Mint-Sage `#D5EED0` primary, Warm Porcelain Cream secondary, Pistachio success, Coral-Blush destructive — zero blue buttons).
- **Semi-Retro Display × Modern Body Typography:** Bold soft-serif `Fraunces` (`SOFT=100`, `WONK=1`) for large display headings, brand wordmark, stat values, item titles, and prices, distinctly paired with crisp `DM Sans` for body copy, subtitles, form labels, and data tables.
- **Semi-Doodle Bottom Rental Mural & Doodle Rental Person Mascot:** Bespoke RentaSpace rainbow house-key logo & favicon, a custom **Doodle Rental Person** mascot (waving hero character, peeking auth card character, curious empty-state/404 character), custom pastel category vector illustrations, a lively 3-step homepage guide, and a panoramic bottom 20–30% semi-doodle background vector mural depicting local renters, storefronts, balloons, and rental gear.
- **Fluid Motion & Accessibility:** Spring entrance animations, floating/waving/blinking SVG motion, continuous category marquee, hero mouse parallax, 3D micro-tilt spotlight cards, animated KPI counters, live booking subtotal preview, and full `prefers-reduced-motion` support.

---

## Security Notes

- Passwords hashed with PBKDF2; CSRF protection on every form; logout is POST-only.
- Role checks run server-side on every dashboard view (**403** on mismatch).
- Admin accounts cannot be self-registered; superusers automatically receive the Admin role.
- ID/proof documents are stored outside the public media folder and served to Admins only.
- Secrets live in `.env` (git-ignored). **Never commit database credentials.**
- Demo passwords are for testing only; change or delete them before any real deployment.

## Roadmap

Storefronts → Rental listings → Search by category/location/keyword → Booking with live availability → Payments → AI rental assistant → Reporting dashboard.

## Known Limitations (Phase 3)

- Profile photos, listing photos, storefront banners, and verification documents use local disk storage (`MEDIA_ROOT` / `PRIVATE_MEDIA_ROOT`); production deployment will integrate Supabase Storage.
- Payments, AI rental assistant, and advanced reporting tiles remain placeholders ("Coming soon") pending Phase 4.
- Browser only, single language and currency (`PHP`), per the project charter.

---

<div align="center">

Built for **IT317 – IT Project Management** · CIT-U College of Computer Studies

</div>
