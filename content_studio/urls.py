from django.urls import path

from content_studio import views

app_name = "content_studio"

urlpatterns = [
    path("", views.studio_view, name="studio"),
    path("drafts/", views.draft_list, name="draft_list"),
    path("drafts/<int:pk>/edit/", views.draft_edit, name="draft_edit"),
    path("drafts/<int:pk>/export/", views.draft_export, name="draft_export"),
    path("drafts/<int:pk>/delete/", views.draft_delete, name="draft_delete"),
]
