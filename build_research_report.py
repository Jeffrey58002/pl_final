import csv
import hashlib
import io
import json
import re
import sys
from collections import Counter
from pathlib import Path

from check_case import compare_case


ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data" / "wave1_replacement"

SOURCE_COMMIT = "bfbafe0e7c1a1f6691d77f9d027ae2f5ae1f5f60"

# Explicit correspondence for this historical wave1 experiment.
CASE_MAP = {
    "A": "research_A",
    "B": "research_B",
}

FIELDS = [
    "trial", "block", "order", "condition", "width",
    "raw", "elapsed_ms", "status", "init_values",
]


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def summarize_csv(data):
    """Summarize A/B in this specific 256-trial wave1 CSV format."""
    reader = csv.DictReader(io.StringIO(data.decode("utf-8")))

    if reader.fieldnames != FIELDS:
        raise ValueError("Unexpected CSV columns.")

    rows = list(reader)

    if len(rows) != 256:
        raise ValueError("Expected 256 rows for one wave1 process.")

    condition_counts = Counter()
    histograms = {condition: Counter() for condition in CASE_MAP}
    non_new_trials = {condition: [] for condition in CASE_MAP}

    for expected_trial, row in enumerate(rows):
        if None in row or any(value is None for value in row.values()):
            raise ValueError("Malformed CSV row.")

        trial = int(row["trial"])
        if trial != expected_trial:
            raise ValueError("Trial IDs must appear once in order, 0–255.")

        condition = row["condition"]
        if condition not in ("A", "B", "C", "D"):
            raise ValueError(f"Unknown condition at trial {trial}.")

        if row["status"] != "ok":
            raise ValueError(f"Non-ok row at trial {trial}.")

        width = 32 if condition in ("A", "B") else 64
        if row["width"] != str(width):
            raise ValueError(f"Unexpected width at trial {trial}.")

        raw = row["raw"].lower()
        if re.fullmatch(rf"[0-9a-f]{{{width // 4}}}", raw) is None:
            raise ValueError(f"Invalid raw value at trial {trial}.")

        condition_counts[condition] += 1

        # C/D remain in the original CSV, but are not linked here.
        if condition not in CASE_MAP:
            continue

        histograms[condition][raw] += 1
        if raw != "deadbeef":
            non_new_trials[condition].append({
                "trial": trial,
                "raw": raw,
            })

    if condition_counts != Counter({"A": 64, "B": 64, "C": 64, "D": 64}):
        raise ValueError("Expected 64 rows per condition.")

    summaries = {}
    for condition, case in CASE_MAP.items():
        histogram = histograms[condition]
        summaries[case] = {
            "condition": condition,
            "trials": condition_counts[condition],
            "new_value": "deadbeef",
            "new_count": histogram["deadbeef"],
            "non_new_count": len(non_new_trials[condition]),
            "raw_histogram": dict(sorted(histogram.items())),
            "non_new_trials": non_new_trials[condition],
        }

    return {
        "total_csv_rows": len(rows),
        "unlinked_conditions": {"C": 64, "D": 64},
        "cases": summaries,
    }


def build_report():
    manifest = json.loads(
        (DATA_DIR / "manifest.json").read_text(encoding="utf-8")
    )

    if (
        manifest["commit"] != SOURCE_COMMIT
        or manifest["batch"] != "wave1-replacement-20261101-r1"
    ):
        raise ValueError("Unexpected historical dataset.")

    # Verify the imported CSVs and source report against their manifest.
    verified = {}
    for name in ("process_1.csv", "process_2.csv", "SOURCE_REPORT.md"):
        data = (DATA_DIR / name).read_bytes()
        if sha256(data) != manifest["files"][name]["sha256"]:
            raise ValueError(f"File hash mismatch: {name}")
        verified[name] = data

    static_analysis = {}
    for case in CASE_MAP.values():
        fragment = ROOT / "examples" / f"{case}.ptx"
        expectation = ROOT / "expectations" / f"{case}.json"

        comparison = compare_case(fragment, expectation)

        if comparison["case"] not in (None, case):
            raise ValueError(f"Expectation case name does not match {case}.")

        static_analysis[case] = {
            "fragment_sha256": sha256(fragment.read_bytes()),
            "expectation_sha256": sha256(expectation.read_bytes()),
            "comparison_report": comparison,
        }

    observations = {}
    for process in ("process_1", "process_2"):
        filename = f"{process}.csv"
        observations[process] = {
            "csv_file": str((DATA_DIR / filename).relative_to(ROOT)),
            "csv_sha256": sha256(verified[filename]),
            **summarize_csv(verified[filename]),
        }

    return {
        "schema_version": 1,
        "source": manifest,
        "linkage": {
            "type": "manual_case_mapping",
            "condition_to_case": CASE_MAP,
            "description": (
                "Current PTX fragments are manually adapted from historical "
                "core_A/core_B. CSV observations belong to the historical "
                "build, not a new execution of the current fragments."
            ),
        },
        "static_analysis": static_analysis,
        "observations": observations,
    }


def main():
    try:
        report = build_report()
    except (OSError, UnicodeError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({
            "schema_version": 1,
            "report_status": "error",
            "message": str(error),
        }, indent=2))
        return 2

    print(json.dumps(report, indent=2, ensure_ascii=False))

    comparisons = [
        item["comparison_report"]["comparison"]
        for item in report["static_analysis"].values()
    ]

    if "not_compared" in comparisons:
        return 2
    if "mismatch" in comparisons:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())