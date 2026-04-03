"""
spec_parser.py — Parses OpenAPI 3.x specs and generates api_data.json test scenarios.
Outputs structured JSON ready to be used by the generic test runner.
No AI dependency — pure spec analysis + heuristic scenario generation.

Usage:
    parser = SpecParser("openapi.yaml")
    features = parser.extract_features()
    # Returns dict: {feature_name: api_data_dict}

    # Or use via CLI:
    python cli.py generate --from-spec=openapi.yaml --feature=contacts
"""

import json
import os
import re
from typing import Any, Optional

try:
    import yaml
    _YAML_AVAILABLE = True
except ImportError:
    _YAML_AVAILABLE = False


class SpecParser:
    """
    Parses an OpenAPI 3.x spec file and generates test scenario JSON
    for each endpoint, suitable for use with the generic API test runner.
    """

    def __init__(self, spec_path: str):
        self.spec_path = spec_path
        self.spec = self._load(spec_path)

    def _load(self, path: str) -> dict:
        """Load YAML or JSON spec file."""
        with open(path, encoding="utf-8") as f:
            content = f.read()

        if path.endswith((".yaml", ".yml")):
            if not _YAML_AVAILABLE:
                raise ImportError("PyYAML is required for YAML specs: pip install pyyaml")
            return yaml.safe_load(content)
        return json.loads(content)

    # ── Public API ────────────────────────────────────────────────────────────

    def extract_features(self) -> dict[str, dict]:
        """
        Parse the spec and return a dict mapping feature names to api_data dicts.
        Feature names are derived from operation tags or path segments.
        """
        features: dict[str, list] = {}

        for path, path_item in self.spec.get("paths", {}).items():
            for method, operation in path_item.items():
                if method.upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                    continue

                feature = self._infer_feature(operation, path)
                scenarios = self._generate_scenarios(path, method.upper(), operation)

                if feature not in features:
                    features[feature] = []
                features[feature].extend(scenarios)

        # Wrap into api_data format
        result = {}
        for feature, scenarios in features.items():
            # Infer a representative endpoint for this feature
            first_path = next(
                (p for p, pi in self.spec.get("paths", {}).items()
                 for m, op in pi.items()
                 if self._infer_feature(op, p) == feature),
                f"/api/{feature}"
            )
            result[feature] = {
                "endpoint": first_path,
                "method": "POST",
                "base_url_env_var": "BASE_URL",
                "generated_from_spec": True,
                "spec_file": os.path.basename(self.spec_path),
                "test_scenarios": scenarios,
            }

        return result

    def list_endpoints(self) -> list[dict]:
        """Return a flat list of all endpoints with method, path, and operation ID."""
        endpoints = []
        for path, path_item in self.spec.get("paths", {}).items():
            for method, operation in path_item.items():
                if method.upper() not in ("GET", "POST", "PUT", "PATCH", "DELETE"):
                    continue
                endpoints.append({
                    "method":       method.upper(),
                    "path":         path,
                    "operation_id": operation.get("operationId", ""),
                    "tags":         operation.get("tags", []),
                    "summary":      operation.get("summary", ""),
                })
        return endpoints

    def coverage_report(self, tested_endpoints: list[str]) -> dict:
        """
        Compare spec endpoints against a list of tested endpoints.
        Returns coverage percentage and lists of covered/uncovered endpoints.
        """
        all_endpoints = {f"{e['method']} {e['path']}" for e in self.list_endpoints()}
        tested_set = set(tested_endpoints)
        covered = all_endpoints & tested_set
        uncovered = all_endpoints - tested_set

        return {
            "total":       len(all_endpoints),
            "covered":     len(covered),
            "uncovered":   len(uncovered),
            "percentage":  round(len(covered) / max(len(all_endpoints), 1) * 100, 1),
            "covered_list":   sorted(covered),
            "uncovered_list": sorted(uncovered),
        }

    # ── Scenario generation ───────────────────────────────────────────────────

    def _generate_scenarios(self, path: str, method: str, operation: dict) -> list[dict]:
        """Generate test scenarios for a single operation."""
        scenarios = []
        op_id = operation.get("operationId", self._path_to_id(path, method))
        request_body = operation.get("requestBody", {})
        schema = self._extract_schema(request_body)
        required_fields = schema.get("required", []) if schema else []
        properties = schema.get("properties", {}) if schema else {}

        # 1. Happy path — all required fields with valid example values
        if schema:
            valid_payload = self._build_valid_payload(properties, required_fields)
            scenarios.append({
                "id": f"{op_id}_HAPPY",
                "name": f"{operation.get('summary', op_id)} — valid request",
                "payload": valid_payload,
                "expected_status": self._infer_success_status(method, operation),
                "validations": ["response.status_code < 300"],
            })

        # 2. Empty body (if POST/PUT/PATCH with body)
        if method in ("POST", "PUT", "PATCH") and schema:
            scenarios.append({
                "id": f"{op_id}_EMPTY_BODY",
                "name": f"{op_id} — empty body",
                "payload": {},
                "expected_status": 400,
                "validations": ["response.status_code == 400"],
            })

        # 3. Missing each required field
        for field in required_fields[:5]:  # cap at 5 to avoid explosion
            payload = self._build_valid_payload(properties, required_fields)
            del payload[field]
            scenarios.append({
                "id": f"{op_id}_MISSING_{field.upper()}",
                "name": f"{op_id} — missing required field '{field}'",
                "payload": payload,
                "expected_status": 400,
                "validations": [
                    "response.status_code == 400",
                    f"'{field}' in response.text.lower() or 'required' in response.text.lower()",
                ],
            })

        # 4. Security: XSS + SQL injection in first string field
        string_fields = [
            f for f, props in properties.items()
            if props.get("type") == "string" and "password" not in f.lower()
        ]
        if string_fields:
            target_field = string_fields[0]
            for label, payload_str in [
                ("XSS", "<script>alert(1)</script>"),
                ("SQL", "' OR 1=1 --"),
            ]:
                payload = self._build_valid_payload(properties, required_fields)
                payload[target_field] = payload_str
                scenarios.append({
                    "id": f"{op_id}_SEC_{label}",
                    "name": f"{op_id} — {label} injection in '{target_field}'",
                    "payload": payload,
                    "expected_status": 400,
                    "validations": [
                        "response.status_code in [400, 401]",
                        "response.status_code != 500",
                        f"'{payload_str[:10]}' not in response.text",
                    ],
                })

        return scenarios

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _infer_feature(self, operation: dict, path: str) -> str:
        """Derive a feature name from operation tags or path segments."""
        tags = operation.get("tags", [])
        if tags:
            return tags[0].lower().replace(" ", "_").replace("-", "_")
        # Fall back to first meaningful path segment
        parts = [p for p in path.strip("/").split("/") if not p.startswith("{")]
        return parts[-1] if parts else "unknown"

    def _extract_schema(self, request_body: dict) -> Optional[dict]:
        """Extract JSON schema from requestBody."""
        content = request_body.get("content", {})
        json_content = content.get("application/json", {})
        schema = json_content.get("schema", {})

        # Resolve $ref if present (basic support — no external refs)
        if "$ref" in schema:
            ref_path = schema["$ref"].replace("#/", "").split("/")
            resolved = self.spec
            for part in ref_path:
                resolved = resolved.get(part, {})
            return resolved

        return schema or None

    def _build_valid_payload(self, properties: dict, required: list) -> dict:
        """Build a valid example payload using spec examples or type-based defaults."""
        payload = {}
        for field in required:
            props = properties.get(field, {})
            payload[field] = self._example_value(field, props)
        return payload

    def _example_value(self, field_name: str, props: dict) -> Any:
        """Return a plausible example value for a field based on its schema."""
        # Use spec-provided example first
        if "example" in props:
            return props["example"]

        field_lower = field_name.lower()
        field_type  = props.get("type", "string")
        field_fmt   = props.get("format", "")

        # Smart defaults by field name
        if "email" in field_lower:
            return "testuser@example.com"
        if "password" in field_lower or "confirm" in field_lower:
            return "Test@1234"
        if "name" in field_lower:
            return "Test User"
        if "phone" in field_lower:
            return "+15551234567"
        if "url" in field_lower:
            return "https://example.com"
        if "date" in field_lower or field_fmt == "date":
            return "2025-01-01"
        if "id" in field_lower and field_type == "integer":
            return 1

        # Type-based fallbacks
        type_defaults = {
            "string":  "test_value",
            "integer": 1,
            "number":  1.0,
            "boolean": True,
            "array":   [],
            "object":  {},
        }
        return type_defaults.get(field_type, "test_value")

    def _infer_success_status(self, method: str, operation: dict) -> int:
        """Infer the expected success status code from the operation's responses."""
        responses = operation.get("responses", {})
        for code in (200, 201, 202, 204):
            if str(code) in responses:
                return code
        return 200 if method == "GET" else 201

    @staticmethod
    def _path_to_id(path: str, method: str) -> str:
        """Convert /api/v1/auth/login + POST → AUTH_LOGIN_POST"""
        parts = [p for p in path.strip("/").split("/") if not p.startswith("{")]
        return "_".join(parts[-2:] + [method]).upper().replace("-", "_")
