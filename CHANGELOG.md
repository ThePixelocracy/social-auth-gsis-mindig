# Changelog

All notable changes to `social-auth-gsis-mindig` are listed here. Versions follow [PEP 440](https://peps.python.org/pep-0440/).

## 1.0.0

First stable release. The code is the same as in `1.0.0a1`; only the package metadata and the documentation change.

- The package is no longer marked as alpha (`Development Status :: 5 - Production/Stable`), so `pip install social-auth-gsis-mindig` installs it without `--pre`.
- The README lists more known issues: errors that end in a 500 instead of the login error page, and HTTP 401/403 from GSIS on social-auth-core 5.x raising the same error as a refused PA login. They will be fixed in a later release.
- Added this changelog.

## 1.0.0a1 (2026-12-11)

First release of the fork. Changes compared to `social-auth-gsis` 0.5.8:

### Compatibility

- Works with social-auth-core 5.x, 6.x and 7.x, with the matching social-auth-app-django 6.x, 7.x and 8.x. social-auth-core 5.0.0 fixes [CVE-2026-57178](https://github.com/advisories/GHSA-3c93-f73f-qc9h). 0.5.8 pins social-auth-core below 5.
- Requires Python 3.10+ and Django 5.2+. Allows xmltodict from 0.13.0 up to 1.x.
- The import name, backend paths, pipeline paths and settings are unchanged (`social_auth_gsis`).

### Errors

- On social-auth-core 6+, the `social_user` pipeline step raises `AuthPolicyError` (PA login for a user that does not exist) and `AuthAssociationError` (GSIS account linked to a different user), because `AuthForbidden` and `AuthAlreadyAssociated` no longer exist there. On social-auth-core 5.x it still raises `AuthForbidden` and `AuthAlreadyAssociated`.

### Packaging

- Published as `social-auth-gsis-mindig`. Built with hatchling instead of Poetry, with `__init__.py` files in `social_auth_gsis` and `social_auth_gsis.pipeline`.

### Tests

- A pytest suite for all GSIS login flows, run through the real `social_django` views with GSIS mocked. It also records the current error behaviour.
- tox envs for social-auth-core 5, 6 and 7, the lowest supported versions, Django 6.0, and Python 3.10 and 3.13, run against the built wheel.

### Documentation

- README rewritten for the fork: requirements, installation, settings, errors, known issues.
- An upgrade guide from `social-auth-gsis`: backup, package swap, login buttons as POST forms, database migrations, exception names and messages, rollback.

### Project

- MIT `LICENSE` file.
- `SECURITY.md` with how to report vulnerabilities privately.
- A GitHub Actions workflow that runs the tests and, when a version bump is merged into `main`, publishes to PyPI through trusted publishing and creates the `v<version>` GitHub release.
