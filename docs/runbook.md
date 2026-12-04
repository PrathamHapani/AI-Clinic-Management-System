# Runbook (backend)

## Start / stop (Ubuntu systemd sketch)
- `systemctl start|stop|restart clinic-web clinic-worker clinic-beat`
- Web: Gunicorn behind Nginx + Let's Encrypt
- Worker/beat: Celery with Redis broker

## Deploy
1. Pull `main`
2. `pip install -r requirements/production.txt`
3. `python manage.py migrate`
4. `python manage.py collectstatic --noinput`
5. Restart systemd units

## Rollback
1. Deploy previous git tag
2. Reverse only migrations that are safe; otherwise restore DB backup
3. Restart services

## Restore drill
1. Decrypt and restore `pg_dump` into scratch DB
2. Point a staging settings module at scratch
3. Run `pytest` smoke + `manage.py check`
4. Record elapsed time (target ≤ 4 hours)

## Rotate keys
- Rotate `DJANGO_SECRET_KEY` and session cookies (forces re-login)
- Rotate DB and Redis passwords; update systemd env files
- Never commit secrets
