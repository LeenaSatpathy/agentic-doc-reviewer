"""Orchestrates a panel of review agents over a single document."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor

from .agents import ReviewAgent, default_agents
from .backends import Backend, default_backend
from .report import ReviewReport


class Orchestrator:
    """Runs every agent against the document and collects a :class:`ReviewReport`.

    Agents are independent, so they run on a thread pool. With the offline
    backend this is just convenience; with an API backend it overlaps network
    latency across agents.
    """

    def __init__(
        self,
        backend: Backend | None = None,
        agents: list[ReviewAgent] | None = None,
        max_workers: int = 4,
    ) -> None:
        self.backend = backend or default_backend()
        self.agents = agents or default_agents()
        self.max_workers = max_workers

    def review(self, document: str, document_name: str = "document") -> ReviewReport:
        report = ReviewReport(document_name=document_name, backend=self.backend.name)
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            results = pool.map(lambda a: a.run(document, self.backend), self.agents)
        # Preserve the declared agent order rather than completion order.
        by_name = {r.agent: r for r in results}
        report.results = [by_name[a.name] for a in self.agents]
        return report
