from django import forms


class InlogForm(forms.Form):
    wachtwoord = forms.CharField(
        label="Wachtwoord",
        max_length=200,
        widget=forms.PasswordInput(attrs={"autofocus": True, "autocomplete": "current-password", "class": "veld"}),
    )
    naam = forms.CharField(
        label="Je voornaam (optioneel)",
        max_length=60,
        required=False,
        widget=forms.TextInput(attrs={"autocomplete": "given-name", "class": "veld"}),
        help_text="Zo zien je collega's wie een contactmoment of e-mail registreerde.",
    )
