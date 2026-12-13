"""Shared types for the production agents.

Every agent returns a Report with structured Issues. Severity meanings:
  P0 - blocks publication or template approval
  P1 - strong retention/quality risk, should fix before batching
  P2 - optional polish
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Issue:
    check: str
    severity: str
    message: str
    section_id: str | None = None
    fixable: bool = False
    detail: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {
            "check": self.check,
            "severity": self.severity,
            "message": self.message,
            "section_id": self.section_id,
            "fixable": self.fixable,
            "detail": self.detail,
        }


@dataclass
class Report:
    agent: str
    passed: bool
    issues: list[Issue] = field(default_factory=list)
    metrics: dict = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def by_severity(self, severity: str) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == severity]

    def as_dict(self) -> dict:
        return {
            "agent": self.agent,
            "passed": self.passed,
            "issues": [issue.as_dict() for issue in self.issues],
            "metrics": self.metrics,
            "notes": self.notes,
        }


def estimate_speech_seconds(text: str, words_per_second: float = 2.6) -> float:
    words = len([w for w in text.split() if w.strip()])
    return words / words_per_second
