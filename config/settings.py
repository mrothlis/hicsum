"""Django settings for Hicsum.

Every deployment-specific value comes from an environment variable, so the
same code and container image run at any institution and on any host
(Linux with Docker, a Linux service, Windows Server with IIS, Azure, AWS,
Google Cloud). See .env.example for every setting with an explanation.
"""

import os
from pathlib import Path

import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent


def load_env_file(path: Path) -> None:
    """Read NAME=value lines from a settings file into the environment.

    Installs without Docker keep their settings in a .env file next to
    manage.py. Values already set in the environment win.
    """
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        os.environ.setdefault(name, value)


load_env_file(Path(os.environ.get("HICSUM_ENV_FILE", BASE_DIR / ".env")))


def env_bool(name: str, default: bool = False) -> bool:
    return os.environ.get(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


DEBUG = env_bool("DJANGO_DEBUG", False)
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "insecure-dev-key-do-not-use-in-production"
    else:
        raise RuntimeError("Set DJANGO_SECRET_KEY (or DJANGO_DEBUG=true for local development).")
# The key signs sessions and check-in codes, so a known or short one lets
# people forge both. Refuse the example value from .env.example.
if not DEBUG and (len(SECRET_KEY) < 32 or SECRET_KEY.startswith("change-me")):
    raise RuntimeError(
        "DJANGO_SECRET_KEY is the example value or too short. Generate one with: "
        'python -c "import secrets; print(secrets.token_urlsafe(50))"'
    )

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
CSRF_TRUSTED_ORIGINS = env_list("DJANGO_CSRF_TRUSTED_ORIGINS")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "hicsum",
    # Single sign-on (see config/sso.py and docs/single-sign-on.md).
    "allauth",
    "allauth.account",
    "allauth.socialaccount",
    "allauth.socialaccount.providers.openid_connect",
]

MIDDLEWARE = [
    # Answers /healthz before the host check, for load balancers and cloud
    # platforms that probe the container by IP address.
    "hicsum.health.HealthCheckMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "hicsum.security_headers.SecurityHeadersMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    # After a password sign-in, asks for the code from an authenticator app
    # (TWO_FACTOR_REQUIRED, hicsum/two_factor.py).
    "hicsum.two_factor.TwoFactorMiddleware",
    "allauth.account.middleware.AccountMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # A mounted theme folder (THEME_DIR) overrides any built-in template.
        "DIRS": [p for p in [os.environ.get("THEME_DIR"), BASE_DIR / "templates"] if p],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "hicsum.context_processors.site_settings",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": dj_database_url.config(
        default=f"sqlite:///{BASE_DIR / 'db.sqlite3'}",
        conn_max_age=600,
    )
}
# SQL Server or Azure SQL: DATABASE_URL=mssql://user:password@host:1433/database
# (pip install -r requirements-sqlserver.txt).
if os.environ.get("DATABASE_URL", "").lower().startswith(("mssql://", "mssqlms://")):
    DATABASES["default"]["ENGINE"] = "mssql"
    DATABASES["default"].setdefault("OPTIONS", {}).setdefault("python_driver", "mssql_python")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = os.environ.get("TIME_ZONE", "America/New_York")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
if DEBUG:
    STORAGES["staticfiles"] = {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"}

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "hicsum:home"
LOGOUT_REDIRECT_URL = "login"
AUTHENTICATION_BACKENDS = [
    "django.contrib.auth.backends.ModelBackend",
    "allauth.account.auth_backends.AuthenticationBackend",
]

# Behind a TLS-terminating reverse proxy (Caddy, IIS, a cloud load balancer).
DJANGO_BEHIND_HTTPS_PROXY = env_bool("DJANGO_BEHIND_HTTPS_PROXY", False)
if DJANGO_BEHIND_HTTPS_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_SSL_REDIRECT = env_bool("DJANGO_SSL_REDIRECT", False)
SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("DJANGO_HSTS_INCLUDE_SUBDOMAINS", False)
SECURE_HSTS_PRELOAD = env_bool("DJANGO_HSTS_PRELOAD", False)
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = DJANGO_BEHIND_HTTPS_PROXY or SECURE_SSL_REDIRECT

# Signed-in sessions end after this many hours without activity (default 24).
SESSION_COOKIE_AGE = int(float(os.environ.get("DJANGO_SESSION_HOURS", "24")) * 3600)
SESSION_SAVE_EVERY_REQUEST = True
SESSION_EXPIRE_AT_BROWSER_CLOSE = env_bool("DJANGO_SESSION_BROWSER_CLOSE", False)
SESSION_COOKIE_HTTPONLY = True
MESSAGE_STORAGE = "django.contrib.messages.storage.session.SessionStorage"

CSP_POLICY = os.environ.get("CSP_POLICY", "").strip()
CSP_REPORT_ONLY = env_bool("CSP_REPORT_ONLY", False)

# Roster files are small; this caps every request body.
DATA_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024

# --- Attendance -------------------------------------------------------------
# Shown in the page header and on printed reports.
SITE_NAME = os.environ.get("HICSUM_SITE_NAME", "Hicsum").strip() or "Hicsum"
INSTITUTION_NAME = os.environ.get("HICSUM_INSTITUTION_NAME", "").strip()
# What instructors call the LMS, in help text (for example D2L, or a local name for Brightspace).
LMS_NAME = os.environ.get("HICSUM_LMS_NAME", "").strip() or "Brightspace"
# The site's public address, such as https://hicsum.example.edu. Used in the
# QR code and the short check-in address on the projector. Empty: taken from
# each request.
SITE_URL = os.environ.get("HICSUM_SITE_URL", "").strip().rstrip("/")
# How often the check-in code changes, in seconds. The code just before the
# current one is also accepted, so a student typing as it changes still gets in.
CHECKIN_CODE_SECONDS = int(os.environ.get("CHECKIN_CODE_SECONDS", "30"))
# How long a check-in stays open if the instructor doesn't close it, in minutes.
CHECKIN_MAX_MINUTES = int(os.environ.get("CHECKIN_MAX_MINUTES", "20"))
# Extra minutes for students marked for extended check-in (no reason is stored).
CHECKIN_EXTENDED_MINUTES = int(os.environ.get("CHECKIN_EXTENDED_MINUTES", "10"))
# Wrong codes one student may try for one class meeting.
CHECKIN_MAX_ATTEMPTS = int(os.environ.get("CHECKIN_MAX_ATTEMPTS", "10"))
# Short notes on a mark. false hides the note field everywhere.
NOTES_ENABLED = env_bool("HICSUM_NOTES_ENABLED", True)
NOTE_MAX_LENGTH = 200
# Flag a student to their instructor after this many absences in a row. 0: off.
ABSENCE_STREAK_ALERT = int(os.environ.get("ABSENCE_STREAK_ALERT", "3"))
# Students' page with their own marks and totals. false turns it off for
# every section; when true, each instructor can still turn it off.
STUDENT_SELF_VIEW = env_bool("STUDENT_SELF_VIEW", True)
# Lets instructors turn on the optional location check at check-in. Off until
# your security office agrees (see docs/security.md, "Check-in safeguards").
CHECKIN_LOCATION_ALLOWED = env_bool("CHECKIN_LOCATION_ALLOWED", False)
# Absence alert emails ("early alert"). ABSENCE_EMAILS lets instructors turn
# them on for a section; ABSENCE_EMAILS_TO_ADVISORS also lets them include the
# student's advisor. Both need the EMAIL_* settings below. Off by default.
ABSENCE_EMAILS = env_bool("ABSENCE_EMAILS", False)
ABSENCE_EMAILS_TO_ADVISORS = env_bool("ABSENCE_EMAILS_TO_ADVISORS", False)
# Outgoing mail (SMTP), from your mail team. Empty EMAIL_HOST: emails
# are written to the log instead of sent, which is fine for a trial.
EMAIL_HOST = os.environ.get("EMAIL_HOST", "").strip()
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = env_bool("EMAIL_USE_TLS", True)
    EMAIL_USE_SSL = env_bool("EMAIL_USE_SSL", False)
    EMAIL_TIMEOUT = 30
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "").strip() or "attendance@localhost"
# Keep each term's records this many days after the term ends, then
# "manage.py purge_expired_terms" deletes them. 0 keeps everything. Your
# records retention schedule decides the right value; there is no safe default.
RETENTION_DAYS_AFTER_TERM = int(os.environ.get("RETENTION_DAYS_AFTER_TERM", "0"))
# Where nightly roster files are read from (manage.py sync_rosters). Empty: off.
ROSTER_CSV_DIR = os.environ.get("ROSTER_CSV_DIR", "").strip()

# --- Logging ------------------------------------------------------------------
# Everything goes to standard output, where Docker, systemd, IIS and cloud
# platforms collect it. LOG_FORMAT=json writes one JSON object per line.
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
LOG_FORMAT = os.environ.get("LOG_FORMAT", "text").strip().lower()
LOG_FILE = os.environ.get("LOG_FILE", "").strip()
_log_handlers = ["console"] + (["file"] if LOG_FILE else [])
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "text": {"format": "%(asctime)s %(levelname)s %(name)s %(message)s"},
        "json": {"()": "hicsum.log_format.JSONFormatter"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "stream": "ext://sys.stdout",
            "formatter": "json" if LOG_FORMAT == "json" else "text",
        },
        **(
            {
                "file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": LOG_FILE,
                    "maxBytes": 10 * 1024 * 1024,
                    "backupCount": 10,
                    "encoding": "utf-8",
                    "formatter": "json" if LOG_FORMAT == "json" else "text",
                }
            }
            if LOG_FILE
            else {}
        ),
    },
    "root": {"handlers": _log_handlers, "level": LOG_LEVEL},
    "loggers": {
        "django": {"level": "WARNING"},
        "hicsum.audit": {"level": "INFO"},
    },
}

# Sign-in throttling for username and password sign-in (hicsum/forms.py).
LOGIN_MAX_FAILURES = int(os.environ.get("LOGIN_MAX_FAILURES", "10"))
LOGIN_LOCKOUT_MINUTES = int(os.environ.get("LOGIN_LOCKOUT_MINUTES", "15"))

# Two-factor sign-in for password sign-ins (hicsum/two_factor.py):
# admins (default), everyone, or off. Single sign-on users keep their
# institution's MFA instead.
TWO_FACTOR_REQUIRED = os.environ.get("TWO_FACTOR_REQUIRED", "admins").strip().lower() or "admins"
if TWO_FACTOR_REQUIRED not in ("admins", "everyone", "off"):
    raise RuntimeError("TWO_FACTOR_REQUIRED must be admins, everyone or off.")

# --- Site check and health alerts (hicsum/sitecheck.py) ---------------
# Who gets an email when a check fails. Empty: every superuser with an email.
ALERT_EMAILS = [a.strip() for a in os.environ.get("ALERT_EMAILS", "").split(",") if a.strip()]
# A backup heartbeat older than this many hours is a problem. 0 turns the
# backup checks off (for installs whose backups live elsewhere, e.g. cloud).
BACKUP_MAX_AGE_HOURS = int(os.environ.get("BACKUP_MAX_AGE_HOURS", "26"))
# Shown to the Site check page so it can warn when the offsite copy is not set.
BACKUP_OFFSITE_DEST = os.environ.get("BACKUP_OFFSITE_DEST", "").strip()
# When the single sign-on client secret (or SAML certificate) expires,
# as YYYY-MM-DD; the Site check warns 30 days ahead.
SSO_SECRET_EXPIRES = os.environ.get("SSO_SECRET_EXPIRES", "").strip()

# --- Single sign-on ---------------------------------------------------
# SSO_PROTOCOL=saml or oidc turns it on; LOCAL_LOGIN=admins-only then limits
# username/password sign-in to superuser (break-glass) accounts. Every other
# SSO_* setting is described in config/sso.py and docs/single-sign-on.md.
from . import sso as _sso  # noqa: E402

globals().update(_sso.build())
if SSO_PROTOCOL == "saml":  # noqa: F821 (set by the line above)
    INSTALLED_APPS.append("allauth.socialaccount.providers.saml")

SOCIALACCOUNT_ADAPTER = "hicsum.sso.SocialAccountAdapter"
ACCOUNT_ADAPTER = "hicsum.sso.AccountAdapter"
SOCIALACCOUNT_ONLY = True
ACCOUNT_EMAIL_VERIFICATION = "none"
SOCIALACCOUNT_EMAIL_VERIFICATION = "none"
SOCIALACCOUNT_EMAIL_AUTHENTICATION = False
SOCIALACCOUNT_STORE_TOKENS = False
SOCIALACCOUNT_LOGIN_ON_GET = False
ACCOUNT_LOGOUT_REDIRECT_URL = LOGOUT_REDIRECT_URL
if DJANGO_BEHIND_HTTPS_PROXY:
    ACCOUNT_DEFAULT_HTTP_PROTOCOL = "https"
