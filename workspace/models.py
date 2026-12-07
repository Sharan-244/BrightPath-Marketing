from django.conf import settings
from django.db import models

from core.utils import CURRENCY_SYMBOLS
from core.validators import SafeUploadPath, validate_safe_http_url

CURRENCY_CHOICES = [
    ("USD", "USD ($) - US Dollar"),
    ("EUR", "EUR (€) - Euro"),
    ("GBP", "GBP (£) - British Pound"),
    ("INR", "INR (₹) - Indian Rupee"),
    ("CAD", "CAD (CA$) - Canadian Dollar"),
    ("AUD", "AUD (A$) - Australian Dollar"),
]

BUSINESS_TYPE_CHOICES = [
    ("retail", "Retail / Local Shop"),
    ("services", "Professional or Personal Services"),
    ("food_beverage", "Food, Cafe, or Bakery"),
    ("health_wellness", "Health, Fitness, or Wellness"),
    ("creative", "Creative Studio or Freelancer"),
    ("ecommerce", "Online Store / E-commerce"),
    ("local_trades", "Home & Local Trades"),
    ("other", "Other Small Business"),
]

GOAL_CHOICES = [
    ("brand_awareness", "Build awareness in my local or online community"),
    ("lead_generation", "Collect customer inquiries and leads"),
    ("product_sales", "Promote products and drive direct purchases"),
    ("customer_retention", "Stay connected with repeat customers"),
    ("local_foot_traffic", "Bring more visitors to a physical location"),
]

TIMEZONE_CHOICES = [
    ("UTC", "UTC (Coordinated Universal Time)"),
    ("America/New_York", "America/New_York (Eastern Time)"),
    ("America/Chicago", "America/Chicago (Central Time)"),
    ("America/Denver", "America/Denver (Mountain Time)"),
    ("America/Los_Angeles", "America/Los_Angeles (Pacific Time)"),
    ("America/Toronto", "America/Toronto"),
    ("America/Vancouver", "America/Vancouver"),
    ("America/Sao_Paulo", "America/Sao_Paulo"),
    ("Europe/London", "Europe/London"),
    ("Europe/Dublin", "Europe/Dublin"),
    ("Europe/Paris", "Europe/Paris"),
    ("Europe/Berlin", "Europe/Berlin"),
    ("Europe/Madrid", "Europe/Madrid"),
    ("Europe/Amsterdam", "Europe/Amsterdam"),
    ("Asia/Dubai", "Asia/Dubai"),
    ("Asia/Kolkata", "Asia/Kolkata (IST)"),
    ("Asia/Singapore", "Asia/Singapore"),
    ("Asia/Tokyo", "Asia/Tokyo"),
    ("Asia/Manila", "Asia/Manila"),
    ("Australia/Sydney", "Australia/Sydney"),
    ("Australia/Melbourne", "Australia/Melbourne"),
    ("Pacific/Auckland", "Pacific/Auckland"),
]


class BusinessProfile(models.Model):
    """Represents a single business owner's isolated marketing workspace."""

    owner = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="business_profile",
    )
    name = models.CharField(max_length=120)
    business_type = models.CharField(
        max_length=40,
        choices=BUSINESS_TYPE_CHOICES,
        default="retail",
    )
    description = models.TextField(blank=True)
    category = models.CharField(max_length=80, blank=True)
    website = models.URLField(max_length=300, blank=True)
    contact_email = models.EmailField(blank=True)
    location = models.CharField(max_length=120, blank=True)
    currency = models.CharField(
        max_length=3,
        choices=CURRENCY_CHOICES,
        default="USD",
    )
    timezone = models.CharField(
        max_length=64,
        choices=TIMEZONE_CHOICES,
        default="UTC",
    )
    primary_goal = models.CharField(
        max_length=40,
        choices=GOAL_CHOICES,
        default="brand_awareness",
    )
    logo = models.ImageField(
        upload_to=SafeUploadPath("logos"),
        blank=True,
        null=True,
    )
    demo_mode_enabled = models.BooleanField(default=False)
    onboarding_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name

    @property
    def currency_symbol(self) -> str:
        return CURRENCY_SYMBOLS.get(self.currency, self.currency)

    def clean(self):
        super().clean()
        if self.website:
            self.website = validate_safe_http_url(self.website)
