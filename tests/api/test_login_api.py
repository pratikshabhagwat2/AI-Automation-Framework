"""
test_login_api.py — API tests for Login endpoint.
Loads all scenarios from data/api_test_data/login_api_data.json.
No AI at runtime — fully offline execution.
"""

import pytest
import json
from core.api_client import APIClient
from core.test_loader import load_api_scenarios, load_json
from core.bug_reporter import report_from_api_failure
from core.rca_engine import RCAEngine

# ── Fixtures ────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def client():
    """Shared API client for all login tests."""
    return APIClient()


@pytest.fixture(scope="module")
def rca():
    """RCA engine loaded with login patterns."""
    return RCAEngine("login")


@pytest.fixture(scope="module")
def api_meta():
    """Full API test data file (endpoint, method, scenarios)."""
    return load_json("api_test_data/login_api_data.json")


@pytest.fixture(scope="module")
def scenarios():
    """All scenarios from login_api_data.json."""
    return load_api_scenarios("login")


# ── Helper ───────────────────────────────────────────────────────────────────

def _eval_validation(expr: str, response) -> bool:
    """
    Safely evaluate a validation expression string against a response object.
    Expressions are written in the JSON as Python expressions.
    """
    try:
        return bool(eval(expr, {"response": response, "__builtins__": {}}))
    except Exception as e:
        pytest.fail(f"Validation expression failed to evaluate: '{expr}' — {e}")


# ── Parametrized Tests ───────────────────────────────────────────────────────

def pytest_generate_tests(metafunc):
    """
    Dynamically parametrize test_scenario with all scenarios from JSON.
    Each scenario becomes its own named test case in the report.
    """
    if "scenario" in metafunc.fixturenames:
        scenarios = load_api_scenarios("login")
        metafunc.parametrize(
            "scenario",
            scenarios,
            ids=[s["id"] for s in scenarios],
        )


class TestLoginAPI:
    """
    Data-driven API tests for POST /api/v1/auth/login.
    Each test loads its data from the pre-generated JSON file.
    Failures are auto-reported as structured bug reports.
    """

    def test_scenario(self, client, rca, api_meta, scenario):
        """
        Run a single login API scenario:
        1. Send request with scenario payload
        2. Assert status code matches expected
        3. Run all defined validation expressions
        4. On failure: generate bug report + RCA
        """
        endpoint = api_meta["endpoint"]
        method = api_meta["method"]
        payload = scenario["payload"]
        expected_status = scenario["expected_status"]

        # Handle scenarios that should be sent without Content-Type header
        if scenario.get("send_as_raw"):
            response = client.request(
                method=method,
                path=endpoint,
                payload=payload,
                headers=scenario.get("headers", {}),
                override_headers=True,
            )
        else:
            response = client.request(method=method, path=endpoint, payload=payload)

        # ── Status code assertion ─────────────────────────────────────────
        if response.status_code != expected_status:
            # Auto-generate bug report
            bug = report_from_api_failure(
                scenario={**scenario, "endpoint": endpoint, "method": method},
                actual_status=response.status_code,
                response_body=response.text,
                feature="Login",
            )

            # Run RCA
            top = rca.top_cause(
                actual_status=response.status_code,
                response_body=response.text,
            )
            rca_msg = f"\nRCA: {top['likely_cause']}" if top else ""

            pytest.fail(
                f"[{scenario['id']}] {scenario['name']}\n"
                f"  Expected status : {expected_status}\n"
                f"  Actual status   : {response.status_code}\n"
                f"  Response body   : {response.text[:300]}\n"
                f"  Bug report saved: {bug['id'][:8]}"
                f"{rca_msg}"
            )

        # ── Validation expressions ────────────────────────────────────────
        for expr in scenario.get("validations", []):
            # Replace Python-style 'A' * 500 shorthand in expressions
            assert _eval_validation(expr, response), (
                f"[{scenario['id']}] Validation failed: {expr}\n"
                f"Response: {response.text[:300]}"
            )


# ── Additional focused tests (non-parametrized) ───────────────────────────

class TestLoginAPIFocused:
    """
    Focused tests that go beyond status-code checks —
    token quality, security headers, response time.
    """

    def test_valid_login_returns_non_empty_token(self, client):
        """Happy path: token must be a non-empty string."""
        payload = {"email": "testuser@example.com", "password": "Test@1234"}
        response = client.post("/api/v1/auth/login", payload=payload)
        assert response.status_code == 200, f"Login failed: {response.text}"
        body = response.json()
        assert "access_token" in body, "access_token key missing from response"
        assert isinstance(body["access_token"], str), "access_token must be a string"
        assert len(body["access_token"]) > 20, "access_token looks too short to be a real JWT"

    def test_valid_login_response_time_under_2s(self, client):
        """Performance: login must complete under 2000ms."""
        payload = {"email": "testuser@example.com", "password": "Test@1234"}
        response = client.post("/api/v1/auth/login", payload=payload)
        assert response.elapsed_ms < 2000, (
            f"Login took {response.elapsed_ms}ms — expected under 2000ms. "
            "Possible causes: high bcrypt rounds, missing DB index, slow network."
        )

    def test_error_response_does_not_expose_stack_trace(self, client):
        """Security: error responses must not leak internal stack traces."""
        payload = {"email": "' OR 1=1 --", "password": "anything"}
        response = client.post("/api/v1/auth/login", payload=payload)
        assert "traceback" not in response.text.lower(), "Stack trace leaked in response"
        assert "sqlalchemy" not in response.text.lower(), "ORM name leaked in response"
        assert "file \"" not in response.text.lower(), "File path leaked in response"

    def test_response_content_type_is_json(self, client):
        """All responses must return application/json Content-Type."""
        payload = {"email": "testuser@example.com", "password": "Test@1234"}
        response = client.post("/api/v1/auth/login", payload=payload)
        assert "application/json" in response.headers.get("Content-Type", ""), (
            f"Expected Content-Type: application/json, got: {response.headers.get('Content-Type')}"
        )

    def test_invalid_credentials_error_message_is_generic(self, client):
        """
        Security: error for wrong password must NOT reveal whether email exists.
        Both 'email not found' and 'wrong password' are information leaks.
        """
        payload = {"email": "nobody@nowhere.com", "password": "anything"}
        response = client.post("/api/v1/auth/login", payload=payload)
        body_lower = response.text.lower()
        assert "email not found" not in body_lower, "Response reveals whether email exists"
        assert "user not found" not in body_lower, "Response reveals whether user exists"
        assert "no account" not in body_lower, "Response reveals account existence"
