from django.contrib import admin

from workspace.models import BusinessProfile


@admin.register(BusinessProfile)
class BusinessProfileAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "business_type", "currency", "timezone", "onboarding_completed")
    search_fields = ("name", "owner__username", "location")
