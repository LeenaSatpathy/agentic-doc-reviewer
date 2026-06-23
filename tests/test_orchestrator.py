import unittest
from pathlib import Path

from agentic_doc_reviewer import HeuristicBackend, Orchestrator

SAMPLE = Path(__file__).resolve().parents[1] / "examples" / "sample_proposal.md"


class OrchestratorTests(unittest.TestCase):
    def test_review_sample_finds_major_issues(self) -> None:
        document = SAMPLE.read_text(encoding="utf-8")
        report = Orchestrator(backend=HeuristicBackend()).review(document, "sample")

        self.assertEqual(report.backend, "heuristic")
        # Three agents always report back, in declared order.
        self.assertEqual([r.agent for r in report.results][0], "Clarity & Structure")
        self.assertEqual(len(report.results), 3)

        counts = report.severity_counts()
        # The sample deliberately includes "guaranteed", "risk-free", and TODOs.
        self.assertGreater(counts["major"], 0)

        md = report.to_markdown()
        self.assertIn("# Review: sample", md)
        self.assertIn("Summary:", md)


if __name__ == "__main__":
    unittest.main()
