"""Samenstellen en versturen van e-mails naar sponsors."""
from django.core.mail import EmailMessage
from django.template import Context, Template
from django.utils import timezone

from .models import Contactmoment, EmailLog


def aanspreking(sponsor):
    cp = sponsor.contactpersonen.filter(primair=True).first() or sponsor.contactpersonen.first()
    if cp:
        return f"Beste {cp.voornaam}"
    return f"Beste {sponsor.naam}"


def _render(tekst, context):
    return Template(tekst).render(Context(context, autoescape=False))


def stel_samen(sjabloon, sponsor, activiteit=None, bijdrage=None):
    """Geeft (onderwerp, inhoud) met de placeholders ingevuld voor één sponsor."""
    cp = sponsor.contactpersonen.filter(primair=True).first() or sponsor.contactpersonen.first()
    datum = timezone.localtime(activiteit.datum_tijd) if activiteit else None
    context = {
        "sponsor": sponsor.naam,
        "contactpersoon": str(cp) if cp else sponsor.naam,
        "aanspreking": aanspreking(sponsor),
        "activiteit": activiteit.titel if activiteit else "",
        "activiteit_datum": f"{datum:%d/%m/%Y}" if datum else "",
        "activiteit_uur": f"{datum:%H:%M}" if datum else "",
        "activiteit_locatie": activiteit.locatie if activiteit else "",
        "activiteit_omschrijving": activiteit.omschrijving if activiteit else "",
        "bedrag": f"{bijdrage.bedrag:.2f}".replace(".", ",") if bijdrage else "",
    }
    onderwerp = " ".join(_render(sjabloon.onderwerp, context).split())  # geen regeleinden in het onderwerp
    return onderwerp, _render(sjabloon.inhoud, context)


def verstuur(sponsor, onderwerp, inhoud, door="", bijdrage=None, verbinding=None):
    """Verstuurt één mail, logt het resultaat en registreert een contactmoment.
    Geeft (gelukt, foutmelding) terug."""
    aan = sponsor.primair_email
    if not aan:
        return False, "Geen e-mailadres bekend."
    try:
        EmailMessage(subject=onderwerp, body=inhoud, to=[aan], connection=verbinding).send(fail_silently=False)
        gelukt, fout = True, ""
    except Exception as exc:  # een fout bij één sponsor mag de rest van de verzending niet blokkeren
        gelukt, fout = False, str(exc)

    EmailLog.objects.create(
        sponsor=sponsor, aan=aan, onderwerp=onderwerp, inhoud=inhoud,
        gelukt=gelukt, fout=fout, verzonden_door_naam=door,
    )
    if gelukt:
        Contactmoment.objects.create(
            sponsor=sponsor, wijze=Contactmoment.Wijze.EMAIL, status=Contactmoment.Status.AFGEROND,
            onderwerp=onderwerp, notities=inhoud, medewerker_naam=door,
        )
        if bijdrage is not None:
            bijdrage.bedankt_op = timezone.localdate()
            bijdrage.save(update_fields=["bedankt_op"])
    return gelukt, fout
