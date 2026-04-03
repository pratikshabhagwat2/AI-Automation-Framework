"""
bug_dedup.py — Hash-based bug report deduplication.
Prevents the same failure from being filed as a new bug on every test run.
No AI dependency — pure SHA-256 hashing against a local index.

How it works:
    1. When a bug is about to be saved, compute its dedup hash.
    2. Check hash against known_hashes.json in the reports dir.
    3. If seen before → skip save, return "duplicate" status.
    4. If new → save bug report, record hash in known_hashes.json.
"""

import hashlib
import json
import os
from datetime import datetime, timezone

REPORTS_DIR   = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "reports"))
HASHES_FILE   = os.path.join(REPORTS_DIR, "bugs", "known_hashes.json")


class BugDedup:
    """
    Maintains a persistent set of seen bug hashes.
    Thread-safe enough for sequential test runs; not designed for parallel writes.
    """

    def __init__(self, hashes_file: str = HASHES_FILE):
        self.hashes_file = hashes_file
        self._known: dict[str, dict] = self._load()

    # ── Public API ────────────────────────────────────────────────────────────

    def is_duplicate(self, bug: dict) -> bool:
        """Return True if this bug has been seen before."""
        return self.compute_hash(bug) in self._known

    def mark_known(self, bug: dict) -> str:
        """Record a bug hash so it won't be re-filed. Returns the hash."""
        h = self.compute_hash(bug)
        self._known[h] = {
            "first_seen": datetime.now(timezone.utc).isoformat(),
            "title":      bug.get("title", ""),
            "feature":    bug.get("feature", ""),
            "test_id":    bug.get("test_id", ""),
        }
        self._save()
        return h

    def check_and_mark(self, bug: dict) -> tuple[bool, str]:
        """
        Convenience method: check if duplicate AND mark it if new.

        Returns:
            (is_duplicate, hash)
            If is_duplicate is True, the bug was already known — skip filing.
            If is_duplicate is False, the bug is new and has been marked.
        """
        h = self.compute_hash(bug)
        if h in self._known:
            return True, h
        self.mark_known(bug)
        return False, h

    def reset(self):
        """Clear all known hashes. Useful when starting a fresh regression cycle."""
        self._known = {}
        self._save()

    def stats(self) -> dict:
        """Return stats about the known hashes index."""
        return {
            "total_known": len(self._known),
            "hashes_file": self.hashes_file,
        }

    # ── Hash computation ──────────────────────────────────────────────────────

    @staticmethod
    def compute_hash(bug: dict) -> str:
        """
        Compute a stable dedup hash from bug identity fields.
        Same feature + endpoint + expected + actual status → same hash.
        Ignores: timestamp, UUID, response body (which varies).
        """
        context = bug.get("context", {})
        identity = "|".join([
            str(bug.get("feature", "")),
            str(context.get("endpoint", "")),
            str(bug.get("test_id", "")),
            str(context.get("response_status", "")),
            str(bug.get("expected", "")),
        ])
        return hashlib.sha256(identity.encode("utf-8")).hexdigest()[:16]

    # ── Persistence ───────────────────────────────────────────────────────────

    def _load(self) -> dict:
        os.makedirs(os.path.dirname(self.hashes_file), exist_ok=True)
        if not os.path.exists(self.hashes_file):
            return {}
        with open(self.hashes_file, encoding="utf-8") as f:
            try:
                return json.load(f)
            except json.JSONDecodeError:
                return {}

    def _save(self):
        with open(self.hashes_file, "w", encoding="utf-8") as f:
            json.dump(self._known, f, indent=2)


# ── Module-level singleton (shared across test run) ───────────────────────────

_default_dedup = None


def get_dedup() -> BugDedup:
    """Return the module-level singleton BugDedup instance."""
    global _default_dedup
    if _default_dedup is None:
        _default_dedup = BugDedup()
    return _default_dedup
