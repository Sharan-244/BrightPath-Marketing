from django.contrib import admin

from customers.models import AudienceSegment, Contact


@admin.register(Contact)
class ContactAdmin(admin.ModelAdmin):
    list_display = ("display_label", "workspace", "source", "consent_status", "is_demo", "created_at")
    list_filter = ("consent_status", "source", "is_demo")
    search_fields = ("name", "email", "phone", "tags")


@admin.register(AudienceSegment)
class AudienceSegmentAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace", "consent_filter", "source_filter", "is_demo")
    list_filter = ("consent_filter", "is_demo")
    search_fields = ("name", "tag_filter")
