"""
conftest.py — Root pytest configuration.
Configures Playwright, logging, and shared fixtures.
"""

import os
import logging
import pytest
from playwright.sync_api import sync_playwright

# ── Logging ───────────────────────────────────────────────────────────────────

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)


# ── Playwright fixtures ───────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def browser_type_launch_args():
    """Playwright browser launch arguments."""
    return {
        "headless": os.getenv("HEADLESS", "true").lower() == "true",
        "slow_mo": int(os.getenv("SLOW_MO", "0")),
    }


@pytest.fixture(scope="session")
def playwright_instance():
    with sync_playwright() as pw:
        yield pw


@pytest.fixture(scope="session")
def browser(playwright_instance, browser_type_launch_args):
    """Shared browser instance for the whole test session."""
    browser = playwright_instance.chromium.launch(**browser_type_launch_args)
    yield browser
    browser.close()


@pytest.fixture(scope="function")
def context(browser):
    """Fresh browser context per test (isolated cookies/storage)."""
    ctx = browser.new_context(
        viewport={"width": 1440, "height": 900},
        record_video_dir=os.getenv("VIDEO_DIR", None),  # Set VIDEO_DIR to record videos
    )
    yield ctx
    ctx.close()


@pytest.fixture(scope="function")
def page(context):
    """Fresh page per test."""
    p = context.new_page()

    # Capture console errors automatically
    p._console_errors = []
    p.on("console", lambda msg: p._console_errors.append(msg.text) if msg.type == "error" else None)

    yield p
    p.close()


# ── Reports directory ─────────────────────────────────────────────────────────

@pytest.fixture(scope="session", autouse=True)
def ensure_reports_dir():
    """Create reports directories if they don't exist."""
    for subdir in ["bugs", "html"]:
        os.makedirs(os.path.join("reports", subdir), exist_ok=True)


# ── Environment info ──────────────────────────────────────────────────────────

def pytest_addoption(parser):
    """Register custom CLI options for the generic test runner."""
    parser.addoption(
        "--feature",
        action="store",
        default=None,
        help="Run tests for a single feature only (e.g. --feature=login)",
    )
    parser.addoption(
        "--env",
        action="store",
        default=None,
        help="Target environment: local / staging / production / ci",
    )


def pytest_report_header(config):
    """Show environment info in pytest header."""
    base_url = os.getenv("BASE_URL", "http://localhost:8000")
    ui_url   = os.getenv("UI_BASE_URL", os.getenv("BASE_URL", "http://localhost:3000"))
    headless = os.getenv("HEADLESS", "true")
    feature  = config.getoption("--feature", default=None) or "all"
    return [
        f"API Base URL : {base_url}",
        f"UI  Base URL : {ui_url}",
        f"Headless     : {headless}",
        f"Environment  : {os.getenv('ENV', 'local')}",
        f"Feature      : {feature}",
    ]
