from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("apps.accounts.urls")),        # /login/  /logout/
    path("compras/", include("apps.compras.urls")),  # /compras/...
]
