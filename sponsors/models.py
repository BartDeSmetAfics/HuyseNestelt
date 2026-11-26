from decimal import Decimal

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Sponsor(models.Model):
    class Type(models.TextChoices):
        BEDRIJF = "bedrijf", "Bedrijf"
        PARTICULIER = "particulier", "Particulier"
        ORGANISATIE = "organisatie", "Organisatie / club / stichting"

    class Status(models.TextChoices):
        PROSPECT = "prospect", "Prospect"
        ACTIEF = "actief", "Actieve sponsor"
        INACTIEF = "inactief", "Niet (meer) actief"

    naam = models.CharField("Naam", max_length=200)
    type = models.CharField(max_length=20, choices=Type.choices, default=Type.BEDRIJF)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PROSPECT)
    email = models.EmailField("E-mail", blank=True)
    telefoon = models.CharField(max_length=50, blank=True)
    website = models.URLField(blank=True)
    straat = models.CharField("Straat en nummer", max_length=200, blank=True)
    postcode = models.CharField(max_length=20, blank=True)
    gemeente = models.CharField(max_length=100, blank=True)
    land = models.CharField(max_length=100, default="België", blank=True)
    btw_nummer = models.CharField("BTW-/ondernemingsnummer", max_length=30, blank=True)
    notities = models.TextField(blank=True)
    aangemaakt = models.DateTimeField(auto_now_add=True)
    gewijzigd = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["naam"]
        verbose_name = "sponsor"
        verbose_name_plural = "sponsors"

    def __str__(self):
        return self.naam

    def get_absolute_url(self):
        return reverse("sponsor_detail", args=[self.pk])

    @property
    def totaal_opbrengst(self):
        return self.bijdragen.filter(ontvangen=True).aggregate(t=models.Sum("bedrag"))["t"] or Decimal("0")

    @property
    def laatste_contact(self):
        return (
            self.contactmomenten.filter(status=Contactmoment.Status.AFGEROND)
            .order_by("-datum_tijd")
            .first()
        )

    @property
    def primair_email(self):
        """Eerst het e-mailadres van de primaire contactpersoon, anders dat van de sponsor."""
        cp = self.contactpersonen.filter(primair=True).exclude(email="").first()
        return cp.email if cp else self.email


class Contactpersoon(models.Model):
    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="contactpersonen")
    voornaam = models.CharField(max_length=100)
    achternaam = models.CharField(max_length=100, blank=True)
    functie = models.CharField(max_length=100, blank=True)
    email = models.EmailField("E-mail", blank=True)
    telefoon = models.CharField(max_length=50, blank=True)
    primair = models.BooleanField("Primaire contactpersoon", default=False)
    notities = models.TextField(blank=True)

    class Meta:
        ordering = ["-primair", "achternaam", "voornaam"]
        verbose_name = "contactpersoon"
        verbose_name_plural = "contactpersonen"

    def __str__(self):
        return f"{self.voornaam} {self.achternaam}".strip()

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.primair:  # maximaal één primaire contactpersoon per sponsor
            self.sponsor.contactpersonen.exclude(pk=self.pk).update(primair=False)


class Activiteit(models.Model):
    """Een activiteit van de vzw (event, opendeurdag, ...) waarvoor sponsors uitgenodigd worden."""

    titel = models.CharField(max_length=200)
    datum_tijd = models.DateTimeField("Datum en uur")
    locatie = models.CharField(max_length=200, blank=True)
    omschrijving = models.TextField(blank=True)

    class Meta:
        ordering = ["datum_tijd"]
        verbose_name = "activiteit"
        verbose_name_plural = "activiteiten"

    def __str__(self):
        return f"{self.titel} ({timezone.localtime(self.datum_tijd):%d/%m/%Y})"


class Contactmoment(models.Model):
    class Wijze(models.TextChoices):
        TELEFOON = "telefoon", "Telefoon"
        EMAIL = "email", "E-mail"
        BEZOEK = "bezoek", "Bezoek"
        BRIEF = "brief", "Brief"
        EVENT = "event", "Op een activiteit"
        ANDERS = "anders", "Anders"

    class Status(models.TextChoices):
        GEPLAND = "gepland", "Gepland"
        AFGEROND = "afgerond", "Afgerond"

    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="contactmomenten")
    contactpersoon = models.ForeignKey(
        Contactpersoon, on_delete=models.SET_NULL, null=True, blank=True, related_name="contactmomenten"
    )
    datum_tijd = models.DateTimeField("Datum en uur", default=timezone.now)
    wijze = models.CharField("Wijze van contact", max_length=20, choices=Wijze.choices, default=Wijze.TELEFOON)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AFGEROND)
    onderwerp = models.CharField(max_length=200)
    notities = models.TextField(blank=True)
    opvolging_op = models.DateField("Opvolgen op", null=True, blank=True)
    medewerker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-datum_tijd"]
        verbose_name = "contactmoment"
        verbose_name_plural = "contactmomenten"

    def __str__(self):
        return f"{self.get_wijze_display()} met {self.sponsor} op {timezone.localtime(self.datum_tijd):%d/%m/%Y}"

    def get_absolute_url(self):
        return reverse("sponsor_detail", args=[self.sponsor_id])


class Bijdrage(models.Model):
    class Soort(models.TextChoices):
        GELD = "geld", "Financiële bijdrage"
        NATURA = "natura", "Bijdrage in natura"
        ADVERTENTIE = "advertentie", "Advertentie / zichtbaarheid"
        ANDERS = "anders", "Anders"

    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="bijdragen")
    datum = models.DateField(default=timezone.localdate)
    bedrag = models.DecimalField("Bedrag (€)", max_digits=10, decimal_places=2)
    soort = models.CharField(max_length=20, choices=Soort.choices, default=Soort.GELD)
    omschrijving = models.CharField(max_length=200, blank=True)
    activiteit = models.ForeignKey(
        Activiteit, on_delete=models.SET_NULL, null=True, blank=True, related_name="bijdragen"
    )
    ontvangen = models.BooleanField("Ontvangen", default=True)
    bedankt_op = models.DateField("Bedankt op", null=True, blank=True)

    class Meta:
        ordering = ["-datum"]
        verbose_name = "bijdrage"
        verbose_name_plural = "bijdragen"

    def __str__(self):
        return f"€ {self.bedrag} van {self.sponsor} ({self.datum:%d/%m/%Y})"

    def get_absolute_url(self):
        return reverse("sponsor_detail", args=[self.sponsor_id])


class EmailTemplate(models.Model):
    """Herbruikbare e-mail. Gebruik {{ sponsor }}, {{ contactpersoon }}, {{ aanspreking }},
    {{ activiteit }}, {{ bedrag }} in onderwerp en inhoud."""

    naam = models.CharField(max_length=100, unique=True)
    onderwerp = models.CharField(max_length=200)
    inhoud = models.TextField()

    class Meta:
        ordering = ["naam"]
        verbose_name = "e-mailsjabloon"
        verbose_name_plural = "e-mailsjablonen"

    def __str__(self):
        return self.naam


class EmailLog(models.Model):
    sponsor = models.ForeignKey(Sponsor, on_delete=models.CASCADE, related_name="emails")
    aan = models.EmailField()
    onderwerp = models.CharField(max_length=200)
    inhoud = models.TextField()
    verzonden_op = models.DateTimeField(default=timezone.now)
    gelukt = models.BooleanField(default=True)
    fout = models.TextField(blank=True)
    verzonden_door = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        ordering = ["-verzonden_op"]
        verbose_name = "verzonden e-mail"
        verbose_name_plural = "verzonden e-mails"

    def __str__(self):
        return f"{self.onderwerp} → {self.aan}"
