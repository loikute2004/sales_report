import os

from django.core.exceptions import ImproperlyConfigured

from .base import *  # noqa: F403

MIDDLEWARE = list(MIDDLEWARE)  # noqa: F405
MIDDLEWARE.insert(
    1,
    "whitenoise.middleware.WhiteNoiseMiddleware",
)
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
    },
}

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set in production.")

ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("ALLOWED_HOSTS", "").split(",")
    if host.strip()
]
if not ALLOWED_HOSTS:
    raise ImproperlyConfigured("ALLOWED_HOSTS must be set in production.")

if not os.environ.get("DATABASE_URL"):
    raise ImproperlyConfigured("DATABASE_URL must be set in production.")
DATABASE_CONFIG = DATABASES["default"]  # noqa: F405
if DATABASE_CONFIG["ENGINE"] != "django.db.backends.postgresql":
    raise ImproperlyConfigured(
        "Production requires PostgreSQL configured through DATABASE_URL."
    )

for required_setting in (
    "REDIS_URL",
    "REDIS_CACHE_URL",
    "EMAIL_HOST",
    "DEFAULT_FROM_EMAIL",
):
    if not os.environ.get(required_setting):
        raise ImproperlyConfigured(f"{required_setting} must be set in production.")
