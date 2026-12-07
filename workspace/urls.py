from django.urls import path

from workspace import views

app_name = "workspace"

urlpatterns = [
    path("onboarding/", views.onboarding_view, name="onboarding"),
    path("settings/", views.settings_view, name="settings"),
    path("demo/load/", views.demo_load_view, name="demo_load"),
    path("demo/clear/", views.demo_clear_view, name="demo_clear"),
    path("export-json/", views.export_workspace_json, name="export_json"),
]
