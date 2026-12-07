from django import forms

from core.validators import SafeImageField, validate_safe_http_url
from workspace.models import BusinessProfile


class OnboardingForm(forms.ModelForm):
    """Streamlined onboarding form for new small business owners."""

    load_sample_data = forms.BooleanField(
        required=False,
        initial=False,
        label="Load clearly labelled sample demo data to explore immediately",
        help_text=(
            "Optional. Sample records are clearly marked 'Sample / Demo' and are "
            "kept separate from your real business analytics. You can clear them anytime."
        ),
    )

    class Meta:
        model = BusinessProfile
        fields = [
            "name",
            "business_type",
            "location",
            "currency",
            "primary_goal",
        ]
        labels = {
            "name": "Business name",
            "business_type": "Business type",
            "location": "City or region (optional)",
            "currency": "Preferred currency",
            "primary_goal": "Primary marketing goal",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Maple Street Bakery"}
            ),
            "business_type": forms.Select(attrs={"class": "form-select"}),
            "location": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Austin, TX"}
            ),
            "currency": forms.Select(attrs={"class": "form-select"}),
            "primary_goal": forms.Select(attrs={"class": "form-select"}),
        }


class BusinessProfileForm(forms.ModelForm):
    """Full business profile and workspace preference editor."""

    logo = SafeImageField(
        required=False,
        label="Business logo (JPG, PNG, or WebP, max 2 MB)",
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": ".jpg,.jpeg,.png,.webp"}
        ),
    )

    class Meta:
        model = BusinessProfile
        fields = [
            "name",
            "business_type",
            "category",
            "description",
            "website",
            "contact_email",
            "location",
            "currency",
            "timezone",
            "primary_goal",
            "logo",
        ]
        labels = {
            "name": "Business name",
            "business_type": "Business type",
            "category": "Category or niche (optional)",
            "description": "Short business description",
            "website": "Business website URL (optional)",
            "contact_email": "Public contact email (optional)",
            "location": "Location (optional)",
            "currency": "Default currency",
            "timezone": "Workspace timezone",
            "primary_goal": "Primary marketing goal",
            "logo": "Business logo (JPG, PNG, or WebP, max 2 MB)",
        }
        widgets = {
            "name": forms.TextInput(attrs={"class": "form-control"}),
            "business_type": forms.Select(attrs={"class": "form-select"}),
            "category": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Artisan Pastries & Coffee"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Describe what you offer and who you serve...",
                }
            ),
            "website": forms.URLInput(
                attrs={"class": "form-control", "placeholder": "https://example.com"}
            ),
            "contact_email": forms.EmailInput(
                attrs={"class": "form-control", "placeholder": "hello@example.com"}
            ),
            "location": forms.TextInput(attrs={"class": "form-control"}),
            "currency": forms.Select(attrs={"class": "form-select"}),
            "timezone": forms.Select(attrs={"class": "form-select"}),
            "primary_goal": forms.Select(attrs={"class": "form-select"}),
            "logo": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": ".jpg,.jpeg,.png,.webp"}
            ),
        }

    def clean_website(self):
        return validate_safe_http_url(self.cleaned_data.get("website", ""))
