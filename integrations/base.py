"""
integrations/base.py — Abstract base class for all bug tracker integrations.
Implement this interface to add support for any issue tracker.

Implementations: lark.py, jira.py
"""

from abc import ABC, abstractmethod
from typing import Optional


class BugTracker(ABC):
    """
    Abstract interface for filing bugs to an external tracker.

    Implement file_bug() at minimum.
    All other methods have sensible no-op defaults.
    """

    @abstractmethod
    def file_bug(self, bug: dict) -> str:
        """
        File a bug report to the tracker.

        Args:
            bug: Standard bug report dict (from bug_reporter.create_bug_report)

        Returns:
            Ticket URL or ID string. Empty string if filing failed.
        """

    def update_bug(self, ticket_id: str, update: dict) -> bool:
        """
        Update an existing ticket (optional).

        Args:
            ticket_id: The ticket URL or ID returned by file_bug()
            update: Dict of fields to update (tracker-specific)

        Returns:
            True if successful
        """
        return False

    def is_configured(self) -> bool:
        """
        Return True if the tracker has all required credentials/config.
        Called before file_bug to avoid unintended API calls.
        """
        return False

    def format_title(self, bug: dict) -> str:
        """Default title formatter — override to match tracker conventions."""
        return f"[{bug.get('severity','P3')}] {bug.get('feature','')} > {bug.get('title','')}"

    def format_description(self, bug: dict) -> str:
        """Default markdown-formatted description."""
        steps = "\n".join(f"  {i+1}. {s}" for i, s in enumerate(bug.get("steps_to_reproduce", [])))
        ctx   = bug.get("context", {})
        return (
            f"## Summary\n{bug.get('title','')}\n\n"
            f"## Steps to Reproduce\n{steps}\n\n"
            f"## Expected\n{bug.get('expected','')}\n\n"
            f"## Actual\n{bug.get('actual','')}\n\n"
            f"## Root Cause\n{bug.get('possible_root_cause','')}\n\n"
            f"## Context\n"
            f"- Endpoint: `{ctx.get('endpoint','N/A')}`\n"
            f"- Status received: `{ctx.get('response_status','N/A')}`\n"
            f"- Test ID: `{bug.get('test_id','N/A')}`\n"
        )

    def batch_file(self, bugs: list[dict], stop_on_error: bool = False) -> list[dict]:
        """
        File multiple bug reports.

        Returns:
            List of dicts with {bug, ticket_id, success, error}
        """
        results = []
        for bug in bugs:
            try:
                ticket_id = self.file_bug(bug)
                results.append({"bug": bug, "ticket_id": ticket_id, "success": True})
            except Exception as e:
                results.append({"bug": bug, "ticket_id": "", "success": False, "error": str(e)})
                if stop_on_error:
                    break
        return results


class NoOpTracker(BugTracker):
    """
    Passthrough tracker — logs bugs to console but does not file anywhere.
    Used as the default when no tracker is configured.
    """

    def file_bug(self, bug: dict) -> str:
        print(f"[NoOpTracker] Bug not filed (no tracker configured): {bug.get('title','')}")
        return ""

    def is_configured(self) -> bool:
        return True  # Always "configured" — just does nothing
