"""
rca_engine.py — Offline pattern-based Root Cause Analysis engine.
Matches test failures against pre-generated RCA patterns from JSON.
No AI dependency at runtime.
"""

import re
import logging
from core.test_loader import load_rca_patterns

logger = logging.getLogger(__name__)


class RCAEngine:
    """
    Matches failure signals against known RCA patterns.
    Patterns are loaded from data/rca_patterns/<feature>_rca_patterns.json.
    """

    def __init__(self, feature: str):
        self.feature = feature
        try:
            self.patterns = load_rca_patterns(feature)
        except FileNotFoundError:
            logger.warning("No RCA patterns found for feature: %s", feature)
            self.patterns = []

    def analyze(
        self,
        actual_status: int,
        response_body: str = "",
        error_message: str = "",
    ) -> list[dict]:
        """
        Find matching RCA patterns for a given failure.

        Args:
            actual_status: HTTP status code received
            response_body: Raw response body text
            error_message: Optional error/exception message from test runner

        Returns:
            List of matching RCA pattern dicts, sorted by relevance
        """
        combined_signal = f"status:{actual_status} {response_body} {error_message}".lower()
        matches = []

        for pattern in self.patterns:
            score = self._score_pattern(pattern, actual_status, combined_signal)
            if score > 0:
                matches.append({**pattern, "_score": score})

        # Sort by relevance score descending
        matches.sort(key=lambda x: x["_score"], reverse=True)
        return matches

    def top_cause(
        self,
        actual_status: int,
        response_body: str = "",
        error_message: str = "",
    ) -> dict | None:
        """Return the single best-matching RCA pattern, or None if no match."""
        results = self.analyze(actual_status, response_body, error_message)
        return results[0] if results else None

    def _score_pattern(self, pattern: dict, actual_status: int, combined_signal: str) -> int:
        """
        Score a pattern against the failure signal.
        Higher = better match.
        """
        score = 0
        error_pattern_text = pattern.get("error_pattern", "").lower()

        # Direct status code mention in pattern text
        if str(actual_status) in error_pattern_text:
            score += 10

        # Keyword overlap between signal and pattern description
        signal_words = set(re.findall(r"\w+", combined_signal))
        pattern_words = set(re.findall(r"\w+", error_pattern_text))
        overlap = len(signal_words & pattern_words)
        score += overlap

        # Boost for high-signal keywords
        high_signal_keywords = {
            500: ["500", "exception", "crash", "stack trace", "internal"],
            401: ["401", "unauthorized", "credentials", "password", "hash"],
            400: ["400", "validation", "invalid", "required", "format"],
            429: ["429", "rate", "limit", "throttle"],
        }
        boosters = high_signal_keywords.get(actual_status, [])
        for kw in boosters:
            if kw in error_pattern_text:
                score += 5

        return score

    def format_rca_report(self, matches: list[dict]) -> str:
        """Format RCA matches as a human-readable string for reports."""
        if not matches:
            return "No matching RCA patterns found."

        lines = ["--- Root Cause Analysis ---"]
        for i, match in enumerate(matches[:3], 1):  # Show top 3
            lines.append(f"\n[Match {i}] {match['error_pattern']}")
            lines.append(f"  Likely Cause : {match['likely_cause']}")
            lines.append(f"  Suggested Fix: {match['suggested_fix']}")
        return "\n".join(lines)
