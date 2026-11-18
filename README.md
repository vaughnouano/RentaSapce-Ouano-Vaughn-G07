# RentaSpace - Phase 1: Project Setup + Account Feature
Django (backend + templates) + Supabase PostgreSQL. No SQLite.

## Setup (5 steps)
1. Supabase: create a project > Project Settings > Database > Connection string > **URI** (use Session pooler, port 5432). Replace `[YOUR-PASSWORD]`; URL-encode special characters (`@` -> `%40`).
2. `python -m venv venv && source venv/bin/activate` (Windows: `venv\Scripts\activate`) then `pip install -r requirements.txt`
3. `cp .env.example .env` (Windows: `copy .env.example .env`) and paste your `DATABASE_URL` and a random `DJANGO_SECRET_KEY`.
4. `python manage.py migrate` then `python manage.py seed_demo` (demo admin/owner/customer, password `RentaSpace123!`) - or `python manage.py createsuperuser` (superusers get the Admin role automatically).
5. `python manage.py runserver` > http://127.0.0.1:8000

## Demo accounts (after seed_demo)
| Role | Username | Password |
|---|---|---|
| Admin | admin | RentaSpace123! |
| Business Owner | owner | RentaSpace123! |
| Customer | customer | RentaSpace123! |

## Roles
- **Admin** - verification queue (approve/reject owners, view ID + proof), user stats.
- **Business Owner** - registers with valid ID + proof of inventory ownership (charter), status Pending/Approved/Rejected.
- **Customer** - renter dashboard.
Wrong-role URLs return **403**; logged-out users are redirected to login.

## Tests
`DJANGO_TEST_SQLITE=1 python manage.py test` (flag is only for the offline test-suite; runtime requires `DATABASE_URL`).

## Notes
- Profile photos: `media/`. Verification docs: `private_media/` (never publicly served; admin-only view). For production, move both to Supabase Storage.
- Login accepts username or email.
