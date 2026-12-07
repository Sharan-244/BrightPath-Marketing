from django.urls import path

from analytics import views

app_name = "analytics"

urlpatterns = [
    path("", views.analytics_report, name="report"),
    path("record/", views.metric_create, name="metric_create"),
    path("import/", views.metric_import_csv, name="metric_import"),
    path("metrics/<int:pk>/delete/", views.metric_delete, name="metric_delete"),
    path("export/", views.report_export_csv, name="export_csv"),
]
