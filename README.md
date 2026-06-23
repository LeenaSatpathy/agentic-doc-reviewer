# agentic-doc-reviewer

A small **multi-agent system for reviewing large enterprise documents** —
proposals, SOWs, regulatory text. A panel of specialized agents (clarity,
risk/compliance, internal consistency) reads the document in parallel and
returns a single, severity-ranked markdown report.

It ships with two interchangeable backends:

| Backend | Needs network? | Use |
| --- | --- | --- |
| `heuristic` | No | Deterministic rule-based reviewer. Default offline; powers the tests. |
| `anthropic` | Yes (`ANTHROPIC_API_KEY`) | Calls the Anthropic Messages API for richer review. |

The agent logic only depends on a one-method `Backend` interface, so swapping or
adding models never touches the orchestration code.

> Built as an applied-R&D prototype exploring AI-assisted collaborative review
> of long-form documents.

## Why it's structured this way

Prototyping against a frontier model is great, but a research prototype also has
to run in CI, on a laptop with no key, and produce explainable output for
stakeholder demos. The deterministic fallback backend makes all of that
possible while keeping the "real" path one flag away.

## Install

```bash
pip install -e .            # core (offline) install
pip install -e ".[llm]"     # also installs the Anthropic SDK
```

## Use

```bash
# Offline review of the bundled sample (no key required)
python -m agentic_doc_reviewer review examples/sample_proposal.md

# Or via the installed console script
adr review examples/sample_proposal.md --out report.md

# Use a live model
export ANTHROPIC_API_KEY=sk-...
adr review examples/sample_proposal.md --backend anthropic
```

As a gate in CI:

```bash
adr review examples/sample_proposal.md --fail-on-major
```

## Library use

```python
from agentic_doc_reviewer import Orchestrator, HeuristicBackend

report = Orchestrator(backend=HeuristicBackend()).review(open("doc.md").read(), "doc.md")
print(report.severity_counts())   # {'major': 2, 'minor': 9, 'info': 0}
print(report.to_markdown())
```

## Architecture

```
document ──▶ Orchestrator ──▶ ThreadPool ──▶ [Clarity] [Risk] [Consistency]
                                                  │        │         │
                                              Backend.complete(system, prompt)
                                                  │        │         │
                                                  ▼        ▼         ▼
                                              parsed Findings ─▶ ReviewReport ─▶ markdown
```

* `backends.py` — `Backend` interface, `AnthropicBackend`, offline `HeuristicBackend`.
* `agents.py` — focus areas, prompts, and parsing into `Finding` objects.
* `orchestrator.py` — fan-out across agents, ordered aggregation.
* `report.py` — `ReviewReport` data model + markdown rendering.
* `cli.py` — `click` CLI.

## Tests

```bash
python -m unittest discover -s tests -v
```

(Tests use only the standard library and the offline backend — no network, no key.)

## License

MIT
