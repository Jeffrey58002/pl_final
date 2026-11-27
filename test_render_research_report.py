import copy
import json
import unittest
from pathlib import Path

from render_research_report import render_markdown


ROOT = Path(__file__).resolve().parent


class TestRenderResearchReport(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.report = json.loads(
            (ROOT / "reports" / "research_report.json").read_text(
                encoding="utf-8"
            )
        )

    def test_historical_results_remain_separate(self):
        text = render_markdown(self.report)

        self.assertIn(
            "| process_1 | research_B | 64 | 62 | 2 |",
            text,
        )
        self.assertIn(
            "| process_2 | research_B | 64 | 0 | 64 |",
            text,
        )
        self.assertIn("Non-NEW trial IDs: 0, 6.", text)
        self.assertIn(
            self.report["source"]["commit"],
            text,
        )

    def test_mismatch_is_not_presented_as_match(self):
        report = copy.deepcopy(self.report)
        comparison = report["static_analysis"]["research_B"][
            "comparison_report"
        ]
        comparison["comparison"] = "mismatch"

        text = render_markdown(report)

        self.assertIn(
            "| research_B | Warning found | "
            "Differs from expectation |",
            text,
        )
        self.assertNotIn(
            "| research_B | Warning found | "
            "Matches expectation |",
            text,
        )

    def test_failed_report_is_rejected(self):
        report = {
            "schema_version": 1,
            "report_status": "error",
            "message": "File hash mismatch",
        }

        with self.assertRaisesRegex(ValueError, "failed report"):
            render_markdown(report)


if __name__ == "__main__":
    unittest.main()