import calendar
import csv
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib import messages
from django.core.mail import get_connection
from django.db.models import Count, Max, OuterRef, Q, Subquery, Sum
from django.db.models.functions import ExtractYear
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView

from . import mailing
from .forms import (
    ActiviteitForm,
    BijdrageForm,
    ContactmomentForm,
    ContactpersoonForm,
    EmailTemplateForm,
    EmailVerzendForm,
    SponsorForm,
)
from .models import (
    Activiteit,
    Bijdrage,
    Contactmoment,
    Contactpersoon,
    EmailLog,
    EmailTemplate,
    Sponsor,
)

MAANDEN = [
    "", "januari", "februari", "maart", "april", "mei", "juni",
    "juli", "augustus", "september", "oktober", "november", "december",
]


# --------------------------------------------------------------------------- dashboard
def dashboard(request):
    nu = timezone.now()
    vandaag = timezone.localdate()
    ontvangen = Bijdrage.objects.filter(ontvangen=True)

    per_jaar = (
        ontvangen.annotate(jaar=ExtractYear("datum"))
        .values("jaar")
        .annotate(totaal=Sum("bedrag"), aantal=Count("id"))
        .order_by("-jaar")
    )
    top_sponsors = (
        Sponsor.objects.annotate(totaal=Sum("bijdragen__bedrag", filter=Q(bijdragen__ontvangen=True)))
        .filter(totaal__gt=0)
        .order_by("-totaal")[:5]
    )
    slapend = (
        Sponsor.objects.filter(status=Sponsor.Status.ACTIEF)
        .annotate(
            laatste=Max("contactmomenten__datum_tijd", filter=Q(contactmomenten__status="afgerond"))
        )
        .filter(Q(laatste__isnull=True) | Q(laatste__lt=nu - timedelta(days=180)))
        .order_by("laatste")[:8]
    )
    context = {
        "opbrengst_dit_jaar": ontvangen.filter(datum__year=vandaag.year).aggregate(t=Sum("bedrag"))["t"] or 0,
        "opbrengst_totaal": ontvangen.aggregate(t=Sum("bedrag"))["t"] or 0,
        "aantal_actief": Sponsor.objects.filter(status=Sponsor.Status.ACTIEF).count(),
        "aantal_prospect": Sponsor.objects.filter(status=Sponsor.Status.PROSPECT).count(),
        "niet_bedankt": ontvangen.filter(bedankt_op__isnull=True).select_related("sponsor")[:8],
        "komende": Contactmoment.objects.filter(status="gepland", datum_tijd__gte=nu)
        .select_related("sponsor").order_by("datum_tijd")[:8],
        "opvolgingen": Contactmoment.objects.filter(opvolging_op__isnull=False, opvolging_op__lte=vandaag + timedelta(days=7))
        .select_related("sponsor").order_by("opvolging_op")[:8],
        "komende_activiteiten": Activiteit.objects.filter(datum_tijd__gte=nu)[:5],
        "per_jaar": per_jaar,
        "top_sponsors": top_sponsors,
        "slapend": slapend,
        "vandaag": vandaag,
    }
    return render(request, "sponsors/dashboard.html", context)


# --------------------------------------------------------------------------- sponsors
class SponsorList(ListView):
    template_name = "sponsors/sponsor_list.html"
    context_object_name = "sponsors"
    paginate_by = 50

    def get_queryset(self):
        # Subqueries in plaats van Sum/Max over joins: anders wordt het totaal vermenigvuldigd
        # met het aantal contactmomenten of contactpersonen van een sponsor.
        totaal = (
            Bijdrage.objects.filter(sponsor=OuterRef("pk"), ontvangen=True)
            .values("sponsor").annotate(t=Sum("bedrag")).values("t")
        )
        laatste = (
            Contactmoment.objects.filter(sponsor=OuterRef("pk"), status=Contactmoment.Status.AFGEROND)
            .order_by("-datum_tijd").values("datum_tijd")[:1]
        )
        qs = Sponsor.objects.annotate(totaal=Subquery(totaal), laatste=Subquery(laatste))
        q = self.request.GET.get("q", "").strip()
        status = self.request.GET.get("status", "")
        if q:
            via_contactpersoon = Contactpersoon.objects.filter(
                Q(voornaam__icontains=q) | Q(achternaam__icontains=q)
            ).values("sponsor")
            qs = qs.filter(
                Q(naam__icontains=q) | Q(email__icontains=q) | Q(gemeente__icontains=q) | Q(pk__in=via_contactpersoon)
            )
        if status:
            qs = qs.filter(status=status)
        return qs.order_by("naam")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(q=self.request.GET.get("q", ""), status=self.request.GET.get("status", ""),
                   statussen=Sponsor.Status.choices)
        return ctx


class SponsorDetail(DetailView):
    model = Sponsor
    template_name = "sponsors/sponsor_detail.html"

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        s = self.object
        ctx.update(
            contactpersonen=s.contactpersonen.all(),
            contactmomenten=s.contactmomenten.select_related("contactpersoon"),
            bijdragen=s.bijdragen.select_related("activiteit"),
            emails=s.emails.all()[:20],
        )
        return ctx


class SponsorCreate(CreateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "sponsors/form.html"
    extra_context = {"titel": "Nieuwe sponsor"}


class SponsorUpdate(UpdateView):
    model = Sponsor
    form_class = SponsorForm
    template_name = "sponsors/form.html"
    extra_context = {"titel": "Sponsor bewerken"}


class SponsorDelete(DeleteView):
    model = Sponsor
    template_name = "sponsors/bevestig_verwijder.html"
    success_url = reverse_lazy("sponsor_list")


# ------------------------------------------- onderdelen van een sponsor (generiek)
def maak_kind_views(model, form_class, naam):
    """Maakt create/update/delete views voor een model dat bij een sponsor hoort."""

    class Basis:
        def dispatch(self, request, *args, **kwargs):
            self.sponsor = get_object_or_404(Sponsor, pk=kwargs["sponsor_pk"])
            return super().dispatch(request, *args, **kwargs)

        def get_queryset(self):
            return model.objects.filter(sponsor=self.sponsor)

        def get_success_url(self):
            return self.sponsor.get_absolute_url()

    class Form(Basis):
        template_name = "sponsors/form.html"

        def get_form_kwargs(self):
            kw = super().get_form_kwargs()
            if model is Contactmoment:
                kw["sponsor"] = self.sponsor
            return kw

        def get_context_data(self, **kwargs):
            ctx = super().get_context_data(**kwargs)
            ctx["sponsor"] = self.sponsor
            return ctx

        def form_valid(self, form):
            form.instance.sponsor = self.sponsor
            return super().form_valid(form)

    class Create(Form, CreateView):
        extra_context = {"titel": f"Nieuw: {naam}"}

        def get_initial(self):
            initial = super().get_initial()
            if model is Contactmoment and self.request.GET.get("gepland"):
                initial["status"] = Contactmoment.Status.GEPLAND
            return initial

    class Update(Form, UpdateView):
        extra_context = {"titel": f"{naam.capitalize()} bewerken"}

    class Delete(Basis, DeleteView):
        template_name = "sponsors/bevestig_verwijder.html"

    for k in (Create, Update, Delete):
        k.model = model
    Create.form_class = Update.form_class = form_class
    return Create.as_view(), Update.as_view(), Delete.as_view()


cp_create, cp_update, cp_delete = maak_kind_views(Contactpersoon, ContactpersoonForm, "contactpersoon")
cm_create, cm_update, cm_delete = maak_kind_views(Contactmoment, ContactmomentForm, "contactmoment")
bj_create, bj_update, bj_delete = maak_kind_views(Bijdrage, BijdrageForm, "bijdrage")


# --------------------------------------------------------------------------- activiteiten
class ActiviteitList(ListView):
    model = Activiteit
    template_name = "sponsors/activiteit_list.html"
    context_object_name = "activiteiten"

    def get_queryset(self):
        return Activiteit.objects.annotate(totaal=Sum("bijdragen__bedrag")).order_by("-datum_tijd")


class ActiviteitCreate(CreateView):
    model = Activiteit
    form_class = ActiviteitForm
    template_name = "sponsors/form.html"
    success_url = reverse_lazy("activiteit_list")
    extra_context = {"titel": "Nieuwe activiteit"}


class ActiviteitUpdate(UpdateView):
    model = Activiteit
    form_class = ActiviteitForm
    template_name = "sponsors/form.html"
    success_url = reverse_lazy("activiteit_list")
    extra_context = {"titel": "Activiteit bewerken"}


class ActiviteitDelete(DeleteView):
    model = Activiteit
    template_name = "sponsors/bevestig_verwijder.html"
    success_url = reverse_lazy("activiteit_list")


# --------------------------------------------------------------------------- agenda
def _agenda_items(start, einde):
    """Alle agenda-items tussen twee datums (inclusief), gegroepeerd per dag."""
    tz = timezone.get_current_timezone()
    van = timezone.make_aware(datetime.combine(start, datetime.min.time()), tz)
    tot = timezone.make_aware(datetime.combine(einde + timedelta(days=1), datetime.min.time()), tz)
    per_dag = defaultdict(list)

    for cm in Contactmoment.objects.filter(datum_tijd__gte=van, datum_tijd__lt=tot).select_related("sponsor"):
        lokaal = timezone.localtime(cm.datum_tijd)
        per_dag[lokaal.date()].append({
            "soort": "gepland" if cm.status == "gepland" else "gedaan",
            "uur": f"{lokaal:%H:%M}",
            "tekst": f"{cm.get_wijze_display()}: {cm.sponsor.naam}",
            "url": reverse("sponsor_detail", args=[cm.sponsor_id]),
        })
    for cm in Contactmoment.objects.filter(opvolging_op__gte=start, opvolging_op__lte=einde).select_related("sponsor"):
        per_dag[cm.opvolging_op].append({
            "soort": "opvolging", "uur": "",
            "tekst": f"Opvolgen: {cm.sponsor.naam}",
            "url": reverse("sponsor_detail", args=[cm.sponsor_id]),
        })
    for a in Activiteit.objects.filter(datum_tijd__gte=van, datum_tijd__lt=tot):
        lokaal = timezone.localtime(a.datum_tijd)
        per_dag[lokaal.date()].append({
            "soort": "activiteit", "uur": f"{lokaal:%H:%M}", "tekst": a.titel,
            "url": reverse("activiteit_edit", args=[a.pk]),
        })
    for lijst in per_dag.values():
        lijst.sort(key=lambda i: i["uur"])
    return per_dag


def agenda(request, jaar=None, maand=None):
    vandaag = timezone.localdate()
    jaar, maand = jaar or vandaag.year, maand or vandaag.month
    if not (1 <= maand <= 12 and 1900 < jaar < 2200):
        return redirect("agenda")
    weken = calendar.Calendar(firstweekday=0).monthdatescalendar(jaar, maand)
    per_dag = _agenda_items(weken[0][0], weken[-1][-1])
    raster = [
        [{"datum": d, "buiten": d.month != maand, "vandaag": d == vandaag, "items": per_dag.get(d, [])} for d in week]
        for week in weken
    ]
    vorige = date(jaar, maand, 1) - timedelta(days=1)
    volgende = date(jaar, maand, 28) + timedelta(days=4)
    return render(request, "sponsors/agenda.html", {
        "raster": raster, "jaar": jaar, "maand_naam": MAANDEN[maand],
        "vorige": (vorige.year, vorige.month), "volgende": (volgende.year, volgende.month),
        "dagen": ["ma", "di", "wo", "do", "vr", "za", "zo"],
    })


def _ics_tekst(tekst):
    return (tekst or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\r", "").replace("\n", "\\n")


def agenda_ics(request):
    """Download alle geplande contactmomenten, opvolgingen en activiteiten als .ics
    (te importeren in Google Agenda, Outlook of Apple Agenda)."""
    nu = timezone.now()
    stempel = nu.strftime("%Y%m%dT%H%M%SZ")
    regels = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Huyse Nestelt VZW//CRM//NL", "CALSCALE:GREGORIAN"]

    def event(uid, begin, eind, titel, beschrijving=""):
        regels.extend([
            "BEGIN:VEVENT", f"UID:{uid}@huysenestelt-crm", f"DTSTAMP:{stempel}",
            f"DTSTART:{begin.astimezone(dt_timezone.utc):%Y%m%dT%H%M%SZ}",
            f"DTEND:{eind.astimezone(dt_timezone.utc):%Y%m%dT%H%M%SZ}",
            f"SUMMARY:{_ics_tekst(titel)}", f"DESCRIPTION:{_ics_tekst(beschrijving)}", "END:VEVENT",
        ])

    for cm in Contactmoment.objects.filter(status="gepland", datum_tijd__gte=nu - timedelta(days=1)).select_related("sponsor"):
        event(f"cm{cm.pk}", cm.datum_tijd, cm.datum_tijd + timedelta(hours=1),
              f"{cm.get_wijze_display()}: {cm.sponsor.naam} – {cm.onderwerp}", cm.notities)
    for a in Activiteit.objects.filter(datum_tijd__gte=nu - timedelta(days=1)):
        event(f"act{a.pk}", a.datum_tijd, a.datum_tijd + timedelta(hours=2), a.titel, a.omschrijving)
    tz = timezone.get_current_timezone()
    for cm in Contactmoment.objects.filter(opvolging_op__gte=timezone.localdate()).select_related("sponsor"):
        dag = timezone.make_aware(datetime.combine(cm.opvolging_op, datetime.min.time().replace(hour=9)), tz)
        event(f"opv{cm.pk}", dag, dag + timedelta(minutes=30), f"Opvolgen: {cm.sponsor.naam}", cm.onderwerp)

    regels.append("END:VCALENDAR")
    antwoord = HttpResponse("\r\n".join(regels) + "\r\n", content_type="text/calendar; charset=utf-8")
    antwoord["Content-Disposition"] = 'attachment; filename="huyse-nestelt-agenda.ics"'
    return antwoord


# --------------------------------------------------------------------------- e-mail
def _getal(waarde):
    try:
        return int(waarde)
    except (TypeError, ValueError):
        return None


def email_nieuw(request):
    """Eén of meerdere sponsors mailen op basis van een sjabloon (voorbeeld → verzenden)."""
    kan_verzenden = settings.EMAIL_ACTIEF or settings.EMAIL_TESTMODUS
    bijdrage_pk = _getal(request.POST.get("bijdrage") or request.GET.get("bijdrage"))
    bijdrage = get_object_or_404(Bijdrage, pk=bijdrage_pk) if bijdrage_pk else None
    initial = {}
    sponsor_pk = _getal(request.GET.get("sponsor"))
    if sponsor_pk:
        initial["sponsors"] = [sponsor_pk]
    if bijdrage:
        initial["sponsors"] = [bijdrage.sponsor_id]
        sjabloon = EmailTemplate.objects.filter(naam__icontains="bedank").first()
        if sjabloon:
            initial["sjabloon"] = sjabloon.pk
        if bijdrage.activiteit_id:
            initial["activiteit"] = bijdrage.activiteit_id

    form = EmailVerzendForm(request.POST or None, initial=initial)
    voorbeeld = None
    if request.method == "POST" and form.is_valid():
        sjabloon = form.cleaned_data["sjabloon"]
        activiteit = form.cleaned_data["activiteit"]
        sponsors = list(form.cleaned_data["sponsors"])

        def bijdrage_voor(s):
            return bijdrage if bijdrage and bijdrage.sponsor_id == s.pk else None

        berichten = [(s, *mailing.stel_samen(sjabloon, s, activiteit, bijdrage_voor(s))) for s in sponsors]
        if request.POST.get("actie") == "verzenden":
            if not kan_verzenden:
                messages.error(request, "Er is geen mailserver ingesteld; er werd niets verzonden.")
            else:
                # Eén verbinding voor alle mails: sneller, en een onbereikbare mailserver
                # wordt meteen gemeld in plaats van per mail te blijven wachten.
                verbinding = get_connection(fail_silently=False)
                try:
                    verbinding.open()
                except Exception as exc:
                    messages.error(request, f"Kon geen verbinding maken met de mailserver: {exc}")
                else:
                    gelukt, mislukt = 0, []
                    try:
                        for s, onderwerp, inhoud in berichten:
                            ok, fout = mailing.verstuur(
                                s, onderwerp, inhoud, bijdrage=bijdrage_voor(s), verbinding=verbinding
                            )
                            if ok:
                                gelukt += 1
                            else:
                                mislukt.append(f"{s.naam}: {fout}")
                    finally:
                        verbinding.close()
                    if gelukt:
                        messages.success(request, f"{gelukt} e-mail(s) verzonden.")
                    for m in mislukt:
                        messages.error(request, f"Niet verzonden – {m}")
                    return redirect(sponsors[0].get_absolute_url() if len(sponsors) == 1 else "dashboard")
        voorbeeld = [
            {"sponsor": s, "aan": s.primair_email, "onderwerp": o, "inhoud": i} for s, o, i in berichten
        ]
    return render(request, "sponsors/email_nieuw.html", {
        "form": form, "voorbeeld": voorbeeld, "bijdrage": bijdrage,
        "kan_verzenden": kan_verzenden, "testmodus": settings.EMAIL_TESTMODUS,
    })


class EmailLogList(ListView):
    model = EmailLog
    template_name = "sponsors/email_log.html"
    context_object_name = "mails"
    paginate_by = 50
    queryset = EmailLog.objects.select_related("sponsor")


class TemplateList(ListView):
    model = EmailTemplate
    template_name = "sponsors/template_list.html"
    context_object_name = "sjablonen"


class TemplateCreate(CreateView):
    model = EmailTemplate
    form_class = EmailTemplateForm
    template_name = "sponsors/form.html"
    success_url = reverse_lazy("template_list")
    extra_context = {"titel": "Nieuw e-mailsjabloon", "hulp": "Beschikbare invulvelden: {{ aanspreking }}, {{ sponsor }}, {{ contactpersoon }}, {{ activiteit }}, {{ activiteit_datum }}, {{ activiteit_uur }}, {{ activiteit_locatie }}, {{ activiteit_omschrijving }}, {{ bedrag }}"}


class TemplateUpdate(UpdateView):
    model = EmailTemplate
    form_class = EmailTemplateForm
    template_name = "sponsors/form.html"
    success_url = reverse_lazy("template_list")
    extra_context = TemplateCreate.extra_context | {"titel": "E-mailsjabloon bewerken"}


class TemplateDelete(DeleteView):
    model = EmailTemplate
    template_name = "sponsors/bevestig_verwijder.html"
    success_url = reverse_lazy("template_list")


# --------------------------------------------------------------------------- export
def _csv_cel(waarde):
    """Voorkomt dat Excel een cel als formule uitvoert (CSV-injectie)."""
    waarde = "" if waarde is None else str(waarde)
    return "'" + waarde if waarde[:1] in ("=", "+", "-", "@", "\t", "\r") else waarde


def _csv_antwoord(bestandsnaam):
    r = HttpResponse(content_type="text/csv; charset=utf-8")
    r["Content-Disposition"] = f'attachment; filename="{bestandsnaam}"'
    r.write("\ufeff")  # BOM zodat Excel de accenten goed leest
    return r, csv.writer(r, delimiter=";")


def export_sponsors(request):
    r, w = _csv_antwoord("sponsors.csv")
    w.writerow(["Naam", "Type", "Status", "E-mail", "Telefoon", "Straat", "Postcode", "Gemeente", "Land", "Totaal ontvangen (€)"])
    for s in Sponsor.objects.all():
        w.writerow([_csv_cel(x) for x in (s.naam, s.get_type_display(), s.get_status_display(), s.email, s.telefoon,
                                           s.straat, s.postcode, s.gemeente, s.land, s.totaal_opbrengst)])
    return r


def export_bijdragen(request):
    r, w = _csv_antwoord("bijdragen.csv")
    w.writerow(["Datum", "Sponsor", "Soort", "Bedrag (€)", "Omschrijving", "Activiteit", "Ontvangen", "Bedankt op"])
    for b in Bijdrage.objects.select_related("sponsor", "activiteit"):
        w.writerow([_csv_cel(x) for x in (b.datum, b.sponsor.naam, b.get_soort_display(), b.bedrag, b.omschrijving,
                                           b.activiteit or "", "ja" if b.ontvangen else "nee", b.bedankt_op or "")])
    return r


def export_contactmomenten(request):
    r, w = _csv_antwoord("contactmomenten.csv")
    w.writerow(["Datum", "Sponsor", "Wijze", "Status", "Onderwerp", "Notities", "Opvolgen op"])
    for c in Contactmoment.objects.select_related("sponsor"):
        w.writerow([_csv_cel(x) for x in (timezone.localtime(c.datum_tijd).strftime("%d/%m/%Y %H:%M"), c.sponsor.naam,
                                           c.get_wijze_display(), c.get_status_display(), c.onderwerp, c.notities,
                                           c.opvolging_op or "")])
    return r
