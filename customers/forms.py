from django import forms

from customers.models import AudienceSegment, Contact


class ContactForm(forms.ModelForm):
    """Create or update an authorized contact record."""

    authorized_collection_confirmed = forms.BooleanField(
        required=True,
        label="I confirm this business is authorized to store this contact information.",
        help_text=(
            "Only record contacts who shared their details directly or gave permission. "
            "Do not store sensitive personal information."
        ),
        widget=forms.CheckboxInput(attrs={"class": "form-check-input"}),
    )

    class Meta:
        model = Contact
        fields = [
            "name",
            "email",
            "phone",
            "source",
            "consent_status",
            "tags",
            "last_activity_date",
            "notes",
            "authorized_collection_confirmed",
        ]
        labels = {
            "name": "Name (optional)",
            "email": "Email address",
            "phone": "Phone number",
            "source": "How was this contact collected?",
            "consent_status": "Marketing consent status",
            "tags": "Tags (comma-separated, optional)",
            "last_activity_date": "Last customer activity date (optional)",
            "notes": "Authorized customer notes (avoid sensitive personal details)",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Jordan Rivera"}
            ),
            "email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": "customer@example.com"}
            ),
            "phone": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "+1 555-0148"}
            ),
            "source": forms.Select(attrs={"class": "form-select"}),
            "consent_status": forms.Select(attrs={"class": "form-select"}),
            "tags": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "newsletter, repeat-buyer"}
            ),
            "last_activity_date": forms.DateInput(
                attrs={"class": "form-control", "type": "date"}
            ),
            "notes": forms.Textarea(attrs={"class": "form-control", "rows": 3}),
        }

    def clean(self):
        cleaned = super().clean()
        email = (cleaned.get("email") or "").strip().lower()
        phone = (cleaned.get("phone") or "").strip()
        if not email and not phone:
            raise forms.ValidationError(
                "Please provide at least an email address or a phone number."
            )
        return cleaned


class AudienceSegmentForm(forms.ModelForm):
    """Create or update a transparent rule-based audience segment."""

    class Meta:
        model = AudienceSegment
        fields = [
            "name",
            "description",
            "consent_filter",
            "source_filter",
            "tag_filter",
            "active_within_days",
        ]
        labels = {
            "name": "Segment name",
            "description": "Description (optional)",
            "consent_filter": "Consent rule",
            "source_filter": "Collection source filter (optional)",
            "tag_filter": "Tag contains (optional)",
            "active_within_days": "Active within the last N days (optional)",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Newsletter Subscribers"}
            ),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 2}),
            "consent_filter": forms.Select(attrs={"class": "form-select"}),
            "source_filter": forms.Select(attrs={"class": "form-select"}),
            "tag_filter": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. repeat-buyer"}
            ),
            "active_within_days": forms.NumberInput(
                attrs={"class": "form-control", "min": "1", "max": "3650"}
            ),
        }
