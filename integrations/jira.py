"""
integrations/jira.py — Files bugs to Jira via REST API v3.
No AI dependency — plain HTTP calls.

Required env vars:
    JIRA_BASE_URL    — e.g. https://yourorg.atlassian.net
    JIRA_EMAIL       — Atlassian account email
    JIRA_API_TOKEN   — API token from id.atlassian.com/manage-profile/security/api-tokens
    JIRA_PROJECT_KEY — Project key (e.g. QA, BUGS, PLATFORM)

Optional env vars:
    JIRA_ISSUE_TYPE  — Default: Bug
    JIRA_COMPONENT   — Component name to assign (optional)
"""

import logging
import os
import requests
from requests.auth import HTTPBasicAuth
from integrations.base import BugTracker

logger = logging.getLogger(__name__)

_SEVERITY_PRIORITY = {
    "P0": "Highest",
    "P1": "High",
    "P2": "Medium",
    "P3": "Low",
}


class JiraTracker(BugTracker):
    """
    Files bugs to Jira Cloud via REST API v3.
    Returns the Jira ticket URL (e.g. https://org.atlassian.net/browse/QA-123).
    """

    def __init__(self):
        self.base_url    = os.getenv("JIRA_BASE_URL", "").rstrip("/")
        self.email       = os.getenv("JIRA_EMAIL", "")
        self.api_token   = os.getenv("JIRA_API_TOKEN", "")
        self.project_key = os.getenv("JIRA_PROJECT_KEY", "QA")
        self.issue_type  = os.getenv("JIRA_ISSUE_TYPE", "Bug")
        self.component   = os.getenv("JIRA_COMPONENT", "")
        self._auth       = HTTPBasicAuth(self.email, self.api_token)
        self._headers    = {
            "Accept":       "application/json",
            "Content-Type": "application/json",
        }

    def is_configured(self) -> bool:
        return bool(self.base_url and self.email and self.api_token)

    # ── Main entry point ──────────────────────────────────────────────────────

    def file_bug(self, bug: dict) -> str:
        """
        Create a Jira issue from a bug report dict.
        Returns the ticket URL or empty string on failure.
        """
        if not self.is_configured():
            logger.warning("JiraTracker: missing credentials — set JIRA_BASE_URL, JIRA_EMAIL, JIRA_API_TOKEN")
            return ""

        payload = self._build_payload(bug)
        url = f"{self.base_url}/rest/api/3/issue"

        try:
            resp = requests.post(
                url,
                json=payload,
                auth=self._auth,
                headers=self._headers,
                timeout=15,
            )
            resp.raise_for_status()
            issue_key  = resp.json().get("key", "")
            ticket_url = f"{self.base_url}/browse/{issue_key}"
            logger.info("Jira ticket created: %s", ticket_url)
            return ticket_url

        except requests.HTTPError as e:
            logger.error(
                "Jira API error %d: %s — payload was: %s",
                e.response.status_code,
                e.response.text[:300],
                str(payload)[:200],
            )
            return ""
        except requests.RequestException as e:
            logger.error("Jira request failed: %s", e)
            return ""

    def update_bug(self, ticket_id: str, update: dict) -> bool:
        """
        Update a Jira ticket.
        ticket_id should be the issue key (e.g. QA-123) or full URL.
        update is a dict of Jira field updates.
        """
        if not self.is_configured():
            return False

        # Extract key from URL if needed
        issue_key = ticket_id.split("/")[-1] if "/" in ticket_id else ticket_id
        url = f"{self.base_url}/rest/api/3/issue/{issue_key}"

        try:
            resp = requests.put(
                url,
                json={"fields": update},
                auth=self._auth,
                headers=self._headers,
                timeout=15,
            )
            resp.raise_for_status()
            return True
        except requests.RequestException as e:
            logger.error("Jira update failed for %s: %s", issue_key, e)
            return False

    # ── Payload builder ───────────────────────────────────────────────────────

    def _build_payload(self, bug: dict) -> dict:
        """Build the Jira issue creation payload."""
        description = self._build_adf_description(bug)
        priority    = _SEVERITY_PRIORITY.get(bug.get("severity", "P3"), "Low")

        fields = {
            "project":     {"key": self.project_key},
            "summary":     self.format_title(bug),
            "description": description,
            "issuetype":   {"name": self.issue_type},
            "priority":    {"name": priority},
            "labels":      [
                bug.get("feature", "unknown").lower(),
                bug.get("severity", "P3").lower(),
                "automated-qa",
            ],
        }

        if self.component:
            fields["components"] = [{"name": self.component}]

        return {"fields": fields}

    def _build_adf_description(self, bug: dict) -> dict:
        """
        Build description in Atlassian Document Format (ADF) — required for Jira Cloud API v3.
        """
        ctx   = bug.get("context", {})
        steps = bug.get("steps_to_reproduce", [])

        def heading(text, level=3):
            return {"type": "heading", "attrs": {"level": level},
                    "content": [{"type": "text", "text": text}]}

        def para(text):
            return {"type": "paragraph", "content": [{"type": "text", "text": str(text)}]}

        def code(text):
            return {"type": "paragraph", "content": [
                {"type": "text", "text": str(text),
                 "marks": [{"type": "code"}]}
            ]}

        def bullet_list(items):
            return {
                "type": "bulletList",
                "content": [
                    {"type": "listItem", "content": [para(item)]}
                    for item in items
                ]
            }

        content = [
            heading("Summary"),
            para(bug.get("title", "")),
            heading("Steps to Reproduce"),
            bullet_list(steps) if steps else para("N/A"),
            heading("Expected"),
            para(bug.get("expected", "")),
            heading("Actual"),
            para(bug.get("actual", "")),
            heading("Possible Root Cause"),
            para(bug.get("possible_root_cause", "")),
            heading("Context"),
            code(f"Endpoint : {ctx.get('endpoint', 'N/A')}"),
            code(f"Status   : {ctx.get('response_status', 'N/A')}"),
            code(f"Test ID  : {bug.get('test_id', 'N/A')}"),
            code(f"Bug ID   : {bug.get('id', '')[:8]}"),
        ]

        return {"type": "doc", "version": 1, "content": content}
