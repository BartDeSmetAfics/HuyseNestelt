"""Vult de database met fictieve voorbeelddata om het CRM uit te proberen."""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from sponsors.models import Activiteit, Bijdrage, Contactmoment, Contactpersoon, Sponsor


class Command(BaseCommand):
    help = "Voegt fictieve demo-sponsors toe (alleen gebruiken om uit te proberen)."

    def handle(self, *args, **options):
        nu = timezone.now()
        act, _ = Activiteit.objects.get_or_create(
            titel="Zomerfeest (demo)", defaults={"datum_tijd": nu + timedelta(days=30), "locatie": "Huyse Nestelt"}
        )
        data = [
            ("Bakkerij Demo BV", Sponsor.Type.BEDRIJF, Sponsor.Status.ACTIEF, "Els", "Peeters", "els@demo.example"),
            ("Familie Demo", Sponsor.Type.PARTICULIER, Sponsor.Status.PROSPECT, "Jan", "Janssens", "jan@demo.example"),
        ]
        for naam, type_, status, vn, an, mail in data:
            s, nieuw = Sponsor.objects.get_or_create(naam=naam, defaults={"type": type_, "status": status, "email": mail, "gemeente": "Gent"})
            if not nieuw:
                continue
            Contactpersoon.objects.create(sponsor=s, voornaam=vn, achternaam=an, email=mail, primair=True)
            Contactmoment.objects.create(sponsor=s, wijze="telefoon", onderwerp="Kennismaking", datum_tijd=nu - timedelta(days=200))
            Contactmoment.objects.create(sponsor=s, wijze="bezoek", status="gepland", onderwerp="Bezoek plannen",
                                         datum_tijd=nu + timedelta(days=5), opvolging_op=(nu + timedelta(days=12)).date())
            if status == Sponsor.Status.ACTIEF:
                Bijdrage.objects.create(sponsor=s, bedrag=Decimal("500"), omschrijving="Jaarlijkse steun", activiteit=act)
        self.stdout.write(self.style.SUCCESS("Demo-data toegevoegd."))
