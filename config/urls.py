from django.contrib import admin
from django.urls import include, path
from inventory import views

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("health/live", views.live),
    path("health/ready", views.ready),
    path("", include("inventory.urls")),
]
