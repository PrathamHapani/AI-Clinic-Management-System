# Database roles

## Roles

| Role | Purpose |
|------|---------|
| `clinic_owner` | Owns tables, runs **migrations only**. Not used by Gunicorn/Celery. |
| `clinic_app` | Runtime app. `LOGIN`, **not** superuser, **no** `BYPASSRLS`, no table ownership. |
| `clinic` | Legacy non-login role used in tests via `SET ROLE clinic`. Granted to `clinic_app`. |

Passwords are chosen by you and stored only in `.env` / secret manager. Never commit them.

## Create roles (once)

```powershell
# In pgAdmin or: psql -U postgres -d clinic_db -f scripts\sql\create_database_roles.sql
# Edit CHANGE_ME_OWNER / CHANGE_ME_APP in that file before running, then revert the file.
```

After creating roles, transfer ownership of app tables to `clinic_owner` (as postgres), then grant DML to `clinic_app`. Migration `core.0004_...` enables missing RLS and tightens append-only grants.

## `.env` (local / production)

```
# Runtime (Gunicorn, Celery, runserver)
DATABASE_URL=postgres://clinic_app:YOUR_APP_PASSWORD@127.0.0.1:5432/clinic_db

# Migrations only
MIGRATION_DATABASE_URL=postgres://clinic_owner:YOUR_OWNER_PASSWORD@127.0.0.1:5432/clinic_db
```

## Run migrations as owner (PowerShell)

```powershell
cd G:\AI_Clinic_Management_System\backend
.\.venv\Scripts\Activate.ps1
$env:DJANGO_USE_MIGRATION_DATABASE = "1"
python manage.py migrate
Remove-Item Env:DJANGO_USE_MIGRATION_DATABASE
```

## Pytest

Tests still create the test database with the configured `DATABASE_URL` user. RLS proof tests use `SET ROLE clinic` so they never rely on a superuser bypass. Keep `clinic` granted the same table privileges as `clinic_app`.

## Append-only tables

`audit_auditevent`, `inventory_stockmovement`, `appointments_appointmentstatushistory`, `notifications_deliveryattempt`:
`clinic` / `clinic_app` get **SELECT, INSERT** only (no UPDATE/DELETE). Audit also has a DB trigger blocking mutation.
