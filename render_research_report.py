import argparse
import json
import sys
from pathlib import Path


ANALYSIS_LABELS = {
    "no_warning": "No warning",
    "warning": "Warning found",
    "not_analyzed": "Not analyzed",
}

COMPARISON_LABELS = {
    "match": "Matches expectation",
    "mismatch": "Differs from expectation",
    "not_compared": "Could not compare",
}


def render_markdown(report):
    if report.get("report_status") == "error":
        raise ValueError(
            "Cannot summarize a failed report: "
            + report.get("message", "unknown error")
        )

    if report.get("schema_version") != 1:
        raise ValueError("Unsupported report schema.")

    source = report["source"]

    lines = [
        "# Program Patterns and Historical Observations",
        "",
        "This report combines the analysis of current PTX fragments",
        "with observations from a historical GPU experiment.",
        "The fragments are manually mapped to historical cases A and B.",
        "The observations are not new executions of the current fragments.",
        "",
        "## Program Pattern Checks",
        "",
        "| Case | Checker result | Comparison with expectation |",
        "|---|---|---|",
    ]

    for case, item in report["static_analysis"].items():
        comparison = item["comparison_report"]
        actual = comparison["actual"]

        analysis_label = (
            "Unavailable"
            if actual is None
            else ANALYSIS_LABELS[actual["status"]]
        )
        comparison_label = COMPARISON_LABELS[
            comparison["comparison"]
        ]

        lines.append(
            f"| {case} | {analysis_label} | {comparison_label} |"
        )

    lines.extend([
        "",
        "A warning can be intentional. A match means that the checker",
        "result agrees with the configured expectation.",
        "",
        "## Historical Readback Results",
        "",
        "NEW is the value written by these historical A/B kernels",
        "(`deadbeef`). Non-NEW means any different readback value.",
        "The two processes are shown separately.",
        "",
        "| Process | Case | Trials | NEW | Non-NEW |",
        "|---|---|---:|---:|---:|",
    ])

    for process, observation in report["observations"].items():
        for case, result in observation["cases"].items():
            lines.append(
                f"| {process} | {case} | {result['trials']} | "
                f"{result['new_count']} | {result['non_new_count']} |"
            )

    lines.extend([
        "",
        "## Readback Values and Trials",
        "",
    ])

    for process, observation in report["observations"].items():
        for case, result in observation["cases"].items():
            histogram = ", ".join(
                f"`{value}`: {count}"
                for value, count in sorted(
                    result["raw_histogram"].items()
                )
            )

            trials = result["non_new_trials"]
            preview = ", ".join(
                str(item["trial"]) for item in trials[:8]
            ) or "none"

            if len(trials) > 8:
                preview += f" (first 8 of {len(trials)})"

            lines.extend([
                f"### {process} / {case}",
                "",
                f"- Readback values: {histogram}.",
                f"- Non-NEW trial IDs: {preview}.",
                "",
            ])

    lines.extend([
        "Trial IDs are local to each process and start at zero.",
        "The JSON report retains the complete non-NEW trial lists.",
        "Conditions C and D remain in the source CSVs but are not",
        "linked to checker cases in this report.",
        "",
        "## Source",
        "",
        f"- Repository: {source['repository']}",
        f"- Source commit: `{source['commit']}`",
        f"- Batch: `{source['batch']}`",
        "",
        "The JSON report records file hashes and original data paths.",
        "",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser(
        description="Render a research JSON report as Markdown."
    )
    parser.add_argument("report", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if args.report.resolve() == args.output.resolve():
        print("ERROR: input and output must differ.", file=sys.stderr)
        return 2

    try:
        report = json.loads(args.report.read_text(encoding="utf-8"))
        markdown = render_markdown(report)

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(markdown, encoding="utf-8")

    except (
        OSError, UnicodeError, ValueError,
        KeyError, TypeError, AttributeError
    ) as error:
        print(f"ERROR: {error}", file=sys.stderr)
        return 2

    print(f"Summary written to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())