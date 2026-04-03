"""
tests/api/test_runner.py — Generic API test runner.
Discovers all features with api_data.json and runs their scenarios.
Add a new feature by dropping data/features/{name}/api_data.json — no Python needed.

Run all features:   pytest tests/api/test_runner.py
Run one feature:    pytest tests/api/test_runner.py --feature=login
Run by priority:    pytest tests/api/test_runner.py -k "HAPPY or 401"
"""

import os
import pytest
from core.api_client import APIClient
from core.feature_registry import FeatureRegistry
from core.bug_reporter import create_bug_report, save_bug_report
from core.bug_dedup import get_dedup
from core.rca_engine import RCAEngine


# ── Scenario collection ───────────────────────────────────────────────────────

def _collect_scenarios(feature_filter: str = None) -> list[tuple[str, str, dict]]:
    """
    Discover all features and collect (feature, endpoint, scenario) tuples.
    If feature_filter is given, only that feature is included.
    """
    registry   = FeatureRegistry()
    features   = registry.discover_with_api()

    if feature_filter:
        features = [f for f in features if f == feature_filter]

    collected = []
    for feature in features:
        try:
            data = registry.load_api_data(feature)
            endpoint = data.get("endpoint", "")
            method   = data.get("method", "POST")
            for scenario in data.get("test_scenarios", []):
                # Inject endpoint/method into scenario so test has full context
                enriched = {**scenario, "_endpoint": endpoint, "_method": method, "_feature": feature}
                collected.append((feature, scenario["id"], enriched))
        except (FileNotFoundError, KeyError):
            pass

    return collected


# ── pytest hooks ─────────────────────────────────────────────────────────────

def pytest_generate_tests(metafunc):
    """Dynamically parametrize test_api_scenario with all discovered scenarios."""
    if "scenario_tuple" not in metafunc.fixturenames:
        return

    feature_filter = metafunc.config.getoption("--feature", default=None)
    scenarios = _collect_scenarios(feature_filter)

    if not scenarios:
        # No scenarios → single skip entry so pytest doesn't error
        metafunc.parametrize("scenario_tuple", [None], ids=["no_scenarios_found"])
        return

    metafunc.parametrize(
        "scenario_tuple",
        scenarios,
        ids=[f"{feat}::{sid}" for feat, sid, _ in scenarios],
    )


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="module")
def api_client():
    return APIClient()


@pytest.fixture(scope="session")
def dedup():
    return get_dedup()


@pytest.fixture(scope="module")
def rca_engines() -> dict:
    """Cache RCA engines per feature to avoid reloading on every test."""
    cache: dict[str, RCAEngine] = {}

    def get(feature: str) -> RCAEngine:
        if feature not in cache:
            cache[feature] = RCAEngine(feature)
        return cache[feature]

    return get


# ── Helper ─────────────────────────────────────────────────────────────────────

def _eval_validation(expr: str, response) -> bool:
    """Safely evaluate a validation expression against the response."""
    try:
        return bool(eval(expr, {"response": response, "__builtins__": {}}))
    except Exception as e:
        pytest.fail(f"Validation expression error: '{expr}' — {e}")


# ── The generic test ───────────────────────────────────────────────────────────

class TestAPIRunner:
    """
    One test class, one test method — runs every scenario from every feature.
    New features are picked up automatically from data/features/.
    """

    def test_api_scenario(self, api_client, dedup, rca_engines, scenario_tuple):
        """
        Generic API scenario runner.
        For each scenario:
          1. Send the HTTP request
          2. Assert expected status code
          3. Run all validation expressions
          4. On failure: check dedup, generate bug report, log RCA
        """
        if scenario_tuple is None:
            pytest.skip("No API scenarios found — add data/features/{name}/api_data.json")

        feature, scenario_id, scenario = scenario_tuple

        endpoint         = scenario["_endpoint"]
        method           = scenario["_method"]
        payload          = scenario.get("payload")
        expected_status  = scenario["expected_status"]
        rca              = rca_engines(feature)

        # Send request
        if scenario.get("send_as_raw"):
            response = api_client.request(
                method=method, path=endpoint, payload=payload,
                headers=scenario.get("headers", {}), override_headers=True,
            )
        else:
            response = api_client.request(method=method, path=endpoint, payload=payload)

        # ── Status assertion ──────────────────────────────────────────────────
        if response.status_code != expected_status:
            bug = create_bug_report(
                title=f"{feature.title()} > {scenario['name']} returned {response.status_code} (expected {expected_status})",
                steps_to_reproduce=[
                    f"Send {method} {endpoint}",
                    f"Payload: {str(payload)[:200]}",
                    f"Expected HTTP {expected_status}",
                ],
                expected=f"HTTP {expected_status}",
                actual=f"HTTP {response.status_code} — {response.text[:300]}",
                severity=_infer_severity(expected_status, response.status_code),
                possible_root_cause=_infer_root_cause(expected_status, response.status_code),
                feature=feature.title(),
                test_id=scenario_id,
                endpoint=endpoint,
                payload=payload,
                response_status=response.status_code,
                response_body=response.text,
            )

            is_dup, h = dedup.check_and_mark(bug)
            if not is_dup:
                save_bug_report(bug)

            top = rca.top_cause(response.status_code, response.text)
            rca_msg = f"\n  RCA   : {top['likely_cause']}" if top else ""

            pytest.fail(
                f"\n  Feature  : {feature}\n"
                f"  Scenario : {scenario_id} — {scenario['name']}\n"
                f"  Expected : HTTP {expected_status}\n"
                f"  Actual   : HTTP {response.status_code}\n"
                f"  Body     : {response.text[:200]}\n"
                f"  Dedup    : {'duplicate (not re-filed)' if is_dup else f'new bug {h}'}"
                f"{rca_msg}"
            )

        # ── Validation expressions ────────────────────────────────────────────
        for expr in scenario.get("validations", []):
            assert _eval_validation(expr, response), (
                f"[{feature}::{scenario_id}] Validation failed: {expr}\n"
                f"Response: {response.text[:300]}"
            )


# ── Severity / RCA helpers (mirrors bug_reporter logic) ──────────────────────

def _infer_severity(expected: int, actual: int) -> str:
    if actual == 500:
        return "P0"
    if expected == 200 and actual != 200:
        return "P1"
    if expected in (400, 401) and actual == 200:
        return "P0"
    if actual in (400, 401, 403):
        return "P2"
    return "P3"


def _infer_root_cause(expected: int, actual: int) -> str:
    if actual == 500:
        return "Unhandled server exception — check server logs"
    if expected == 200 and actual == 401:
        return "Auth failure — credential mismatch or expired token"
    if expected == 200 and actual == 400:
        return "Validation rejection — check schema constraints"
    if expected in (400, 401) and actual == 200:
        return "Security bypass — input sanitization or auth check missing"
    if expected == 429 and actual != 429:
        return "Rate limiting not applied to this endpoint"
    return "Unexpected — review handler and middleware chain"
