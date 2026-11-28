"""Wie een contactmoment of e-mail registreerde, wordt nu als naam bewaard
(er zijn geen gebruikersaccounts meer, wel één gedeeld wachtwoord)."""
from django.db import migrations, models


def kopieer_namen(apps, schema_editor):
    Contactmoment = apps.get_model("sponsors", "Contactmoment")
    EmailLog = apps.get_model("sponsors", "EmailLog")
    for cm in Contactmoment.objects.exclude(medewerker=None).select_related("medewerker"):
        cm.medewerker_naam = cm.medewerker.username[:100]
        cm.save(update_fields=["medewerker_naam"])
    for mail in EmailLog.objects.exclude(verzonden_door=None).select_related("verzonden_door"):
        mail.verzonden_door_naam = mail.verzonden_door.username[:100]
        mail.save(update_fields=["verzonden_door_naam"])


class Migration(migrations.Migration):
    dependencies = [("sponsors", "0002_standaard_sjablonen")]

    operations = [
        migrations.AddField(
            model_name="contactmoment",
            name="medewerker_naam",
            field=models.CharField(blank=True, max_length=100, verbose_name="Door"),
        ),
        migrations.AddField(
            model_name="emaillog",
            name="verzonden_door_naam",
            field=models.CharField(blank=True, max_length=100, verbose_name="Verzonden door"),
        ),
        migrations.RunPython(kopieer_namen, migrations.RunPython.noop),
        migrations.RemoveField(model_name="contactmoment", name="medewerker"),
        migrations.RemoveField(model_name="emaillog", name="verzonden_door"),
    ]
