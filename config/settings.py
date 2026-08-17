"""
Django settings for the HRIS import preview.

Everything that varies between environments is read from os.environ so the
same settings module works locally, in tests and inside the container.
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-not-secret")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    host.strip()
    for host in os.environ.get("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]

INSTALLED_APPS = [
    "imports",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# DATABASE_URL points at Postgres (Neon in practice, with ?sslmode=require in
# the URL). Without it a local SQLite file is used so the app and the tests
# run with no setup. conn_health_checks matters for Neon: an idle compute
# scales to zero and drops the connection, and the check replaces it quietly.
DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=int(os.environ.get("DB_CONN_MAX_AGE", "600")),
        conn_health_checks=True,
    )
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Upload cap. A 100k-row HRIS export is roughly 12 MB, so 20 MB leaves room
# without letting someone post something huge.
MAX_UPLOAD_BYTES = int(os.environ.get("MAX_UPLOAD_BYTES", 20 * 1024 * 1024))

# Store per-upload ImportRun metadata after analysis. Off by default so the
# app and its tests need no database setup at all.
PERSIST_IMPORT_RUNS = os.environ.get("PERSIST_IMPORT_RUNS", "0") == "1"

# Plain key=value lines on stdout. Each import writes a handful of lifecycle
# events with counts and a request_id, never employee data.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "kv": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "kv"},
    },
    "root": {"handlers": ["console"], "level": "WARNING"},
    "loggers": {
        "imports": {"level": os.environ.get("IMPORTS_LOG_LEVEL", "INFO"), "propagate": True},
    },
}
