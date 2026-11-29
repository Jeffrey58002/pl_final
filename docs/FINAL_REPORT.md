# A Byte-Level Static Checker for Read-After-Discard Patterns
# in Restricted PTX Fragments

## Table of Contents

- [1. Project Overview](#1-project-overview)
- [2. Motivation and Research Connection](#2-motivation-and-research-connection)
- [3. What is discard, and what does it do?](#3-what-is-discard-and-what-does-it-do)
- [4. Supported Language and Assumptions](#4-supported-language-and-assumptions)
- [5. Implementation](#5-implementation)
- [6. Analysis Rules](#6-analysis-rules)
- [7. Research Case Study](#7-research-case-study)
- [8. Evaluation](#8-evaluation)
- [9. Limitations and Possible Extensions](#9-limitations-and-possible-extensions)
- [10. Conclusion](#10-conclusion)
- [11. AI Assistance](#11-ai-assistance)
- [Project Materials](#project-materials)
- [12. Demo](#12-demo)

## 1. Project Overview

This project implements a small static checker for a specific memory-access pattern: reading bytes after they have been discarded without subsequently overwriting them.

The checker accepts restricted PTX instruction fragments and reports the load location, affected byte offsets, and associated discard locations. It is implemented in Python using only the standard library and does not require a GPU to run.

The project connects prior GPU discard experiments with programming language concepts through parsing, an intermediate representation, abstract analysis states, and instruction transfer rules.

The tool also compares analysis results with user-defined expectations.

This is useful for some research programs (such as mine) that intentionally contain a read-after-discard pattern, this can help flag anomolies: a warning may be expected, while a missing or changed warning may indicate an unintended change to the experiment.

The project also connects these checks with historical experiment data and automatically generates both a JSON report and a readable summary.

## 2. Motivation and Research Connection

My prior GPU research includes kernels that intentionally perform a **store**, a **discard**, and a subsequent **load**. These kernels provide concrete examples for developing a source-level checker.

In this course project, I asks a narrower question:

##### Can a static analysis identify which bytes a load reads after a discard, when those bytes have not been overwritten in between?

The checker answers this question under a restricted sequential model.

Prior research provides:
- the CUDA source
- the historical SASS evidence.
> SASS is the low-level, hardware-specific instruction code that an NVIDIA GPU actually executes after PTX is compiled.

The new course-project work consists of the checker, parser, command-line interface, analysis specification, tests, and example evaluation.

## 3. What is `discard`, and what does it do?

The PTX `discard` instruction lets a program drop a selected 128-byte block in the GPU’s L2 cache without writing it back to memory first. As a result, reading that region before writing new data to it may produce values that are not stable or normally predictable. This command allows the developer to discard data that they are certain is no longer needed, thereby saving the time and bandwidth that would otherwise be spent writing it back to memory.

This behavior makes discard interesting for my GPU weird-machine research. A weird machine uses unintended or unusual system behavior as a possible computational mechanism. My research investigates whether the effects produced by discard can be made reproducible and controlled well enough to represent or transform computational state.

The order of memory operations is therefore important. For example, storing a value, discarding the region, and then loading from it represents a different experimental pattern from storing a new value after the discard and before the load.

In this course project, I try to create a checker tool that can be useful to aid me in future research work. It statically checks whether a program contains these important discard, overwrite, and read patterns. This helps verify that an experimental program still matches its intended design before its hardware results are interpreted.

## 4. Supported Language and Assumptions

The checker analyzes small PTX instruction fragments that describe memory operations in a fixed execution order. In other words, the supported fragments contain no branches or loops, and each instruction is written on a separate line.

The analysis focuses on one selected 128-byte region of GPU memory, which is the memory range affected by one PTX discard instruction.

The checker recognizes the following operations:

| Operation | Meaning in this project |
|---|---|
| `discard.global.L2` | Discards the selected 128-byte region at the L2-cache level without first performing a normal write-back. |
| `st.global.cg.u32` | Writes 4 bytes to GPU global memory. |
| `st.global.cg.u64` | Writes 8 bytes to GPU global memory. |
| `ld.global.cg.u32` | Reads 4 bytes from GPU global memory. |
| `ld.global.cg.u64` | Reads 8 bytes from GPU global memory. |
| `membar.gl` | Provides memory ordering for global-memory operations. |

In these instruction names, `st` means store, `ld` means load, `u32` represents 4 bytes, and `u64` represents 8 bytes. The `cg` modifier indicates that the access uses the global cache level, primarily L2 rather than L1.

Blank lines and comments are accepted and ignored.

## 5. Implementation

The implementation contains a core checker and supporting tools for expectation comparison and research reporting.

### Parser

`ptx_parser.py` translates supported memory instructions into tuples:

    (operation, offset, size)

For example, an eight-byte load at offset zero becomes:

    ("load", 0, 8)

The parser checks supported syntax, register conventions, bounds, and offset alignment. It also records the original source line for each operation.

`membar.gl` is also accepted but does not produce a core operation because it does not change discard marks in the analysis.

### Analysis Core

`checker_core.py` processes the operation sequence and maintains a dictionary mapping byte offsets to discard operation indices.

The dictionary does not store the actual memory values. It only records which bytes were discarded and have not yet been overwritten.

### Command-Line Interface

`check_ptx.py` reads an input file and prints diagnostics.

There are 3 types of exit code, each cooresponding to an error:

- 0: analysis completed without discard-related warnings.
- 1: analysis completed with warnings.
- 2: analysis could not be completed.

When reporting a warning, the checker shows the instruction’s line number in the original PTX file, making it easier for the user to locate the relevant code.

### Structured Results and Expectation Comparison

The command-line checker can output JSON so that other programs can read its results directly.

Each case has a JSON file describing the warnings we expect. `check_case.py` compares the actual warnings with those expectations.`

For each experiment case, the user provides an **expectation file** describing whether warnings should appear and, if so, their locations and affected bytes.

`check_case.py` compares the analysis with this expectation. It reports whether they match, differ, or cannot be compared because analysis could not be completed.

For example, case B intentionally reads after discard. Its warning therefore matches the experiment's expectation. If that warning disappears, the comparison reports a mismatch.

### Linking Checks with Historical Observations

`build_research_report.py` combines the case comparisons with two historical experiment CSV files. The program pairs historical cases A and B with their matching PTX examples.

For each process and case, the report records the number of reads that returned the written value, the other observed values, and the trial IDs of those other results. It also records the original file version and file hashes, allowing the source data to be checked later.

`render_research_report.py` converts the JSON report into a readable Markdown summary.

These results come from older experiments. The short PTX examples represent the same A/B patterns, but they did not generate these historical results themselves.

## 6. Analysis Rules

`D` is the checker’s record of bytes that are currently marked as discarded. Initially, `D` is empty.

For a memory access beginning at offset o with size n, we define:

    R(o, n) = {o, o + 1, ..., o + n - 1}

The analysis applies the following rules.

`Discard`:
Mark every byte in the discarded range with the current operation index, replacing any previous marker.

`Store`:
Remove markers for every byte in the written range.

`Load`:
The checker looks for bytes that appear in both the load range and the list of currently marked bytes. If it finds any, it reports a warning. Leave the state unchanged.

Memory barrier:
Leave the discard-mark state unchanged.

For example:

    discard bytes 0-127
    store bytes 0-3
    load bytes 0-7

The store clears only bytes 0-3. The load therefore reports
bytes 4-7.

### Invariant

After processing any number of instructions, a byte remains marked exactly when it has been discarded and has not been overwritten since.

The invariant holds initially because the state is empty.
Discard establishes markers, store removes overwritten markers, and load preserves the state.

Therefore, the checker warns about a load exactly when it reads at least one byte that is still marked as discarded.

## 7. Research Case Study

We use two examples from the earlier GPU experiment: `core_A` and `core_B`.

Case A has the below sequence:

    store -> load

It contains **no discard** and produces no warning.

---

Case B has the below sequence:

    store -> discard -> load

- Because discard occurs after the store, the bytes are marked as discarded again before the load.

- The checker reports the four-byte load at source line 8, with affected offsets [0, 1, 2, 3] and discard source line 6.

- The original build's SASS review records CCTL.E.RML2 between the target store and load in core_B. No such instruction is
recorded for core_A.

- The checker examples are manually adapted instruction fragments.
- The historical SASS belongs to the original experiment build, not to a compilation of these adapted fragments.

### Confirmation in the Compiled GPU Code

PTX instructions are translated into lower-level GPU instructions before execution. Therefore, I also inspected the compiled instructions from the original experiment to confirm that the discard operation was still present after compilation.

In the original build, `core_B` contained the SASS instruction `CCTL.E.RML2` between its store and load. This is the compiled low-level instruction corresponding to the PTX discard operation. `core_A`, which did not use discard, did not contain this instruction.

This check confirms that the compiled A and B kernels had the intended instruction difference.

## 8. Evaluation

We tested whether the checker could correctly handle 3 basic
situations:

1. A program that should produce a warning.
2. A program that should not produce a warning.
3. An input that the checker cannot analyze.

The main question was what happens between a discard and a later load.

- We tested whether writing new data after discard removes the warning.
- We also tested whether rewriting only part of the data leaves a warning for the bytes that were not rewritten.

### Automated Tests

We ran several tests, these tests cover:

- Parsing supported PTX instructions.
- Tracking discarded and overwritten bytes.
- Reporting warnings and source-line numbers.
- Producing JSON output.
- Comparing actual warnings with expected warnings.
- Displaying comparison results in the final summary.

### Example Programs

We ran 6 example programs to demonstrate the checker’s behavior:

| Example | What we tested | Result |
|---|---|---|
| No discard | Reading memory without an earlier discard | No warning |
| Research case A | Storing a value and then reading it without discard | No warning |
| Research case B | Storing a value, discarding the region, and then reading it without another store | Warning |
| Partial overwrite | Rewriting only part of the data before reading a larger range | Warning for the bytes that were not rewritten |
| Copying a read value | Reading discarded data, storing the returned value elsewhere, and reading the new location | The first load produced a warning, but the later load did not |
| Unsupported input | Providing a branch instruction that the checker does not support | The checker reported that it could not analyze the input |

All 6 examples produced the expected results.

The copied-value example also shows an important limitation. The checker tracks whether memory bytes were discarded or overwritten, but it does not follow the actual value after that value is copied to another location.

### Historical Experiment Results

We also connected the checker results with data from 2 of my earlier GPU experiment processes.

Each historical dataset contains 256 trials across 4 conditions.
This project uses conditions A and B, giving 128 A/B trials from each process and 256 linked trials in total. Conditions C and D remain in the original data but are not used in this report.

The checker found that both PTX examples matched their expected
patterns:

- Case A had no read-after-discard warning.
- Case B had the expected read-after-discard warning.

The historical readback results were:

| Process | Case | Returned NEW | Returned another value |
|---|---|---:|---:|
| 1 | A | 64 | 0 |
| 1 | B | 62 | 2 |
| 2 | A | 64 | 0 |
| 2 | B | 0 | 64 |

`NEW` is the value `deadbeef`, which was written by the historical experiment. In these A/B results, every value classified as non-NEW was `0`.

The same B instruction pattern was connected with different results in the 2 processes. `Process 1` returned `NEW` in 62 of 64 B trials, while `process 2` returned zero in all 64 B trials.

This difference showcases why the program check and the hardware results should be reported separately. The checker confirms that the intended instruction pattern is present, but it does not explain or predict the value returned by the GPU.

The report keeps the trial numbers and source-file information so that unusual results can be examined later.

These observations came from earlier GPU experiments. The PTX examples used by the checker were manually created to represent the same A and B instruction patterns. The historical results were not produced by new executions of these example files.


### Historical Data Integration

We also applied the reporting workflow to 2 existing GPU experiment datasets. Each dataset contains 256 trials across 4 conditions.
This project links conditions A and B, covering 128 trials per process and 256 linked trials in total. Conditions C and D remain in the source files but are outside this linkage.

Both PTX examples matched their configured expectations: A had no
warning, while B had the expected **read-after-discard** warning.

The generated report presents the historical observations separately
for each process:

| Process | Case | Returned NEW | Returned another value |
|---|---|---:|---:|
| 1 | A | 64 | 0 |
| 1 | B | 62 | 2 |
| 2 | A | 64 | 0 |
| 2 | B | 0 | 64 |

- NEW refers to the value written by the historical kernels,
`deadbeef`. All non-NEW values in these A/B observations were zero.

The table illustrates why program checks and experimental observations
are reported separately. The same B instruction pattern is associated
with different readback distributions in the two historical processes.

The workflow automatically brings these results together and retains
the relevant trial IDs. However, it does not determine the cause of the difference between processes.


## 9. Limitations and Possible Extensions

- The checker supports only a small part of PTX. It analyzes instructions that appear in a fixed order and does not currently support branches, loops, arbitrary addresses, or complete PTX programs.

- The checker records whether each byte was discarded and whether it was later overwritten. It does not record the actual value stored in that byte, and it does not follow values as they move between GPU registers or memory locations, which might be a helpful function to support in the future works.
    
    The `copied_readback` example demonstrates this limitation. The first load reads from discarded memory and produces a warning. The loaded value is then stored at another location. That store removes any discard mark at the new location, so a later load from the new location does not produce another warning. The checker does not remember that the stored value originally came from discarded memory.

- The connection between the PTX examples and the data is currently specified manually. The tool does not automatically extract these PTX fragments from a complete CUDA program.

Possible future improvements include:

- Following values after they are copied.
- Tracking more than one memory region.
- Supporting more PTX instructions and address forms.
- Extracting supported instruction fragments from larger programs.
- Supporting branches and loops.

## 10. Conclusion

This project implements a static checker for read-after-discard patterns in restricted PTX fragments. Its byte-level tracking
distinguishes complete and partial overwrites and reports the relevant source locations.

The expectation comparison makes the checker useful for experimental code: an intentional warning can be accepted, while a missing or
changed warning can draw attention to an unintended change.

The reporting workflow links these checks with historical readback data. It helps the user review program structure and observed behavior
together, with source information and trial-level records.

The project demonstrates how explicit state-transfer rules can support a small program-analysis tool and a repeatable research workflow.



## 11. AI Assistance

I use ChatGPT Astra 6 to help with general coding task, and to explain some fundamental knowledge related to GPUs and PTX language. I also use it to polish my writings.

I have reviewed all of the codes and their outputs generated by the AI.

The AI model did not made any major mistakes, especially when it comes to programming. It does, however, have a tendency of generating too much unnecessary tests and some scripts feels excessive.

## Project Materials

- README.md: usage and supported scope.
- docs/ANALYSIS_MODEL.md: transfer rules and invariant.
- docs/RESEARCH_CASE_STUDY.md: original research correspondence.
- docs/EVALUATION_RESULTS.md: recorded example outputs.
- references/gpu-discard-experiment/: preserved research materials.

## 12. Demo

This section showcases how to check the intended program patterns and combine the checks with historical experiment results. We uses Python and the existing project files, no GPU or additional Python packages are required. 

Run the commands below from the repository root. These commands analyze the PTX examples and summarize saved data; they do not run new GPU experiments.

### 12.1 Checking the Program Patterns

First, run the automated tests:

```bash
python3 -m unittest -v test_checker_core test_ptx_parser test_cli test_cli_json test_check_case test_render_research_report
```

Next, compare the examples with their expectation files. The `echo $?` command displays the exit code of the preceding command in a Bash terminal.

```bash
python3 check_case.py examples/research_A.ptx expectations/research_A.json
echo $?

python3 check_case.py examples/research_B.ptx expectations/research_B.json
echo $?

python3 check_case.py examples/research_A.ptx expectations/research_B.json
echo $?

python3 check_case.py examples/unsupported.ptx expectations/research_B.json
echo $?
```

The expected comparison results are:

| Demonstration | Expected result | Exit code |
|---|---|---:|
| Case A with A's expectation | `match`: no warning is expected or found | 0 |
| Case B with B's expectation | `match`: the intentional warning is found | 0 |
| Case A with B's expectation | `mismatch`: B's expected warning is missing | 1 |
| Unsupported input | `not_compared`: the checker cannot analyze the input | 2 |

- The third command deliberately uses the wrong expectation to demonstrate how the tool reports a difference. The exit code of `1` is expected in this demonstration. 

- The unsupported example demonstrates a separate outcome: the tool cannot complete the analysis. A warning for case B is intentional and expected.

![Automated tests and program-pattern comparisons](images/demo_checks.png)

*Figure 1. Automated tests and comparisons showing a match, a mismatch, and unsupported input.*

### 12.2 Connecting the Checks with Historical Results

Generate the combined JSON report and its readable summary:

```bash
mkdir -p reports
python3 build_research_report.py > reports/research_report.json
echo $?

python3 render_research_report.py reports/research_report.json reports/RESEARCH_SUMMARY.md
echo $?

cat reports/RESEARCH_SUMMARY.md
```

Both report commands should return exit code 0. The full report is in `reports/RESEARCH_SUMMARY.md`.

| Process | Case | NEW | Non-NEW |
|---|---|---:|---:|
| 1 | A | 64 | 0 |
| 1 | B | 62 | 2 |
| 2 | A | 64 | 0 |
| 2 | B | 0 | 64 |

This demonstrates the purpose of the reporting workflow: the same B program pattern can be reviewed alongside different historical readback results. The report also retains the observed values, trial IDs, and source information.

![Program checks and historical readback results](images/demo_results.png)

*Figure 2. The generated summary connects program-pattern checks with historical observations from two separate processes.*
