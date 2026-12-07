from django.contrib import admin

from core.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "workspace", "action", "target_type", "summary")
    list_filter = ("action", "target_type")
    search_fields = ("summary", "workspace__name")
