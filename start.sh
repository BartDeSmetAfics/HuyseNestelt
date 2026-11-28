#!/bin/sh
# Start het CRM: controleer de instellingen, wacht op de database, voer de migraties uit
# en start de webserver. Railway (Railpack) gebruikt dit script via railpack.json, andere
# hosts via de Procfile. Laat in Railway "Custom Start Command" daarom leeg.
set -e
python manage.py controleer_configuratie
python manage.py wacht_op_database
python manage.py migrate --noinput
# Niet-kritieke stappen: een fout hier mag het starten niet tegenhouden.
python manage.py collectstatic --noinput --verbosity 0 || echo "LET OP: collectstatic mislukt; de site werkt toch."
python manage.py clearsessions || echo "LET OP: oude sessies opruimen mislukt."
exec gunicorn config.wsgi \
  --bind "0.0.0.0:${PORT:-8000}" \
  --workers "${WEB_CONCURRENCY:-2}" \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
