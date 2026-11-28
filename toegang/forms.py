from django import forms


class InlogForm(forms.Form):
    wachtwoord = forms.CharField(
        label="Wachtwoord",
        max_length=200,
        widget=forms.PasswordInput(attrs={"autofocus": True, "autocomplete": "current-password", "class": "veld"}),
    )
