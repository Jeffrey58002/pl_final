import unittest

from checker_core import analyze


class TestCheckerCore(unittest.TestCase):

    def test_store_then_load(self):
        operations = [
            ("store", 0, 4),
            ("load", 0, 4),
        ]

        self.assertEqual(analyze(operations), [])

    def test_read_after_discard(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4),
        ]

        self.assertEqual(analyze(operations), [{
            "load_step": 2,
            "affected_bytes": [0, 1, 2, 3],
            "discard_steps": [1],
        }])

    def test_overwrite_entire_read_range(self):
        operations = [
            ("discard", 0, 128),
            ("store", 0, 8),
            ("load", 0, 8),
        ]

        self.assertEqual(analyze(operations), [])

    def test_partial_overwrite(self):
        operations = [
            ("discard", 0, 128),
            ("store", 0, 4),
            ("load", 0, 8),
        ]

        self.assertEqual(analyze(operations), [{
            "load_step": 3,
            "affected_bytes": [4, 5, 6, 7],
            "discard_steps": [1],
        }])

    def test_store_elsewhere_does_not_clear_read_range(self):
        operations = [
            ("discard", 0, 128),
            ("store", 8, 4),
            ("load", 0, 4),
        ]

        self.assertEqual(analyze(operations), [{
            "load_step": 3,
            "affected_bytes": [0, 1, 2, 3],
            "discard_steps": [1],
        }])

    def test_two_stores_cover_read_range(self):
        operations = [
            ("discard", 0, 128),
            ("store", 0, 4),
            ("store", 4, 4),
            ("load", 0, 8),
        ]

        self.assertEqual(analyze(operations), [])

    def test_repeated_loads_keep_warning(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4),
            ("load", 0, 4),
        ]

        self.assertEqual(analyze(operations), [
            {
                "load_step": 2,
                "affected_bytes": [0, 1, 2, 3],
                "discard_steps": [1],
            },
            {
                "load_step": 3,
                "affected_bytes": [0, 1, 2, 3],
                "discard_steps": [1],
            },
        ])

    def test_discard_again_after_store(self):
        operations = [
            ("discard", 0, 128),
            ("store", 0, 4),
            ("discard", 0, 128),
            ("load", 0, 4),
        ]

        self.assertEqual(analyze(operations), [{
            "load_step": 4,
            "affected_bytes": [0, 1, 2, 3],
            "discard_steps": [3],
        }])

    # Taint tracking: values copied from discarded bytes.

    def test_copied_value_is_flagged(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4, "%r2"),
            ("store", 4, 4, "%r2"),
            ("load", 4, 4, "%r3"),
        ]

        self.assertEqual(analyze(operations), [
            {
                "load_step": 2,
                "affected_bytes": [0, 1, 2, 3],
                "discard_steps": [1],
            },
            {
                "load_step": 4,
                "affected_bytes": [4, 5, 6, 7],
                "discard_steps": [1],
                "copied_by_store_steps": [3],
            },
        ])

    def test_clean_store_from_other_register_clears_copy(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4, "%r2"),
            ("store", 4, 4, "%r2"),
            ("store", 4, 4, "%r5"),
            ("load", 4, 4, "%r3"),
        ]

        # Only the first load warns; the clean store replaced the copy.
        self.assertEqual(len(analyze(operations)), 1)

    def test_clean_load_removes_register_taint(self):
        operations = [
            ("store", 8, 4, "%r9"),
            ("discard", 0, 128),
            ("load", 0, 4, "%r2"),
            ("store", 8, 4, "%r9"),
            ("load", 8, 4, "%r2"),
            ("store", 16, 4, "%r2"),
            ("load", 16, 4, "%r4"),
        ]

        # %r2 is reloaded from clean bytes 8-11 before being stored,
        # so the final load is not flagged.
        self.assertEqual(
            [warning["load_step"] for warning in analyze(operations)],
            [3],
        )

    def test_taint_passes_through_two_copies(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4, "%r2"),
            ("store", 4, 4, "%r2"),
            ("load", 4, 4, "%r3"),
            ("store", 8, 4, "%r3"),
            ("load", 8, 4, "%r4"),
        ]

        warnings = analyze(operations)

        self.assertEqual(warnings[-1], {
            "load_step": 6,
            "affected_bytes": [8, 9, 10, 11],
            "discard_steps": [1],
            "copied_by_store_steps": [5],
        })

    def test_discard_replaces_copied_mark(self):
        operations = [
            ("discard", 0, 128),
            ("load", 0, 4, "%r2"),
            ("store", 4, 4, "%r2"),
            ("discard", 0, 128),
            ("load", 4, 4, "%r3"),
        ]

        # The second discard makes bytes 4-7 directly discarded again.
        self.assertEqual(analyze(operations)[-1], {
            "load_step": 5,
            "affected_bytes": [4, 5, 6, 7],
            "discard_steps": [4],
        })

    def test_unknown_operation_is_rejected(self):
        operations = [
            ("branch", 0, 4),
        ]

        with self.assertRaisesRegex(ValueError, "unsupported operation"):
            analyze(operations)

    def test_outside_target_is_rejected(self):
        operations = [
            ("load", 124, 8),
        ]

        with self.assertRaisesRegex(ValueError, "outside the target"):
            analyze(operations)


if __name__ == "__main__":
    unittest.main()