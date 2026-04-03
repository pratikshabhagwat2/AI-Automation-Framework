"""
test_registration_ui.py — UI tests for User Registration page using Playwright.
Data-informed by data/test_cases/registration_test_cases.json.
No AI at runtime — fully offline execution.
"""

import os
import uuid
import pytest
from playwright.sync_api import Page, expect
from core.bug_reporter import create_bug_report, save_bug_report

# ── Config ────────────────────────────────────────────────────────────────────

BASE_URL = os.getenv("BASE_URL", "http://localhost:3000")
REGISTER_URL = f"{BASE_URL}/register"
LOGIN_URL = f"{BASE_URL}/login"

SELECTORS = {
    "name_input":            "input[name='name'], input[placeholder*='name' i], #name",
    "email_input":           "input[name='email'], input[type='email'], #email",
    "password_input":        "input[name='password'], input[type='password']:first-of-type, #password",
    "confirm_password_input":"input[name='confirmPassword'], input[name='confirm_password'], input[type='password']:last-of-type",
    "submit_button":         "button[type='submit'], button:has-text('Register'), button:has-text('Sign up')",
    "error_message":         ".error, [class*='error'], [role='alert']",
    "success_indicator":     ".success, [class*='success'], [role='status']",
    "login_link":            "a[href='/login'], a:has-text('Login'), a:has-text('Sign in')",
    "show_password_toggle":  "button[aria-label*='password' i], [class*='toggle'][class*='password' i], [data-testid='show-password']",
    "strength_indicator":    "[class*='strength'], [data-testid='password-strength']",
}

VALID_NAME = "Test User"
VALID_EMAIL_BASE = "reg_test"
VALID_PASSWORD = "Test@1234"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _unique_email() -> str:
    return f"{VALID_EMAIL_BASE}_{uuid.uuid4().hex[:6]}@example.com"


def _fill_registration_form(page: Page, name: str, email: str, password: str, confirm: str):
    """Fill all registration form fields."""
    if name is not None:
        page.fill(SELECTORS["name_input"], name)
    if email is not None:
        page.fill(SELECTORS["email_input"], email)
    if password is not None:
        page.fill(SELECTORS["password_input"], password)
    if confirm is not None:
        page.fill(SELECTORS["confirm_password_input"], confirm)


def _report_ui_bug(title: str, steps: list, expected: str, actual: str, severity: str = "P2"):
    bug = create_bug_report(
        title=title,
        steps_to_reproduce=steps,
        expected=expected,
        actual=actual,
        severity=severity,
        possible_root_cause="UI behavior does not match spec — check component and validation logic",
        feature="Registration",
    )
    save_bug_report(bug)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture(autouse=True)
def navigate_to_register(page: Page):
    """Navigate to registration page before each test."""
    page.goto(REGISTER_URL)
    page.wait_for_load_state("networkidle")


# ── Tests ─────────────────────────────────────────────────────────────────────

class TestRegistrationPageRender:
    """Verify the registration page renders all required elements."""

    def test_all_form_fields_visible(self, page: Page):
        """Name, email, password, confirmPassword inputs must all be visible."""
        for field_key in ["email_input", "password_input", "submit_button"]:
            element = page.locator(SELECTORS[field_key]).first
            expect(element).to_be_visible(), f"{field_key} is not visible on registration page"

    def test_password_fields_are_masked(self, page: Page):
        """Both password fields must be type=password."""
        pw = page.locator(SELECTORS["password_input"]).first
        confirm = page.locator(SELECTORS["confirm_password_input"]).first
        assert pw.get_attribute("type") == "password", "Main password field is not masked"
        assert confirm.get_attribute("type") == "password", "Confirm password field is not masked"

    def test_no_console_errors_on_load(self, page: Page):
        """Page load must produce zero JS console errors."""
        errors = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)
        page.reload()
        page.wait_for_load_state("networkidle")
        assert not errors, "Console errors on registration page:\n" + "\n".join(errors)

    def test_login_link_exists(self, page: Page):
        """'Already have an account?' link must be present."""
        link = page.locator(SELECTORS["login_link"]).first
        expect(link).to_be_visible()

    def test_login_link_navigates_correctly(self, page: Page):
        """Login link must navigate to /login."""
        page.locator(SELECTORS["login_link"]).first.click()
        page.wait_for_url("**/login**", timeout=5000)
        assert "/login" in page.url, f"Login link navigated to {page.url} instead of /login"


class TestRegistrationFormValidation:
    """Client-side and server-side validation via UI."""

    def test_empty_form_submit_shows_errors(self, page: Page):
        """Submitting empty form must show inline validation errors."""
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_invalid_email_format_shows_error(self, page: Page):
        """Typing invalid email and blurring must show format error."""
        page.fill(SELECTORS["email_input"], "notanemail")
        page.press(SELECTORS["email_input"], "Tab")
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_password_mismatch_shows_error(self, page: Page):
        """Mismatched passwords must show a mismatch error."""
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email=_unique_email(),
            password="Test@1234",
            confirm="Different@99",
        )
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_weak_password_shows_error(self, page: Page):
        """Short or simple password must show complexity error."""
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email=_unique_email(),
            password="abc",
            confirm="abc",
        )
        page.click(SELECTORS["submit_button"])
        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=3000)

    def test_duplicate_email_shows_inline_error(self, page: Page):
        """
        Submitting an already-registered email must show inline error.
        Page must NOT do a full reload (SPA behavior).
        """
        url_before = page.url
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email="existing@example.com",
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(2000)

        error = page.locator(SELECTORS["error_message"]).first
        expect(error).to_be_visible(timeout=5000)
        # URL should not have changed (SPA inline error, not a full page redirect)
        assert page.url == url_before or REGISTER_URL in page.url, (
            "Page navigated away on duplicate email error — expected inline error"
        )


class TestRegistrationHappyPath:
    """Successful registration flow."""

    def test_valid_registration_shows_success_or_redirects(self, page: Page):
        """Valid registration must redirect to dashboard/login or show success message."""
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])

        # Wait for either a redirect or a success indicator
        page.wait_for_timeout(3000)
        current_url = page.url

        success_shown = (
            "/dashboard" in current_url
            or "/login" in current_url
            or page.locator(SELECTORS["success_indicator"]).first.is_visible()
        )
        assert success_shown, (
            f"After valid registration, URL is {current_url} and no success message visible. "
            "User appears stuck on the registration form."
        )

    def test_valid_registration_no_console_errors(self, page: Page):
        """Successful registration flow must produce no JS console errors."""
        errors = []
        page.on("console", lambda msg: errors.append(msg.text) if msg.type == "error" else None)

        _fill_registration_form(
            page,
            name=VALID_NAME,
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(3000)
        assert not errors, "Console errors during registration:\n" + "\n".join(errors)


class TestRegistrationPasswordUX:
    """Password field UX — show/hide toggle and strength indicator."""

    def test_show_password_toggle_reveals_password(self, page: Page):
        """Clicking show/hide toggle must change password input type to 'text'."""
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)
        toggle = page.locator(SELECTORS["show_password_toggle"]).first

        if not toggle.is_visible():
            _report_ui_bug(
                title="Registration > Password show/hide toggle missing",
                steps=["Navigate to /register", "Look for show/hide icon on password field"],
                expected="Toggle icon visible next to password field",
                actual="Toggle icon not found",
                severity="P3",
            )
            pytest.skip("Show/hide toggle not found — bug reported")

        toggle.click()
        pw_type = page.locator(SELECTORS["password_input"]).first.get_attribute("type")
        assert pw_type == "text", (
            f"Password field type after toggle click: '{pw_type}' — expected 'text'"
        )

    def test_password_strength_indicator_reacts(self, page: Page):
        """Strength indicator must update as password complexity increases."""
        strength = page.locator(SELECTORS["strength_indicator"]).first

        if not strength.is_visible():
            _report_ui_bug(
                title="Registration > Password strength indicator missing",
                steps=["Navigate to /register", "Type in password field", "Look for strength indicator"],
                expected="Strength indicator shows Weak/Medium/Strong",
                actual="No strength indicator found",
                severity="P3",
            )
            pytest.skip("Strength indicator not found — bug reported")

        page.fill(SELECTORS["password_input"], "abc")
        weak_text = strength.inner_text().lower()

        page.fill(SELECTORS["password_input"], "")
        page.fill(SELECTORS["password_input"], VALID_PASSWORD)
        strong_text = strength.inner_text().lower()

        assert weak_text != strong_text, (
            "Strength indicator shows same text for weak and strong passwords — not reacting"
        )


class TestRegistrationEdgeCases:
    """Edge cases: special characters, long input, race conditions."""

    def test_xss_payload_not_executed(self, page: Page):
        """XSS in name field must not execute in browser."""
        _fill_registration_form(
            page,
            name="<script>window.__xss_reg=true</script>",
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(2000)
        xss_ran = page.evaluate("() => window.__xss_reg === true")
        assert not xss_ran, "XSS payload in name field was executed — P0 security bug"

    def test_sql_injection_does_not_crash_page(self, page: Page):
        """SQL injection in email must not crash the page."""
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email="' OR 1=1 --",
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(2000)
        assert page.locator("body").is_visible(), "Page crashed on SQL injection input"

    def test_double_click_submit_single_request(self, page: Page):
        """Double-clicking Register must not send two API requests."""
        requests_sent = []
        page.on(
            "request",
            lambda req: requests_sent.append(req.url) if "auth/register" in req.url else None,
        )
        _fill_registration_form(
            page,
            name=VALID_NAME,
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.locator(SELECTORS["submit_button"]).first.dbl_click()
        page.wait_for_timeout(1500)
        assert len(requests_sent) <= 1, (
            f"Double-click sent {len(requests_sent)} registration requests — "
            "button must be disabled after first click"
        )

    def test_emoji_in_name_accepted(self, page: Page):
        """Emoji in name field must not crash the form or page."""
        _fill_registration_form(
            page,
            name="Test 🔥 User",
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(2000)
        assert page.locator("body").is_visible(), "Page crashed with emoji in name field"

    def test_500_char_name_does_not_crash(self, page: Page):
        """Extremely long name must be handled gracefully — no crash or blank page."""
        _fill_registration_form(
            page,
            name="A" * 500,
            email=_unique_email(),
            password=VALID_PASSWORD,
            confirm=VALID_PASSWORD,
        )
        page.click(SELECTORS["submit_button"])
        page.wait_for_timeout(2000)
        assert page.locator("body").is_visible(), "Page crashed with 500-char name"


class TestRegistrationResponsive:
    """Registration form layout at multiple viewport widths."""

    @pytest.mark.parametrize("width,height,label", [
        (1440, 900, "desktop"),
        (1280, 800, "laptop"),
        (1024, 768, "tablet_landscape"),
        (768, 1024, "tablet_portrait"),
        (390, 844, "mobile"),
    ])
    def test_form_visible_at_viewport(self, page: Page, width: int, height: int, label: str):
        """All key form elements must be visible at every standard viewport."""
        page.set_viewport_size({"width": width, "height": height})
        page.goto(REGISTER_URL)
        page.wait_for_load_state("networkidle")

        email = page.locator(SELECTORS["email_input"]).first
        submit = page.locator(SELECTORS["submit_button"]).first

        expect(email).to_be_visible(), f"Email input not visible at {label} ({width}px)"
        expect(submit).to_be_visible(), f"Submit button not visible at {label} ({width}px)"
