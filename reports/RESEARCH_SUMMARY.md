# Program Patterns and Historical Observations

This report combines the analysis of current PTX fragments
with observations from a historical GPU experiment.
The fragments are manually mapped to historical cases A and B.
The observations are not new executions of the current fragments.

## Program Pattern Checks

| Case | Checker result | Comparison with expectation |
|---|---|---|
| research_A | No warning | Matches expectation |
| research_B | Warning found | Matches expectation |

A warning can be intentional. A match means that the checker
result agrees with the configured expectation.

## Historical Readback Results

NEW is the value written by these historical A/B kernels
(`deadbeef`). Non-NEW means any different readback value.
The two processes are shown separately.

| Process | Case | Trials | NEW | Non-NEW |
|---|---|---:|---:|---:|
| process_1 | research_A | 64 | 64 | 0 |
| process_1 | research_B | 64 | 62 | 2 |
| process_2 | research_A | 64 | 64 | 0 |
| process_2 | research_B | 64 | 0 | 64 |

## Readback Values and Trials

### process_1 / research_A

- Readback values: `deadbeef`: 64.
- Non-NEW trial IDs: none.

### process_1 / research_B

- Readback values: `00000000`: 2, `deadbeef`: 62.
- Non-NEW trial IDs: 0, 6.

### process_2 / research_A

- Readback values: `deadbeef`: 64.
- Non-NEW trial IDs: none.

### process_2 / research_B

- Readback values: `00000000`: 64.
- Non-NEW trial IDs: 3, 6, 10, 13, 16, 23, 27, 29 (first 8 of 64).

Trial IDs are local to each process and start at zero.
The JSON report retains the complete non-NEW trial lists.
Conditions C and D remain in the source CSVs but are not
linked to checker cases in this report.

## Source

- Repository: https://github.com/Jeffrey58002/gpu-discard-experiment
- Source commit: `bfbafe0e7c1a1f6691d77f9d027ae2f5ae1f5f60`
- Batch: `wave1-replacement-20261101-r1`

The JSON report records file hashes and original data paths.
