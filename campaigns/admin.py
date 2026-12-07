from django.contrib import admin

from campaigns.models import Campaign


@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = ("name", "workspace", "channel", "status", "start_date", "end_date", "is_demo")
    list_filter = ("channel", "status", "is_demo")
    search_fields = ("name", "target_audience", "workspace__name")
