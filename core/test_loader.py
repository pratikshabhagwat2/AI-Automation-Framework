"""
test_loader.py — Loads AI-generated test data from JSON files.
Supports both new data/features/{name}/ and legacy data/ flat structure.
Uses FeatureRegistry for resolution — no AI dependency.
"""

import json
import os
from typing import Any

from core.feature_registry import FeatureRegistry

# Legacy root data directory (backward compat)
DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data")

_registry = FeatureRegistry()


def load_json(relative_path: str) -> Any:
    """
    Load a JSON file relative to the data/ directory (legacy path support).

    Args:
        relative_path: Path relative to data/ (e.g. 'test_cases/login_test_cases.json')
    """
    full_path = os.path.abspath(os.path.join(DATA_DIR, relative_path))
    if not os.path.exists(full_path):
        raise FileNotFoundError(f"Test data file not found: {full_path}")
    with open(full_path, "r", encoding="utf-8") as f:
        return json.load(f)


def load_api_scenarios(feature: str) -> list[dict]:
    """
    Load API test scenarios for a feature.
    Checks data/features/{feature}/api_data.json first, then legacy location.
    """
    return _registry.load_scenarios(feature)


def load_test_cases(feature: str) -> list[dict]:
    """
    Load structured test cases for a feature.
    Checks data/features/{feature}/test_cases.json first, then legacy location.
    """
    return _registry.load_test_cases(feature)


def load_rca_patterns(feature: str) -> list[dict]:
    """
    Load RCA patterns for a feature.
    Checks data/features/{feature}/rca_patterns.json first, then legacy location.
    """
    return _registry.load_rca_patterns(feature)


def get_scenarios_by_status(feature: str, expected_status: int) -> list[dict]:
    """Filter API scenarios by expected HTTP status code."""
    return [s for s in load_api_scenarios(feature) if s.get("expected_status") == expected_status]


def get_test_cases_by_type(feature: str, case_type: str) -> list[dict]:
    """Filter test cases by type: 'positive', 'negative', or 'edge'."""
    return [c for c in load_test_cases(feature) if c.get("type") == case_type]


def get_test_cases_by_priority(feature: str, priority: str) -> list[dict]:
    """Filter test cases by priority: 'High', 'Medium', or 'Low'."""
    return [c for c in load_test_cases(feature) if c.get("priority") == priority]


def list_features() -> list[str]:
    """Return all discovered feature names."""
    return _registry.discover_all()
