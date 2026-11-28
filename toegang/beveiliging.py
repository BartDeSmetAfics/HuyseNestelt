"""Toegang met één gedeeld wachtwoord, met een limiet op mislukte pogingen per IP-adres."""
import hashlib
import hmac
import ipaddress
import logging
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import InlogPoging, IpStatus

log = logging.getLogger("crm.toegang")

JOURNAAL_BEWAREN = timedelta(days=90)  # het journaal bevat IP-adressen: niet langer bewaren dan nodig
TELLER_BEWAREN = timedelta(days=30)


# --------------------------------------------------------------------------- wachtwoord
def ingesteld_wachtwoord():
    return settings.CRM_PASSWORD or settings.CRM_TESTWACHTWOORD


def vingerafdruk():
    """Kenmerk van het huidige wachtwoord dat in de sessie bewaard wordt.
    Wijzig je het wachtwoord, dan zijn alle bestaande sessies meteen ongeldig."""
    wachtwoord = ingesteld_wachtwoord()
    if not wachtwoord:
        return ""
    return hmac.new(settings.SECRET_KEY.encode(), b"crm-toegang:" + wachtwoord.encode(), hashlib.sha256).hexdigest()


def wachtwoord_klopt(poging):
    verwacht = ingesteld_wachtwoord()
    if not verwacht:
        return False
    # Hashes vergelijken in constante tijd, zodat de duur niets verraadt.
    return hmac.compare_digest(
        hashlib.sha256(poging.strip().encode()).digest(), hashlib.sha256(verwacht.encode()).digest()
    )


def is_ingelogd(request):
    kenmerk = vingerafdruk()
    sessie = str(request.session.get("toegang", ""))
    return bool(kenmerk) and hmac.compare_digest(sessie.encode(), kenmerk.encode())


# --------------------------------------------------------------------------- IP-adres
def _als_ip(waarde):
    waarde = (waarde or "").strip().strip('"')
    if waarde.startswith("[") and "]" in waarde:  # [IPv6]:poort
        waarde = waarde[1 : waarde.index("]")]
    elif waarde.count(":") == 1:  # IPv4:poort
        waarde = waarde.split(":")[0]
    try:
        return str(ipaddress.ip_address(waarde))
    except ValueError:
        return None


def client_ip(request):
    """IP-adres van de bezoeker.

    Op Railway loopt elke aanvraag via de proxy van Railway. Die zet het echte adres in
    X-Real-IP en overschrijft wat een bezoeker zelf meestuurt, zodat het niet te
    vervalsen is. Lokaal nemen we het adres van de verbinding zelf."""
    header = settings.CLIENT_IP_HEADER
    if header:
        waarde = request.META.get("HTTP_" + header.upper().replace("-", "_"), "")
        ip = _als_ip(waarde.split(",")[0])
        if ip:
            return ip
    return _als_ip(request.META.get("REMOTE_ADDR")) or "0.0.0.0"


# --------------------------------------------------------------------------- pogingen
@dataclass
class Uitkomst:
    status: str  # "gelukt", "mislukt", "geblokkeerd" of "niet_ingesteld"
    resterend: int = 0
    tot: datetime | None = None


def blokkering(ip):
    """Tot wanneer dit IP-adres geblokkeerd is, of None."""
    return (
        IpStatus.objects.filter(ip=ip, geblokkeerd_tot__gt=timezone.now())
        .values_list("geblokkeerd_tot", flat=True)
        .first()
    )


def probeer_in_te_loggen(ip, wachtwoord, naam="", browser=""):
    if not ingesteld_wachtwoord():
        return Uitkomst("niet_ingesteld")
    nu = timezone.now()
    venster = timedelta(minutes=settings.LOCKOUT_MINUTES)
    maximum = settings.MAX_LOGIN_ATTEMPTS
    _opruimen(nu)

    # Eerst een poging "reserveren" (teller +1) en pas daarna het wachtwoord controleren.
    # De rij is daarbij vergrendeld, zodat ook gelijktijdige aanvragen nooit meer dan
    # `maximum` wachtwoorden per IP-adres kunnen uitproberen.
    with transaction.atomic():
        st, _ = IpStatus.objects.select_for_update().get_or_create(ip=ip)
        if st.geblokkeerd_tot and st.geblokkeerd_tot <= nu:
            st.mislukt, st.geblokkeerd_tot = 0, None  # blokkering is voorbij
        elif not st.geblokkeerd_tot and st.laatste_poging and st.laatste_poging < nu - venster:
            st.mislukt = 0  # oude fouten vervallen
        if st.geblokkeerd_tot or st.mislukt >= maximum:
            st.geblokkeerd_tot = st.geblokkeerd_tot or nu + venster
            st.save()
            tot, poging = st.geblokkeerd_tot, None
        else:
            st.mislukt += 1
            st.laatste_poging = nu
            st.save()
            tot, poging = None, st.mislukt

    if poging is None:
        _journaal(ip, InlogPoging.Resultaat.GEBLOKKEERD, naam, browser)
        log.warning("Inlogpoging geweigerd: %s is geblokkeerd tot %s", ip, _tijd(tot))
        return Uitkomst("geblokkeerd", tot=tot)

    if wachtwoord_klopt(wachtwoord):
        IpStatus.objects.filter(ip=ip).update(mislukt=0, geblokkeerd_tot=None)
        _journaal(ip, InlogPoging.Resultaat.GELUKT, naam, browser)
        log.info("Ingelogd vanaf %s (%s)", ip, naam or "zonder naam")
        return Uitkomst("gelukt")

    _journaal(ip, InlogPoging.Resultaat.MISLUKT, naam, browser)
    if poging >= maximum:
        tot = nu + venster
        IpStatus.objects.filter(ip=ip).update(geblokkeerd_tot=tot)
        log.warning("IP-adres %s geblokkeerd tot %s na %s mislukte pogingen", ip, _tijd(tot), poging)
        return Uitkomst("geblokkeerd", tot=tot)
    log.info("Verkeerd wachtwoord vanaf %s (%s/%s)", ip, poging, maximum)
    return Uitkomst("mislukt", resterend=maximum - poging)


def _tijd(moment):
    return timezone.localtime(moment).strftime("%d/%m/%Y %H:%M")


def deblokkeer(status):
    IpStatus.objects.filter(pk=status.pk).update(mislukt=0, geblokkeerd_tot=None)


def _journaal(ip, resultaat, naam, browser):
    InlogPoging.objects.create(ip=ip, resultaat=resultaat, naam=(naam or "")[:60], browser=(browser or "")[:255])


def _opruimen(nu):
    InlogPoging.objects.filter(tijdstip__lt=nu - JOURNAAL_BEWAREN).delete()
    IpStatus.objects.filter(laatste_poging__lt=nu - TELLER_BEWAREN).filter(
        Q(geblokkeerd_tot__isnull=True) | Q(geblokkeerd_tot__lt=nu)
    ).delete()
