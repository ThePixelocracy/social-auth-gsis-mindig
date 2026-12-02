"""Django settings for the test suite.

This directory is put on sys.path by pytest (see ``pythonpath`` in
pyproject.toml), so this module is imported as ``settings``. The repository
root is deliberately *not* on sys.path, so that under tox the tests run
against the installed wheel rather than the source tree.
"""

SECRET_KEY = "test-secret-key"
DEBUG = False
ALLOWED_HOSTS = ["testserver"]
USE_TZ = True
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"

INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "social_django",
]

MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
]

ROOT_URLCONF = "urls"

DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"},
}

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]

LOGIN_REDIRECT_URL = "/done/"

AUTHENTICATION_BACKENDS = [
    "social_auth_gsis.backends.GSISOAuth2",
    "social_auth_gsis.backends.GSISOAuth2Testing",
    "social_auth_gsis.backends.GSISOTPOAuth2",
    "social_auth_gsis.backends.GSISOTPOAuth2Testing",
    "social_auth_gsis.backends.GSISPAOAuth2",
    "social_auth_gsis.backends.GSISPAOAuth2Testing",
    "django.contrib.auth.backends.ModelBackend",
]

# Same pipeline as the one documented in README.md.
SOCIAL_AUTH_PIPELINE = (
    "social_core.pipeline.social_auth.social_details",
    "social_core.pipeline.social_auth.social_uid",
    "social_core.pipeline.social_auth.auth_allowed",
    "social_auth_gsis.pipeline.social_auth.social_user",
    "social_core.pipeline.social_auth.associate_user",
    "social_core.pipeline.social_auth.load_extra_data",
    "social_core.pipeline.user.user_details",
)

# Every backend reads its credentials from SOCIAL_AUTH_<BACKEND NAME>_KEY and
# _SECRET, so each *_testing backend needs its own pair. Distinct values let
# the tests check which pair each backend used.
SOCIAL_AUTH_GSIS_KEY = "key-gsis"
SOCIAL_AUTH_GSIS_SECRET = "secret-gsis"
SOCIAL_AUTH_GSIS_TESTING_KEY = "key-gsis-testing"
SOCIAL_AUTH_GSIS_TESTING_SECRET = "secret-gsis-testing"
SOCIAL_AUTH_GSIS_OTP_KEY = "key-gsis-otp"
SOCIAL_AUTH_GSIS_OTP_SECRET = "secret-gsis-otp"
SOCIAL_AUTH_GSIS_OTP_TESTING_KEY = "key-gsis-otp-testing"
SOCIAL_AUTH_GSIS_OTP_TESTING_SECRET = "secret-gsis-otp-testing"
SOCIAL_AUTH_GSIS_PA_KEY = "key-gsis-pa"
SOCIAL_AUTH_GSIS_PA_SECRET = "secret-gsis-pa"
SOCIAL_AUTH_GSIS_PA_TESTING_KEY = "key-gsis-pa-testing"
SOCIAL_AUTH_GSIS_PA_TESTING_SECRET = "secret-gsis-pa-testing"

# Redirect URLs are shared between a backend and its *_testing variant.
SOCIAL_AUTH_GSIS_REDIRECT_URL = "https://app.example/complete/gsis/"
SOCIAL_AUTH_GSIS_OTP_REDIRECT_URL = "https://app.example/complete/gsis_otp/"
SOCIAL_AUTH_GSIS_PA_REDIRECT_URL = "https://app.example/complete/gsis_pa/"

SOCIAL_AUTH_GSIS_DEBUG = False
