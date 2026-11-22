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