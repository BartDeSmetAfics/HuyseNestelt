from io import StringIO

from django.core import mail
from django.core.management import call_command
from django.test import TestCase, override_settings

from .models import Contactmoment, EmailLog, EmailTemplate, Sponsor

WACHTWOORD = "een-lang-geheim-wachtwoord"


@override_settings(CRM_PASSWORD=WACHTWOORD, CRM_TESTWACHTWOORD="", CLIENT_IP_HEADER="")
class SponsorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("demo_data", stdout=StringIO())
        cls.sponsor = Sponsor.objects.get(naam="Bakkerij Demo BV")
        cls.bijdrage = cls.sponsor.bijdragen.first()

    def setUp(self):
        self.client.post("/inloggen/", {"wachtwoord": WACHTWOORD})

    def test_alle_paginas_openen(self):
        s, b = self.sponsor, self.bijdrage
        cm = s.contactmomenten.first()
        urls = [
            "/", "/sponsors/", "/sponsors/?q=bakk&status=actief", f"/sponsors/{s.pk}/", f"/sponsors/{s.pk}/bewerken/",
            "/sponsors/nieuw/", f"/sponsors/{s.pk}/contactmoment/nieuw/", f"/sponsors/{s.pk}/contactmoment/nieuw/?gepland=1",
            f"/sponsors/{s.pk}/contactmoment/{cm.pk}/", f"/sponsors/{s.pk}/bijdrage/nieuw/",
            f"/sponsors/{s.pk}/bijdrage/{b.pk}/verwijderen/", f"/sponsors/{s.pk}/contactpersoon/nieuw/",
            "/activiteiten/", "/activiteiten/nieuw/", "/agenda/", "/agenda/2026/12/", "/agenda.ics",
            "/email/nieuw/", f"/email/nieuw/?bijdrage={b.pk}", f"/email/nieuw/?sponsor={s.pk}", "/email/verzonden/",
            "/email/sjablonen/", "/email/sjablonen/nieuw/", "/beveiliging/",
            "/export/sponsors.csv", "/export/bijdragen.csv", "/export/contactmomenten.csv",
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_totaal_in_sponsorlijst_klopt(self):
        # Bakkerij Demo heeft 2 contactmomenten en 1 ontvangen bijdrage van € 500
        for url in ("/sponsors/", "/sponsors/?q=Peeters"):
            with self.subTest(url=url):
                r = self.client.get(url)
                self.assertContains(r, "Bakkerij Demo BV")
                self.assertContains(r, "500,00")
                self.assertNotContains(r, "1000,00")

    def test_ongeldige_parameters_geven_geen_fout(self):
        self.assertEqual(self.client.get("/email/nieuw/?bijdrage=abc&sponsor=xyz").status_code, 200)

    def test_404_pagina(self):
        self.assertContains(self.client.get("/bestaat-niet/"), "Pagina niet gevonden", status_code=404)

    def test_contactmoment_door_is_optioneel(self):
        for onderwerp, door in (("Bezoek met naam", "Els"), ("Bezoek zonder naam", "")):
            r = self.client.post(f"/sponsors/{self.sponsor.pk}/contactmoment/nieuw/", {
                "datum_tijd": "2026-12-01T10:00", "wijze": "bezoek", "status": "gepland",
                "onderwerp": onderwerp, "notities": "", "opvolging_op": "", "medewerker_naam": door,
            })
            self.assertEqual(r.status_code, 302)
            self.assertEqual(Contactmoment.objects.get(onderwerp=onderwerp).medewerker_naam, door)

    def test_bedankmail(self):
        sjabloon = EmailTemplate.objects.get(naam__icontains="bedank")
        data = {"sponsors": [self.sponsor.pk], "sjabloon": sjabloon.pk, "bijdrage": self.bijdrage.pk, "actie": "voorbeeld"}
        self.assertContains(self.client.post("/email/nieuw/", data), "Beste Els")
        data["actie"] = "verzenden"
        self.assertEqual(self.client.post("/email/nieuw/", data).status_code, 302)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("500,00", mail.outbox[0].body)
        self.bijdrage.refresh_from_db()
        self.assertIsNotNone(self.bijdrage.bedankt_op)
        self.assertTrue(EmailLog.objects.get().gelukt)
        self.assertTrue(Contactmoment.objects.filter(wijze="email").exists())

    @override_settings(EMAIL_ACTIEF=False, EMAIL_TESTMODUS=False)
    def test_zonder_mailserver_wordt_niets_verzonden(self):
        sjabloon = EmailTemplate.objects.first()
        r = self.client.post("/email/nieuw/", {"sponsors": [self.sponsor.pk], "sjabloon": sjabloon.pk, "actie": "verzenden"})
        self.assertContains(r, "er werd niets verzonden")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(EmailLog.objects.count(), 0)
