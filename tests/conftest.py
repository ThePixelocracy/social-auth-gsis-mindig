from importlib.metadata import version

import django
import social_auth_gsis


def pytest_report_header(config):
    # Show which versions and which copy of the package each run tested.
    return [
        f"django={django.get_version()} "
        f"social-auth-core={version('social-auth-core')} "
        f"social-auth-app-django={version('social-auth-app-django')}",
        f"social_auth_gsis imported from: {social_auth_gsis.__file__}",
    ]
