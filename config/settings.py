"""Instellingen voor het Huyse Nestelt CRM.

Lokaal werkt alles zonder extra instellingen (testwachtwoord: "test").
Op Railway worden de veilige productie-instellingen automatisch actief.
Alle variabelen staan uitgelegd in README.md en .env.example.
"""
import os
import secrets
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def env_str(naam, standaard=""):
    return os.environ.get(naam, standaard).strip()


def env_bool(naam, standaard=False):
    waarde = env_str(naam).lower()
    if not waarde:
        return standaard
    return waarde in ("1", "true", "yes", "ja", "oui", "on")


def env_int(naam, standaard):
    try:
        return int(env_str(naam))
    except ValueError:
        return standaard


def env_lijst(naam):
    return [d.strip() for d in os.environ.get(naam, "").split(",") if d.strip()]


# Railway zet deze variabelen zelf: zo weet het CRM dat het online draait.
OP_RAILWAY = any(os.environ.get(k) for k in ("RAILWAY_ENVIRONMENT", "RAILWAY_ENVIRONMENT_NAME", "RAILWAY_PROJECT_ID"))

DEBUG = env_bool("DEBUG", standaard=not OP_RAILWAY)


# --------------------------------------------------------------------------- geheime sleutel
_VOORBEELD_SLEUTELS = {"", "vervang-door-een-lange-willekeurige-string"}


def _geheime_sleutel():
    sleutel = env_str("SECRET_KEY")
    if sleutel not in _VOORBEELD_SLEUTELS:
        return sleutel
    if DEBUG:
        return "dev-only-niet-gebruiken-in-productie"
    # Geen (bruikbare) SECRET_KEY: maak een willekeurige sleutel aan en bewaar ze in een
    # bestand, zodat alle processen in deze container dezelfde gebruiken. Na een nieuwe
    # deploy moet iedereen dan opnieuw inloggen; stel SECRET_KEY in om dat te vermijden.
    pad = BASE_DIR / ".secret_key"
    if not pad.exists():
        tijdelijk = pad.with_name(f".secret_key.{os.getpid()}")
        tijdelijk.write_text(secrets.token_urlsafe(64))
        tijdelijk.chmod(0o600)
        try:
            os.link(tijdelijk, pad)  # atomair: mislukt als een ander proces ons voor was
        except FileExistsError:
            pass
        except OSError:
            if not pad.exists():
                os.replace(tijdelijk, pad)
        finally:
            tijdelijk.unlink(missing_ok=True)
    return pad.read_text().strip()


SECRET_KEY = _geheime_sleutel()
SECRET_KEY_INGESTELD = env_str("SECRET_KEY") not in _VOORBEELD_SLEUTELS


# --------------------------------------------------------------------------- domeinen
def _zonder_schema(waarde):
    return waarde.split("://")[-1].strip().strip("/")


if OP_RAILWAY:
    # Railway stuurt enkel verkeer door voor de domeinen die aan deze service gekoppeld zijn
    # (*.up.railway.app, een eigen domein, de healthcheck). Elk domein dat je in Railway
    # koppelt of wijzigt, werkt dus meteen: er hoeft niets aangepast te worden.
    ALLOWED_HOSTS = ["*"]
else:
    ALLOWED_HOSTS = [_zonder_schema(h) for h in env_lijst("ALLOWED_HOSTS")]
    if DEBUG:
        ALLOWED_HOSTS += ["localhost", "127.0.0.1", "[::1]"]

# Formulieren op het eigen domein werken altijd (zelfde herkomst, gecontroleerd via HTTPS);
# deze lijst is alleen nodig voor bijkomende herkomsten.
_NIET_PUBLIEK = {"localhost", "127.0.0.1", "[::1]", "healthcheck.railway.app", "*"}
CSRF_TRUSTED_ORIGINS = sorted(
    {(o if "://" in o else f"https://{o}").rstrip("/") for o in env_lijst("CSRF_TRUSTED_ORIGINS")}
    | {f"https://{h}" for h in ALLOWED_HOSTS if h not in _NIET_PUBLIEK and not h.startswith(".")}
)


# --------------------------------------------------------------------------- applicatie
INSTALLED_APPS = [
    "django.contrib.auth",  # enkel nog nodig voor oude migraties
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "toegang",
    "sponsors",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "toegang.middleware.ToegangMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.messages.context_processors.messages",
                "toegang.context_processors.crm",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


# --------------------------------------------------------------------------- database
DATABASE_HINT = (
    "Oplossing: in Railway, CRM-service → Variables → New Variable → Add Reference → kies DATABASE_URL "
    "van de database-service (Railway vult dan bv. ${{Postgres.DATABASE_URL}} in). Kopieer niet de tekst "
    "die bij de database-service zelf staat, en controleer de verwijzing als je die service hernoemt."
)


def _database_config():
    """Leest DATABASE_URL en geeft (configuratie, probleem) terug.

    Een probleem laat de import van de instellingen niet crashen: start.sh controleert het
    eerst (manage.py controleer_configuratie) en legt het in gewone taal uit in de logs."""
    sqlite = f"sqlite:///{BASE_DIR / 'db.sqlite3'}"
    url = env_str("DATABASE_URL")
    if not url:
        if OP_RAILWAY:
            # Nooit stilletjes op een tijdelijke database draaien: dan gaan gegevens verloren.
            return dj_database_url.parse(sqlite), "DATABASE_URL ontbreekt of is leeg (verwijst de variabele nog naar de juiste database-service?)."
        return dj_database_url.parse(sqlite), ""
    if "${{" in url:
        return dj_database_url.parse(sqlite), "DATABASE_URL bevat een verwijzing die Railway niet kon invullen."
    try:
        config = dj_database_url.parse(url, conn_max_age=600, conn_health_checks=True)
    except ValueError:
        return dj_database_url.parse(sqlite), "DATABASE_URL is geen geldig database-adres."
    if config["ENGINE"] != "django.db.backends.sqlite3" and not (config.get("NAME") and config.get("USER") and config.get("HOST")):
        probleem = "DATABASE_URL is onvolledig (gebruiker, server of databasenaam ontbreekt)."
        if config.get("HOST") and config["HOST"] == env_str("RAILWAY_PRIVATE_DOMAIN"):
            probleem += " Het adres wijst naar de CRM-service zelf in plaats van naar de database."
        return config, probleem
    return config, ""


_db, DATABASE_PROBLEEM = _database_config()
DATABASES = {"default": _db}
IS_SQLITE = DATABASES["default"]["ENGINE"] == "django.db.backends.sqlite3"
if IS_SQLITE:
    # Schrijfacties netjes na elkaar laten gebeuren (belangrijk voor de teller van inlogpogingen).
    DATABASES["default"].setdefault("OPTIONS", {}).update({"transaction_mode": "IMMEDIATE", "timeout": 20})
_VOLUME = env_str("RAILWAY_VOLUME_MOUNT_PATH")
# Op Railway zonder PostgreSQL (of volume) verdwijnen alle gegevens bij elke nieuwe deploy.
DATA_NIET_PERMANENT = (
    OP_RAILWAY and IS_SQLITE and not (_VOLUME and str(DATABASES["default"]["NAME"]).startswith(_VOLUME))
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"


# --------------------------------------------------------------------------- taal en tijd
LANGUAGE_CODE = "nl-be"
TIME_ZONE = "Europe/Brussels"
USE_I18N = True
USE_TZ = True


# --------------------------------------------------------------------------- statische bestanden
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # Zonder manifest: de site werkt ook als collectstatic (nog) niet gedraaid heeft.
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedStaticFilesStorage"},
}
WHITENOISE_USE_FINDERS = True


# --------------------------------------------------------------------------- toegang
CRM_PASSWORD = env_str("CRM_PASSWORD")
# Lokaal zonder CRM_PASSWORD geldt het testwachtwoord "test" (nooit op Railway).
CRM_TESTWACHTWOORD = "test" if (DEBUG and not OP_RAILWAY and not CRM_PASSWORD) else ""
MAX_LOGIN_ATTEMPTS = max(1, env_int("MAX_LOGIN_ATTEMPTS", 3))
LOCKOUT_MINUTES = max(1, env_int("LOCKOUT_MINUTES", 60))
# Header met het echte IP-adres van de bezoeker. De proxy van Railway zet X-Real-IP zelf
# en overschrijft wat een bezoeker meestuurt. Lokaal: het adres van de verbinding.
CLIENT_IP_HEADER = env_str("CLIENT_IP_HEADER", "X-Real-IP" if OP_RAILWAY else "")

SESSION_COOKIE_NAME = "hn_crm_sessie"
SESSION_COOKIE_AGE = max(1, env_int("SESSION_HOURS", 12)) * 3600  # uitgelogd na zoveel uur zonder activiteit
SESSION_SAVE_EVERY_REQUEST = True


# --------------------------------------------------------------------------- e-mail
EMAIL_HOST = env_str("EMAIL_HOST")
EMAIL_ACTIEF = bool(EMAIL_HOST)
# Lokaal zonder mailserver: e-mails verschijnen in het terminalvenster.
EMAIL_TESTMODUS = not EMAIL_ACTIEF and DEBUG
if EMAIL_ACTIEF:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = env_int("EMAIL_PORT", 587)
    EMAIL_HOST_USER = env_str("EMAIL_HOST_USER")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True) and not EMAIL_USE_SSL
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
EMAIL_TIMEOUT = 20
DEFAULT_FROM_EMAIL = env_str("DEFAULT_FROM_EMAIL", "Huyse Nestelt VZW <info@huysenestelt.be>")


# --------------------------------------------------------------------------- beveiliging
X_FRAME_OPTIONS = "DENY"
SECURE_REFERRER_POLICY = "same-origin"
if OP_RAILWAY or not DEBUG:
    # Railway beëindigt HTTPS in zijn proxy en meldt dat via deze header.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", True)
    SECURE_REDIRECT_EXEMPT = [r"^health/$"]  # de healthcheck van Railway gebruikt gewoon http
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = env_int("SECURE_HSTS_SECONDS", 60 * 60 * 24 * 30)


# --------------------------------------------------------------------------- logs (zichtbaar in Railway)
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"kort": {"format": "[{levelname}] {name}: {message}", "style": "{"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "kort"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "django": {"handlers": ["console"], "level": "INFO", "propagate": False},
        "django.server": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
