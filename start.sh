#!/bin/sh
# Start het CRM: wacht op de database, voer de migraties uit en start de webserver.
# Railway (Railpack) gebruikt dit script via railpack.json, andere hosts via de Procfile.
set -e
python manage.py wacht_op_database
python manage.py migrate --noinput
python manage.py collectstatic --noinput --verbosity 0
python manage.py clearsessions
exec gunicorn config.wsgi \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
