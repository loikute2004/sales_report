from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from config.health import healthz

urlpatterns = [
    path("healthz/", healthz, name="healthz"),
    path("admin/", admin.site.urls),
    path(
        "api/schema/",
        SpectacularAPIView.as_view(
            permission_classes=[],
            authentication_classes=[],
        ),
        name="api-schema",
    ),
    path(
        "api/docs/",
        SpectacularSwaggerView.as_view(
            url_name="api-schema",
            permission_classes=[],
            authentication_classes=[],
        ),
        name="api-docs",
    ),
    path(
        "api/",
        include(("apps.tickets.api.urls", "api"), namespace="api"),
    ),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("apps.tickets.urls")),
]

if settings.DEBUG:
    urlpatterns += [path("__debug__/", include("debug_toolbar.urls"))]
