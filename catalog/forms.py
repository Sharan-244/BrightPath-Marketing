from decimal import Decimal

from django import forms

from catalog.models import Product
from core.validators import SafeImageField, validate_safe_http_url


class ProductForm(forms.ModelForm):
    """Create or update a product or service listing."""

    image = SafeImageField(
        required=False,
        label="Product image (JPG, PNG, or WebP, max 2 MB)",
        widget=forms.ClearableFileInput(
            attrs={"class": "form-control", "accept": ".jpg,.jpeg,.png,.webp"}
        ),
    )

    class Meta:
        model = Product
        fields = [
            "name",
            "category",
            "price",
            "currency",
            "status",
            "product_url",
            "description",
            "image",
        ]
        labels = {
            "name": "Product or service name",
            "category": "Category (optional)",
            "price": "Price",
            "currency": "Currency",
            "status": "Catalog status",
            "product_url": "Product or booking page URL (optional)",
            "description": "Description",
            "image": "Product image (JPG, PNG, or WebP, max 2 MB)",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Seasonal Gift Box"}
            ),
            "category": forms.TextInput(
                attrs={"class": "form-control", "placeholder": "e.g. Baked Goods"}
            ),
            "price": forms.NumberInput(
                attrs={"class": "form-control", "step": "0.01", "min": "0"}
            ),
            "currency": forms.Select(attrs={"class": "form-select"}),
            "status": forms.Select(attrs={"class": "form-select"}),
            "product_url": forms.URLInput(
                attrs={"class": "form-control", "placeholder": "https://example.com/item"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "placeholder": "Key details, pricing notes, or what makes this helpful for customers.",
                }
            ),
            "image": forms.ClearableFileInput(
                attrs={"class": "form-control", "accept": ".jpg,.jpeg,.png,.webp"}
            ),
        }

    def __init__(self, *args, workspace=None, **kwargs):
        super().__init__(*args, **kwargs)
        if workspace is not None and not self.instance.pk and "currency" not in self.initial:
            self.initial["currency"] = workspace.currency

    def clean_price(self):
        price = self.cleaned_data.get("price")
        if price is not None and price < Decimal("0.00"):
            raise forms.ValidationError("Price cannot be negative.")
        return price

    def clean_product_url(self):
        return validate_safe_http_url(self.cleaned_data.get("product_url", ""))
