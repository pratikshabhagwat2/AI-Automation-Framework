"""
test_registration_api.py — API tests for User Registration endpoint.
Data-driven: all scenarios loaded from data/api_test_data/registration_api_data.json.
No AI at runtime — fully offline execution.
"""

import pytest
import uuid
from core.api_client import APIClient
from core.test_loader import load_api_scenarios, load_json
from core.bug_reporter import report_from_api_failure
from core.rca_engine import RCAEngine

FEATURE = "Registration"
ENDPOINT = "/api/v1/auth/register"
LOGIN_ENDPOINT = "/api/v1/auth/login"


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    return APIClient()


@pytest.fixture(scope="module")
def rca():
    return RCAEngine("registration")


@pytest.fixture(scope="module")
def api_meta():
    return load_json("api_test_data/registration_api_data.json")


# ── Helpers ───────────────────────────────────────────────────────────────────

def _unique_email(prefix: str = "test") -> str:
    """Generate a unique email to avoid 409 conflicts between test runs."""
    return f"{prefix}_{uuid.uuid4().hex[:8]}@example.com"


def _eval_validation(expr: str, response) -> bool:
    try:
        return bool(eval(expr, {"response": response, "__builtins__": {}}))
    except Exception as e:
        pytest.fail(f"Validation expression failed to evaluate: '{expr}' — {e}")


# ── Parametrized tests ────────────────────────────────────────────────────────

def pytest_generate_tests(metafunc):
    if "scenario" in metafunc.fixturenames:
        scenarios = load_api_scenarios("registration")
        metafunc.parametrize(
            "scenario",
            scenarios,
            ids=[s["id"] for s in scenarios],
        )


class TestRegistrationAPI:
    """
    Data-driven tests for POST /api/v1/auth/register.
    Each scenario is loaded from JSON — no hardcoded values here.
    """

    def test_scenario(self, client, rca, api_meta, scenario):
        """
        Run a single registration scenario.
        On failure: auto-generate bug report + top RCA match.
        """
        payload = dict(scenario["payload"])  # shallow copy

        # For positive scenarios, generate a unique email to avoid replay conflicts
        if scenario["expected_status"] == 201 and payload.get("email"):
            base = payload["email"].split("@")[0]
            payload["email"] = _unique_email(base)
            # Keep confirmPassword in sync if it was matching password
            if scenario["payload"].get("confirmPassword") == scenario["payload"].get("password"):
                payload["confirmPassword"] = payload.get("password", "")

        response = client.post(ENDPOINT, payload=payload)

        if response.status_code != scenario["expected_status"]:
            bug = report_from_api_failure(
                scenario={**scenario, "endpoint": ENDPOINT, "method": "POST", "payload": payload},
                actual_status=response.status_code,
                response_body=response.text,
                feature=FEATURE,
            )
            top = rca.top_cause(actual_status=response.status_code, response_body=response.text)
            rca_msg = f"\nRCA: {top['likely_cause']}" if top else ""

            pytest.fail(
                f"[{scenario['id']}] {scenario['name']}\n"
                f"  Expected status : {scenario['expected_status']}\n"
                f"  Actual status   : {response.status_code}\n"
                f"  Body            : {response.text[:300]}\n"
                f"  Bug ID          : {bug['id'][:8]}"
                f"{rca_msg}"
            )

        for expr in scenario.get("validations", []):
            assert _eval_validation(expr, response), (
                f"[{scenario['id']}] Validation failed: {expr}\n"
                f"Response: {response.text[:300]}"
            )


# ── Focused security & integration tests ─────────────────────────────────────

class TestRegistrationSecurity:
    """Security-focused tests not fully covered by the data-driven suite."""

    def test_password_not_returned_in_response(self, client):
        """Registered user's password must never appear in the response."""
        payload = {
            "name": "Secure User",
            "email": _unique_email("secure"),
            "password": "Test@1234",
            "confirmPassword": "Test@1234",
        }
        response = client.post(ENDPOINT, payload=payload)
        assert response.status_code == 201, f"Registration failed: {response.text}"
        assert "Test@1234" not in response.text, (
            "Plain-text password was returned in the registration response — P0 security bug"
        )

    def test_password_stored_as_hash(self, client):
        """
        After registration, the stored password must be a bcrypt hash.
        This test requires a debug/internal endpoint that returns the user record,
        or direct DB access. Mark as skip if not available.
        """
        # This test is a placeholder — implement with DB fixture or admin endpoint
        pytest.skip(
            "Requires DB access or internal admin endpoint to verify stored hash. "
            "Add a DB fixture in conftest.py to enable this test."
        )

    def test_no_stack_trace_in_error_response(self, client):
        """Error responses must not include internal stack traces."""
        payload = {"email": "' OR 1=1 --", "password": "anything", "confirmPassword": "anything"}
        response = client.post(ENDPOINT, payload=payload)
        assert "traceback" not in response.text.lower(), "Stack trace leaked in error response"
        assert "file \"" not in response.text.lower(), "File path leaked in error response"
        assert "sqlalchemy" not in response.text.lower(), "ORM name leaked in error response"

    def test_xss_not_reflected_in_response(self, client):
        """XSS payload in name must not be reflected unescaped in the response."""
        payload = {
            "name": "<script>alert(1)</script>",
            "email": _unique_email("xss"),
            "password": "Test@1234",
            "confirmPassword": "Test@1234",
        }
        response = client.post(ENDPOINT, payload=payload)
        assert "<script>" not in response.text, (
            "XSS payload reflected unescaped in registration response — P0 security bug"
        )


class TestRegistrationIntegration:
    """
    Cross-feature integration tests:
    Registration → Login flow.
    """

    def test_register_then_login_succeeds(self, client):
        """
        Full lifecycle: register a new user then immediately login.
        This is the most critical end-to-end check for the auth system.
        """
        email = _unique_email("e2e")
        password = "Test@1234"

        # Step 1: Register
        reg_payload = {
            "name": "E2E Test User",
            "email": email,
            "password": password,
            "confirmPassword": password,
        }
        reg_response = client.post(ENDPOINT, payload=reg_payload)
        assert reg_response.status_code == 201, (
            f"Registration failed: {reg_response.status_code} — {reg_response.text[:300]}"
        )

        # Step 2: Login with same credentials
        login_payload = {"email": email, "password": password}
        login_response = client.post(LOGIN_ENDPOINT, payload=login_payload)
        assert login_response.status_code == 200, (
            f"Login failed after successful registration: "
            f"{login_response.status_code} — {login_response.text[:300]}\n"
            "Likely cause: email verification blocking login, or password hash mismatch."
        )
        assert login_response.json().get("access_token"), (
            "Login succeeded but access_token is missing from response"
        )

    def test_duplicate_registration_blocked(self, client):
        """
        Register the same email twice — second attempt must return 409, not 500 or 200.
        """
        email = _unique_email("dup")
        payload = {
            "name": "Dup User",
            "email": email,
            "password": "Test@1234",
            "confirmPassword": "Test@1234",
        }

        first = client.post(ENDPOINT, payload=payload)
        assert first.status_code == 201, f"First registration failed: {first.text}"

        second = client.post(ENDPOINT, payload=payload)
        assert second.status_code == 409, (
            f"Duplicate registration returned {second.status_code} instead of 409.\n"
            f"Body: {second.text[:300]}\n"
            "Likely cause: missing unique constraint or IntegrityError not mapped to 409."
        )

    def test_registration_response_time_under_2s(self, client):
        """Registration must complete in under 2 seconds."""
        payload = {
            "name": "Perf User",
            "email": _unique_email("perf"),
            "password": "Test@1234",
            "confirmPassword": "Test@1234",
        }
        response = client.post(ENDPOINT, payload=payload)
        assert response.elapsed_ms < 2000, (
            f"Registration took {response.elapsed_ms}ms — expected under 2000ms.\n"
            "Possible causes: bcrypt rounds too high (>12), slow email service call blocking response."
        )
