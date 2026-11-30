import argparse
import json
import sys
from pathlib import Path

from check_ptx import analyze_file


def validate_expectation(data):
    """Reject incomplete or contradictory expectation files."""
    required = {"case", "expected_status", "expected_warnings"}

    if not isinstance(data, dict) or set(data) != required:
        raise ValueError(
            "Expectation must contain exactly: case, "
            "expected_status, expected_warnings."
        )

    if not isinstance(data["case"], str) or not data["case"].strip():
        raise ValueError("case must be a nonempty string.")

    status = data["expected_status"]
    warnings = data["expected_warnings"]

    if status not in ("no_warning", "warning"):
        raise ValueError(
            "expected_status must be no_warning or warning."
        )

    if not isinstance(warnings, list):
        raise ValueError("expected_warnings must be a list.")

    if (status == "warning") != bool(warnings):
        raise ValueError(
            "warning requires a nonempty warning list; "
            "no_warning requires an empty list."
        )

    for warning in warnings:
        keys = {"load_line", "affected_bytes", "discard_lines"}
        copied_keys = keys | {"copied_by_store_lines"}

        if not isinstance(warning, dict) or set(warning) not in (
            keys, copied_keys
        ):
            raise ValueError("Invalid expected warning fields.")

        line = warning["load_line"]
        if type(line) is not int or line < 1:
            raise ValueError("load_line must be a positive integer.")

        for key in ("affected_bytes", "discard_lines",
                    "copied_by_store_lines"):
            if key not in warning:
                continue

            values = warning[key]
            if (
                not isinstance(values, list)
                or not values
                or any(type(value) is not int for value in values)
            ):
                raise ValueError(f"{key} must be a nonempty integer list.")

            if values != sorted(set(values)):
                raise ValueError(f"{key} must be sorted without duplicates.")

        if any(b < 0 or b >= 128 for b in warning["affected_bytes"]):
            raise ValueError("affected_bytes must be within 0 through 127.")

        if any(d < 1 or d >= line for d in warning["discard_lines"]):
            raise ValueError("discard_lines must precede load_line.")

        if any(
            s < 1 or s >= line
            for s in warning.get("copied_by_store_lines", [])
        ):
            raise ValueError(
                "copied_by_store_lines must precede load_line."
            )


def compare_case(input_path, expectation_path):
    report = {
        "schema_version": 1,
        "case": None,
        "input_file": str(input_path),
        "expectation_file": str(expectation_path),
        "comparison": "not_compared",
        "expected": None,
        "actual": None,
        "differences": [],
        "error": None,
    }

    try:
        data = json.loads(expectation_path.read_text(encoding="utf-8"))
        validate_expectation(data)
    except (OSError, UnicodeError, ValueError) as error:
        report["error"] = {
            "kind": "expectation_error",
            "message": str(error),
        }
        return report

    report["case"] = data["case"]
    expected = {
        "status": data["expected_status"],
        "warnings": data["expected_warnings"],
    }
    report["expected"] = expected

    actual = analyze_file(input_path)
    report["actual"] = actual

    if actual["status"] == "not_analyzed":
        report["error"] = {
            "kind": "analysis_unavailable",
            "message": actual["error"]["message"],
        }
        return report

    for field in ("status", "warnings"):
        if expected[field] != actual[field]:
            report["differences"].append({
                "field": field,
                "expected": expected[field],
                "actual": actual[field],
            })

    report["comparison"] = (
        "mismatch" if report["differences"] else "match"
    )
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Compare PTX analysis with an expected case pattern."
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("expectation", type=Path)
    args = parser.parse_args()

    report = compare_case(args.input, args.expectation)
    print(json.dumps(report, indent=2, ensure_ascii=False))

    return {
        "match": 0,
        "mismatch": 1,
        "not_compared": 2,
    }[report["comparison"]]


if __name__ == "__main__":
    sys.exit(main())