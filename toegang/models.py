from django.db import models


class IpStatus(models.Model):
    """Teller van mislukte inlogpogingen per IP-adres."""

    ip = models.GenericIPAddressField("IP-adres", unique=True)
    mislukt = models.PositiveIntegerField("Mislukte pogingen", default=0)
    laatste_poging = models.DateTimeField(null=True, blank=True)
    geblokkeerd_tot = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = "IP-status"
        verbose_name_plural = "IP-statussen"

    def __str__(self):
        return self.ip


class InlogPoging(models.Model):
    """Journaal van alle inlogpogingen (wordt na 90 dagen automatisch gewist)."""

    class Resultaat(models.TextChoices):
        GELUKT = "gelukt", "Gelukt"
        MISLUKT = "mislukt", "Verkeerd wachtwoord"
        GEBLOKKEERD = "geblokkeerd", "Geweigerd (IP geblokkeerd)"

    tijdstip = models.DateTimeField(auto_now_add=True, db_index=True)
    ip = models.GenericIPAddressField("IP-adres")
    resultaat = models.CharField(max_length=20, choices=Resultaat.choices)
    naam = models.CharField(max_length=60, blank=True)
    browser = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-tijdstip"]
        verbose_name = "inlogpoging"
        verbose_name_plural = "inlogpogingen"

    def __str__(self):
        return f"{self.ip} – {self.get_resultaat_display()}"
