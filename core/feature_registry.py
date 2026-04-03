"""
feature_registry.py — Discovers and manages all test features.
Supports both new data/features/{name}/ and legacy data/ flat structure.
No AI dependency — reads from filesystem only.
"""

import os
import json
from typing import Optional

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
FEATURES_DIR  = os.path.join(_ROOT, "data", "features")
LEGACY_DIR    = os.path.join(_ROOT, "data")


class FeatureRegistry:
    """
    Central registry for all QA features.

    New features live in:   data/features/{name}/  (manifest + api_data + ui_config + ...)
    Legacy features live in: data/api_test_data/, data/test_cases/, data/rca_patterns/

    Both structures are supported transparently — new location takes precedence.
    """

    # ── Discovery ─────────────────────────────────────────────────────────────

    @staticmethod
    def discover_all() -> list[str]:
        """Return sorted list of all feature names found in data/features/."""
        if not os.path.exists(FEATURES_DIR):
            return []
        return sorted(
            d for d in os.listdir(FEATURES_DIR)
            if os.path.isdir(os.path.join(FEATURES_DIR, d))
        )

    @staticmethod
    def discover_with_api() -> list[str]:
        """Return features that have API test data (api_data.json or legacy file)."""
        return [f for f in FeatureRegistry.discover_all() if FeatureRegistry.has_api_data(f)]

    @staticmethod
    def discover_with_ui() -> list[str]:
        """Return features that have a UI config (ui_config.json)."""
        return [f for f in FeatureRegistry.discover_all() if FeatureRegistry.has_ui_config(f)]

    # ── Loaders (new → legacy fallback) ───────────────────────────────────────

    @staticmethod
    def load_manifest(feature: str) -> dict:
        """Load manifest.json. Returns minimal dict if not found."""
        path = os.path.join(FEATURES_DIR, feature, "manifest.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        return {"feature": feature, "display_name": feature.title()}

    @staticmethod
    def load_api_data(feature: str) -> dict:
        """
        Load API test data.
        Checks: data/features/{feature}/api_data.json
        Falls back to: data/api_test_data/{feature}_api_data.json
        """
        new_path = os.path.join(FEATURES_DIR, feature, "api_data.json")
        if os.path.exists(new_path):
            with open(new_path, encoding="utf-8") as f:
                return json.load(f)

        legacy_path = os.path.join(LEGACY_DIR, "api_test_data", f"{feature}_api_data.json")
        if os.path.exists(legacy_path):
            with open(legacy_path, encoding="utf-8") as f:
                return json.load(f)

        raise FileNotFoundError(
            f"No api_data.json found for '{feature}'. "
            f"Checked:\n  {new_path}\n  {legacy_path}"
        )

    @staticmethod
    def load_scenarios(feature: str) -> list[dict]:
        """Return list of API test scenarios for a feature."""
        data = FeatureRegistry.load_api_data(feature)
        return data.get("test_scenarios", [])

    @staticmethod
    def load_test_cases(feature: str) -> list[dict]:
        """Load test_cases.json with legacy fallback."""
        new_path = os.path.join(FEATURES_DIR, feature, "test_cases.json")
        if os.path.exists(new_path):
            with open(new_path, encoding="utf-8") as f:
                return json.load(f).get("test_cases", [])

        legacy_path = os.path.join(LEGACY_DIR, "test_cases", f"{feature}_test_cases.json")
        if os.path.exists(legacy_path):
            with open(legacy_path, encoding="utf-8") as f:
                return json.load(f).get("test_cases", [])
        return []

    @staticmethod
    def load_rca_patterns(feature: str) -> list[dict]:
        """Load rca_patterns.json with legacy fallback."""
        new_path = os.path.join(FEATURES_DIR, feature, "rca_patterns.json")
        if os.path.exists(new_path):
            with open(new_path, encoding="utf-8") as f:
                return json.load(f).get("patterns", [])

        legacy_path = os.path.join(LEGACY_DIR, "rca_patterns", f"{feature}_rca_patterns.json")
        if os.path.exists(legacy_path):
            with open(legacy_path, encoding="utf-8") as f:
                return json.load(f).get("patterns", [])
        return []

    @staticmethod
    def load_ui_config(feature: str) -> Optional[dict]:
        """Load ui_config.json. Returns None if not found."""
        path = os.path.join(FEATURES_DIR, feature, "ui_config.json")
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                return json.load(f)
        return None

    # ── Checks ────────────────────────────────────────────────────────────────

    @staticmethod
    def has_api_data(feature: str) -> bool:
        try:
            FeatureRegistry.load_api_data(feature)
            return True
        except FileNotFoundError:
            return False

    @staticmethod
    def has_ui_config(feature: str) -> bool:
        return FeatureRegistry.load_ui_config(feature) is not None

    # ── Scaffold ──────────────────────────────────────────────────────────────

    @staticmethod
    def scaffold_files(feature: str) -> dict[str, dict]:
        """
        Return a dict of filename → content for scaffolding a new feature.
        Write each value to data/features/{feature}/{filename}.
        """
        return {
            "manifest.json": {
                "feature": feature,
                "display_name": feature.replace("_", " ").title(),
                "description": f"Tests for {feature}",
                "api": {"endpoint": f"/api/v1/{feature}", "method": "POST"},
                "ui": {"url": f"/{feature}"},
                "tags": [feature]
            },
            "api_data.json": {
                "endpoint": f"/api/v1/{feature}",
                "method": "POST",
                "base_url_env_var": "BASE_URL",
                "test_scenarios": [
                    {
                        "id": f"API_{feature.upper()}_001",
                        "name": "Valid request — happy path",
                        "payload": {},
                        "expected_status": 200,
                        "validations": ["response.status_code == 200"]
                    }
                ]
            },
            "test_cases.json": {
                "feature": feature,
                "generated_by": "scaffold — fill in real cases",
                "test_cases": [
                    {
                        "id": f"{feature.upper()}_001",
                        "description": "Happy path",
                        "steps": ["Send valid request", "Verify success response"],
                        "expected_result": "200 OK",
                        "priority": "High",
                        "type": "positive"
                    }
                ]
            },
            "rca_patterns.json": {
                "feature": feature,
                "patterns": [
                    {
                        "id": "RCA_001",
                        "error_pattern": f"500 on {feature} endpoint",
                        "likely_cause": "Unhandled exception — check server logs",
                        "suggested_fix": "Add try/catch and return structured error response"
                    }
                ]
            },
            "ui_config.json": {
                "feature": feature,
                "url": f"/{feature}",
                "selectors": {
                    "submit_button": "button[type='submit']",
                    "error_message": "[role='alert'], .error"
                },
                "form_fields": [],
                "valid_credentials": {},
                "expected_redirect_after_success": "/dashboard",
                "security_fields": [],
                "masked_fields": [],
                "viewports": [
                    {"width": 1440, "height": 900,  "label": "desktop"},
                    {"width": 1280, "height": 800,  "label": "laptop"},
                    {"width": 390,  "height": 844,  "label": "mobile"}
                ]
            }
        }
