import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CLI = ROOT / "check_ptx.py"


class TestCLIJSON(unittest.TestCase):

    def run_json(self, path):
        result = subprocess.run(
            [sys.executable, str(CLI), "--json", str(path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )

        # stdout must contain one complete JSON document.
        report = json.loads(result.stdout)

        self.assertEqual(result.stderr, "")
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["file"], str(path))

        return result, report

    def test_no_warning(self):
        result, report = self.run_json(
            ROOT / "examples" / "research_A.ptx"
        )

        self.assertEqual(result.returncode, 0)
        self.assertEqual(report["status"], "no_warning")
        self.assertEqual(report["warnings"], [])
        self.assertIsNone(report["error"])

    def test_expected_warning_details(self):
        result, report = self.run_json(
            ROOT / "examples" / "research_B.ptx"
        )

        self.assertEqual(result.returncode, 1)
        self.assertEqual(report["status"], "warning")
        self.assertEqual(report["warnings"], [
            {
                "load_line": 8,
                "affected_bytes": [0, 1, 2, 3],
                "discard_lines": [6],
            }
        ])
        self.assertIsNone(report["error"])

    def test_unsupported_input(self):
        result, report = self.run_json(
            ROOT / "examples" / "unsupported.ptx"
        )

        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["status"], "not_analyzed")
        self.assertIsNone(report["warnings"])
        self.assertEqual(report["error"]["kind"], "analysis_error")
        self.assertIn("Line 2:", report["error"]["message"])

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            result, report = self.run_json(
                Path(directory) / "missing.ptx"
            )

        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["status"], "not_analyzed")
        self.assertIsNone(report["warnings"])
        self.assertEqual(report["error"]["kind"], "input_error")

    def test_comment_only_input(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "comments.ptx"
            path.write_text("// Only a comment.\n", encoding="utf-8")
            result, report = self.run_json(path)

        self.assertEqual(result.returncode, 2)
        self.assertEqual(report["status"], "not_analyzed")
        self.assertIsNone(report["warnings"])
        self.assertEqual(report["error"]["kind"], "empty_input")


if __name__ == "__main__":
    unittest.main()