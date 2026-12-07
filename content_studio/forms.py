from django import forms

from campaigns.models import Campaign
from catalog.models import Product
from content_studio.models import ContentDraft


class ContentStudioForm(forms.ModelForm):
    """Form for generating, editing, and saving promotional content drafts."""

    class Meta:
        model = ContentDraft
        fields = [
            "title",
            "content_type",
            "campaign",
            "product",
            "topic",
            "audience",
            "tone",
            "key_benefit",
            "call_to_action",
            "keywords",
            "subject_line",
            "body",
        ]
        labels = {
            "title": "Draft title (internal label)",
            "content_type": "Content format",
            "campaign": "Related campaign (optional)",
            "product": "Related product or service (optional)",
            "topic": "Topic or offer headline",
            "audience": "Target audience (optional)",
            "tone": "Writing tone",
            "key_benefit": "Key customer benefit (optional)",
            "call_to_action": "Call to action (optional)",
            "keywords": "Keywords or hashtags (comma-separated, optional)",
            "subject_line": "Email subject / announcement headline (optional)",
            "body": "Draft content",
        }
        widgets = {
            "title": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Weekend Pastry Social Post"}
            ),
            "content_type": forms.Select(attrs={"class": "form-select"}),
            "campaign": forms.Select(attrs={"class": "form-select"}),
            "product": forms.Select(attrs={"class": "form-select"}),
            "topic": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Fresh Sourdough Weekend Pre-Orders"}
            ),
            "audience": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Local coffee lovers"}
            ),
            "tone": forms.Select(attrs={"class": "form-select"}),
            "key_benefit": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Baked fresh every morning with local grain"}
            ),
            "call_to_action": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Reserve your loaf by Friday 4 PM"}
            ),
            "keywords": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. bakery, sourdough, local"}
            ),
            "subject_line": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "data-char-counter": "subject-char-count",
                    "data-recommended-max": "60",
                }
            ),
            "body": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 8,
                    "data-char-counter": "body-char-count",
                    "data-recommended-max": "280",
                    "placeholder": "Write your promotional copy here or click 'Generate Template Draft' to start from a clear template.",
                }
            ),
        }

    def __init__(self, *args, workspace=None, require_body=True, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace
        self.fields["body"].required = require_body
        self.fields["title"].required = require_body
        if workspace is not None:
            self.fields["campaign"].queryset = Campaign.objects.filter(
                workspace=workspace
            ).order_by("-updated_at")
            self.fields["product"].queryset = Product.objects.filter(
                workspace=workspace
            ).order_by("name")
        else:
            self.fields["campaign"].queryset = Campaign.objects.none()
            self.fields["product"].queryset = Product.objects.none()

    def clean(self):
        cleaned = super().clean()
        campaign = cleaned.get("campaign")
        product = cleaned.get("product")
        if self.workspace is not None:
            if campaign and campaign.workspace_id != self.workspace.id:
                self.add_error("campaign", "Selected campaign does not belong to your workspace.")
            if product and product.workspace_id != self.workspace.id:
                self.add_error("product", "Selected product does not belong to your workspace.")
        return cleaned
