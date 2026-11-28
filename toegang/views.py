import logging

from django.conf import settings
from django.contrib import messages
from django.db import connection
from django.http import HttpResponse
from django.middleware.csrf import rotate_token
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import beveiliging
from .forms import InlogForm
from .models import InlogPoging, IpStatus

log = logging.getLogger("crm.toegang")


def _veilig_doel(request, doel):
    """Alleen doorsturen naar pagina's van het CRM zelf (geen open redirect)."""
    if doel and url_has_allowed_host_and_scheme(doel, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        return doel
    return ""


def inloggen(request):
    volgende = _veilig_doel(request, request.POST.get("next") or request.GET.get("next", ""))
    if request.crm_ingelogd:
        return redirect(volgende or "dashboard")

    ip = beveiliging.client_ip(request)
    niet_ingesteld = not beveiliging.ingesteld_wachtwoord()
    geblokkeerd_tot = beveiliging.blokkering(ip)
    fout = ""
    form = InlogForm(request.POST or None)

    if request.method == "POST" and not niet_ingesteld and form.is_valid():
        uitkomst = beveiliging.probeer_in_te_loggen(
            ip, form.cleaned_data["wachtwoord"], form.cleaned_data["naam"], request.META.get("HTTP_USER_AGENT", "")
        )
        if uitkomst.status == "gelukt":
            request.session.cycle_key()  # nieuwe sessie-ID na het inloggen
            rotate_token(request)
            request.session["toegang"] = beveiliging.vingerafdruk()
            request.session["naam"] = form.cleaned_data["naam"]
            return redirect(volgende or "dashboard")
        if uitkomst.status == "geblokkeerd":
            geblokkeerd_tot = uitkomst.tot
        else:
            n = uitkomst.resterend
            fout = (
                f"Verkeerd wachtwoord. Nog {n} {'poging' if n == 1 else 'pogingen'} voordat dit IP-adres "
                f"{settings.LOCKOUT_MINUTES} minuten geblokkeerd wordt."
            )

    context = {
        "form": form,
        "volgende": volgende,
        "niet_ingesteld": niet_ingesteld,
        "geblokkeerd_tot": geblokkeerd_tot,
        "fout": fout,
    }
    return render(request, "toegang/inloggen.html", context, status=429 if geblokkeerd_tot else 200)


@require_POST
def uitloggen(request):
    request.session.flush()
    messages.info(request, "Je bent uitgelogd.")
    return redirect("inloggen")


def _controles(request):
    s = settings
    uit = []
    if s.CRM_PASSWORD:
        uit.append(("ok", "Wachtwoord ingesteld via de variabele CRM_PASSWORD."))
    elif s.CRM_TESTWACHTWOORD:
        uit.append(("let_op", "Lokale testmodus: het wachtwoord is 'test'. Stel CRM_PASSWORD in voor echt gebruik."))

    if s.DATABASE_PROBLEEM:
        uit.append(("let_op", f"{s.DATABASE_PROBLEEM} {s.DATABASE_HINT}"))
    elif s.DATA_NIET_PERMANENT:
        uit.append(("let_op", "Geen permanente database: alle gegevens verdwijnen bij de volgende deploy. "
                              "Voeg in Railway een PostgreSQL-database toe en zet DATABASE_URL op ${{Postgres.DATABASE_URL}}."))
    elif s.IS_SQLITE:
        uit.append(("info", "Database: SQLite (lokaal bestand)."))
    else:
        uit.append(("ok", "Database: PostgreSQL – gegevens blijven bewaard."))

    if s.OP_RAILWAY or not s.DEBUG:
        if s.SECRET_KEY_INGESTELD:
            uit.append(("ok", "SECRET_KEY ingesteld."))
        else:
            uit.append(("info", "Geen SECRET_KEY ingesteld: na elke nieuwe deploy moet iedereen opnieuw inloggen."))
        uit.append(("ok", "Beveiligde verbinding (HTTPS).") if request.is_secure() else ("let_op", "Geen HTTPS-verbinding."))

    if s.EMAIL_ACTIEF:
        uit.append(("ok", f"Mailserver ingesteld ({s.EMAIL_HOST})."))
    elif s.EMAIL_TESTMODUS:
        uit.append(("info", "Geen mailserver: lokaal verschijnen e-mails in het terminalvenster."))
    else:
        uit.append(("let_op", "Geen mailserver ingesteld: e-mails kunnen niet verzonden worden."))

    bron = f"header {s.CLIENT_IP_HEADER}" if s.CLIENT_IP_HEADER else "verbinding"
    uit.append(("info", f"Jouw IP-adres volgens het CRM: {beveiliging.client_ip(request)} (bron: {bron})."))
    return uit


def beveiligingspagina(request):
    return render(request, "toegang/beveiliging.html", {
        "controles": _controles(request),
        "geblokkeerd": IpStatus.objects.filter(geblokkeerd_tot__gt=timezone.now()).order_by("-geblokkeerd_tot"),
        "pogingen": InlogPoging.objects.all()[:100],
        "max": settings.MAX_LOGIN_ATTEMPTS,
        "minuten": settings.LOCKOUT_MINUTES,
        "uren": settings.SESSION_COOKIE_AGE // 3600,
    })


@require_POST
def deblokkeer(request, pk):
    status = get_object_or_404(IpStatus, pk=pk)
    beveiliging.deblokkeer(status)
    log.info("IP-adres %s gedeblokkeerd door %s", status.ip, request.session.get("naam") or "een ingelogde gebruiker")
    messages.success(request, f"{status.ip} is gedeblokkeerd.")
    return redirect("beveiliging")


def health(request):
    """Voor de healthcheck van Railway: antwoordt 'ok' als de database bereikbaar is.
    Zolang dit geen 'ok' geeft, laat Railway de vorige (werkende) versie online."""
    if settings.DATABASE_PROBLEEM:
        return HttpResponse(settings.DATABASE_PROBLEEM, status=503, content_type="text/plain; charset=utf-8")
    try:
        connection.ensure_connection()
    except Exception:
        log.exception("Healthcheck: database niet bereikbaar")
        return HttpResponse("database niet bereikbaar", status=503, content_type="text/plain")
    return HttpResponse("ok", content_type="text/plain")


def robots(request):
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")
