import os
from typing import Any

from celery.schedules import crontab


def env(name: str, default: str | None = None) -> str:
    value = os.environ.get(name, default)
    if value is None:
        raise RuntimeError(f"Set {name}. See .env.example.")
    return value


def env_bool(name: str, default: str = "0") -> bool:
    return env(name, default) == "1"


def env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in env(name, default).split(",") if item.strip()]


SECRET_KEY = env("SECRET_KEY")
DEBUG = False
ALLOWED_HOSTS = env_list("ALLOWED_HOSTS", "localhost")
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Demo mode adds addresses that restore data and sign in without a code.
DEMO_MODE = env_bool("DEMO_MODE")
DEMO_CLOCK = env("DEMO_CLOCK", "running")
if DEMO_CLOCK not in {"frozen", "running"}:
    raise RuntimeError("DEMO_CLOCK must be frozen or running.")

# With a running clock each round starts at 18:40 with fresh data. A round must fit into a day.
DEMO_ROUND_MINUTES = int(env("DEMO_ROUND_MINUTES", "60"))
if DEMO_ROUND_MINUTES <= 0 or 24 * 60 % DEMO_ROUND_MINUTES:
    raise RuntimeError("DEMO_ROUND_MINUTES must divide a day into equal parts.")

DEMO_DATA = env("DEMO_DATA", "/srv/demo-data.json")
# Each function restores the tables of its own module.
DEMO_SEEDERS = [
    "modules.volunteers.demo.clear",
    "modules.outreach.demo.clear",
    "modules.kitchen.demo.clear",
    "modules.cases.demo.clear",
    "modules.beds.demo.clear",
    "modules.access.demo.seed",
    "modules.guests.demo.seed",
    "modules.beds.demo.seed",
    "modules.cases.demo.seed",
    "modules.access.demo.seed_opened",
    "modules.outreach.demo.seed",
    "modules.kitchen.demo.seed",
    "modules.volunteers.demo.seed",
    "modules.donations.demo.seed",
    "modules.records.demo.seed",
]

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.postgres",
    "rest_framework",
    "drf_spectacular",
    "allauth",
    "allauth.account",
    "allauth.mfa",
    "allauth.headless",
    "django_celery_beat",
    "modules.core",
    "modules.access",
    "modules.guests",
    "modules.beds",
    "modules.cases",
    "modules.outreach",
    "modules.kitchen",
    "modules.volunteers",
    "modules.donations",
    "modules.records",
    "modules.reports",
]

MIDDLEWARE = [
    "modules.core.tracing.Traced",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "modules.access.middleware.EndOldSessions",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
ASGI_APPLICATION = "config.asgi.application"
APPEND_SLASH = False

# Two database users. The running system uses "app", which owns nothing and cannot get
# around row-level security. Only migrations and tests use "owner".
# See docs/decisions/0001-two-database-users.md.
DB_APP_USER = env("DB_APP_USER")
DB_APP_PASSWORD = env("DB_APP_PASSWORD")


def database(role: str) -> dict[str, Any]:
    if role not in {"app", "owner"}:
        raise RuntimeError("DATABASE_ROLE must be app or owner.")
    owner = role == "owner"
    return {
        "ENGINE": "django.db.backends.postgresql",
        "HOST": env("DB_HOST", "db"),
        "PORT": env("DB_PORT", "5432"),
        "NAME": env("DB_NAME"),
        "USER": env("DB_OWNER_USER") if owner else DB_APP_USER,
        "PASSWORD": env("DB_OWNER_PASSWORD") if owner else DB_APP_PASSWORD,
        "OPTIONS": {"connect_timeout": 3},
    }


DATABASES = {"default": database(env("DATABASE_ROLE", "app"))}

# Where traces go, for example http://jaeger:4318. Empty: nothing is traced.
OTEL_EXPORTER_OTLP_ENDPOINT = env("OTEL_EXPORTER_OTLP_ENDPOINT", "")
TRACE_SHARE = float(env("TRACE_SHARE", "1"))

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"plain": {"()": "modules.core.logs.Plain"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": "WARNING"},
    # Django would print nothing here, because its own handlers are for development and email.
    "loggers": {"django": {"handlers": [], "level": "WARNING", "propagate": True}},
}

REDIS_URL = env("REDIS_URL", "redis://redis:6379/0")
CACHES = {
    "default": {"BACKEND": "django.core.cache.backends.redis.RedisCache", "LOCATION": REDIS_URL}
}

AUTH_USER_MODEL = "access.StaffUser"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
    )
]

AUTHENTICATION_BACKENDS = ["allauth.account.auth_backends.AuthenticationBackend"]

# Sign-in with email, password and a code. modules/access/urls.py lists the open addresses.
HEADLESS_ONLY = True
HEADLESS_CLIENTS = ("browser",)
ALLAUTH_TRUSTED_PROXY_COUNT = 1  # Caddy
ACCOUNT_ADAPTER = "modules.access.adapters.AccountAdapter"
ACCOUNT_USER_MODEL_USERNAME_FIELD = None
ACCOUNT_LOGIN_METHODS = {"email"}
ACCOUNT_SIGNUP_FIELDS = ["email*", "password1*"]
ACCOUNT_EMAIL_VERIFICATION = "none"  # An administrator creates accounts.
MFA_ADAPTER = "modules.access.adapters.TwoStepAdapter"
MFA_SUPPORTED_TYPES = ["totp", "recovery_codes"]
MFA_ALLOW_UNVERIFIED_EMAIL = True
MFA_RECOVERY_CODES_SHOW_ONCE = True
MFA_TOTP_ISSUER = "Havana Home Residence"
TWO_STEP_KEY = env("TWO_STEP_KEY")

# Copies of identity papers have a key of their own. A leak of one key does not open the other.
PAPERS_KEY = env("PAPERS_KEY")
# Uploads stay in memory until they are encrypted. A larger file is refused, not put on disk.
FILE_UPLOAD_HANDLERS = ["django.core.files.uploadhandler.MemoryFileUploadHandler"]
FILE_UPLOAD_MAX_MEMORY_SIZE = 11 * 1024 * 1024
SHELTER_PHONE = env("SHELTER_PHONE", "[SHELTER PHONE]")

# Volunteers get their link by email. Without a mail server, only the demo can show links.
EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_USER", "")
EMAIL_HOST_PASSWORD = env("EMAIL_PASSWORD", "")
EMAIL_USE_TLS = True
EMAIL_TIMEOUT = 10
DEFAULT_FROM_EMAIL = env("EMAIL_FROM", "volunteers@localhost")
PUBLIC_URL = env("PUBLIC_URL", "http://localhost:8080")

# Browsers accept these names only from this very address, over a safe connection.
SESSION_COOKIE_NAME = "__Host-session"
CSRF_COOKIE_NAME = "__Host-csrf"
SESSION_COOKIE_AGE = 12 * 60 * 60
SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SECURE = True
CSRF_COOKIE_SAMESITE = "Lax"

LANGUAGE_CODE = "en-gb"
TIME_ZONE = "UTC"
USE_TZ = True

REST_FRAMEWORK = {
    # Closed unless a view says otherwise.
    "DEFAULT_PERMISSION_CLASSES": ["modules.core.policies.PolicyPermission"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "modules.core.errors.exception_handler",
    # A full design check resets the demo 107 times, so the limit leaves room for that.
    "DEFAULT_THROTTLE_RATES": {
        "demo": "120/min",
        # In a public demo a visitor must not wipe the work of the others all the time.
        "demo_reset": "120/min" if DEMO_CLOCK == "frozen" else "6/hour",
        "visitor_forms": "10/hour",
        "visitor_lookups": "30/min",
    },
    "NUM_PROXIES": 1,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "Havana Home Residence",
    "DESCRIPTION": "All data in this project is invented.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "ENUM_NAME_OVERRIDES": {
        "HealthState": "modules.core.serializers.STATES",
        "Role": "modules.access.models.Role",
        "RoomKind": "modules.beds.models.ROOMS_THAT_SUIT",
        "BoardRoomKind": "modules.beds.models.RoomKind",
        "AllocationKind": "modules.beds.models.Kind",
        "WaitingSource": "modules.beds.models.Source",
        "BedStatus": "modules.beds.serializers.STATUSES",
        "Direction": "modules.beds.models.Direction",
        "Destination": "modules.beds.models.Destination",
        "CaseStage": "modules.cases.models.Stage",
        "CaseArea": "modules.cases.models.Area",
        "ReferralAnswer": "modules.cases.models.Answer",
        "ClosedReason": "modules.beds.models.ClosedReason",
        "GivenRole": "modules.access.admin_views.GIVEN_BY_ADMINS",
        "PaperKind": "modules.cases.models.PaperKind",
        "OpenedHow": "modules.cases.serializers.HOW",
        "AfterMovingIn": "modules.cases.models.After",
        "AtHomeResult": "modules.cases.models.AtHome",
        "ReminderKind": "modules.cases.serializers.REMINDER_KINDS",
        "Need": "modules.guests.models.Need",
        "Gift": "modules.outreach.models.Gift",
        "ActionKind": "modules.outreach.models.ActionKind",
        "SyncResultKind": "modules.outreach.serializers.RESULTS",
        "SyncProblem": "modules.outreach.serializers.PROBLEMS",
        "BedRequestStatus": "modules.outreach.serializers.REQUEST_STATUSES",
        "FoodNeed": "modules.guests.models.FoodNeed",
        "Cook": "modules.kitchen.models.Cook",
        "Unit": "modules.kitchen.models.Unit",
        "Skill": "modules.volunteers.models.Skill",
        "Outcome": "modules.volunteers.models.Outcome",
        "StockStatus": "modules.kitchen.stock.StockStatus",
        "CountReason": "modules.kitchen.serializers.REASONS",
        "ConsentPurpose": "modules.guests.consent.Purpose",
        "ConsentRecipient": "modules.guests.consent.Recipient",
        "Here": "modules.beds.serializers.HERE",
        "WhoType": "modules.beds.serializers.WHO",
    },
}

# Only invented weather and unsent messages exist. See modules/outreach/weather.py.
WEATHER_SERVICE = env("WEATHER_SERVICE", "test")
MESSAGE_SERVICE = env("MESSAGE_SERVICE", "test")
PAYMENT_SERVICE = env("PAYMENT_SERVICE", "test")
# The organisation that gets the money which visitors give.
GIFTS_GO_TO = env("GIFTS_GO_TO", "havana-home-residence")
COLD_PLAN_OPENS_AT = float(env("COLD_PLAN_OPENS_AT", "-5"))
COLD_PLAN_CLOSES_ABOVE = float(env("COLD_PLAN_CLOSES_ABOVE", "-2"))

CELERY_BROKER_URL = env("CELERY_BROKER_URL", "redis://redis:6379/1")
CELERY_TASK_IGNORE_RESULT = True
CELERY_TIMEZONE = TIME_ZONE
CELERY_BEAT_SCHEDULER = "django_celery_beat.schedulers:DatabaseScheduler"
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# A run that waited longer than its interval is dropped, because a newer one does the same work.
CELERY_BEAT_SCHEDULE = {
    "begin-demo-again": {
        "task": "modules.core.tasks.begin_demo_again",
        "schedule": 5.0,
        "options": {"expires": 5},
    },
    "publish-due-events": {
        "task": "modules.core.tasks.publish_due_events",
        "schedule": 5.0,
        "options": {"expires": 5},
    },
    "look-at-forecast": {
        "task": "modules.outreach.tasks.look_at_forecast",
        "schedule": 30 * 60.0,
        "options": {"expires": 25 * 60},
    },
    "forget-volunteers": {
        "task": "modules.volunteers.tasks.forget_old_volunteers",
        "schedule": 60 * 60.0,
        "options": {"expires": 60 * 60},
    },
    "delete-old-records": {
        "task": "modules.records.tasks.delete_old_records",
        "schedule": crontab(minute=0),
        "options": {"expires": 50 * 60},
    },
    "forget-old-events": {
        "task": "modules.core.tasks.forget_old_events",
        "schedule": 60 * 60.0,
        "options": {"expires": 60 * 60},
    },
}
