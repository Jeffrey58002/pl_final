TARGET_SIZE = 128
SUPPORTED_OPERATIONS = {"discard", "store", "load"}


def analyze(operations):
    """
    Analyze operations on one 128-byte target.

    Each operation is:
        (kind, offset, size)

    Assumptions:
    - Operations occur in the given order.
    - All offsets refer to the same target.
    - This function does not verify GPU memory ordering.
    """
    discarded = {}
    warnings = []

    for step, (kind, offset, size) in enumerate(operations, start=1):
        # Reject unsupported operations instead of silently skipping them.
        if kind not in SUPPORTED_OPERATIONS:
            raise ValueError(f"Step {step}: unsupported operation {kind!r}")

        if type(offset) is not int or type(size) is not int:
            raise ValueError(f"Step {step}: offset and size must be integers")

        if offset < 0 or size <= 0 or offset + size > TARGET_SIZE:
            raise ValueError(f"Step {step}: access is outside the target")

        # This first model supports discarding the entire target only.
        if kind == "discard" and (offset != 0 or size != TARGET_SIZE):
            raise ValueError(
                f"Step {step}: discard must cover the entire 128-byte target"
            )

        accessed_bytes = range(offset, offset + size)

        if kind == "discard":
            for byte in accessed_bytes:
                discarded[byte] = step

        elif kind == "store":
            for byte in accessed_bytes:
                discarded.pop(byte, None)

        elif kind == "load":
            affected = [
                byte for byte in accessed_bytes
                if byte in discarded
            ]

            if affected:
                sources = sorted({
                    discarded[byte] for byte in affected
                })

                warnings.append({
                    "load_step": step,
                    "affected_bytes": affected,
                    "discard_steps": sources,
                })

    return warnings


def show_result(name, warnings):
    print(f"\n{name}")

    if not warnings:
        print("  No discard-related warning under this model.")
        return

    for warning in warnings:
        print(f"  Warning at load step {warning['load_step']}")
        print(f"  Affected byte offsets: {warning['affected_bytes']}")
        print(f"  Related discard steps: {warning['discard_steps']}")


if __name__ == "__main__":
    cases = {
        "A: store then load": [
            ("store", 0, 4),
            ("load", 0, 4),
        ],
        "B: store, discard, then load": [
            ("store", 0, 4),
            ("discard", 0, 128),
            ("load", 0, 4),
        ],
        "Partial overwrite": [
            ("discard", 0, 128),
            ("store", 0, 4),
            ("load", 0, 8),
        ],
    }

    expected = {
        "A: store then load": [],
        "B: store, discard, then load": [{
            "load_step": 3,
            "affected_bytes": [0, 1, 2, 3],
            "discard_steps": [2],
        }],
        "Partial overwrite": [{
            "load_step": 3,
            "affected_bytes": [4, 5, 6, 7],
            "discard_steps": [1],
        }],
    }

    for name, operations in cases.items():
        result = analyze(operations)

        # Compare against manually determined answers.
        if result != expected[name]:
            raise AssertionError(f"Unexpected result for {name}: {result}")

        show_result(name, result)

    print("\nAll 3 example checks passed.")