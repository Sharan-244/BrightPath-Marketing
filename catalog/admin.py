from django.contrib import admin

from catalog.models import Product


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace", "category", "price", "currency", "status", "is_demo")
    list_filter = ("status", "currency", "is_demo")
    search_fields = ("name", "category", "workspace__name")
