# AGENTS.md

`social-auth-gsis-mindig` is a Django / python-social-auth backend for GSIS, published on PyPI. The package code is in `social_auth_gsis/` and the tests are in `tests/`.

## Tests

- Full matrix, run against the built wheel: `uvx --with tox-uv tox`
- One env: `uvx --with tox-uv tox -e core7`
- Quick run in the dev environment: `uv run pytest`

The tox envs are listed in `pyproject.toml` and in the README's Development section. When you add or remove one, update both.

## Releasing

Publishing is automated by `.github/workflows/publish.yml`:

1. In the PR, bump `version` in `pyproject.toml` (PEP 440, for example `1.0.0a2`, `1.0.0rc1`, `1.0.0`). Also update the version mentioned in `README.md`.
2. Merge the PR into `main`. The workflow runs the tests, builds the package, publishes it to PyPI through trusted publishing, then creates the `v<version>` tag and a GitHub release with the built files. Alpha, beta, rc and dev versions are marked as pre-releases.

If the version in `pyproject.toml` is already on PyPI, the merge runs the tests and doesn't publish. PRs show a warning when the version wasn't bumped. A PR that should not release (docs, tests, CI) doesn't need a bump.

Don't upload to PyPI by hand, and don't create release tags by hand: the workflow does both. To publish again without a new merge, run the workflow manually (`workflow_dispatch`) on `main`.
