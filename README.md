# Huyse Nestelt VZW – CRM

Webapplicatie (Django) om de sponsors van Huyse Nestelt VZW op te volgen. Fase 1: **sponsors**. Fase 2 (later): **gasten**.

## Wat kan het?
- **Toegang met één gedeeld wachtwoord** (variabele `CRM_PASSWORD`). Na 3 mislukte pogingen wordt een IP-adres 60 minuten geblokkeerd.
- **Sponsors**: naam, type, status (prospect / actief / niet actief), adres, contactgegevens, notities
- **Contactpersonen** per sponsor (met primaire contactpersoon)
- **Contactmomenten**: datum en uur, wijze (telefoon, e-mail, bezoek, brief, activiteit), onderwerp, notities, status (gepland/afgerond), opvolgdatum en wie het contact had
- **Bijdragen**: bedrag, soort, datum, gekoppelde activiteit, ontvangen ja/nee, bedankt op
- **Agenda**: maandoverzicht + download als `.ics` (Google/Outlook/Apple Agenda)
- **E-mails** via sjablonen (bedanking, aankondiging activiteit, sponsoringsvraag) met voorbeeld vóór verzending; elke mail wordt gelogd en als contactmoment opgeslagen
- **Overzicht**: opbrengst per jaar, top-sponsors, nog te bedanken, op te volgen, sponsors zonder recent contact
- **Beveiliging**: status van de instellingen, geblokkeerde IP-adressen (deblokkeren) en het inlogjournaal
- **Export** naar CSV (sponsors, bijdragen, contactmomenten)

## Online op Railway
1. De GitHub-repo is gekoppeld aan een Railway-service; elke push naar `main` wordt automatisch online gezet.
2. Voeg in het project een database toe: **+ Create → Database → PostgreSQL**. Zonder PostgreSQL verdwijnen alle gegevens bij elke nieuwe deploy (het CRM toont dan een waarschuwing).
3. Open de CRM-service → **Variables** en voeg toe:

   | Variabele | Waarde |
   |---|---|
   | `CRM_PASSWORD` | het wachtwoord om binnen te komen (vrij te kiezen) |
   | `DATABASE_URL` | een **verwijzing** naar de database: **New Variable → Add Reference → DATABASE_URL** van de Postgres-service (Railway vult dan bv. `${{Postgres.DATABASE_URL}}` in). Kopieer **niet** de tekst die bij de Postgres-service zelf staat (`postgresql://${{PGUSER}}…`): binnen de CRM-service is die leeg. Hernoem je de database-service, controleer dan deze verwijzing. |
   | `SECRET_KEY` | *optioneel*: lange willekeurige tekst, anders moet iedereen na elke deploy opnieuw inloggen |

   Klik daarna op **Deploy** om de wijzigingen toe te passen.
4. **Settings → Networking → Generate Domain** geeft het webadres. Elk domein dat je in Railway koppelt of wijzigt (een nieuwe `*.up.railway.app`-naam of een eigen domein) werkt meteen, zonder instellingen in het CRM: Railway stuurt alleen verkeer voor de domeinen van deze service door. `DEBUG`, `ALLOWED_HOSTS` en `CSRF_TRUSTED_ORIGINS` zijn niet nodig.
5. Laat **Settings → Deploy → Custom Start Command** leeg: `railpack.json` start het CRM via `start.sh` (instellingen controleren, database afwachten, migraties, gunicorn).
6. Zet **Settings → Deploy → Healthcheck Path** op `/health/`. Railway zet een nieuwe versie dan pas online als die echt werkt (database bereikbaar); anders blijft de vorige versie draaien.

### Als een deploy mislukt
Dankzij de healthcheck blijft de vorige versie online. Open de mislukte deploy → **Deploy Logs**: regels met `FOUT:` leggen in gewone taal uit wat er mis is (bv. een verkeerde of lege `DATABASE_URL`) en hoe je het oplost. Op Railway start het CRM nooit zonder echte database, zodat er geen gegevens in een tijdelijke database belanden.

Wie het webadres én het wachtwoord kent, kan het CRM gebruiken. Een nieuw wachtwoord in Railway logt meteen iedereen uit.

### Optionele variabelen
| Variabele | Standaard | Betekenis |
|---|---|---|
| `MAX_LOGIN_ATTEMPTS` | `3` | mislukte pogingen per IP-adres vóór de blokkering |
| `LOCKOUT_MINUTES` | `60` | duur van de blokkering (fouten tellen zo lang mee) |
| `SESSION_HOURS` | `12` | uitgelogd na zoveel uur zonder activiteit |
| `CLIENT_IP_HEADER` | `X-Real-IP` op Railway | header met het echte IP-adres van de bezoeker |
| `ALLOWED_HOSTS` | – | alleen buiten Railway: toegelaten domeinnamen |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | – | mailserver (SMTP) |

### E-mail op Railway
Railway blokkeert uitgaande SMTP op de Free-, Trial- en Hobby-abonnementen; dat werkt pas vanaf Pro. Op de andere abonnementen is een mailservice met een HTTPS-API nodig (bv. Brevo of Resend); die koppeling is nog niet ingebouwd. Zonder mailserver kan je e-mails samenstellen en bekijken, maar niet verzenden.

## Lokaal testen (Windows PowerShell)
```powershell
git clone https://github.com/BartDeSmetAfics/HuyseNestelt.git
cd HuyseNestelt
py -m venv .venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate
python manage.py demo_data   # optioneel: fictieve voorbeelden
python manage.py runserver
```
Open http://127.0.0.1:8000/. Zonder `CRM_PASSWORD` is het lokale testwachtwoord `test`. E-mails verschijnen lokaal in het terminalvenster. Tests: `python manage.py test`.

## Huisstijl
- Kleuren uit de website van Huyse Nestelt: koraal `#FF675D` (knoppen, menu), geel `#F6CF7A` (vormen), warm zand `#F2F0EA` (achtergrond). Alles staat als variabelen bovenaan `static/style.css`.
- Lettertypes (in `static/fonts`, zonder verbinding met Google): **Spirax** voor titels, menu en knoppen – het gratis lettertype dat het dichtst bij de sierletter van de website komt – en **Nunito** voor de gewone tekst. Beide vallen onder de SIL Open Font License.
- `static/huyse-nestelt-logo.png` en `static/favicon.png` zijn uitgeknipt uit een schermafbeelding van de website. Heb je het officiële logobestand (SVG of PNG) of het lettertype van de website, vervang dan die bestanden voor een scherper resultaat.

## Beveiliging en privacy
- Elk IP-adres krijgt 3 pogingen binnen 60 minuten; daarna volgt een blokkering van 60 minuten. Ook gelijktijdige pogingen tellen correct mee. Al ingelogde collega's kunnen een IP-adres deblokkeren via **Beveiliging**.
- Op Railway komt het IP-adres uit `X-Real-IP`; de proxy van Railway overschrijft die header, zodat bezoekers ze niet kunnen vervalsen. **Beveiliging** toont welk IP-adres het CRM voor jou ziet: zien verschillende mensen hetzelfde adres, dan klopt de detectie niet.
- Wachtwoorden worden in constante tijd vergeleken, sessies werken alleen via HTTPS en zoekmachines worden geweerd.
- Het inlogjournaal (met IP-adressen) wordt na 90 dagen gewist. Het CRM bevat persoonsgegevens (AVG/GDPR): deel het wachtwoord alleen met wie het nodig heeft.
