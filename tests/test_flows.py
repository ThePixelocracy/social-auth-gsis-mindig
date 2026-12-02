"""End-to-end login flows for every GSIS backend, with GSIS mocked.

Each test goes through the real social_django views: POST to
/login/<backend>/ (redirect to GSIS), then GET to /complete/<backend>/
(the GSIS callback), with the token and userinfo endpoints mocked.
"""

from dataclasses import dataclass
from importlib.metadata import version
from urllib.parse import parse_qs, urlparse

import pytest
import responses
import social_core.exceptions
from django.contrib.auth import get_user_model
from django.test import Client
from social_django.models import UserSocialAuth

CORE_MAJOR = int(version("social-auth-core").split(".")[0])

TAX_ID = "123456789"

# Attribute values are padded on purpose: the backend strips them.
USERINFO_XML = (
    f'<root><userinfo userid="u" taxid="{TAX_ID} " lastname=" ΠΑΠΑΔΟΠΟΥΛΟΣ" '
    'firstname="ΓΙΩΡΓΟΣ " fathername="" mothername="" birthyear=""/></root>'
)


@dataclass(frozen=True)
class Flow:
    name: str
    base: str
    key: str
    redirect_url: str
    username: str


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


def complete_login(client, flow, state):
    """GET /complete/<backend>/ with GSIS mocked; return response and calls."""
    with responses.RequestsMock() as rsps:
        rsps.add(
            responses.POST,
            f"{flow.base}/oauth/token",
            json={"access_token": "AT", "token_type": "bearer", "expires_in": 3600},
        )
        rsps.add(
            responses.GET,
            f"{flow.base}/userinfo?format=xml",
            body=USERINFO_XML,
        )
        response = client.get(
            f"/complete/{flow.name}/", {"code": "CODE", "state": state}
        )
        calls = list(rsps.calls)
    return response, calls


def login(client, flow):
    query = start_login(client, flow)
    return complete_login(client, flow, query["state"][0])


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

    assert not get_user_model().objects.exists()
    assert not UserSocialAuth.objects.exists()
    assert "_auth_user_id" not in client.session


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
