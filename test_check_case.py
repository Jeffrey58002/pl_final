import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent

EXPECT_A = {
    "case": "research_A",
    "expected_status": "no_warning",
    "expected_warnings": [],
}

EXPECT_B = {
    "case": "research_B",
    "expected_status": "warning",
    "expected_warnings": [
        {
            "load_line": 8,
            "affected_bytes": [0, 1, 2, 3],
            "discard_lines": [6],
        }
    ],
}


class TestCheckCase(unittest.TestCase):

    def run_case(self, filename, expected):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "expectation.json"
            config.write_text(json.dumps(expected), encoding="utf-8")

            result = subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "check_case.py"),
                    str(ROOT / "examples" / filename),
                    str(config),
                ],
                capture_output=True,
                text=True,
                check=False,
                timeout=10,
            )

        self.assertEqual(result.stderr, "")
        return result.returncode, json.loads(result.stdout)

    def test_A_matches(self):
        code, report = self.run_case("research_A.ptx", EXPECT_A)
        self.assertEqual(code, 0)
        self.assertEqual(report["comparison"], "match")
        self.assertEqual(report["differences"], [])

    def test_B_warning_is_expected(self):
        code, report = self.run_case("research_B.ptx", EXPECT_B)
        self.assertEqual(code, 0)
        self.assertEqual(report["comparison"], "match")
        self.assertEqual(report["actual"]["status"], "warning")

    def test_missing_expected_warning(self):
        code, report = self.run_case("research_A.ptx", EXPECT_B)
        self.assertEqual(code, 1)
        self.assertEqual(report["comparison"], "mismatch")
        self.assertEqual(
            {item["field"] for item in report["differences"]},
            {"status", "warnings"},
        )

    def test_unexpected_warning(self):
        code, report = self.run_case("research_B.ptx", EXPECT_A)
        self.assertEqual(code, 1)
        self.assertEqual(report["comparison"], "mismatch")

    def test_changed_byte_range(self):
        expected = copy.deepcopy(EXPECT_B)
        expected["expected_warnings"][0]["affected_bytes"] = [0, 1]

        code, report = self.run_case("research_B.ptx", expected)
        self.assertEqual(code, 1)
        self.assertEqual(report["comparison"], "mismatch")
        self.assertEqual(
            [item["field"] for item in report["differences"]],
            ["warnings"],
        )

    def test_unsupported_input_is_not_compared(self):
        code, report = self.run_case("unsupported.ptx", EXPECT_B)
        self.assertEqual(code, 2)
        self.assertEqual(report["comparison"], "not_compared")
        self.assertEqual(report["actual"]["status"], "not_analyzed")

    def test_invalid_expectation_is_not_compared(self):
        invalid = copy.deepcopy(EXPECT_B)
        invalid["expected_warnings"] = []

        code, report = self.run_case("research_B.ptx", invalid)
        self.assertEqual(code, 2)
        self.assertEqual(report["comparison"], "not_compared")
        self.assertEqual(report["error"]["kind"], "expectation_error")
        self.assertIsNone(report["actual"])


if __name__ == "__main__":
    unittest.main()