from django import forms
from django.utils import timezone

from .models import (
    Activiteit,
    Bijdrage,
    Contactmoment,
    Contactpersoon,
    EmailTemplate,
    Sponsor,
)


class StijlMixin:
    """Voegt CSS-klassen toe aan alle velden."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for veld in self.fields.values():
            w = veld.widget
            if isinstance(w, (forms.CheckboxInput, forms.CheckboxSelectMultiple, forms.RadioSelect)):
                continue
            w.attrs.setdefault("class", "veld")


class SponsorForm(StijlMixin, forms.ModelForm):
    class Meta:
        model = Sponsor
        fields = [
            "naam", "type", "status", "email", "telefoon", "website",
            "straat", "postcode", "gemeente", "land", "btw_nummer", "notities",
        ]
        widgets = {"notities": forms.Textarea(attrs={"rows": 4})}


class ContactpersoonForm(StijlMixin, forms.ModelForm):
    class Meta:
        model = Contactpersoon
        exclude = ["sponsor"]
        widgets = {"notities": forms.Textarea(attrs={"rows": 3})}


class DatumTijdInput(forms.DateTimeInput):
    input_type = "datetime-local"

    def __init__(self, **kwargs):
        super().__init__(format="%Y-%m-%dT%H:%M", **kwargs)


class ContactmomentForm(StijlMixin, forms.ModelForm):
    datum_tijd = forms.DateTimeField(
        label="Datum en uur",
        widget=DatumTijdInput(),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
    )

    class Meta:
        model = Contactmoment
        fields = ["datum_tijd", "wijze", "status", "contactpersoon", "onderwerp", "notities", "opvolging_op", "medewerker_naam"]
        labels = {"medewerker_naam": "Door (wie had het contact?)"}
        widgets = {
            "notities": forms.Textarea(attrs={"rows": 4}),
            "opvolging_op": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, sponsor=None, **kwargs):
        super().__init__(*args, **kwargs)
        if sponsor is not None:
            self.fields["contactpersoon"].queryset = sponsor.contactpersonen.all()
        if not self.instance.pk:
            self.initial["datum_tijd"] = timezone.localtime().replace(second=0, microsecond=0)


class BijdrageForm(StijlMixin, forms.ModelForm):
    class Meta:
        model = Bijdrage
        exclude = ["sponsor"]
        widgets = {
            "datum": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "bedankt_op": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }


class ActiviteitForm(StijlMixin, forms.ModelForm):
    datum_tijd = forms.DateTimeField(
        label="Datum en uur",
        widget=DatumTijdInput(),
        input_formats=["%Y-%m-%dT%H:%M", "%Y-%m-%dT%H:%M:%S"],
    )

    class Meta:
        model = Activiteit
        fields = ["titel", "datum_tijd", "locatie", "omschrijving"]
        widgets = {"omschrijving": forms.Textarea(attrs={"rows": 5})}


class EmailTemplateForm(StijlMixin, forms.ModelForm):
    class Meta:
        model = EmailTemplate
        fields = ["naam", "onderwerp", "inhoud"]
        widgets = {"inhoud": forms.Textarea(attrs={"rows": 14})}


class EmailVerzendForm(StijlMixin, forms.Form):
    sponsors = forms.ModelMultipleChoiceField(
        queryset=Sponsor.objects.all(), widget=forms.CheckboxSelectMultiple, label="Ontvangers"
    )
    sjabloon = forms.ModelChoiceField(queryset=EmailTemplate.objects.all(), label="Sjabloon")
    activiteit = forms.ModelChoiceField(
        queryset=Activiteit.objects.all(), required=False, label="Activiteit (optioneel)"
    )
