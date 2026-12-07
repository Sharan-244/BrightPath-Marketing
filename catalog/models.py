from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from core.utils import format_money
from core.validators import SafeUploadPath, validate_safe_http_url
from workspace.models import CURRENCY_CHOICES, BusinessProfile


class Product(models.Model):
    """A product or service promoted inside a business workspace."""

    STATUS_CHOICES = [
        ("active", "Active"),
        ("draft", "Draft"),
        ("archived", "Archived"),
    ]

    workspace = models.ForeignKey(
        BusinessProfile,
        on_delete=models.CASCADE,
        related_name="products",
    )
    name = models.CharField(max_length=140)
    description = models.TextField(blank=True)
    category = models.CharField(max_length=80, blank=True, db_index=True)
    price = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.00"))],
    )
    currency = models.CharField(
        max_length=3,
        choices=CURRENCY_CHOICES,
        default="USD",
    )
    product_url = models.URLField(max_length=300, blank=True)
    image = models.ImageField(
        upload_to=SafeUploadPath("products"),
        blank=True,
        null=True,
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="active",
        db_index=True,
    )
    is_demo = models.BooleanField(default=False, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at", "name"]
        indexes = [
            models.Index(fields=["workspace", "status"]),
            models.Index(fields=["workspace", "is_demo"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(price__gte=Decimal("0.00")),
                name="catalog_product_price_non_negative",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    @property
    def formatted_price(self) -> str:
        return format_money(self.price, self.currency)

    def clean(self):
        super().clean()
        if self.price is not None and self.price < Decimal("0.00"):
            raise ValidationError({"price": "Price cannot be negative."})
        if self.product_url:
            self.product_url = validate_safe_http_url(self.product_url)
