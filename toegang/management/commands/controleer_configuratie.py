from django.conf import settings
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Controleert de instellingen vóór het starten en legt problemen in gewone taal uit."
    requires_system_checks = []

    def handle(self, *args, **opties):
        fouten, waarschuwingen = [], []
        if settings.DATABASE_PROBLEEM:
            fouten.append(f"{settings.DATABASE_PROBLEEM} {settings.DATABASE_HINT}")
        if settings.OP_RAILWAY and not settings.CRM_PASSWORD:
            waarschuwingen.append("CRM_PASSWORD is niet ingesteld: niemand kan inloggen tot die variabele bestaat.")
        if settings.DATA_NIET_PERMANENT and not settings.DATABASE_PROBLEEM:
            waarschuwingen.append(
                "Geen DATABASE_URL: het CRM gebruikt een tijdelijke database die bij elke deploy gewist wordt. "
                + settings.DATABASE_HINT
            )

        for tekst in waarschuwingen:
            self.stderr.write(f"LET OP: {tekst}")
        if fouten:
            for tekst in fouten:
                self.stderr.write(f"FOUT: {tekst}")
            raise CommandError(
                "Het CRM start niet tot dit opgelost is. Met een healthcheck (/health/) blijft de vorige versie online."
            )
        self.stdout.write("Instellingen in orde.")
