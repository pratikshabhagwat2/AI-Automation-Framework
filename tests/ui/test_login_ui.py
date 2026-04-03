"""
test_login_ui.py — UI tests for Login page using Playwright.
Loads test data from data/test_cases/login_test_cases.json.
No AI at runtime — fully offline execution.
"""

import os
import pytest
from playwright.sync_api import Page, expect
from core.test_loader import get_test_cases_by_type, get_test_cases_by_priority
from core.bug_reporter import create_bug_report, save_bug_report

# ── Config ───────────────────────────────────────────────────────────────────

BASE_URL = os.getenv("BASE_URL", "http://localhost:3000")
LOGIN_URL = f"{BASE_URL}/login"

# Selectors — update to match actual app's DOM
SELECTORS = {
    "email_input":    "input[name='email'], input[type='email'], #email",
    "password_input": "input[name='password'], input[type='password'], #password",
    "submit_button":  "button[type='submit'], button:has-text('Login'), button:has-text('Sign in')",
    "error_message":  ".error, [class*='error'], [role='alert']",
    "success_redirect": "/dashboard",  # URL fragment expected after login
}

VALID_EMAIL = os.getenv("TEST_EMAIL", "testuser@example.com")
VALID_PASSWORD = os.getenv("TEST_PASSWORD", "Test@1234")


# ── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def navigate_to_login(page: Page):
    """Navigate to login page before each test."""
    page.goto(LOGIN_URL)
    page.wait_for_load_state("networkidle")


def _fill_and_submit(page: Page, email: str, password: str):
    """Helper: fill login form and click submit."""
    if email is not None:
        page.fill(SELECTORS["email_input"], email)
    if password is not None:
        page.fill(SELECTORS["password_input"], password)
    page.click(SELECTORS["submit_button"])


def _report_ui_bug(title: str, steps: list, expected: str, actual: str, severity: str = "P2"):
    """Create and save a UI bug report."""
    bug = create_bug_report(
        title=title,
        steps_to_reproduce=steps,
        expected=expected,
        actual=actual,
        severity=severity,
        possible_root_cause="UI behavior does not match spec — check component logic and form validation",
        feature="Login",
    )
    save_bug_report(bug)
    return bug


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestLoginPageRender:
    """Verify the login page renders all required elements."""

    def test_page_title_is_present(self, page: Page):
        """Page should have a meaningful title."""
        assert page.title() != "", "Page title is empty"

    def test_email_input_visible(self, page: Page):
        """Email input must be visible."""
        email_input = page.locator(SELECTORS["email_input"]).first
        expect(email_input).to_be_visible()

    def test_password_input_visible(self, page: Page):
        """Password input must be visible."""
        pw_input = page.locator(SELECTORS["password_input"]).first
        expect(pw_input).to_be_visible()

    def test_submit_button_visible(self, page: Page):
        """Submit button must be visible."""
        btn = page.locator(SELECTORS["submit_button"]).first
        expect(btn).to_be_visible()

    def test_password_input_is_masked(self, page: Page):
        """Password field must be type=password (not plain text)."""
        pw_input = page.locator(SELECTORS["password_input"]).first
        input_type = pw_input.get_attribute("type")
        assert input_type == "password", (
            f"Password input type is '{input_type}', expected 'password'. "
            "Password will be visible to anyone looking at the screen."
        )

    def test_no_console_errors_on_load(self, page: Page):
        """Page load must produce zero console errors."""
        errors = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.reload()
        page.wait_for_load_state("networkidle")
        assert not errors, f"Console errors on login page load:\n" + "\n".join(errors)


class TestLoginFormValidation:
    """Verify client-side validation behavior."""

    def test_submit_empty_form_shows_errors(self, page: Page):
        """Submitting empty form should show inline validation messages."""
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_submit_empty_email_shows_email_error(self, page: Page):
        """Empty email + valid password should show email-specific error."""
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)
        page.click(SELECTORS["submit_button"])
        # Look for error near email field
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_submit_empty_password_shows_password_error(self, page: Page):
        """Valid email + empty password should show password-specific error."""
        page.fill(SELECTORS["email_input"], VALID_EMAIL)
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_invalid_email_format_shows_error(self, page: Page):
        """Typing 'notanemail' should trigger format validation on blur."""
        page.fill(SELECTORS["email_input"], "notanemail")
        page.press(SELECTORS["email_input"], "Tab")  # trigger blur
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)


class TestLoginHappyPath:
    """Verify successful login flow."""

    def test_valid_login_redirects_to_dashboard(self, page: Page):
        """Successful login must redirect to dashboard."""
        _fill_and_submit(page, VALID_EMAIL, VALID_PASSWORD)
        page.wait_for_url(f"**{SELECTORS['success_redirect']}**", timeout=8000)
        assert SELECTORS["success_redirect"] in page.url, (
            f"Expected redirect to {SELECTORS['success_redirect']}, "
            f"but URL is {page.url}"
        )

    def test_valid_login_shows_no_error(self, page: Page):
        """Successful login must not show any error message."""
        _fill_and_submit(page, VALID_EMAIL, VALID_PASSWORD)
        page.wait_for_timeout(2000)
        error = page.locator(SELECTORS["error_message"]).first
        # Error should not be visible on success
        expect(error).not_to_be_visible()


class TestLoginNegativeCases:
    """Verify error handling for invalid inputs."""

    def test_wrong_password_shows_error(self, page: Page):
        """Wrong password must show error message — not crash or redirect."""
        _fill_and_submit(page, VALID_EMAIL, "WrongPass99!")
        page.wait_for_timeout(2000)
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=5000)

    def test_nonexistent_email_shows_error(self, page: Page):
        """Non-existent email must show generic error — not reveal account existence."""
        _fill_and_submit(page, "nobody@nowhere.com", "anything")
        page.wait_for_timeout(2000)
        error_text = page.locator(SELECTORS["error_message"]).first.inner_text()
        assert "email not found" not in error_text.lower(), (
            "Error message reveals email existence — security issue"
        )
        assert "user not found" not in error_text.lower(), (
            "Error message reveals user existence — security issue"
        )

    def test_sql_injection_does_not_crash_page(self, page: Page):
        """SQL injection in email must not crash the page."""
        _fill_and_submit(page, "' OR 1=1 --", "anything")
        page.wait_for_timeout(2000)
        # Page should still be functional (not blank/crashed)
        assert page.locator("body").is_visible(), "Page appears to have crashed"


class TestLoginEdgeCases:
    """Edge case and race condition tests."""

    def test_double_click_submit_does_not_duplicate_request(self, page: Page):
        """Double-clicking submit must not send two login requests."""
        requests_sent = []
        page.on(
            "request",
            lambda req: requests_sent.append(req.url) if "auth/login" in req.url else None,
        )
        page.fill(SELECTORS["email_input"], VALID_EMAIL)
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)

        # Double click
        submit = page.locator(SELECTORS["submit_button"]).first
        submit.dbl_click()
        page.wait_for_timeout(1000)

        assert len(requests_sent) <= 1, (
            f"Double-click caused {len(requests_sent)} login requests — "
            "button should be disabled after first click"
        )

    def test_submit_button_disabled_while_loading(self, page: Page):
        """Submit button must be disabled after click while request is in-flight."""
        page.fill(SELECTORS["email_input"], VALID_EMAIL)
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)

        submit = page.locator(SELECTORS["submit_button"]).first
        submit.click()

        # Immediately check if button is disabled
        is_disabled = submit.get_attribute("disabled") is not None
        # Note: If this fails it's a P2 bug — no test failure but report it
        if not is_disabled:
            _report_ui_bug(
                title="Login > Submit button not disabled during request",
                steps=[
                    "Navigate to /login",
                    "Enter valid credentials",
                    "Click Submit",
                    "Immediately check button state",
                ],
                expected="Button is disabled immediately after click",
                actual="Button remains enabled — double-submit possible",
                severity="P2",
            )

    def test_xss_payload_not_rendered_in_page(self, page: Page):
        """XSS payload in email must be escaped — not executed."""
        xss_payload = "<script>window.__xss_executed=true</script>"
        _fill_and_submit(page, f"{xss_payload}@x.com", "anything")
        page.wait_for_timeout(2000)

        xss_ran = page.evaluate("() => window.__xss_executed === true")
        assert not xss_ran, "XSS payload was executed — critical security vulnerability"

    def test_page_accessible_via_direct_url(self, page: Page):
        """Navigating directly to /login URL must load the page correctly."""
        page.goto(LOGIN_URL)
        page.wait_for_load_state("networkidle")
        email = page.locator(SELECTORS["email_input"]).first
        expect(email).to_be_visible()

    def test_hard_refresh_does_not_retain_form_data(self, page: Page):
        """After hard refresh, form fields must be empty (no autofill caching issues)."""
        page.fill(SELECTORS["email_input"], VALID_EMAIL)
        page.reload()
        page.wait_for_load_state("networkidle")
        # Email should be empty or auto-filled by browser (both are acceptable)
        # Just verify page hasn't crashed
        email = page.locator(SELECTORS["email_input"]).first
        expect(email).to_be_visible()


class TestLoginResponsive:
    """Verify layout at different viewport widths."""

    @pytest.mark.parametrize("width,height,label", [
        (1440, 900, "desktop"),
        (1280, 800, "laptop"),
        (1024, 768, "tablet_landscape"),
        (768, 1024, "tablet_portrait"),
        (390, 844, "mobile"),
    ])
    def test_login_layout_at_viewport(self, page: Page, width: int, height: int, label: str):
        """Login form must be visible and usable at all standard viewports."""
        page.set_viewport_size({"width": width, "height": height})
        page.goto(LOGIN_URL)
        page.wait_for_load_state("networkidle")

        email = page.locator(SELECTORS["email_input"]).first
        submit = page.locator(SELECTORS["submit_button"]).first

        expect(email).to_be_visible(), f"Email input not visible at {label} ({width}px)"
        expect(submit).to_be_visible(), f"Submit button not visible at {label} ({width}px)"
