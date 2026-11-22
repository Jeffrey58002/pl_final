import argparse
import sys
from pathlib import Path

from ptx_parser import parse_ptx, check_ptx


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Check a restricted PTX instruction fragment for reads "
            "after discard. Assumes one aligned 128-byte target "
            "and appropriately ordered accesses."
        )
    )
    parser.add_argument(
        "file",
        type=Path,
        help="Path to the PTX instruction fragment",
    )
    args = parser.parse_args()

    # First, read the input file.
    try:
        text = args.file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        print(
            f"ERROR: cannot read {args.file}: {error}",
            file=sys.stderr,
        )
        return 2

    # Then, parse and analyze it.
    try:
        operations, _ = parse_ptx(text)

        if not operations:
            print(
                "NOT ANALYZED: no supported memory operations found.",
                file=sys.stderr,
            )
            return 2

        warnings = check_ptx(text)

    except ValueError as error:
        print(
            f"NOT ANALYZED: {error}",
            file=sys.stderr,
        )
        return 2

    if not warnings:
        print(f"{args.file}: no discard-related warnings under this model.")
        return 0

    for warning in warnings:
        print(
            f"{args.file}:{warning['load_line']}: warning: "
            "read after discard without complete overwrite"
        )
        print(f"  Affected byte offsets: {warning['affected_bytes']}")
        print(f"  Related discard lines: {warning['discard_lines']}")

    return 1


if __name__ == "__main__":
    sys.exit(main())