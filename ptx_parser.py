import re

from checker_core import analyze


# Supported address forms:
# [%rd1]
# [%rd1+8]
# [%rd1 + 8]
ADDRESS = r"\[\s*%rd1\s*(?:\+\s*(?P<offset>[0-9]+))?\s*\]"

DISCARD = re.compile(
    rf"discard\.global\.L2\s+{ADDRESS}\s*,\s*128\s*;"
)

STORE = re.compile(
    rf"st\.global\.cg\.u(?P<bits>32|64)\s+"
    rf"{ADDRESS}\s*,\s*(?P<value>%r[0-9]+|%rd[0-9]+)\s*;"
)

LOAD = re.compile(
    rf"ld\.global\.cg\.u(?P<bits>32|64)\s+"
    rf"(?P<value>%r[0-9]+|%rd[0-9]+)\s*,\s*{ADDRESS}\s*;"
)


def parse_ptx(text):
    operations = []
    source_lines = []

    for line_number, original_line in enumerate(text.splitlines(), start=1):
        # Remove a trailing // comment, then surrounding whitespace.
        line = original_line.split("//", 1)[0].strip()

        if not line:
            continue

        # Recognized ordering instruction.
        # It does not change the byte marks.
        # This parser assumes that GPU accesses are properly ordered.
        if re.fullmatch(r"membar\.gl\s*;", line):
            continue

        operation = None

        for kind, pattern in (
            ("discard", DISCARD),
            ("store", STORE),
            ("load", LOAD),
        ):
            match = pattern.fullmatch(line)

            if match is None:
                continue

            offset = int(match.group("offset") or "0")

            if kind == "discard":
                size = 128
            else:
                bits = int(match.group("bits"))
                size = bits // 8
                register = match.group("value")

                register_pattern = (
                    r"%r[0-9]+" if bits == 32 else r"%rd[0-9]+"
                )

                if re.fullmatch(register_pattern, register) is None:
                    raise ValueError(
                        f"Line {line_number}: register does not match width"
                    )

                if kind == "load" and register == "%rd1":
                    raise ValueError(
                        f"Line {line_number}: cannot overwrite target register"
                    )

            if offset + size > 128:
                raise ValueError(
                    f"Line {line_number}: access is outside the target"
                )

            if offset % size != 0:
                raise ValueError(
                    f"Line {line_number}: unsupported unaligned offset"
                )

            if kind == "discard":
                operation = (kind, offset, size)
            else:
                # Keep the register for taint tracking.
                operation = (kind, offset, size, register)
            break

        if operation is None:
            raise ValueError(
                f"Line {line_number}: unsupported or malformed instruction: "
                f"{line}"
            )

        operations.append(operation)
        source_lines.append(line_number)

    return operations, source_lines


def check_ptx(text):
    operations, source_lines = parse_ptx(text)
    warnings = analyze(operations)

    results = []

    for warning in warnings:
        result = {
            "load_line": source_lines[warning["load_step"] - 1],
            "affected_bytes": warning["affected_bytes"],
            "discard_lines": [
                source_lines[step - 1]
                for step in warning["discard_steps"]
            ],
        }

        # Present only for reads of a value copied from discarded bytes.
        if "copied_by_store_steps" in warning:
            result["copied_by_store_lines"] = [
                source_lines[step - 1]
                for step in warning["copied_by_store_steps"]
            ]

        results.append(result)

    return results

# Basic example.
if __name__ == "__main__":
    example = """// Partial overwrite example
discard.global.L2 [%rd1], 128;
st.global.cg.u32 [%rd1], %r2;
ld.global.cg.u64 %rd2, [%rd1];
"""

    operations, source_lines = parse_ptx(example)

    print("Operations:", operations)
    print("Source lines:", source_lines)
    print("Warnings:", check_ptx(example))