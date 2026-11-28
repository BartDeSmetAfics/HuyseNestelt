import time

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.core.management.base import BaseCommand, CommandError
from django.db import connections
from django.db.utils import OperationalError


class Command(BaseCommand):
    help = "Wacht tot de database bereikbaar is (handig vlak na het starten op Railway)."

    def add_arguments(self, parser):
        parser.add_argument("--seconden", type=int, default=60)

    def handle(self, *args, **opties):
        verbinding = connections["default"]
        einde = time.monotonic() + opties["seconden"]
        while True:
            try:
                verbinding.ensure_connection()
                return
            except ImproperlyConfigured as fout:
                raise CommandError(f"De database is verkeerd ingesteld ({fout}). {settings.DATABASE_HINT}")
            except OperationalError as fout:
                if time.monotonic() > einde:
                    raise CommandError(f"Database niet bereikbaar: {fout}")
                self.stderr.write(f"Database nog niet bereikbaar ({fout}); nieuwe poging over 2 seconden…")
                verbinding.close()
                time.sleep(2)
