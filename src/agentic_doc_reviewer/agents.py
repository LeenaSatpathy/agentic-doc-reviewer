"""Specialized review agents.

Each agent owns a focus area, a system prompt (used by LLM backends), and a
small parser that turns raw backend text into structured :class:`Finding`
objects with a severity. Agents never call the network directly; they only know
about the :class:`Backend` interface, which makes them trivial to unit test.
"""

from __future__ import annotations

from dataclasses import dataclass

from .backends import Backend
from .report import AgentResult, Finding


@dataclass
class ReviewAgent:
    name: str
    focus: str          # routing hint for the heuristic backend
    severity: str       # default severity for this agent's findings
    system_prompt: str

    def build_prompt(self, document: str) -> str:
        return (
            f"focus: {self.focus}\n"
            f"Review the document below for issues in your focus area. "
            f"Return one short bullet per issue, no preamble.\n\n"
            f"<document>\n{document}\n</document>"
        )

    def parse(self, raw: str) -> list[Finding]:
        findings: list[Finding] = []
        for line in raw.splitlines():
            line = line.strip().lstrip("-*•").strip()
            if not line or line.lower().startswith("no issues"):
                continue
            findings.append(Finding(agent=self.name, severity=self.severity, message=line))
        return findings

    def run(self, document: str, backend: Backend) -> AgentResult:
        raw = backend.complete(self.system_prompt, self.build_prompt(document))
        return AgentResult(agent=self.name, findings=self.parse(raw))


def default_agents() -> list[ReviewAgent]:
    """The standard review panel used by the CLI."""
    return [
        ReviewAgent(
            name="Clarity & Structure",
            focus="clarity",
            severity="minor",
            system_prompt=(
                "You are an editor improving the clarity, concision, and structure "
                "of enterprise documents. Flag long sentences, passive voice, hedging, "
                "and vague language."
            ),
        ),
        ReviewAgent(
            name="Risk & Compliance",
            focus="risk",
            severity="major",
            system_prompt=(
                "You are a compliance reviewer for proposals and regulatory text. "
                "Flag absolute guarantees, unsupported compliance claims, and unresolved "
                "placeholders that create legal or reputational risk."
            ),
        ),
        ReviewAgent(
            name="Internal Consistency",
            focus="consistency",
            severity="minor",
            system_prompt=(
                "You check documents for internal consistency: conflicting figures, "
                "undefined acronyms, and numbers that appear to be copy/paste errors."
            ),
        ),
    ]
