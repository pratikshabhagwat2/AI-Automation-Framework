"""
integrations/lark.py — Files bugs to Lark (Feishu) via webhook or Open API.
No AI dependency — plain HTTP calls.

Required env vars:
    LARK_WEBHOOK_URL   — Incoming webhook URL for a Lark bot
    LARK_APP_ID        — (optional) For Open API task creation
    LARK_APP_SECRET    — (optional) For Open API task creation
    LARK_PROJECT_KEY   — Project/space key to file tickets into
"""

import json
import logging
import os
import requests
from integrations.base import BugTracker

logger = logging.getLogger(__name__)

# Severity → Lark priority label mapping
_SEVERITY_PRIORITY = {
    "P0": "urgent",
    "P1": "high",
    "P2": "medium",
    "P3": "low",
}


class LarkTracker(BugTracker):
    """
    Files bugs to Lark via:
      1. Webhook message (always available if LARK_WEBHOOK_URL is set)
      2. Task/ticket creation via Lark Open API (requires APP_ID + SECRET)
    """

    def __init__(self):
        self.webhook_url   = os.getenv("LARK_WEBHOOK_URL", "")
        self.app_id        = os.getenv("LARK_APP_ID", "")
        self.app_secret    = os.getenv("LARK_APP_SECRET", "")
        self.project_key   = os.getenv("LARK_PROJECT_KEY", "")

    def is_configured(self) -> bool:
        return bool(self.webhook_url or (self.app_id and self.app_secret))

    # ── Main entry point ──────────────────────────────────────────────────────

    def file_bug(self, bug: dict) -> str:
        """
        File a bug to Lark.
        Uses webhook if available; falls back to console log if not configured.
        Returns the webhook URL (as a pseudo ticket ID) or empty string.
        """
        if not self.is_configured():
            logger.warning("LarkTracker: no credentials configured — bug not filed")
            return ""

        if self.webhook_url:
            return self._send_webhook(bug)

        logger.warning("LarkTracker: Open API filing not implemented — use webhook mode")
        return ""

    # ── Webhook implementation ────────────────────────────────────────────────

    def _send_webhook(self, bug: dict) -> str:
        """Send a formatted Lark card message via webhook."""
        card = self._build_card(bug)
        payload = {"msg_type": "interactive", "card": card}

        try:
            resp = requests.post(
                self.webhook_url,
                json=payload,
                headers={"Content-Type": "application/json"},
                timeout=10,
            )
            resp.raise_for_status()
            result = resp.json()
            if result.get("code") != 0:
                logger.error("Lark webhook error: %s", result)
                return ""
            logger.info("Bug filed to Lark: %s", bug.get("title", ""))
            return self.webhook_url

        except requests.RequestException as e:
            logger.error("Failed to send to Lark webhook: %s", e)
            return ""

    def _build_card(self, bug: dict) -> dict:
        """Build a Lark interactive card for a bug report."""
        sev      = bug.get("severity", "P3")
        feature  = bug.get("feature", "Unknown")
        title    = bug.get("title", "")
        steps    = bug.get("steps_to_reproduce", [])
        expected = bug.get("expected", "")
        actual   = bug.get("actual", "")
        rca      = bug.get("possible_root_cause", "")
        ctx      = bug.get("context", {})

        color_map = {"P0": "red", "P1": "orange", "P2": "blue", "P3": "grey"}
        header_color = color_map.get(sev, "grey")

        steps_text = "\n".join(f"{i+1}. {s}" for i, s in enumerate(steps))

        return {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag": "plain_text", "content": f"[{sev}] {feature} > {title}"},
                "template": header_color,
            },
            "elements": [
                {
                    "tag": "div",
                    "fields": [
                        {"is_short": True,  "text": {"tag": "lark_md", "content": f"**Feature**\n{feature}"}},
                        {"is_short": True,  "text": {"tag": "lark_md", "content": f"**Severity**\n{sev}"}},
                        {"is_short": False, "text": {"tag": "lark_md", "content": f"**Endpoint**\n`{ctx.get('endpoint','N/A')}`"}},
                    ],
                },
                {"tag": "hr"},
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**Steps to Reproduce**\n{steps_text}"}},
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**Expected**\n{expected}"}},
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**Actual**\n{actual}"}},
                {"tag": "hr"},
                {"tag": "div", "text": {"tag": "lark_md", "content": f"**Possible Root Cause**\n{rca}"}},
                {"tag": "note", "elements": [
                    {"tag": "plain_text", "content": f"Test ID: {bug.get('test_id','N/A')} | Bug ID: {bug.get('id','')[:8]}"}
                ]},
            ],
        }
