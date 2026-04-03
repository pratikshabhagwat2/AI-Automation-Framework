"""
bug_reporter.py — Auto-generates structured bug reports from test failures.
No AI dependency — uses predefined schema and runtime test data.
Saves reports to reports/bugs/ as JSON files.
"""

import json
import os
import uuid
from datetime import datetime, timezone
from typing import Optional

REPORTS_DIR = os.path.join(os.path.dirname(__file__), "..", "reports", "bugs")


def _ensure_reports_dir():
    os.makedirs(REPORTS_DIR, exist_ok=True)


def create_bug_report(
    title: str,
    steps_to_reproduce: list[str],
    expected: str,
    actual: str,
    severity: str,
    possible_root_cause: str,
    feature: str = "Unknown",
    test_id: Optional[str] = None,
    endpoint: Optional[str] = None,
    payload: Optional[dict] = None,
    response_status: Optional[int] = None,
    response_body: Optional[str] = None,
) -> dict:
    """
    Build a structured bug report dict.

    Args:
        title: Short descriptive title
        steps_to_reproduce: Ordered list of steps
        expected: What should have happened
        actual: What actually happened
        severity: P0 / P1 / P2 / P3
        possible_root_cause: Best guess at root cause
        feature: Feature area (e.g. 'Login')
        test_id: Test case ID that caught the bug (e.g. 'API_LOGIN_002')
        endpoint: API endpoint if applicable
        payload: Request payload if applicable
        response_status: HTTP status code received
        response_body: Raw response body (truncated to 500 chars)

    Returns:
        Bug report dict conforming to the standard schema
    """
    bug = {
        "id": str(uuid.uuid4()),
        "created_at": datetime.now(timezone.utc).isoformat(),
        "feature": feature,
        "test_id": test_id,
        "title": title,
        "steps_to_reproduce": steps_to_reproduce,
        "expected": expected,
        "actual": actual,
        "severity": severity,
        "possible_root_cause": possible_root_cause,
        "context": {
            "endpoint": endpoint,
            "payload": payload,
            "response_status": response_status,
            "response_body": (response_body or "")[:500],
        },
    }
    return bug


def save_bug_report(bug: dict) -> str:
    """
    Save a bug report to disk as a JSON file.

    Args:
        bug: Bug report dict from create_bug_report()

    Returns:
        File path of saved report
    """
    _ensure_reports_dir()
    filename = f"bug_{bug['id'][:8]}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    filepath = os.path.join(REPORTS_DIR, filename)
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(bug, f, indent=2)
    return filepath


def report_from_api_failure(
    scenario: dict,
    actual_status: int,
    response_body: str,
    feature: str = "Unknown",
) -> dict:
    """
    Convenience wrapper: create and save a bug report from a failed API test scenario.

    Args:
        scenario: The scenario dict from api_test_data JSON
        actual_status: The HTTP status code that was actually received
        response_body: Raw response text
        feature: Feature name

    Returns:
        Saved bug report dict
    """
    bug = create_bug_report(
        title=f"{feature} > {scenario['name']} returned {actual_status} (expected {scenario['expected_status']})",
        steps_to_reproduce=[
            f"Send {scenario.get('method', 'POST')} request to endpoint",
            f"Payload: {json.dumps(scenario.get('payload', {}))}",
            f"Expected status: {scenario['expected_status']}",
        ],
        expected=f"HTTP {scenario['expected_status']}",
        actual=f"HTTP {actual_status} — Body: {response_body[:300]}",
        severity=_infer_severity(scenario["expected_status"], actual_status),
        possible_root_cause=_infer_root_cause(scenario["expected_status"], actual_status),
        feature=feature,
        test_id=scenario.get("id"),
        endpoint=scenario.get("endpoint"),
        payload=scenario.get("payload"),
        response_status=actual_status,
        response_body=response_body,
    )
    save_bug_report(bug)
    return bug


def _infer_severity(expected: int, actual: int) -> str:
    """Heuristic severity based on status mismatch."""
    if actual == 500:
        return "P0"  # Server crash is always critical
    if expected == 200 and actual != 200:
        return "P1"  # Core happy path broken
    if expected in (400, 401) and actual == 200:
        return "P0"  # Security bypass
    if actual in (400, 401, 403):
        return "P2"
    return "P3"


def _infer_root_cause(expected: int, actual: int) -> str:
    """Map status mismatch to likely root cause using RCA patterns."""
    if actual == 500:
        return "Unhandled server exception — check server logs for stack trace"
    if expected == 200 and actual == 401:
        return "Authentication failure — password hash mismatch or expired credentials"
    if expected == 200 and actual == 400:
        return "Request rejected by validation layer — check schema constraints"
    if expected in (400, 401) and actual == 200:
        return "Security bypass — input sanitization or auth check missing"
    if expected == 429 and actual != 429:
        return "Rate limiting not applied to this endpoint or threshold too high"
    return "Unexpected status — review handler logic and middleware chain"
