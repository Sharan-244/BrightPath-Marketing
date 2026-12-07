from django.urls import path

from catalog import views

app_name = "catalog"

urlpatterns = [
    path("", views.product_list, name="list"),
    path("new/", views.product_create, name="create"),
    path("<int:pk>/", views.product_detail, name="detail"),
    path("<int:pk>/edit/", views.product_update, name="edit"),
    path("<int:pk>/archive/", views.product_archive_toggle, name="archive_toggle"),
    path("<int:pk>/delete/", views.product_delete, name="delete"),
]
