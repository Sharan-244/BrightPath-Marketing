from django.contrib import admin

from content_studio.models import ContentDraft


@admin.register(ContentDraft)
class ContentDraftAdmin(admin.ModelAdmin):
    list_display = ("title", "workspace", "content_type", "generation_source", "is_demo", "updated_at")
    list_filter = ("content_type", "generation_source", "is_demo")
    search_fields = ("title", "topic", "workspace__name")
