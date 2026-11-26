from django.db import migrations

SJABLONEN = [
    (
        "Bedankt voor uw sponsoring",
        "Dank u wel voor uw steun aan Huyse Nestelt",
        """{{ aanspreking }},

Namens heel Huyse Nestelt VZW willen we u hartelijk bedanken voor uw bijdrage van € {{ bedrag }}. Dankzij sponsors zoals {{ sponsor }} kunnen we onze gasten een warme en onvergetelijke ervaring bieden.

We houden u graag op de hoogte van wat we met uw steun realiseren. Aarzel zeker niet om ons te contacteren als u vragen hebt of eens langs wilt komen.

Met vriendelijke groeten,
Huyse Nestelt VZW
""",
    ),
    (
        "Aankondiging activiteit",
        "Uitnodiging: {{ activiteit }} op {{ activiteit_datum }}",
        """{{ aanspreking }},

Graag nodigen we u uit voor onze volgende activiteit: {{ activiteit }}.

Wanneer: {{ activiteit_datum }} om {{ activiteit_uur }}
Waar: {{ activiteit_locatie }}

{{ activiteit_omschrijving }}

We hopen u daar te mogen verwelkomen. Laat ons gerust weten of u erbij kunt zijn.

Met vriendelijke groeten,
Huyse Nestelt VZW
""",
    ),
    (
        "Vraag naar sponsoring",
        "Samen maken we Huyse Nestelt mogelijk",
        """{{ aanspreking }},

Huyse Nestelt VZW zoekt partners die ons werk willen ondersteunen. Graag stellen we u persoonlijk voor wat we doen en hoe {{ sponsor }} een verschil kan maken.

Mogen we binnenkort eens langskomen of telefoneren?

Met vriendelijke groeten,
Huyse Nestelt VZW
""",
    ),
]


def toevoegen(apps, schema_editor):
    EmailTemplate = apps.get_model("sponsors", "EmailTemplate")
    for naam, onderwerp, inhoud in SJABLONEN:
        EmailTemplate.objects.get_or_create(naam=naam, defaults={"onderwerp": onderwerp, "inhoud": inhoud})


class Migration(migrations.Migration):
    dependencies = [("sponsors", "0001_initial")]
    operations = [migrations.RunPython(toevoegen, migrations.RunPython.noop)]
