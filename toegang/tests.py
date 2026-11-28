import os
from datetime import timedelta
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from config import settings as crm_settings

from .models import InlogPoging, IpStatus

WACHTWOORD = "een-lang-geheim-wachtwoord"


@override_settings(CRM_PASSWORD=WACHTWOORD, CRM_TESTWACHTWOORD="", MAX_LOGIN_ATTEMPTS=3, LOCKOUT_MINUTES=60, CLIENT_IP_HEADER="")
class ToegangTests(TestCase):
    def login(self, wachtwoord=WACHTWOORD, client=None, **extra):
        return (client or self.client).post("/inloggen/", {"wachtwoord": wachtwoord}, **extra)

    def test_loginpagina_vraagt_alleen_het_wachtwoord(self):
        r = self.client.get("/inloggen/")
        self.assertContains(r, 'name="wachtwoord"')
        self.assertNotContains(r, 'name="naam"')

    def test_alles_vereist_wachtwoord(self):
        for url in ["/", "/sponsors/", "/agenda/", "/beveiliging/", "/export/sponsors.csv", "/agenda.ics"]:
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertEqual(r.status_code, 302)
                self.assertTrue(r["Location"].startswith("/inloggen/"))

    def test_health_en_robots_zonder_wachtwoord(self):
        self.assertContains(self.client.get("/health/"), "ok")
        self.assertContains(self.client.get("/robots.txt"), "Disallow: /")

    def test_juist_wachtwoord(self):
        r = self.login()
        self.assertEqual(r["Location"], "/")
        self.assertContains(self.client.get("/"), "Uitloggen")
        self.assertEqual(InlogPoging.objects.get().resultaat, "gelukt")

    def test_drie_fouten_blokkeren_het_ip(self):
        self.assertContains(self.login("fout-1"), "Nog 2 pogingen")
        self.assertContains(self.login("fout-2"), "Nog 1 poging ")
        self.assertContains(self.login("fout-3"), "geblokkeerd tot", status_code=429)
        # ook het juiste wachtwoord wordt nu geweigerd, zonder het te controleren
        self.assertEqual(self.login().status_code, 429)
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get("/inloggen/").status_code, 429)
        self.assertEqual(InlogPoging.objects.filter(resultaat="mislukt").count(), 3)
        self.assertEqual(InlogPoging.objects.filter(resultaat="geblokkeerd").count(), 1)

    def test_ander_ip_blijft_toegelaten(self):
        for _ in range(3):
            self.login("fout")
        self.assertEqual(self.login(REMOTE_ADDR="10.0.0.2").status_code, 302)

    def test_blokkering_vervalt(self):
        for _ in range(3):
            self.login("fout")
        IpStatus.objects.update(geblokkeerd_tot=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.login().status_code, 302)

    def test_oude_fouten_vervallen(self):
        self.login("fout")
        self.login("fout")
        IpStatus.objects.update(laatste_poging=timezone.now() - timedelta(minutes=61))
        self.assertContains(self.login("fout"), "Nog 2 pogingen")

    def test_gelukte_login_zet_teller_terug(self):
        self.login("fout")
        self.login("fout")
        self.login()
        self.client.post("/uitloggen/")
        self.assertContains(self.login("fout"), "Nog 2 pogingen")

    def test_uitloggen(self):
        self.login()
        self.client.post("/uitloggen/")
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_nieuw_wachtwoord_logt_iedereen_uit(self):
        self.login()
        with self.settings(CRM_PASSWORD="een-ander-wachtwoord-123"):
            self.assertEqual(self.client.get("/").status_code, 302)

    def test_zonder_ingesteld_wachtwoord_geen_toegang(self):
        with self.settings(CRM_PASSWORD="", CRM_TESTWACHTWOORD=""):
            self.assertContains(self.client.get("/inloggen/"), "CRM_PASSWORD")
            self.login("")
            self.login("iets")
            self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(InlogPoging.objects.count(), 0)

    def test_geen_open_redirect(self):
        r = self.client.post("/inloggen/?next=https://kwaad.example/", {"wachtwoord": WACHTWOORD})
        self.assertEqual(r["Location"], "/")

    def test_doorsturen_naar_gevraagde_pagina(self):
        r = self.client.post("/inloggen/", {"wachtwoord": WACHTWOORD, "next": "/agenda/"})
        self.assertEqual(r["Location"], "/agenda/")

    @override_settings(CLIENT_IP_HEADER="X-Real-IP")
    def test_ip_uit_header_van_railway(self):
        for _ in range(3):
            self.login("fout", HTTP_X_REAL_IP="203.0.113.5", REMOTE_ADDR="100.64.0.7")
        # hetzelfde bezoekers-IP blijft geblokkeerd, ook via een andere proxyverbinding
        self.assertEqual(self.login(HTTP_X_REAL_IP="203.0.113.5", REMOTE_ADDR="100.64.0.9").status_code, 429)
        # een andere bezoeker achter dezelfde proxy niet
        self.assertEqual(self.login(HTTP_X_REAL_IP="198.51.100.7", REMOTE_ADDR="100.64.0.7").status_code, 302)

    def test_deblokkeren_door_collega(self):
        for _ in range(3):
            self.login("fout")
        collega = self.client_class()
        self.login(client=collega, REMOTE_ADDR="10.0.0.2")
        status = IpStatus.objects.get(ip="127.0.0.1")
        self.assertContains(collega.get("/beveiliging/"), "127.0.0.1")
        collega.post(f"/beveiliging/deblokkeer/{status.pk}/")
        self.assertEqual(self.login().status_code, 302)

    def test_journaal_wordt_opgeruimd(self):
        oud = InlogPoging.objects.create(ip="10.9.9.9", resultaat="mislukt")
        InlogPoging.objects.filter(pk=oud.pk).update(tijdstip=timezone.now() - timedelta(days=91))
        self.login()
        self.assertFalse(InlogPoging.objects.filter(pk=oud.pk).exists())

    @override_settings(DATABASE_PROBLEEM="DATABASE_URL is onvolledig.")
    def test_healthcheck_faalt_bij_databaseprobleem(self):
        # zo zet Railway een kapotte versie nooit online
        self.assertEqual(self.client.get("/health/").status_code, 503)


class DatabaseInstellingTests(SimpleTestCase):
    def probleem(self, url, **extra):
        with mock.patch.dict(os.environ, {"DATABASE_URL": url, **extra}):
            return crm_settings._database_config()

    def test_juiste_verwijzing(self):
        config, probleem = self.probleem("postgresql://postgres:geheim@postgres.railway.internal:5432/railway")
        self.assertEqual(probleem, "")
        self.assertEqual(config["NAME"], "railway")

    def test_gekopieerde_postgres_tekst(self):
        # Wat Railway invult als de tekst van de Postgres-service in de CRM-service geplakt wordt
        config, probleem = self.probleem("postgresql://:@web.railway.internal:5432/", RAILWAY_PRIVATE_DOMAIN="web.railway.internal")
        self.assertIn("onvolledig", probleem)
        self.assertIn("CRM-service zelf", probleem)

    def test_niet_ingevulde_verwijzing(self):
        self.assertIn("verwijzing", self.probleem("${{Postgres.DATABASE_URL}}")[1])

    def test_onzin(self):
        self.assertIn("geen geldig", self.probleem("uJvAT5vM02KaxdmKYo3ovb34t")[1])

    def test_geen_database_url_lokaal(self):
        self.assertEqual(self.probleem("")[1], "")

    def test_lege_database_url_op_railway_is_een_fout(self):
        # bv. na het hernoemen van de database-service: nooit stil op een tijdelijke database draaien
        with mock.patch.object(crm_settings, "OP_RAILWAY", True):
            self.assertIn("ontbreekt", self.probleem("")[1])

    @override_settings(DATABASE_PROBLEEM="DATABASE_URL is onvolledig.")
    def test_controle_stopt_het_starten(self):
        uitvoer = StringIO()
        with self.assertRaises(CommandError):
            call_command("controleer_configuratie", stdout=StringIO(), stderr=uitvoer)
        self.assertIn("Add Reference", uitvoer.getvalue())

    def test_controle_in_orde(self):
        uitvoer = StringIO()
        call_command("controleer_configuratie", stdout=uitvoer, stderr=StringIO())
        self.assertIn("in orde", uitvoer.getvalue())
