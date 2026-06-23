"""Data structures for review findings and a markdown renderer."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone


@dataclass
class Finding:
    agent: str
    severity: str  # "info" | "minor" | "major"
    message: str


@dataclass
class AgentResult:
    agent: str
    findings: list[Finding] = field(default_factory=list)


@dataclass
class ReviewReport:
    document_name: str
    backend: str
    results: list[AgentResult] = field(default_factory=list)
    created_at: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")
    )

    @property
    def all_findings(self) -> list[Finding]:
        return [f for r in self.results for f in r.findings]

    def severity_counts(self) -> dict[str, int]:
        counts = {"major": 0, "minor": 0, "info": 0}
        for f in self.all_findings:
            counts[f.severity] = counts.get(f.severity, 0) + 1
        return counts

    def to_markdown(self) -> str:
        counts = self.severity_counts()
        lines = [
            f"# Review: {self.document_name}",
            "",
            f"*Backend: `{self.backend}` · generated {self.created_at}*",
            "",
            f"**Summary:** {counts['major']} major · "
            f"{counts['minor']} minor · {counts['info']} info",
            "",
        ]
        for result in self.results:
            lines.append(f"## {result.agent}")
            if not result.findings:
                lines.append("_No issues raised._\n")
                continue
            for f in result.findings:
                badge = {"major": "🔴", "minor": "🟡", "info": "🔵"}.get(f.severity, "•")
                lines.append(f"- {badge} **{f.severity}** — {f.message}")
            lines.append("")
        return "\n".join(lines).rstrip() + "\n"
