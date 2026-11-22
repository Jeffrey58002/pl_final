import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
CLI_PATH = PROJECT_ROOT / "check_ptx.py"


class TestCLI(unittest.TestCase):

    def run_cli(self, input_path):
        return subprocess.run(
            [sys.executable, str(CLI_PATH), str(input_path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )

    def test_no_discard(self):
        result = self.run_cli(
            PROJECT_ROOT / "examples" / "no_discard.ptx"
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "no discard-related warnings under this model",
            result.stdout,
        )
        self.assertEqual(result.stderr, "")

    def test_partial_overwrite(self):
        result = self.run_cli(
            PROJECT_ROOT / "examples" / "partial_overwrite.ptx"
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn(":6: warning:", result.stdout)
        self.assertIn(
            "Affected byte offsets: [4, 5, 6, 7]",
            result.stdout,
        )
        self.assertIn(
            "Related discard lines: [2]",
            result.stdout,
        )
        self.assertEqual(result.stderr, "")

    def test_unsupported_instruction(self):
        result = self.run_cli(
            PROJECT_ROOT / "examples" / "unsupported.ptx"
        )

        self.assertEqual(result.returncode, 2)
        self.assertIn("NOT ANALYZED:", result.stderr)
        self.assertIn("Line 2:", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            missing_path = Path(directory) / "missing.ptx"
            result = self.run_cli(missing_path)

        self.assertEqual(result.returncode, 2)
        self.assertIn("ERROR: cannot read", result.stderr)
        self.assertEqual(result.stdout, "")

    def test_comment_only_file(self):
        with tempfile.TemporaryDirectory() as directory:
            input_path = Path(directory) / "comments.ptx"
            input_path.write_text(
                "// No memory operations here.\n",
                encoding="utf-8",
            )
            result = self.run_cli(input_path)

        self.assertEqual(result.returncode, 2)
        self.assertIn(
            "no supported memory operations",
            result.stderr,
        )
        self.assertEqual(result.stdout, "")

    def test_research_A(self):
        result = self.run_cli(
            PROJECT_ROOT / "examples" / "research_A.ptx"
        )

        self.assertEqual(result.returncode, 0)
        self.assertIn(
            "no discard-related warnings under this model",
            result.stdout,
        )
        self.assertEqual(result.stderr, "")

    def test_research_B(self):
        result = self.run_cli(
            PROJECT_ROOT / "examples" / "research_B.ptx"
        )

        self.assertEqual(result.returncode, 1)
        self.assertIn(":8: warning:", result.stdout)
        self.assertIn(
            "Affected byte offsets: [0, 1, 2, 3]",
            result.stdout,
        )
        self.assertIn(
            "Related discard lines: [6]",
            result.stdout,
        )
        self.assertEqual(result.stderr, "")    


if __name__ == "__main__":
    unittest.main()