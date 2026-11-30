import argparse
import json
import sys
from pathlib import Path

from ptx_parser import parse_ptx, check_ptx


def analyze_file(path):
    """Build a report independently of how it will be displayed."""
    report = {
        "schema_version": 1,
        "file": str(path),
        "status": "not_analyzed",
        "warnings": None,
        "error": None,
    }

    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        report["error"] = {
            "kind": "input_error",
            "message": f"cannot read {path}: {error}",
        }
        return report

    try:
        operations, _ = parse_ptx(text)

        if not operations:
            report["error"] = {
                "kind": "empty_input",
                "message": "no supported memory operations found.",
            }
            return report

        warnings = check_ptx(text)

    except ValueError as error:
        report["error"] = {
            "kind": "analysis_error",
            "message": str(error),
        }
        return report

    report["status"] = "warning" if warnings else "no_warning"
    report["warnings"] = warnings
    return report


def print_text_report(report):
    """Preserve the existing human-readable output."""
    path = report["file"]

    if report["status"] == "not_analyzed":
        error = report["error"]
        prefix = (
            "ERROR"
            if error["kind"] == "input_error"
            else "NOT ANALYZED"
        )
        print(f"{prefix}: {error['message']}", file=sys.stderr)
        return

    if report["status"] == "no_warning":
        print(f"{path}: no discard-related warnings under this model.")
        return

    for warning in report["warnings"]:
        if "copied_by_store_lines" in warning:
            message = "read of a value copied from discarded bytes"
        else:
            message = "read after discard without complete overwrite"

        print(f"{path}:{warning['load_line']}: warning: {message}")
        print(f"  Affected byte offsets: {warning['affected_bytes']}")
        print(f"  Related discard lines: {warning['discard_lines']}")

        if "copied_by_store_lines" in warning:
            print(
                "  Copied by store lines: "
                f"{warning['copied_by_store_lines']}"
            )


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
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the analysis report as JSON",
    )
    args = parser.parse_args()

    report = analyze_file(args.file)

    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print_text_report(report)

    exit_codes = {
        "no_warning": 0,
        "warning": 1,
        "not_analyzed": 2,
    }
    return exit_codes[report["status"]]


if __name__ == "__main__":
    sys.exit(main())