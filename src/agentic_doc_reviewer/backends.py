"""LLM backends for the document-review agents.

The system is backend-agnostic: every agent talks to a small `Backend`
interface that turns a (system_prompt, user_prompt) pair into text. Two
implementations ship with the project:

* ``AnthropicBackend`` calls Anthropic's Messages API. It is used
  automatically when an ``ANTHROPIC_API_KEY`` is present and the optional
  ``anthropic`` package is installed.
* ``HeuristicBackend`` is a fully offline, deterministic reviewer built from
  classic readability/style rules. It needs no network or API key, which keeps
  the project demoable and its tests hermetic.

This mirrors a common applied-research pattern: prototype against a real model,
but keep a deterministic fallback so the pipeline can be exercised in CI and on
an airplane.
"""

from __future__ import annotations

import os
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass


class Backend(ABC):
    """Minimal text-in/text-out interface shared by all agents."""

    name: str = "backend"

    @abstractmethod
    def complete(self, system_prompt: str, user_prompt: str) -> str:
        """Return the model's text response for the given prompts."""


@dataclass
class AnthropicBackend(Backend):
    """Calls the Anthropic Messages API.

    Kept intentionally thin so the agent logic stays backend-independent.
    """

    model: str = "claude-sonnet-4-6"
    max_tokens: int = 1024
    api_key: str | None = None
    name: str = "anthropic"

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.environ.get("ANTHROPIC_API_KEY")

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        # Imported lazily so the package works with zero dependencies offline.
        import anthropic  # type: ignore

        client = anthropic.Anthropic(api_key=self.api_key)
        message = client.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return "".join(
            block.text for block in message.content if block.type == "text"
        )


# --- Offline heuristic reviewer ------------------------------------------------

_PASSIVE_RE = re.compile(
    r"\b(?:is|are|was|were|be|been|being)\b\s+\w+ed\b", re.IGNORECASE
)
_HEDGE_WORDS = {
    "maybe", "perhaps", "possibly", "somewhat", "fairly", "arguably",
    "kind of", "sort of", "i think", "we believe",
}
_RISK_WORDS = {
    "guarantee", "guaranteed", "always", "never", "100%", "risk-free",
    "no risk", "fully compliant", "certainly will",
}
_VAGUE_WORDS = {"thing", "stuff", "etc", "various", "several", "some"}


@dataclass
class HeuristicBackend(Backend):
    """Deterministic, dependency-free reviewer.

    Each agent passes its document inside the user prompt wrapped in
    ``<document>`` tags plus a ``focus:`` directive. The backend inspects the
    focus to decide which family of rules to run, then returns a compact set of
    findings as plain text. This is obviously not a substitute for an LLM, but
    it produces stable, explainable output for demos and tests.
    """

    name: str = "heuristic"

    def complete(self, system_prompt: str, user_prompt: str) -> str:
        focus = _extract(user_prompt, "focus") or "clarity"
        document = _extract(user_prompt, "document") or user_prompt
        sentences = _split_sentences(document)

        if focus.startswith("clarity"):
            findings = self._clarity(sentences)
        elif focus.startswith("risk"):
            findings = self._risk(sentences)
        elif focus.startswith("consistency"):
            findings = self._consistency(document, sentences)
        else:
            findings = self._clarity(sentences)

        if not findings:
            return "No issues found for this focus area."
        return "\n".join(f"- {f}" for f in findings)

    def _clarity(self, sentences: list[str]) -> list[str]:
        out: list[str] = []
        for i, s in enumerate(sentences, start=1):
            words = s.split()
            if len(words) > 35:
                out.append(
                    f"Sentence {i} runs to {len(words)} words; consider splitting "
                    f"for readability."
                )
            if _PASSIVE_RE.search(s):
                out.append(f"Sentence {i} uses passive voice; prefer an active subject.")
            low = s.lower()
            hedges = [h for h in _HEDGE_WORDS if h in low]
            if hedges:
                out.append(
                    f"Sentence {i} hedges ({', '.join(sorted(hedges))}); state the "
                    f"claim directly or qualify it precisely."
                )
            vague = [v for v in _VAGUE_WORDS if re.search(rf"\b{v}\b", low)]
            if vague:
                out.append(
                    f"Sentence {i} contains vague term(s) ({', '.join(sorted(vague))})."
                )
        return out

    def _risk(self, sentences: list[str]) -> list[str]:
        out: list[str] = []
        for i, s in enumerate(sentences, start=1):
            low = s.lower()
            hits = [w for w in _RISK_WORDS if w in low]
            if hits:
                out.append(
                    f"Sentence {i} makes an absolute/compliance claim "
                    f"({', '.join(sorted(hits))}); these are hard to defend and "
                    f"raise legal exposure."
                )
            if "tbd" in low or "todo" in low or "placeholder" in low:
                out.append(f"Sentence {i} still contains an unresolved placeholder.")
        return out

    def _consistency(self, document: str, sentences: list[str]) -> list[str]:
        out: list[str] = []
        numbers = re.findall(r"\$?\d[\d,]*(?:\.\d+)?%?", document)
        seen: dict[str, int] = {}
        for n in numbers:
            seen[n] = seen.get(n, 0) + 1
        # Flag near-duplicate figures that differ slightly (a classic copy/edit bug).
        pct = sorted({float(n.rstrip("%")) for n in numbers if n.endswith("%")})
        for a, b in zip(pct, pct[1:]):
            if 0 < abs(a - b) <= 1.0:
                out.append(
                    f"Percentages {a:g}% and {b:g}% are suspiciously close; confirm "
                    f"they are not meant to be the same figure."
                )
        # Flag defined-then-unused acronyms.
        ignore = {"TODO", "TBD", "FIXME", "OK", "USA", "API"}
        for m in re.finditer(r"\b([A-Z]{2,5})\b", document):
            acro = m.group(1)
            if acro in ignore:
                continue
            if document.count(acro) == 1:
                out.append(f"Acronym '{acro}' is used once and never expanded or reused.")
        return _dedupe(out)


def _extract(text: str, tag: str) -> str | None:
    m = re.search(rf"<{tag}>(.*?)</{tag}>", text, re.DOTALL | re.IGNORECASE)
    if m:
        return m.group(1).strip()
    m = re.search(rf"{tag}:\s*(.+)", text, re.IGNORECASE)
    return m.group(1).strip() if m else None


def _split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", text.strip())
    return [p.strip() for p in parts if p.strip()]


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for it in items:
        if it not in seen:
            seen.add(it)
            out.append(it)
    return out


def default_backend() -> Backend:
    """Pick a backend based on the environment.

    Uses Anthropic when a key and the SDK are both present; otherwise falls back
    to the offline heuristic reviewer.
    """
    if os.environ.get("ANTHROPIC_API_KEY"):
        try:
            import anthropic  # noqa: F401  (probe only)

            return AnthropicBackend()
        except Exception:
            pass
    return HeuristicBackend()
