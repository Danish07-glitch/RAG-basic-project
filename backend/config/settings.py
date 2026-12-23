"""Django settings for the PDF hybrid-search demo."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# Development defaults. Set DJANGO_SECRET_KEY and DJANGO_DEBUG=0 before deploying anywhere.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key-change-me")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "rag",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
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
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
    }
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# This is a local learning app, so the API has no login.
# Without authentication classes DRF never enforces CSRF, so you can still sign in
# to /admin on localhost without breaking the React app's POST requests.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
}

# Retrieval settings. Both models are small, run on CPU, and download on first use.
RAG = {
    "EMBEDDING_MODEL": "sentence-transformers/all-MiniLM-L6-v2",
    "RERANK_MODEL": "cross-encoder/ms-marco-MiniLM-L-6-v2",
    "VECTOR_STORE_DIR": MEDIA_ROOT / "faiss_index",
    "DEFAULT_CHUNK_SIZE": 1000,
    "DEFAULT_CHUNK_OVERLAP": 200,
    "MAX_UPLOAD_MB": 25,
}

# Windows cannot always create the symlinks the Hugging Face cache prefers; it works without them.
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
