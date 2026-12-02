# Social Auth GSIS (mindig fork)

[Python Social Auth](https://python-social-auth.readthedocs.io/en/latest/) backend for the OAuth 2.0 of [GSIS](https://gsis.gr/en) (TaxisNet), intended for use in [Django applications](https://python-social-auth.readthedocs.io/en/latest/configuration/django.html).

`social-auth-gsis-mindig` is a maintained fork of [`social-auth-gsis`](https://pypi.org/project/social-auth-gsis/) 0.5.8. It works with social-auth-core 5, 6 and 7, so it can be used with versions that fix CVE-2026-57178 (fixed in social-auth-core 5.0.0). The original package pins social-auth-core below 5.

The import name is unchanged: the package is still imported as `social_auth_gsis`, and backend paths, pipeline paths and settings are the same as in `social-auth-gsis`. Coming from `social-auth-gsis`? See [Upgrading from social-auth-gsis](#upgrading-from-social-auth-gsis).

## Requirements

- Python 3.10, or newer
- Django 5.2, or newer
- social-auth-core 5.0.0, or newer (up to 7.x)
- social-auth-app-django 6.0.0, or newer (up to 8.x)
- xmltodict 0.13.0, or newer (up to 1.x)

From xmltodict 1.0.1, a GSIS userinfo response with entity declarations in a `<!DOCTYPE>` is rejected and the login fails (`ValueError` from 1.0.2; 1.0.1 rejects any `<!DOCTYPE>` with `ExpatError`). Earlier versions expand such entities silently. GSIS responses normally have no `<!DOCTYPE>`.

Each social-auth-app-django major version works with exactly one social-auth-core major version, and installing this package picks a matching pair for you:

| social-auth-core | social-auth-app-django | Python  | Django |
| ---------------- | ---------------------- | ------- | ------ |
| 5.x              | 6.x                    | 3.10+   | 5.2+   |
| 6.x              | 7.x                    | 3.10+   | 5.2+   |
| 7.x              | 8.x                    | 3.11+   | 5.2+   |

On Python 3.10 the newest you can get is social-auth-core 6.x, which also includes the CVE fix.

## Installation

`1.0.0a1` is a pre-release, so pip installs it only if you name the version or pass `--pre`.

### pip

```console
pip install social-auth-gsis-mindig==1.0.0a1
```

### Poetry

```console
poetry add social-auth-gsis-mindig@1.0.0a1
```

### uv

```console
uv add social-auth-gsis-mindig==1.0.0a1
```

## Usage

To get the GSIS authentication package working with a Django application, both settings and URLs need to be configured.

### Settings

The best place to get started with integrating Social Auth GSIS in a Django project is the settings.

First, the `social_django` app needs to be added in the [`INSTALLED_APPS`](https://docs.djangoproject.com/en/5.2/ref/settings/#std-setting-INSTALLED_APPS) setting of your Django application:

```py
INSTALLED_APPS = [
    # ...the rest of installed apps
    "social_django",
]
```

Next, `social_django.middleware.SocialAuthExceptionMiddleware` needs to be included in [`MIDDLEWARE`](https://docs.djangoproject.com/en/5.2/ref/settings/#std-setting-MIDDLEWARE), right below the `django.middleware.clickjacking.XFrameOptionsMiddleware`:

```py
MIDDLEWARE = [
    # ...the rest of middleware
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "social_django.middleware.SocialAuthExceptionMiddleware",
]
```

In order to only allow creation of users through the social auth pipeline, the [`SOCIAL_AUTH_PIPELINE`](https://python-social-auth.readthedocs.io/en/latest/configuration/django.html#personalized-configuration) Django Social Auth setting needs to be set to the following value:

```py
SOCIAL_AUTH_PIPELINE = (
    "social_core.pipeline.social_auth.social_details",
    "social_core.pipeline.social_auth.social_uid",
    "social_core.pipeline.social_auth.auth_allowed",
    "social_auth_gsis.pipeline.social_auth.social_user",
    "social_core.pipeline.social_auth.associate_user",
    "social_core.pipeline.social_auth.load_extra_data",
    "social_core.pipeline.user.user_details",
)
```

To configure the credentials and redirect URLs of a Social Auth GSIS backend the appropriate settings need to be set as well:

```py
SOCIAL_AUTH_GSIS_KEY = "oauth2_client_key"
SOCIAL_AUTH_GSIS_SECRET = "oauth2_client_secret"
SOCIAL_AUTH_GSIS_REDIRECT_URL = "https://yourapp.local/authorize/gsis/"
```

Finally, the intended backends should be included in the [`AUTHENTICATION_BACKENDS`](https://docs.djangoproject.com/en/5.2/ref/settings/#std-setting-AUTHENTICATION_BACKENDS) setting:

```py
AUTHENTICATION_BACKENDS = (
    "social_auth_gsis.backends.GSISOAuth2",
    # ...the rest of backends included
)
```

#### Debug output

When both `DEBUG` and `SOCIAL_AUTH_GSIS_DEBUG` are `True`, the backend prints the raw GSIS userinfo response (which contains the user's tax ID and name) to standard output.

If `DEBUG = True`, the `SOCIAL_AUTH_GSIS_DEBUG` setting **must be defined**, otherwise login fails with `AttributeError: 'Settings' object has no attribute 'SOCIAL_AUTH_GSIS_DEBUG'`. Set it to `False` unless you need the output:

```py
SOCIAL_AUTH_GSIS_DEBUG = False
```

### URLs

The URLs of Django Social Auth are required to be included also, in order to authenticate users redirected from GSIS' auth:

```py
from django.urls import include, path
from social_django import views as social_django_views


urlpatterns = [
    path("auth/", include("social_django.urls", namespace="social")),
    # ...the rest of URL patterns
]
```

The ability to explicitly set the backend to be used in a URL for authentication, is also possible:

```py
urlpatterns = [
    path(
        "authorize/gsis/",
        social_django_views.complete,
        kwargs={"backend": "gsis"},
        name="authorize",
    ),
    # ...the rest of URL patterns
]
```

### Login button

Since social-auth-app-django 6.0, the login view (`social:begin`) accepts **only POST requests** with a CSRF token. A plain link (`<a href="...">`) gets `405 Method Not Allowed`. Use a form:

```html
<form method="post" action="{% url 'social:begin' 'gsis' %}">
  {% csrf_token %}
  <input type="hidden" name="next" value="{{ request.GET.next }}">
  <button type="submit">Login with TaxisNet</button>
</form>
```

Replace `'gsis'` with the name of the backend you use (see [Backends](#backends)). The GSIS callback (`social:complete`) is still a GET request and needs no change.

## Backends

The following social auth backends are available in `social_auth_gsis.backends`.

| Class                  | Backend name       | GSIS environment |
| ---------------------- | ------------------ | ---------------- |
| `GSISOAuth2`           | `gsis`             | production       |
| `GSISOAuth2Testing`    | `gsis_testing`     | test             |
| `GSISOTPOAuth2`        | `gsis_otp`         | production       |
| `GSISOTPOAuth2Testing` | `gsis_otp_testing` | test             |
| `GSISPAOAuth2`         | `gsis_pa`          | production       |
| `GSISPAOAuth2Testing`  | `gsis_pa_testing`  | test             |

### `GSISOAuth2`

Used for authentication of citizens. A user is created on first login, with username `gsis-<tax id>`. For testing purposes the `GSISOAuth2Testing` backend should be used instead. The following settings are required:

- `SOCIAL_AUTH_GSIS_KEY`
- `SOCIAL_AUTH_GSIS_SECRET`
- `SOCIAL_AUTH_GSIS_REDIRECT_URL`

### `GSISOTPOAuth2`

Used for authentication of citizens, requiring also OTP verification. Users are created and named as with `GSISOAuth2`. For testing purposes the `GSISOTPOAuth2Testing` backend should be used instead. The following settings are required:

- `SOCIAL_AUTH_GSIS_OTP_KEY`
- `SOCIAL_AUTH_GSIS_OTP_SECRET`
- `SOCIAL_AUTH_GSIS_OTP_REDIRECT_URL`

### `GSISPAOAuth2`

Used for authentication of public sector employees (PA for Public Administration). Users are **not** created on login: a user with username `gsis-pa-<tax id>` must already exist, otherwise the login is refused (see [Errors](#errors)). For testing purposes the `GSISPAOAuth2Testing` backend should be used instead. The following settings are required:

- `SOCIAL_AUTH_GSIS_PA_KEY`
- `SOCIAL_AUTH_GSIS_PA_SECRET`
- `SOCIAL_AUTH_GSIS_PA_REDIRECT_URL`

### Testing backends

Each `*Testing` backend talks to `test.gsis.gr` and has its own backend name, so it reads its **own key and secret**, named after the backend name. The redirect URL setting is shared with the production backend:

| Backend            | Key and secret settings                                                  | Redirect URL setting                |
| ------------------ | ------------------------------------------------------------------------ | ----------------------------------- |
| `gsis_testing`     | `SOCIAL_AUTH_GSIS_TESTING_KEY`, `SOCIAL_AUTH_GSIS_TESTING_SECRET`         | `SOCIAL_AUTH_GSIS_REDIRECT_URL`     |
| `gsis_otp_testing` | `SOCIAL_AUTH_GSIS_OTP_TESTING_KEY`, `SOCIAL_AUTH_GSIS_OTP_TESTING_SECRET` | `SOCIAL_AUTH_GSIS_OTP_REDIRECT_URL` |
| `gsis_pa_testing`  | `SOCIAL_AUTH_GSIS_PA_TESTING_KEY`, `SOCIAL_AUTH_GSIS_PA_TESTING_SECRET`   | `SOCIAL_AUTH_GSIS_PA_REDIRECT_URL`  |

## Errors

`social_auth_gsis.pipeline.social_auth.social_user` raises these errors. Their names depend on the social-auth-core version:

| Situation                                                                | social-auth-core 5.x    | social-auth-core 6+    |
| ------------------------------------------------------------------------ | ----------------------- | ---------------------- |
| PA login for a user that does not exist                                  | `AuthForbidden`         | `AuthPolicyError`      |
| The GSIS account is already linked to a different user than `gsis-<tax id>` / `gsis-pa-<tax id>` | `AuthAlreadyAssociated` | `AuthAssociationError` |

Both are imported from `social_core.exceptions` and are subclasses of `AuthException`. `SocialAuthExceptionMiddleware` handles them as before.

## Upgrading from social-auth-gsis

These steps take a project from `social-auth-gsis` 0.5.x (social-auth-core 4.x, social-auth-app-django 5.x) to `social-auth-gsis-mindig`. Your settings, `AUTHENTICATION_BACKENDS`, `SOCIAL_AUTH_PIPELINE` and URLs stay the same.

### 1. Python and Django

social-auth-app-django 6+ requires **Python 3.10+** and **Django 5.2+**; social-auth-core 7 requires **Python 3.11+**. Upgrade Python and Django first, if needed, following the [Django release notes](https://docs.djangoproject.com/en/5.2/releases/), and make sure your project works before you continue.

### 2. Replace the package

Both packages install the same `social_auth_gsis` folder, so **remove the old package first**:

```console
pip uninstall social-auth-gsis
pip install social-auth-gsis-mindig==1.0.0a1
```

In your requirements file, replace `social-auth-gsis` with `social-auth-gsis-mindig`, and remove (or raise) any pins of `social-auth-core` and `social-auth-app-django`:

```diff
-social-auth-gsis==0.5.8
-social-auth-core==4.5.6
-social-auth-app-django==5.4.3
+social-auth-gsis-mindig==1.0.0a1
```

If you pin them on purpose, pick a matching pair from the table in [Requirements](#requirements), for example `social-auth-core>=6,<7` with `social-auth-app-django>=7,<8`.

With Poetry: `poetry remove social-auth-gsis` and then `poetry add social-auth-gsis-mindig@1.0.0a1`.

### 3. Login buttons become POST forms

social-auth-app-django 6+ only accepts POST, with a CSRF token, on the login view. Every login link such as:

```html
<a href="{% url 'social:begin' 'gsis' %}">Login with TaxisNet</a>
```

must become a form:

```html
<form method="post" action="{% url 'social:begin' 'gsis' %}">
  {% csrf_token %}
  <button type="submit">Login with TaxisNet</button>
</form>
```

Search your templates (and any JavaScript or emails) for `social:begin` and for hard-coded `/login/gsis` URLs. A link left as-is returns `405 Method Not Allowed`.

### 4. Database migrations

The new social-auth-app-django versions add migrations to `social_django`:

| Migration                                              | Added in social-auth-app-django | What it does                                         |
| ------------------------------------------------------ | ------------------------------- | ---------------------------------------------------- |
| `0017_usersocialauth_user_social_auth_uid_required`    | 5.9                             | Adds a check constraint: `uid` must not be empty     |
| `0018_usersocialauth_id_key` … `0022_nonce_timestamp_index` | 7.0 and later              | Adds the `id_key` column, nonce changes, data backfills |

**Before migrating, check for rows with an empty `uid`.** If any exist, `0017` fails with `IntegrityError: CHECK constraint failed: user_social_auth_uid_required` (the exact message depends on the database). This only applies if you are coming from social-auth-app-django older than 5.9; if `0017` is already applied, skip this check.

```console
python manage.py showmigrations social_django
```

```console
python manage.py shell -c "from social_django.models import UserSocialAuth; print(UserSocialAuth.objects.filter(uid='').count())"
```

or in SQL:

```sql
SELECT id, provider, user_id FROM social_auth_usersocialauth WHERE uid = '';
```

GSIS backends always store `gsis-<tax id>` or `gsis-pa-<tax id>` as `uid`, so empty rows come from elsewhere. Decide what to do with them (usually delete them, after a backup), then migrate:

```console
python manage.py migrate social_django
```

Existing GSIS logins keep working after the migration: users log in to the same accounts. On social-auth-app-django 7+, rows created before the upgrade keep an empty `id_key`; this does not affect GSIS logins.

### 5. Exception names (social-auth-core 6+ only)

If you end up on social-auth-core 6 or 7, `AuthForbidden` and `AuthAlreadyAssociated` no longer exist (see [Errors](#errors)). Any of your own code that imports them fails with `ImportError`:

```diff
-from social_core.exceptions import AuthAlreadyAssociated, AuthForbidden
+from social_core.exceptions import AuthAssociationError, AuthPolicyError
```

If your code must run on both social-auth-core 5 and 6+, import them like this:

```py
try:  # social-auth-core >= 6
    from social_core.exceptions import AuthAssociationError, AuthPolicyError
except ImportError:  # social-auth-core 5.x
    from social_core.exceptions import AuthAlreadyAssociated as AuthAssociationError
    from social_core.exceptions import AuthForbidden as AuthPolicyError
```

Search for these names in your code, templates and custom error pages (for example a `SOCIAL_AUTH_LOGIN_ERROR_URL` view that checks the exception class).

### 6. Check

- Log in with each GSIS backend you use, preferably against the `*Testing` backends first.
- For `gsis_pa`, check that a known employee can log in and an unknown tax ID is refused.

## Development

The tests use pytest and go through the real `social_django` views with GSIS mocked. [tox](https://tox.wiki/) runs them against the built wheel, with each supported social-auth-core major version:

```console
uvx --with tox-uv tox
```

| tox env     | social-auth-core | social-auth-app-django | Django |
| ----------- | ---------------- | ---------------------- | ------ |
| `core5-min` | 5.0.0 (and xmltodict 0.13.0) | 6.0.0          | 5.2    |
| `core5`     | 5.x              | 6.x                    | 5.2    |
| `core6`     | 6.x              | 7.x                    | 5.2    |
| `core7`     | 7.x              | 8.x                    | 5.2    |
| `django60`  | 7.x              | 8.x                    | 6.0    |
| `py310-core5` | 5.x (Python 3.10) | 6.x                 | 5.2    |
| `py313-core7` | 7.x (Python 3.13) | 8.x                 | 5.2    |

The other envs use the Python that runs tox. The `py310-*` and `py313-*` envs need Python 3.10 and 3.13; you can install them with `uv python install 3.10 3.13`.

Run one env with `uvx --with tox-uv tox -e core7`. To run the tests directly in a development environment: `uv run pytest`.

## License

MIT, see [LICENSE](LICENSE).
