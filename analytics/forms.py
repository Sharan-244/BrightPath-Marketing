from decimal import Decimal

from django import forms
from django.utils import timezone

from analytics.models import CampaignMetric
from campaigns.models import Campaign


class CampaignMetricForm(forms.ModelForm):
    """Record a manual performance metric entry for a workspace campaign."""

    class Meta:
        model = CampaignMetric
        fields = [
            "campaign",
            "date",
            "channel",
            "spend",
            "impressions",
            "clicks",
            "visits",
            "leads",
            "conversions",
            "notes",
        ]
        labels = {
            "campaign": "Campaign",
            "date": "Metric date",
            "channel": "Channel",
            "spend": "Recorded spend",
            "impressions": "Recorded impressions / views",
            "clicks": "Recorded clicks",
            "visits": "Recorded visits",
            "leads": "Recorded leads / inquiries",
            "conversions": "Recorded conversions / sales",
            "notes": "Source note (optional)",
        }
        widgets = {
            "campaign": forms.Select(attrs={"class": "form-select"}),
            "date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
            "channel": forms.Select(attrs={"class": "form-select"}),
            "spend": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "impressions": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "clicks": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "visits": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "leads": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "conversions": forms.NumberInput(attrs={"class": "form-control", "min": "0"}),
            "notes": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Logged from Meta Ads summary"}
            ),
        }

    def __init__(self, *args, workspace=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace
        if not self.instance.pk and "date" not in self.initial:
            self.initial["date"] = timezone.localdate().isoformat()
        if workspace is not None:
            self.fields["campaign"].queryset = Campaign.objects.filter(
                workspace=workspace, is_demo=False
            ).order_by("-updated_at")
        else:
            self.fields["campaign"].queryset = Campaign.objects.none()

    def clean_spend(self):
        spend = self.cleaned_data.get("spend")
        if spend is not None and spend < Decimal("0.00"):
            raise forms.ValidationError("Spend cannot be negative.")
        return spend

    def clean_campaign(self):
        campaign = self.cleaned_data.get("campaign")
        if self.workspace and campaign and campaign.workspace_id != self.workspace.id:
            raise forms.ValidationError("Selected campaign does not belong to your workspace.")
        return campaign


class MetricCSVImportForm(forms.Form):
    """Upload a UTF-8 CSV file of campaign performance metrics."""

    csv_file = forms.FileField(
        label="Metrics CSV file (max 1 MB)",
        help_text=(
            "Required columns: campaign_name, date (YYYY-MM-DD), channel, spend, "
            "impressions, clicks, visits, leads, conversions."
        ),
        widget=forms.FileInput(attrs={"class": "form-control", "accept": ".csv,text/csv"}),
    )

    def clean_csv_file(self):
        file_obj = self.cleaned_data.get("csv_file")
        if not file_obj:
            return file_obj
        if file_obj.size > 1024 * 1024:
            raise forms.ValidationError("CSV file must be 1 MB or smaller.")
        if not file_obj.name.lower().endswith(".csv"):
            raise forms.ValidationError("Please upload a .csv file.")
        return file_obj
