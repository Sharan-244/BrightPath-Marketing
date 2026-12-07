from decimal import Decimal

from django import forms

from campaigns.models import Campaign
from core.validators import validate_safe_http_url


class CampaignForm(forms.ModelForm):
    """Create or update a marketing campaign with validated dates and budget."""

    class Meta:
        model = Campaign
        fields = [
            "name",
            "objective",
            "channel",
            "status",
            "target_audience",
            "start_date",
            "end_date",
            "budget",
            "call_to_action",
            "landing_page_url",
            "notes",
        ]
        labels = {
            "name": "Campaign name",
            "objective": "Primary objective",
            "channel": "Marketing channel",
            "status": "Campaign status",
            "target_audience": "Target audience (optional)",
            "start_date": "Start date",
            "end_date": "End date (optional)",
            "budget": "Planned budget (optional)",
            "call_to_action": "Call to action (optional)",
            "landing_page_url": "Landing page URL (optional)",
            "notes": "Campaign notes",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Spring Weekend Open House"}
            ),
            "objective": forms.Select(attrs={"class": "form-select"}),
            "channel": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "target_audience": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Neighborhood families and repeat buyers"}
            ),
            "start_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "end_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "budget": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "call_to_action": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Reserve your spot online"}
            ),
            "landing_page_url": forms.URLInput(
                attrs={"class": "form-control", "placeholder": "https://example.com/offer"}
            ),
            "notes": forms.Textarea(
                attrs={"class": "form-control", "rows": 3}
            ),
        }

    def clean_budget(self):
        budget = self.cleaned_data.get("budget")
        if budget is not None and budget < Decimal("0.00"):
            raise forms.ValidationError("Budget cannot be negative.")
        return budget

    def clean_landing_page_url(self):
        return validate_safe_http_url(self.cleaned_data.get("landing_page_url", ""))

    def clean(self):
        cleaned = super().clean()
        start_date = cleaned.get("start_date")
        end_date = cleaned.get("end_date")
        if start_date and end_date and end_date < start_date:
            self.add_error(
                "end_date",
                "End date cannot be earlier than the start date.",
            )
        return cleaned
