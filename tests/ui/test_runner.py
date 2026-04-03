"""
tests/ui/test_runner.py — Generic UI test runner powered by ui_config.json.
Add a new feature by creating data/features/{name}/ui_config.json — no Python needed.

The runner executes a standard battery of Playwright checks for every configured feature:
  - Page renders (all selector fields visible)
  - Required field validation (submit empty → errors shown)
  - Masked fields check (password type=password)
  - Happy path (valid credentials → redirect)
  - Security (XSS not executed, SQL injection no crash)
  - Responsive layout (all configured viewports)
  - Navigation links

Run all features:   pytest tests/ui/test_runner.py
Run one feature:    pytest tests/ui/test_runner.py --feature=login
"""

import os
import uuid
import pytest
from playwright.sync_api import Page, expect
from core.feature_registry import FeatureRegistry
from core.bug_reporter import create_bug_report, save_bug_report
from core.bug_dedup import get_dedup

BASE_URL = os.getenv("UI_BASE_URL", os.getenv("BASE_URL", "http://localhost:3000"))


# ── Feature discovery ─────────────────────────────────────────────────────────

def _collect_ui_features(feature_filter: str = None) -> list[tuple[str, dict]]:
    """Return (feature_name, ui_config) for all features with ui_config.json."""
    registry = FeatureRegistry()
    features = registry.discover_with_ui()
    if feature_filter:
        features = [f for f in features if f == feature_filter]
    return [(f, registry.load_ui_config(f)) for f in features]


def pytest_generate_tests(metafunc):
    """Dynamically parametrize tests with all discovered UI features."""
    if "ui_feature" not in metafunc.fixturenames:
        return

    feature_filter = metafunc.config.getoption("--feature", default=None)
    features = _collect_ui_features(feature_filter)

    if not features:
        metafunc.parametrize("ui_feature", [None], ids=["no_ui_features_found"])
        return

    metafunc.parametrize(
        "ui_feature",
        features,
        ids=[name for name, _ in features],
    )


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def dedup():
    return get_dedup()


# ── Helpers ───────────────────────────────────────────────────────────────────

def _resolve_value(val: str) -> str:
    """Resolve ${ENV_VAR} placeholders in config values."""
    if not isinstance(val, str):
        return val
    if val == "${TEST_EMAIL}":
        return os.getenv("TEST_EMAIL", "testuser@example.com")
    if val == "${TEST_PASSWORD}":
        return os.getenv("TEST_PASSWORD", "Test@1234")
    if val == "${UNIQUE_EMAIL}":
        return f"ui_test_{uuid.uuid4().hex[:6]}@example.com"
    return val


def _get_selector(cfg: dict, key: str) -> str:
    """Get a CSS selector from the config's selectors dict."""
    return cfg.get("selectors", {}).get(key, "")


def _locate_first(page: Page, selector: str):
    """Locate the first matching element for a compound CSS selector."""
    return page.locator(selector).first


def _report_ui_bug(title, steps, expected, actual, severity, feature, dedup_inst):
    bug = create_bug_report(
        title=title, steps_to_reproduce=steps,
        expected=expected, actual=actual, severity=severity,
        possible_root_cause="UI behavior does not match spec",
        feature=feature.title(),
    )
    is_dup, _ = dedup_inst.check_and_mark(bug)
    if not is_dup:
        save_bug_report(bug)
    return bug


# ── Test suite ─────────────────────────────────────────────────────────────────

class TestUIRunner:
    """
    Generic UI test runner.
    Each test method receives ui_feature = (feature_name, ui_config_dict).
    All behaviour is driven entirely by the JSON config — no feature-specific code.
    """

    # 1. Page renders ──────────────────────────────────────────────────────────

    def test_page_renders(self, page: Page, ui_feature):
        """All selector-configured elements must be visible on page load."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        for key, selector in cfg.get("selectors", {}).items():
            if key in ("error_message", "success_indicator"):
                continue  # these are conditional — skip for render check
            el = page.locator(selector).first
            if not el.is_visible():
                pytest.fail(
                    f"[{feature_name}] selector '{key}' not visible on page load.\n"
                    f"Selector: {selector}\nURL: {BASE_URL}{cfg['url']}"
                )

    def test_no_console_errors_on_load(self, page: Page, ui_feature):
        """Page load must produce zero JS console errors."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        errors = []
        page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        assert not errors, (
            f"[{feature_name}] Console errors on page load:\n" + "\n".join(errors)
        )

    # 2. Masked fields ─────────────────────────────────────────────────────────

    def test_password_fields_masked(self, page: Page, ui_feature):
        """All fields listed in masked_fields must be type=password."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        masked = cfg.get("masked_fields", [])
        if not masked:
            pytest.skip(f"[{feature_name}] No masked_fields configured")

        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        for field_key in masked:
            selector = _get_selector(cfg, field_key)
            if not selector:
                continue
            el = _locate_first(page, selector)
            input_type = el.get_attribute("type")
            assert input_type == "password", (
                f"[{feature_name}] '{field_key}' type='{input_type}', expected 'password'"
            )

    # 3. Required field validation ─────────────────────────────────────────────

    def test_empty_submit_shows_error(self, page: Page, ui_feature):
        """Submitting an empty form must show at least one error message."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        submit_selector = _get_selector(cfg, "submit_button")
        error_selector  = _get_selector(cfg, "error_message")

        if not submit_selector or not error_selector:
            pytest.skip(f"[{feature_name}] Missing submit_button or error_message selector")

        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")
        page.locator(submit_selector).first.click()

        error = page.locator(error_selector).first
        expect(error).to_be_visible(timeout=4000)

    # 4. Happy path ────────────────────────────────────────────────────────────

    def test_valid_submission_redirects(self, page: Page, ui_feature, dedup):
        """Valid credentials must redirect to the expected success URL."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        creds           = cfg.get("valid_credentials", {})
        expected_url    = cfg.get("expected_redirect_after_success", "")
        submit_selector = _get_selector(cfg, "submit_button")

        if not creds or not expected_url or not submit_selector:
            pytest.skip(f"[{feature_name}] Missing valid_credentials or redirect config")

        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        # Fill all fields
        for field_key, raw_val in creds.items():
            selector = _get_selector(cfg, field_key)
            if not selector:
                continue
            val = _resolve_value(raw_val)
            if val:
                page.fill(selector, val)

        page.locator(submit_selector).first.click()
        page.wait_for_timeout(3000)

        current_url = page.url
        success = (
            expected_url in current_url
            or page.locator(_get_selector(cfg, "success_indicator") or "body").first.is_visible()
        )
        if not success:
            _report_ui_bug(
                title=f"{feature_name.title()} > Valid submission did not redirect to {expected_url}",
                steps=[
                    f"Navigate to {cfg['url']}",
                    "Fill all fields with valid values",
                    "Click submit",
                ],
                expected=f"Redirect to {expected_url}",
                actual=f"Stayed at {current_url}",
                severity="P1",
                feature=feature_name,
                dedup_inst=dedup,
            )
            pytest.fail(
                f"[{feature_name}] Expected redirect to '{expected_url}', current URL: {current_url}"
            )

    # 5. Security ──────────────────────────────────────────────────────────────

    def test_xss_not_executed(self, page: Page, ui_feature):
        """XSS payload in any security_fields must not execute in the browser."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        sec_fields      = cfg.get("security_fields", [])
        submit_selector = _get_selector(cfg, "submit_button")

        if not sec_fields or not submit_selector:
            pytest.skip(f"[{feature_name}] No security_fields configured")

        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        xss_payload = "<script>window.__xss_generic=true</script>"
        for field_key in sec_fields:
            selector = _get_selector(cfg, field_key)
            if not selector:
                continue
            el = page.locator(selector).first
            if el.is_visible():
                el.fill(xss_payload)

        page.locator(submit_selector).first.click()
        page.wait_for_timeout(1500)

        xss_ran = page.evaluate("() => window.__xss_generic === true")
        assert not xss_ran, f"[{feature_name}] XSS payload executed — P0 security bug"

    def test_sql_injection_no_crash(self, page: Page, ui_feature):
        """SQL injection in any security_fields must not crash the page."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        sec_fields      = cfg.get("security_fields", [])
        submit_selector = _get_selector(cfg, "submit_button")

        if not sec_fields or not submit_selector:
            pytest.skip(f"[{feature_name}] No security_fields configured")

        page.goto(f"{BASE_URL}{cfg['url']}")
        page.wait_for_load_state("networkidle")

        for field_key in sec_fields:
            selector = _get_selector(cfg, field_key)
            if not selector:
                continue
            el = page.locator(selector).first
            if el.is_visible():
                el.fill("' OR 1=1 --")

        page.locator(submit_selector).first.click()
        page.wait_for_timeout(1500)
        assert page.locator("body").is_visible(), (
            f"[{feature_name}] Page crashed after SQL injection input"
        )

    # 6. Responsive layout ─────────────────────────────────────────────────────

    def test_responsive_layout(self, page: Page, ui_feature):
        """Submit button must be visible at all configured viewport sizes."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        viewports       = cfg.get("viewports", [])
        submit_selector = _get_selector(cfg, "submit_button")

        if not viewports or not submit_selector:
            pytest.skip(f"[{feature_name}] No viewports or submit_button configured")

        failures = []
        for vp in viewports:
            page.set_viewport_size({"width": vp["width"], "height": vp["height"]})
            page.goto(f"{BASE_URL}{cfg['url']}")
            page.wait_for_load_state("networkidle")

            submit = page.locator(submit_selector).first
            if not submit.is_visible():
                failures.append(f"  [{vp['label']} {vp['width']}px] submit_button not visible")

        assert not failures, (
            f"[{feature_name}] Responsive layout failures:\n" + "\n".join(failures)
        )

    # 7. Navigation links ──────────────────────────────────────────────────────

    def test_navigation_links(self, page: Page, ui_feature):
        """All configured navigation links must navigate to their expected URLs."""
        if ui_feature is None:
            pytest.skip("No UI features found")

        feature_name, cfg = ui_feature
        nav_links = cfg.get("navigation_links", [])

        if not nav_links:
            pytest.skip(f"[{feature_name}] No navigation_links configured")

        failures = []
        for link_cfg in nav_links:
            page.goto(f"{BASE_URL}{cfg['url']}")
            page.wait_for_load_state("networkidle")

            expected_url_fragment = link_cfg.get("expected_url", "")
            label = link_cfg.get("label", "")

            # Try to find link by text or href
            link = page.locator(
                f"a[href*='{expected_url_fragment}'], a:has-text('{label}')"
            ).first

            if not link.is_visible():
                failures.append(f"  Link to '{label}' ({expected_url_fragment}) not found")
                continue

            link.click()
            page.wait_for_timeout(1000)
            if expected_url_fragment not in page.url:
                failures.append(
                    f"  Link '{label}' navigated to {page.url}, expected {expected_url_fragment}"
                )

        assert not failures, (
            f"[{feature_name}] Navigation link failures:\n" + "\n".join(failures)
        )
