"""End-to-end login flows for every GSIS backend, with GSIS mocked.

Each test goes through the real social_django views: POST to
/login/<backend>/ (redirect to GSIS), then GET to /complete/<backend>/
(the GSIS callback), with the token and userinfo endpoints mocked.

The tests record the current behaviour. Where that behaviour is a known
issue (for example an error that ends in a 500 instead of the login error
page), the test says so in a "Known issue" comment.

The test settings do not install SocialAuthExceptionMiddleware, so errors
reach the test as exceptions. With the middleware installed, as the README
recommends, subclasses of SocialAuthBaseException become a redirect to
SOCIAL_AUTH_LOGIN_ERROR_URL and any other exception is a 500 (see
test_exception_middleware_handles_only_social_auth_errors).
"""

from dataclasses import dataclass
from importlib.metadata import version
from urllib.parse import parse_qs, urlparse
from xml.parsers.expat import ExpatError

import pytest
import requests
import responses
import social_core.exceptions
from django.contrib.auth import get_user_model
from django.test import Client
from social_core.exceptions import SocialAuthBaseException
from social_django.models import UserSocialAuth

CORE_VERSION = tuple(int(part) for part in version("social-auth-core").split(".")[:2])
CORE_MAJOR = CORE_VERSION[0]

TAX_ID = "123456789"

# Attribute values are padded on purpose: the backend strips them.
USERINFO_XML = (
    f'<root><userinfo userid="u" taxid="{TAX_ID} " lastname=" ΠΑΠΑΔΟΠΟΥΛΟΣ" '
    'firstname="ΓΙΩΡΓΟΣ " fathername="" mothername="" birthyear=""/></root>'
)

TOKEN_OK = {"json": {"access_token": "AT", "token_type": "bearer", "expires_in": 3600}}
USERINFO_OK = {"body": USERINFO_XML}


@dataclass(frozen=True)
class Flow:
    name: str
    base: str
    key: str
    redirect_url: str
    username: str

    @property
    def secret(self):
        # tests/settings.py names each secret after its key.
        return self.key.replace("key-", "secret-", 1)


CITIZEN_REDIRECT = "https://app.example/complete/gsis/"
OTP_REDIRECT = "https://app.example/complete/gsis_otp/"
PA_REDIRECT = "https://app.example/complete/gsis_pa/"

GSIS = Flow(
    "gsis",
    "https://www1.gsis.gr/oauth2server",
    "key-gsis",
    CITIZEN_REDIRECT,
    f"gsis-{TAX_ID}",
)
GSIS_TESTING = Flow(
    "gsis_testing",
    "https://test.gsis.gr/oauth2server",
    "key-gsis-testing",
    CITIZEN_REDIRECT,
    f"gsis-{TAX_ID}",
)
GSIS_OTP = Flow(
    "gsis_otp",
    "https://www1.gsis.gr/oauth2serverotp",
    "key-gsis-otp",
    OTP_REDIRECT,
    f"gsis-{TAX_ID}",
)
GSIS_OTP_TESTING = Flow(
    "gsis_otp_testing",
    "https://test.gsis.gr/oauth2serverotp",
    "key-gsis-otp-testing",
    OTP_REDIRECT,
    f"gsis-{TAX_ID}",
)
GSIS_PA = Flow(
    "gsis_pa",
    "https://www1.gsis.gr/oauth2servergov",
    "key-gsis-pa",
    PA_REDIRECT,
    f"gsis-pa-{TAX_ID}",
)
GSIS_PA_TESTING = Flow(
    "gsis_pa_testing",
    "https://test.gsis.gr/oauth2servergov",
    "key-gsis-pa-testing",
    PA_REDIRECT,
    f"gsis-pa-{TAX_ID}",
)

CITIZEN_FLOWS = [GSIS, GSIS_TESTING, GSIS_OTP, GSIS_OTP_TESTING]
PA_FLOWS = [GSIS_PA, GSIS_PA_TESTING]
ALL_FLOWS = CITIZEN_FLOWS + PA_FLOWS


def by_name(flows):
    return pytest.mark.parametrize("flow", flows, ids=[f.name for f in flows])


def expected_exception(new_name, old_name):
    """The exception class social_user raises on the installed core."""
    name = new_name if CORE_MAJOR >= 6 else old_name
    return getattr(social_core.exceptions, name)


def start_login(client, flow):
    """POST /login/<backend>/ and return the query of the GSIS redirect."""
    response = client.post(f"/login/{flow.name}/")
    assert response.status_code == 302
    location = response["Location"]
    assert location.startswith(f"{flow.base}/oauth/authorize?"), location
    return parse_qs(urlparse(location).query)


def complete_login(
    client, flow, state, *, token=TOKEN_OK, userinfo=USERINFO_OK, params=None
):
    """GET /complete/<backend>/ with GSIS mocked; return response and calls.

    ``token`` and ``userinfo`` are the mocked GSIS responses (keyword
    arguments for ``responses.add``); None leaves the endpoint unmocked, so
    any request to it fails. ``params`` replaces the callback query string.

    Unused mocks are allowed, because a failing token request means the
    userinfo endpoint is never called. Tests that need both calls check them
    with assert_gsis_calls.
    """
    if params is None:
        params = {"code": "CODE", "state": state}
    with responses.RequestsMock(assert_all_requests_are_fired=False) as rsps:
        if token is not None:
            rsps.add(responses.POST, f"{flow.base}/oauth/token", **token)
        if userinfo is not None:
            rsps.add(responses.GET, f"{flow.base}/userinfo?format=xml", **userinfo)
        response = client.get(f"/complete/{flow.name}/", params)
        calls = list(rsps.calls)
    return response, calls


def login(client, flow, **kwargs):
    query = start_login(client, flow)
    return complete_login(client, flow, query["state"][0], **kwargs)


def assert_nobody_logged_in(client):
    assert not get_user_model().objects.exists()
    assert not UserSocialAuth.objects.exists()
    assert "_auth_user_id" not in client.session


@pytest.fixture
def client():
    return Client()


# --- Step 1: start of the login -------------------------------------------


@pytest.mark.django_db
@by_name(ALL_FLOWS)
def test_login_redirects_to_gsis_authorize(client, flow):
    query = start_login(client, flow)

    assert query["client_id"] == [flow.key]
    assert query["redirect_uri"] == [flow.redirect_url]
    assert query["response_type"] == ["code"]
    assert query["scope"] == ["read"]
    assert query["state"][0]


@pytest.mark.django_db
def test_login_rejects_get(client):
    response = client.get("/login/gsis/")
    assert response.status_code == 405


@pytest.mark.django_db
def test_login_requires_csrf_token():
    client = Client(enforce_csrf_checks=True)
    assert client.post("/login/gsis/").status_code == 403

    token = "a" * 32
    client.cookies["csrftoken"] = token
    response = client.post("/login/gsis/", {"csrfmiddlewaretoken": token})
    assert response.status_code == 302


# --- Step 2: GSIS callback --------------------------------------------------


def assert_gsis_calls(calls, flow, state):
    token_call, userinfo_call = calls
    assert token_call.request.url == f"{flow.base}/oauth/token"
    token_body = parse_qs(token_call.request.body)
    # Each backend, *_testing included, sends its own key and secret.
    assert token_body["client_id"] == [flow.key]
    assert token_body["client_secret"] == [flow.secret]
    assert token_body["code"] == ["CODE"]
    assert token_body["state"] == [state]
    assert token_body["scope"] == ["read"]
    assert token_body["redirect_uri"] == [flow.redirect_url]
    assert userinfo_call.request.url == f"{flow.base}/userinfo?format=xml"
    assert userinfo_call.request.headers["Authorization"] == "Bearer AT"


def assert_logged_in(client, response, user):
    assert response.status_code == 302
    assert response["Location"] == "/done/"
    assert client.session["_auth_user_id"] == str(user.pk)


@pytest.mark.django_db
@by_name(CITIZEN_FLOWS)
def test_citizen_login_creates_user(client, flow):
    query = start_login(client, flow)
    state = query["state"][0]
    response, calls = complete_login(client, flow, state)

    User = get_user_model()
    user = User.objects.get()
    assert user.username == flow.username
    assert user.first_name == "ΓΙΩΡΓΟΣ"
    assert user.last_name == "ΠΑΠΑΔΟΠΟΥΛΟΣ"
    assert not user.has_usable_password()

    social = UserSocialAuth.objects.get()
    assert social.provider == flow.name
    assert social.uid == flow.username
    assert social.user == user

    assert_gsis_calls(calls, flow, state)
    assert_logged_in(client, response, user)


@pytest.mark.django_db
@by_name(CITIZEN_FLOWS)
def test_citizen_second_login_reuses_user(flow):
    login(Client(), flow)
    client = Client()
    response, _ = login(client, flow)

    User = get_user_model()
    assert User.objects.count() == 1
    assert UserSocialAuth.objects.count() == 1
    assert_logged_in(client, response, User.objects.get())


@pytest.mark.django_db
@by_name(PA_FLOWS)
def test_pa_login_for_existing_user(client, flow):
    User = get_user_model()
    existing = User.objects.create(username=flow.username)

    query = start_login(client, flow)
    state = query["state"][0]
    response, calls = complete_login(client, flow, state)

    assert User.objects.count() == 1
    existing.refresh_from_db()
    assert existing.first_name == "ΓΙΩΡΓΟΣ"
    assert existing.last_name == "ΠΑΠΑΔΟΠΟΥΛΟΣ"

    social = UserSocialAuth.objects.get()
    assert social.provider == flow.name
    assert social.uid == flow.username
    assert social.user == existing

    assert_gsis_calls(calls, flow, state)
    assert_logged_in(client, response, existing)


@pytest.mark.django_db
@by_name(PA_FLOWS)
def test_pa_login_refused_for_unknown_user(client, flow):
    error = expected_exception("AuthPolicyError", "AuthForbidden")

    with pytest.raises(error):
        login(client, flow)

    assert_nobody_logged_in(client)


@pytest.mark.django_db
@by_name([GSIS, GSIS_PA])
def test_login_refused_when_uid_is_linked_to_another_user(client, flow):
    """A GSIS account already linked to a different local user is refused."""
    error = expected_exception("AuthAssociationError", "AuthAlreadyAssociated")
    User = get_user_model()
    User.objects.create(username=flow.username)
    other = User.objects.create(username="someone-else")
    UserSocialAuth.objects.create(provider=flow.name, uid=flow.username, user=other)

    with pytest.raises(error):
        login(client, flow)

    assert UserSocialAuth.objects.get().user == other
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
@by_name(CITIZEN_FLOWS)
def test_citizen_login_links_existing_local_user(client, flow):
    """A local gsis-<tax id> user without a GSIS link is linked, not duplicated."""
    User = get_user_model()
    existing = User.objects.create_user(username=flow.username, password="pw")

    response, _ = login(client, flow)

    assert User.objects.count() == 1
    social = UserSocialAuth.objects.get()
    assert social.uid == flow.username
    assert social.user == existing
    existing.refresh_from_db()
    assert existing.first_name == "ΓΙΩΡΓΟΣ"
    assert existing.last_name == "ΠΑΠΑΔΟΠΟΥΛΟΣ"
    # The pipeline leaves the password of an existing user alone.
    assert existing.check_password("pw")
    assert_logged_in(client, response, existing)


@pytest.mark.django_db
@by_name(PA_FLOWS)
def test_pa_second_login_reuses_user(flow):
    User = get_user_model()
    User.objects.create(username=flow.username)
    login(Client(), flow)
    client = Client()
    response, _ = login(client, flow)

    assert User.objects.count() == 1
    assert UserSocialAuth.objects.count() == 1
    assert_logged_in(client, response, User.objects.get())


@pytest.mark.django_db
@by_name([GSIS, GSIS_PA])
def test_login_with_link_created_by_social_auth_gsis_058(client, flow):
    """A UserSocialAuth row created by social-auth-gsis 0.5.8 keeps working.

    0.5.8 stored the same provider and uid. It had no id_key: the column that
    social-auth-app-django 7 adds (migration 0018) is "" for such rows.
    """
    User = get_user_model()
    user = User.objects.create(username=flow.username)
    old = UserSocialAuth.objects.create(
        provider=flow.name,
        uid=flow.username,
        user=user,
        extra_data={
            "auth_time": 1700000000,
            "access_token": "OLD",
            "token_type": "bearer",
            "expires": 3600,
        },
    )

    response, _ = login(client, flow)

    assert User.objects.count() == 1
    social = UserSocialAuth.objects.get()
    assert social.pk == old.pk
    assert social.user == user
    assert social.extra_data["access_token"] == "AT"
    assert getattr(social, "id_key", "") == ""
    assert_logged_in(client, response, user)


# --- SOCIAL_AUTH_GSIS_DEBUG ---------------------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize(
    "debug, gsis_debug, printed",
    [(True, True, True), (True, False, False), (False, True, False)],
    ids=["both-on", "gsis-debug-off", "django-debug-off"],
)
def test_gsis_debug_prints_userinfo(
    client, settings, capsys, debug, gsis_debug, printed
):
    settings.DEBUG = debug
    settings.SOCIAL_AUTH_GSIS_DEBUG = gsis_debug

    response, _ = login(client, GSIS)

    assert response.status_code == 302
    output = capsys.readouterr().out
    assert (f"GSIS USER DATA: {USERINFO_XML}" in output) is printed


@pytest.mark.django_db
def test_missing_gsis_debug_setting_is_ignored_without_debug(client, settings):
    settings.DEBUG = False
    del settings.SOCIAL_AUTH_GSIS_DEBUG

    response, _ = login(client, GSIS)

    assert_logged_in(client, response, get_user_model().objects.get())


@pytest.mark.django_db
def test_missing_gsis_debug_setting_fails_with_debug(client, settings):
    # Known issue: with DEBUG = True and no SOCIAL_AUTH_GSIS_DEBUG setting,
    # every login is a 500 (AttributeError). Documented in the README.
    settings.DEBUG = True
    del settings.SOCIAL_AUTH_GSIS_DEBUG

    with pytest.raises(AttributeError):
        login(client, GSIS)

    assert_nobody_logged_in(client)


# --- Errors from GSIS ---------------------------------------------------------


def expected_http_error(status):
    """The exception an HTTP error from GSIS raises on the installed core."""
    if CORE_MAJOR >= 6:
        return social_core.exceptions.AuthProviderError
    names = {
        400: "AuthCanceled",
        401: "AuthForbidden",
        503: "AuthUnreachableProvider",
    }
    if CORE_VERSION >= (5, 1):
        names[403] = "AuthForbidden"
    name = names.get(status)
    return getattr(social_core.exceptions, name) if name else requests.HTTPError


@pytest.mark.django_db
@pytest.mark.parametrize("status", [400, 401, 403, 500, 503])
@pytest.mark.parametrize("endpoint", ["token", "userinfo"])
def test_http_error_from_gsis(client, endpoint, status):
    # Known issue (social-auth-core 5.x only): 500 (and 403 on 5.0.x) raise
    # requests.HTTPError, which is not a social auth error, so the user gets
    # a 500 instead of the login error page. On core 6+ every status raises
    # AuthProviderError.
    failing = {"status": status, "body": "error"}
    with pytest.raises(expected_http_error(status)):
        login(client, GSIS, **{endpoint: failing})

    assert_nobody_logged_in(client)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "xml, error, match",
    [
        (
            '<root><userinfo userid="u" firstname="F" lastname="L"/></root>',
            KeyError,
            "@taxid",
        ),
        (
            '<root><userinfo userid="u" taxid="1" lastname="L"/></root>',
            KeyError,
            "@firstname",
        ),
        (
            '<root><userinfo userid="u" taxid="1" firstname="F"/></root>',
            KeyError,
            "@lastname",
        ),
        ("<root/>", TypeError, "not subscriptable"),
        ("not xml", ExpatError, "syntax error"),
    ],
    ids=["no-taxid", "no-firstname", "no-lastname", "no-userinfo", "not-xml"],
)
def test_unexpected_userinfo_from_gsis(client, xml, error, match):
    # Known issue: an incomplete or invalid userinfo response raises a plain
    # Python error, so the user gets a 500 instead of the login error page.
    with pytest.raises(error, match=match):
        login(client, GSIS, userinfo={"body": xml})

    assert_nobody_logged_in(client)


# --- Callback without a valid authorization ------------------------------------


@pytest.mark.django_db
@pytest.mark.parametrize("with_state", [True, False], ids=["with-state", "no-state"])
def test_user_cancels_at_gsis(client, with_state):
    query = start_login(client, GSIS)
    params = {"error": "access_denied"}
    if with_state:
        params["state"] = query["state"][0]

    # token=None and userinfo=None: a request to GSIS would fail differently.
    with pytest.raises(social_core.exceptions.AuthCanceled):
        complete_login(client, GSIS, None, token=None, userinfo=None, params=params)

    assert_nobody_logged_in(client)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "params, new_name, old_name",
    [
        ({"code": "CODE", "state": "wrong"}, "AuthSessionError", "AuthStateForbidden"),
        ({"code": "CODE", "state": ""}, "AuthInputError", "AuthMissingParameter"),
        ({"code": "CODE"}, "AuthInputError", "AuthMissingParameter"),
    ],
    ids=["wrong-state", "empty-state", "no-state"],
)
def test_callback_with_bad_state_is_refused(client, params, new_name, old_name):
    start_login(client, GSIS)

    with pytest.raises(expected_exception(new_name, old_name)):
        complete_login(client, GSIS, None, token=None, userinfo=None, params=params)

    assert_nobody_logged_in(client)


@pytest.mark.django_db
def test_exception_middleware_handles_only_social_auth_errors(client, settings):
    settings.MIDDLEWARE = [
        *settings.MIDDLEWARE,
        "social_django.middleware.SocialAuthExceptionMiddleware",
    ]
    settings.SOCIAL_AUTH_LOGIN_ERROR_URL = "/login-error/"

    # A social auth error becomes a redirect to the login error page...
    assert issubclass(social_core.exceptions.AuthCanceled, SocialAuthBaseException)
    query = start_login(client, GSIS)
    response, _ = complete_login(
        client,
        GSIS,
        None,
        token=None,
        userinfo=None,
        params={"error": "access_denied", "state": query["state"][0]},
    )
    assert response.status_code == 302
    assert response["Location"].startswith("/login-error/")

    # ...and any other error is a 500.
    no_taxid = '<root><userinfo userid="u" firstname="F" lastname="L"/></root>'
    with pytest.raises(KeyError):
        login(client, GSIS, userinfo={"body": no_taxid})


# --- Already logged in ----------------------------------------------------------


@pytest.mark.django_db
def test_citizen_login_while_logged_in_as_another_user(client):
    # Known issue: the session stays with the user who was already logged
    # in. A gsis-<tax id> user is created and linked to the GSIS account,
    # but nobody is logged in as that user.
    User = get_user_model()
    other = User.objects.create(username="someone-else")
    client.force_login(other)

    response, _ = login(client, GSIS)

    assert response.status_code == 302
    assert response["Location"] == "/done/"
    assert client.session["_auth_user_id"] == str(other.pk)
    gsis_user = User.objects.get(username=GSIS.username)
    assert UserSocialAuth.objects.get().user == gsis_user
