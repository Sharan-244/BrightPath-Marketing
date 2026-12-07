from django.contrib import admin

from analytics.models import CampaignMetric


@admin.register(CampaignMetric)
class CampaignMetricAdmin(admin.ModelAdmin):
    list_display = ("campaign", "workspace", "date", "channel", "source_type", "spend", "clicks", "leads", "is_demo")
    list_filter = ("channel", "source_type", "is_demo")
    search_fields = ("campaign__name", "workspace__name")
