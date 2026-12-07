# Studio Django full-stack validation

A disposable, authenticated inventory and order management application for LojasNova Studio acceptance testing. Not intended as a commercial ERP.

## Studio
- Profile: Django; Python 3.12; root directory; branch main.
- Start: `gunicorn config.wsgi:application --bind 0.0.0.0:8000`
- Port 8000, health path `/health/ready`, migrations enabled, build command empty.
- Managed PostgreSQL resource primary, DATABASE_URL injected by Studio.
- DJANGO_SETTINGS_MODULE=config.settings (if not inferred).
- SECRET_KEY and ALLOWED_HOSTS: use the values managed by Studio; otherwise configure a strong random secret and the exact public hostname, comma separated.
- Optional one-time administrator: set DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD (at least 16 characters, strong and unique) before the first migration. Both must be set together. Remove the password variable after successful initialization, without changing SECRET_KEY. Never put passwords into the repository. The migration does not reset existing accounts. Without these variables no administrator is created.
- Use HTTPS in production. The health endpoints require no login and never disclose secrets.
- Local development: set STUDIO_LOCAL=1, SECRET_KEY to a local-only value; run migrate, collectstatic, createsuperuser and runserver. SQLite is permitted only in this explicit local mode.

## Acceptance
1. Publish with migrations enabled; /health/ready must report PostgreSQL and schema ready.
2. Log in at /accounts/login/ using the administrator created during the first migration.
3. Create/edit/delete products and orders; upload a small PNG/JPEG/WebP; check /api/products/ and /api/orders/.
4. Verify /admin/ and its CSS. Verify persistence after republishing and rollback, using a compatible schema.
5. Check isolation and automatic network repair with the platform audit evidence separately.

Images are validated, re-encoded and stored as bounded binary data in PostgreSQL (not a local volume). Product/order records are scoped to the signed-in user; Django superusers have access to the whole demo via admin. Orders record purchase quantities and price snapshots; they are not a stock reservation or payment engine. No public signup, seeded credentials or external network services. Automated tests run on GitHub Actions using disposable PostgreSQL.
