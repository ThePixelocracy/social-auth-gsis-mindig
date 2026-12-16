# Social Auth GSIS (mindig fork)

[Python Social Auth](https://python-social-auth.readthedocs.io/en/latest/) backend for the OAuth 2.0 of [GSIS](https://gsis.gr/en) (TaxisNet), intended for use in [Django applications](https://python-social-auth.readthedocs.io/en/latest/configuration/django.html).

`social-auth-gsis-mindig` is a maintained fork of [`social-auth-gsis`](https://pypi.org/project/social-auth-gsis/) 0.5.8. It works with social-auth-core 5, 6 and 7, so it can be used with versions that fix [CVE-2026-57178](https://github.com/advisories/GHSA-3c93-f73f-qc9h) (GHSA-3c93-f73f-qc9h, fixed in social-auth-core 5.0.0). The original package pins social-auth-core below 5.

"mindig" in the name refers to the Greek Ministry of Digital Governance (mindigital). The package is maintained by its [maintainers](#maintainers).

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

### pip

```console
pip install social-auth-gsis-mindig==1.0.0
```

### Poetry

```console
poetry add social-auth-gsis-mindig@1.0.0
```

### uv

```console
uv add social-auth-gsis-mindig==1.0.0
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

## Known issues

- A GSIS login while another user is already logged in keeps that user logged in, and creates and links the `gsis-<tax id>` user without logging in as it. `social-auth-gsis` 0.5.8 with social-auth-core 4.5 and social-auth-app-django 5.4 does the same, so this is not a change from the upgrade.

The following issues end in a server error (500) instead of the login error page, because the error raised is not a social auth error, so `SocialAuthExceptionMiddleware` does not handle it. They will be fixed in a later release:

- An incomplete or invalid userinfo response from GSIS (missing `taxid`, `firstname` or `lastname`, no `userinfo` element, or a body that is not XML) raises `KeyError`, `TypeError` or `ExpatError`.
- With social-auth-core 5.x, an HTTP error from GSIS that core does not map to a social auth error (for example 500, and 403 on 5.0.x) raises `requests.HTTPError`. With core 6 and 7 every HTTP error from GSIS raises `AuthProviderError`.
- With `DEBUG = True` and no `SOCIAL_AUTH_GSIS_DEBUG` setting, every login raises `AttributeError` (see [Debug output](#debug-output)).

With social-auth-core 5.x, an HTTP 401 from GSIS (and 403 from 5.1) raises `AuthForbidden`, the same error as a PA login for a user that does not exist (see [Errors](#errors)), so the two cannot be told apart by the exception class. This will also be fixed in a later release.

## Upgrading from social-auth-gsis

These steps take a project from `social-auth-gsis` 0.5.x (social-auth-core 4.x, social-auth-app-django 5.x) to `social-auth-gsis-mindig`. Your settings, `AUTHENTICATION_BACKENDS`, `SOCIAL_AUTH_PIPELINE` and URLs stay the same. If something goes wrong, see [Rolling back](#rolling-back).

### 1. Python and Django

social-auth-app-django 6+ requires **Python 3.10+** and **Django 5.2+**; social-auth-core 7 requires **Python 3.11+**. Upgrade Python and Django first, if needed, following the [Django release notes](https://docs.djangoproject.com/en/5.2/releases/), and make sure your project works before you continue.

### 2. Back up and check the database

Do this step **before you replace the package**, while `social-auth-gsis` is still installed. social-auth-app-django 7+ adds a column to the `social_django` models that the database only gets when you migrate, so with it installed commands such as `dumpdata` fail until then.

Back up the whole database with your database's own tool (for example `pg_dump`). Also keep a copy of the GSIS links in a form Django can load again:

```console
python manage.py dumpdata social_django.usersocialauth --indent 2 > usersocialauth-backup.json
```

Write down which `social_django` migrations are applied. The last one is the migration to go back to if you need to [roll back](#rolling-back):

```console
python manage.py showmigrations social_django
```

If `0017_usersocialauth_user_social_auth_uid_required` is not applied yet (you are on social-auth-app-django older than 5.5.0), **check for rows with an empty `uid`**. Migration `0017` fails on them with `IntegrityError: CHECK constraint failed: user_social_auth_uid_required` (the exact message depends on the database):

```console
python manage.py shell -c "from social_django.models import UserSocialAuth; print(UserSocialAuth.objects.filter(uid='').count())"
```

or in SQL:

```sql
SELECT id, provider, user_id FROM social_auth_usersocialauth WHERE uid = '';
```

GSIS backends always store `gsis-<tax id>` or `gsis-pa-<tax id>` as `uid`, so empty rows come from elsewhere. A row without a `uid` cannot be used to log in, so usually you delete them (the backup above keeps a copy):

```console
python manage.py shell -c "from social_django.models import UserSocialAuth; print(UserSocialAuth.objects.filter(uid='').delete())"
```

or in SQL:

```sql
DELETE FROM social_auth_usersocialauth WHERE uid = '';
```

### 3. Replace the package

Both packages install the same `social_auth_gsis` folder, so **remove the old package first**, then install the new one:

```console
pip uninstall social-auth-gsis
pip install social-auth-gsis-mindig==1.0.0
```

Check that only the new package is installed:

```console
pip list | grep social-auth-gsis
```

The output must list `social-auth-gsis-mindig` and no `social-auth-gsis`.

**If you uninstall the old package after installing the new one**, the uninstall deletes `social_auth_gsis/backends.py` and `social_auth_gsis/pipeline/social_auth.py`, because both packages own these files. `pip list` still shows `social-auth-gsis-mindig`, but Django fails to start with:

```text
ModuleNotFoundError: No module named 'social_auth_gsis.backends'
```

To fix it, reinstall the new package; `--no-deps` keeps your other packages as they are:

```console
pip install --force-reinstall --no-deps social-auth-gsis-mindig==1.0.0
```

In your requirements file, replace `social-auth-gsis` with `social-auth-gsis-mindig`, and remove (or raise) any pins of `social-auth-core` and `social-auth-app-django`:

```diff
-social-auth-gsis==0.5.8
-social-auth-core==4.5.6
-social-auth-app-django==5.4.3
+social-auth-gsis-mindig==1.0.0
```

If you pin them on purpose, pick a matching pair from the table in [Requirements](#requirements), for example `social-auth-core>=6,<7` with `social-auth-app-django>=7,<8`.

With Poetry, run the two commands one after the other:

```console
poetry remove social-auth-gsis
poetry add social-auth-gsis-mindig@1.0.0
```

With uv, the same:

```console
uv remove social-auth-gsis
uv add social-auth-gsis-mindig==1.0.0
```

If you use `uv pip` instead of a uv project, run `uv pip uninstall social-auth-gsis` and then `uv pip install social-auth-gsis-mindig==1.0.0`. To restore deleted files: `uv pip install --reinstall --no-deps social-auth-gsis-mindig==1.0.0`.

### 4. Login buttons become POST forms

social-auth-app-django 6+ only accepts POST, with a CSRF token, on the login view. Every login link such as:

```html
<a href="{% url 'social:begin' 'gsis' %}">Login with TaxisNet</a>
```

must become a form:

```html
<form method="post" action="{% url 'social:begin' 'gsis' %}">
  {% csrf_token %}
  <input type="hidden" name="next" value="{{ request.GET.next }}">
  <button type="submit">Login with TaxisNet</button>
</form>
```

The `next` field keeps the page the user goes to after logging in, as the `?next=` of a link did.

Search your templates (and any JavaScript or emails) for `social:begin` and for hard-coded `/login/gsis` URLs. A link left as-is returns `405 Method Not Allowed`.

### 5. Database migrations

The new social-auth-app-django versions add these migrations to `social_django`:

| Migration                                            | Added in social-auth-app-django | What it does                                                         |
| ---------------------------------------------------- | ------------------------------- | -------------------------------------------------------------------- |
| `0017_usersocialauth_user_social_auth_uid_required`  | 5.5.0                           | Adds a check constraint: `uid` must not be empty                     |
| `0018_usersocialauth_id_key`                         | 7.0.0                           | Adds the `id_key` column, `""` for existing rows                     |
| `0019_oidc_nonce_lifetime`                           | 7.0.0                           | Gives stored OpenID Connect nonces a lifetime (data only)            |
| `0020_backfill_id_keys`                              | 7.1.0                           | Fills `id_key` for rows of built-in social-core backends (data only) |
| `0021_repair_twitch_id_keys`                         | 7.2.0                           | Corrects `id_key` for Twitch rows (data only)                        |
| `0022_nonce_timestamp_index`                         | 7.2.0                           | Adds an index on the nonce timestamp                                 |

Which ones you get depends on the social-auth-core version you end up on: with core 5 (social-auth-app-django 6.x) up to `0017`, with core 6 or 7 (social-auth-app-django 7.x or 8.x) up to `0022`.

If you skipped the empty `uid` check of [step 2](#2-back-up-and-check-the-database), run it now, before migrating; the SQL queries there work with any package version. Then migrate:

```console
python manage.py migrate social_django
```

Existing GSIS logins keep working after the migration: users log in to the same accounts. GSIS rows keep an empty `id_key` (migration `0020` only fills it for social-core's own backends); this does not affect GSIS logins.

### 6. Exception names and messages (social-auth-core 6+ only)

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

The error **messages** change too. `SocialAuthExceptionMiddleware` shows the message to the user (as a Django message, or in the `?message=` of the error URL), so check any page or test that matches its text:

| Situation                                   | social-auth-core 5.x                                     | social-auth-core 6 and 7                                                                                                  |
| ------------------------------------------- | -------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------- |
| PA login for a user that does not exist     | `Your credentials aren't allowed`                        | `Authentication is not allowed by the application policy.`                                                                |
| GSIS account linked to a different user     | `This account is already in use.`                        | `This identity is already associated with another account.`                                                               |
| Callback with a wrong `state`               | `Wrong state parameter given.`                           | `The authentication session is unavailable. Please restart login.`                                                        |
| Callback without a `state`                  | `Missing needed parameter state`                         | `A required authentication parameter is missing.`                                                                         |
| GSIS answers with an HTTP error             | Depends on the status; some statuses give a 500          | `The authentication provider rejected the request.` (4xx) or `The authentication provider is temporarily unavailable.` (5xx) |
| User cancels at GSIS (`error=access_denied`) | `Authentication process canceled`                       | `Authentication process canceled` (unchanged)                                                                             |

### 7. Other backends and your own code

Installing this package can upgrade social-auth-core to 5, 6 or 7 and social-auth-app-django to 6, 7 or 8 (see [Requirements](#requirements)). Those releases also change other backends and custom code, for example:

- From social-auth-core 5.1, OpenID Connect backends, including ones you wrote yourself, check the `azp` claim of the ID token and reject the login if it doesn't match your client ID.
- From social-auth-core 6, most specialized exception classes, such as `AuthTokenError`, were replaced by new ones, such as `AuthResponseError`. Code that catches `AuthException` keeps working.
- From social-auth-core 6, pipeline steps no longer receive a `request` argument; use `strategy.request` instead.

If your project uses other backends or has its own pipeline steps, read the [social-auth-core](https://github.com/python-social-auth/social-core/blob/master/CHANGELOG.md) and [social-auth-app-django](https://github.com/python-social-auth/social-app-django/blob/master/CHANGELOG.md) changelogs, and test every login method before you deploy to production.

### 8. Check

- Log in with each GSIS backend you use, preferably against the `*Testing` backends first.
- For `gsis_pa`, check that a known employee can log in and an unknown tax ID is refused.
- Log in with every other backend your project uses (see [step 7](#7-other-backends-and-your-own-code)).

### Rolling back

To go back to `social-auth-gsis`, follow these steps in this order.

> **Warning:** rolling back brings back social-auth-core 4.x, which is affected by CVE-2026-57178. Use it only as a temporary measure.

1. Back up the database as it is now.
2. **While `social-auth-gsis-mindig` is still installed**, undo the new `social_django` migrations: migrate back to the last migration that was applied before the upgrade (the one you wrote down in [step 2](#2-back-up-and-check-the-database)). Coming from social-auth-app-django 5.4.x or older, that is `0016`:

   ```console
   python manage.py migrate social_django 0016
   ```

   The old packages do not contain the newer migration files, so once you reinstall them Django can no longer undo those migrations. Undoing `0018` drops the `id_key` column; `0019` to `0021` change data only and are undone without changes.
3. Remove the new package, then install the old ones, in this order (see [step 3](#3-replace-the-package) for why):

   ```console
   pip uninstall social-auth-gsis-mindig
   pip install social-auth-gsis==0.5.8 social-auth-core==4.5.6 social-auth-app-django==5.4.3
   ```

   Use the versions you had before the upgrade, and restore them in your requirements file.
4. If you changed your own code to the new exception names without the `try`/`except` of [step 6](#6-exception-names-and-messages-social-auth-core-6-only), change it back.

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

### Releasing

To release, bump `version` in `pyproject.toml` in the PR, then merge it into `main`. The [publish workflow](https://github.com/ThePixelocracy/social-auth-gsis-mindig/blob/main/.github/workflows/publish.yml) runs the tests, publishes the new version to PyPI and creates a `v<version>` GitHub release. A merge without a version bump doesn't publish anything.

## Maintainers

- Marilena Kadrevi
- Antonios Kritsas

`social-auth-gsis`, which this package is a fork of, was written by Paris Kasidiaris.

Report bugs and ask questions in [GitHub issues](https://github.com/ThePixelocracy/social-auth-gsis-mindig/issues). Report security vulnerabilities privately, as described in [SECURITY.md](https://github.com/ThePixelocracy/social-auth-gsis-mindig/blob/main/SECURITY.md).

## License

MIT, see [LICENSE](https://github.com/ThePixelocracy/social-auth-gsis-mindig/blob/main/LICENSE).
