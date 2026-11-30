import unittest

from ptx_parser import parse_ptx, check_ptx


class TestPtxParser(unittest.TestCase):

    def test_offset_and_width(self):
        text = "ld.global.cg.u64 %rd2, [%rd1+8];"

        operations, lines = parse_ptx(text)

        self.assertEqual(operations, [("load", 8, 8, "%rd2")])
        self.assertEqual(lines, [1])

    def test_partial_overwrite_with_source_lines(self):
        text = (
            "// Example\n"
            "discard.global.L2 [%rd1], 128;\n"
            "membar.gl;\n"
            "st.global.cg.u32 [%rd1], %r2;\n"
            "\n"
            "ld.global.cg.u64 %rd2, [%rd1];\n"
        )

        self.assertEqual(check_ptx(text), [{
            "load_line": 6,
            "affected_bytes": [4, 5, 6, 7],
            "discard_lines": [2],
        }])

    def test_complete_overwrite(self):
        text = (
            "discard.global.L2 [%rd1], 128;\n"
            "st.global.cg.u64 [%rd1], %rd2;\n"
            "ld.global.cg.u64 %rd3, [%rd1];\n"
        )

        self.assertEqual(check_ptx(text), [])

    def test_copied_value_reports_store_line(self):
        text = (
            "discard.global.L2 [%rd1], 128;\n"
            "ld.global.cg.u32 %r2, [%rd1];\n"
            "st.global.cg.u32 [%rd1+4], %r2;\n"
            "ld.global.cg.u32 %r3, [%rd1+4];\n"
        )

        self.assertEqual(check_ptx(text), [
            {
                "load_line": 2,
                "affected_bytes": [0, 1, 2, 3],
                "discard_lines": [1],
            },
            {
                "load_line": 4,
                "affected_bytes": [4, 5, 6, 7],
                "discard_lines": [1],
                "copied_by_store_lines": [3],
            },
        ])

    def test_unsupported_inputs_are_rejected(self):
        examples = [
            "bra loop;",
            "ld.global.cg.u32 %r1, [%rd2];",
            "ld.global.cg.u32 %r1, [%rd1]",  # Missing semicolon.
            "ld.global.cg.u64 %rd1, [%rd1];",  # Changes target address.
            "ld.global.cg.u32 %rd2, [%rd1];",  # Wrong register width.
        ]

        for text in examples:
            with self.subTest(text=text):
                with self.assertRaises(ValueError):
                    check_ptx(text)


if __name__ == "__main__":
    unittest.main()