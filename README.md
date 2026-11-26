# Huyse Nestelt VZW – CRM

Webapplicatie (Django) om sponsors van Huyse Nestelt VZW op te volgen. Fase 1: **sponsors**. Fase 2 (later): **gasten**.

## Wat kan het al?
- **Sponsors**: naam, type, status (prospect / actief / niet actief), adres, contactgegevens, notities
- **Contactpersonen** per sponsor (met primaire contactpersoon)
- **Contactmomenten**: datum en uur, wijze (telefoon, e-mail, bezoek, brief, activiteit), onderwerp, notities, status (gepland/afgerond) en opvolgdatum
- **Bijdragen**: bedrag, soort, datum, gekoppelde activiteit, ontvangen ja/nee, bedankt op
- **Agenda**: maandoverzicht + download als `.ics` (Google/Outlook/Apple Agenda)
- **E-mails** via sjablonen (bedanking, aankondiging activiteit, sponsoringsvraag) met voorbeeld vóór verzending; elke mail wordt gelogd en als contactmoment opgeslagen
- **Overzicht**: opbrengst per jaar, top-sponsors, nog te bedanken, op te volgen, sponsors zonder recent contact
- **Export** naar CSV (sponsors, bijdragen, contactmomenten)

## Lokaal starten
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py demo_data      # optioneel: fictieve voorbeelden
python manage.py runserver
```
Open daarna http://127.0.0.1:8000/ en log in. Beheer (rechtstreeks in de database): `/beheer/`.

## E-mail instellen
Zonder `EMAIL_HOST` worden mails enkel in de console getoond (veilig om te testen). Zet voor echte verzending de variabelen uit `.env.example` in je omgeving.

## Online zetten (bv. Railway)
Zet de variabelen uit `.env.example` (zeker `DEBUG=False`, `SECRET_KEY`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `DATABASE_URL` naar PostgreSQL). Het `Procfile` voert de migraties uit en start gunicorn. Maak daarna een gebruiker aan met `python manage.py createsuperuser`.

## Privacy
Het CRM bevat persoonsgegevens (AVG/GDPR). Gebruik sterke wachtwoorden, geef enkel toegang aan wie het nodig heeft en bewaar geen gegevens langer dan nodig.
