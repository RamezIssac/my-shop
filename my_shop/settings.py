"""
Django settings for my_shop project.

Configuration follows the standard deployment contract: everything
environment-specific is read from the environment (optionally via a
``.env`` file placed next to ``manage.py``). See ``.env.example``.
"""
from datetime import timedelta
from pathlib import Path

import environ
from django.urls import reverse_lazy

# Build paths inside the project like this: BASE_DIR / 'subdir'.
# BASE_DIR is the directory holding manage.py.
BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env(
    # Default local-development values; real deployments set these in .env
    DEBUG=(bool, False),
    ALLOWED_HOSTS=(list, ["127.0.0.1", "localhost"]),
    SECRET_KEY=(str, "django-insecure-^muzt342(d0_ktu884@4xa#63q6pu9xb70*097xjjqnm1^1(4%"),
    POSTGRES_DB=(str, ""),
    POSTGRES_USER=(str, ""),
    POSTGRES_PASSWORD=(str, ""),
    POSTGRES_HOST=(str, "127.0.0.1"),
    POSTGRES_PORT=(str, "5432"),
    REDIS_URL=(str, ""),
    STATIC_ROOT=(str, str(BASE_DIR / "collected_static")),
    MEDIA_ROOT=(str, str(BASE_DIR / "media")),
    DEMO_USERNAME=(str, "test"),
    DEMO_PASSWORD=(str, "testuser123"),
    DEMO_MCP_TOKEN=(str, "aapi_myshopdemo_public-read-only-demo-token"),
    DEMO_RESET_HOURS=(int, 24),
    TURNSTILE_SITE_KEY=(str, ""),
    TURNSTILE_SECRET_KEY=(str, ""),
    TRUSTED_PROXY_CIDRS=(list, []),
    AXES_FAILURE_LIMIT=(int, 5),
    AXES_COOLOFF_MINUTES=(int, 60),
    SENTRY_DSN=(str, ""),
    SENTRY_ENVIRONMENT=(str, "production"),
    SENTRY_RELEASE=(str, ""),
)

# Load .env from the manage.py directory, when present.
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")

# SECURITY WARNING: don't run with debug turned on in production!
DEBUG = env("DEBUG")

ALLOWED_HOSTS = env("ALLOWED_HOSTS")

# Application definition

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "request",
    "erp_framework",
    "sales",
    "expense",
    "general_reports",
    "purchase",
    "request_analytics",
    "crequest",
    "crispy_forms",
    "crispy_bootstrap4",
    "reversion",
    "tabular_permissions",
    "erp_framework.admin.jazzy_tabler_integration",
    "erp_framework.admin",
    # "erp_framework.activity",
    "erp_framework.reporting",
    "slick_reporting",
    "admin_api",
    "admin_api.contrib.search",
    "axes",
    "my_shop",
    "jazzy_tabler",
    "django.contrib.admin",  # comes at the end because the theme is replaced
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "my_shop.middleware.client_ip_middleware",
    "request.middleware.RequestMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "crequest.middleware.CrequestMiddleware",
    "admin_api.middleware.ApiRequestMiddleware",
    "my_shop.demo.read_only_demo",
    "my_shop.demo.demo_reset",
    "axes.middleware.AxesMiddleware",
]

AUTHENTICATION_BACKENDS = [
    "axes.backends.AxesStandaloneBackend",
    "django.contrib.auth.backends.ModelBackend",
]

ROOT_URLCONF = "my_shop.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "my_shop.demo.demo_login",
            ],
        },
    },
]

WSGI_APPLICATION = "my_shop.wsgi.application"

# Database: Postgres when POSTGRES_DB is set, sqlite for local dev otherwise.
if env("POSTGRES_DB"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": env("POSTGRES_DB"),
            "USER": env("POSTGRES_USER"),
            "PASSWORD": env("POSTGRES_PASSWORD"),
            "HOST": env("POSTGRES_HOST"),
            "PORT": env("POSTGRES_PORT"),
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }

# Cache: Redis when REDIS_URL is set, local-memory otherwise.
REDIS_URL = env("REDIS_URL")
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }

# Password validation
# https://docs.djangoproject.com/en/5.2/ref/settings/#auth-password-validators

AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]

# Internationalization
# https://docs.djangoproject.com/en/5.2/topics/i18n/

LANGUAGE_CODE = "en-us"

TIME_ZONE = "UTC"

USE_I18N = True

USE_TZ = True

# Static files (CSS, JavaScript, Images)
# https://docs.djangoproject.com/en/5.2/howto/static-files/

STATIC_URL = "/static/"
STATIC_ROOT = env("STATIC_ROOT")

MEDIA_URL = "/media/"
MEDIA_ROOT = env("MEDIA_ROOT")

# Default primary key field type
# https://docs.djangoproject.com/en/5.2/ref/settings/#default-auto-field

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Behind-proxy (Cloudflare / reverse proxy) HTTPS settings
CSRF_TRUSTED_ORIGINS = [f"https://{host}" for host in ALLOWED_HOSTS if host and host != "*"]
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True

CRISPY_TEMPLATE_PACK = "bootstrap4"

SLICK_REPORTING_FORM_MEDIA = {}

SLICK_REPORTING_DEFAULT_CHARTS_ENGINE = "highcharts"

# RA_ADMIN_INDEX_PAGE = "admin/custom_index.html"
# RA_ADMIN_INDEX_TITLE = "My Shop"
JAZZY_SETTINGS = {
    "site_title": "My Shop ERP",
    "site_header": "My Shop ERP System",
    "site_brand": "My Shop ERP System",
    "welcome_sign": "My Shop: a Django ERP framework demo",
    "icons": {
        "auth": "fas fa-users-cog",
        "auth.user": "fas fa-user",
        "auth.group": "fas fa-users",
        "sales": "fas fa-shopping-cart",
        "sales.sale": "fas fa-shopping-cart",
        "sales.client": "fas fa-user-tie",
        "sales.product": "fas fa-box",
        "purchase": "fas fa-truck",
        "purchase.purchase": "fas fa-truck",
        "expense": "fas fa-money-bill-wave",
        "expense.expense": "fas fa-money-bill-wave",
        "expense.expensetransaction": "fas fa-receipt",
    },
    "changeform_format": "horizontal_tabs",
    # Links to put along the top menu
    "topmenu_links": [
        {
            "name": "Front end dashboard",
            "url": "/front-end-dashboard",
            "new_window": True,
        },
    ],
}

JAZZY_UI_TWEAKS = {
    "navbar": "light",
    "sidebar": "dark",
    "default_theme_mode": "light",  # the navbar toggle switches to dark
    "accent_color": "primary",
}

ERP_FRAMEWORK_SETTINGS = {
    "index_title": "My Shop dashboard",
    "index_template": "admin/custom_index.html",
    # "report_base_template": "request_analytics/base.html",
    # "admin_base_site_template": "request_analytics/base.html",
    "sites": {
        "requests-dashboard": {
            "admin_base_site_template": "request_analytics/base.html",
            "index_template": "request_analytics/index.html",
        }
    },
}

LOGIN_REDIRECT_URL = reverse_lazy("admin:index", current_app="erp_framework_admin")

REQUEST_BASE_URL = "https://my-shop.django-erp.com"

# Public demo: the shared read-only login, its MCP token and the data reset (my_shop/demo.py).
DEMO_USERNAME = env("DEMO_USERNAME")
DEMO_PASSWORD = env("DEMO_PASSWORD")
DEMO_MCP_TOKEN = env("DEMO_MCP_TOKEN")
DEMO_RESET_HOURS = env("DEMO_RESET_HOURS")

# Login protection: Turnstile when both keys are set, axes locks one username from one client IP.
TURNSTILE_SITE_KEY = env("TURNSTILE_SITE_KEY")
TURNSTILE_SECRET_KEY = env("TURNSTILE_SECRET_KEY")
TRUSTED_PROXY_CIDRS = env("TRUSTED_PROXY_CIDRS")
AXES_FAILURE_LIMIT = env("AXES_FAILURE_LIMIT")
AXES_COOLOFF_TIME = timedelta(minutes=env("AXES_COOLOFF_MINUTES"))
AXES_LOCKOUT_PARAMETERS = [["username", "ip_address"]]
AXES_CLIENT_IP_CALLABLE = "my_shop.client_ip.client_ip"
AXES_RESET_ON_SUCCESS = True

# Error tracking (GlitchTip, Sentry protocol): an empty DSN loads no SDK.
SENTRY_DSN = env("SENTRY_DSN")
if SENTRY_DSN:
    import sentry_sdk

    sentry_sdk.init(
        dsn=SENTRY_DSN,
        environment=env("SENTRY_ENVIRONMENT"),
        release=env("SENTRY_RELEASE") or None,
    )
