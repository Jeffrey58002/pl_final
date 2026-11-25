# A Byte-Level Static Checker for Read-After-Discard Patterns
# in Restricted PTX Fragments

## 1. Project Overview

This project implements a small static checker for a specific
memory-access pattern: reading bytes after they have been discarded
without subsequently overwriting them.

The checker accepts restricted PTX instruction fragments and reports
the load location, affected byte offsets, and associated discard
locations. It is implemented in Python using only the standard library
and does not require a GPU to run.

The project connects prior GPU discard experiments with programming
language concepts through parsing, an intermediate representation,
abstract analysis states, and instruction transfer rules.

## 2. Motivation and Research Connection

My prior GPU research includes kernels that intentionally perform
a store, a discard, and a subsequent load. These kernels provide
concrete examples for developing a source-level checker.

In this course project, I asks a narrower question than the hardware research:

Can a static analysis identify which bytes a load reads after a
discard, when those bytes have not been overwritten in between?

The checker answers this question under a restricted sequential model.

Prior research provides the CUDA source and historical SASS evidence.
The new course-project work consists of the checker, parser,
command-line interface, analysis specification, tests, and example
evaluation.

## 3. Supported Language and Assumptions

The input language consists of straight-line PTX instruction fragments,
with one instruction per line.

Supported operations include:

- discard.global.L2 over the entire 128-byte target.
- st.global.cg.u32 and st.global.cg.u64.
- ld.global.cg.u32 and ld.global.cg.u64.
- membar.gl.
- Blank lines and line comments.

Addresses use a fixed target register, %rd1, optionally followed by
a nonnegative constant byte offset.

The analysis assumes one appropriately aligned 128-byte target,
one thread, appropriately ordered accesses, and no concurrent
interference.

Branches, loops, arbitrary pointer computations, and complete PTX
modules are outside the supported input language. Unsupported
instructions will be rejected by the checker.

## 4. Implementation

The implementation has 3 main components.

### Parser

ptx_parser.py translates supported memory instructions into tuples:

    (operation, offset, size)

For example, an eight-byte load at offset zero becomes:

    ("load", 0, 8)

The parser checks supported syntax, register conventions, bounds,
and offset alignment. It also records the original source line
for each operation.

membar.gl is accepted but does not produce a core operation because
it does not change discard marks in the analysis.

### Analysis Core

checker_core.py processes the operation sequence and maintains
a dictionary mapping byte offsets to discard operation indices.

The dictionary records outstanding discard marks rather than
concrete memory values.

### Command-Line Interface

check_ptx.py reads an input file and prints diagnostics.

Exit codes distinguish three outcomes:

- 0: analysis completed without discard-related warnings.
- 1: analysis completed with warnings.
- 2: analysis could not be completed.

Diagnostics use original source lines rather than internal
operation indices.

## 5. Analysis Rules

Let D map marked byte offsets to their most recent discard
operation indices. Initially, D is empty.

For a memory access beginning at offset o with size n, define:

    R(o, n) = {o, o + 1, ..., o + n - 1}

The analysis applies the following rules.

Discard:
Mark every byte in the discarded range with the current operation
index, replacing any previous marker.

Store:
Remove markers for every byte in the written range.

Load:
Intersect the read range with the marked byte offsets.
If the intersection is nonempty, report those bytes and their
discard sources. Leave the state unchanged.

Memory barrier:
Leave the discard-mark state unchanged.

For example:

    discard bytes 0-127
    store bytes 0-3
    load bytes 0-7

The store clears only bytes 0-3. The load therefore reports
bytes 4-7.

### Invariant

After each processed prefix, a byte is marked if and only if
it has been discarded within that prefix and has not been
overwritten since its most recent discard.

The invariant holds initially because the state is empty.
Discard establishes markers, store removes overwritten markers,
and load preserves the state.

Consequently, the rules identify exactly the selected
read-after-discard pattern within this operation model.

## 6. Research Case Study

We adpopted 2 examples (core_A and core_B) in the prior
GPU experiment.

Case A has the below sequence:

    store -> load

It contains no discard and produces no warning.

Case B has the below sequence:

    store -> discard -> load

- The earlier store does not clear the later discard marker.
- The checker reports the four-byte load at source line 8, with affected offsets [0, 1, 2, 3] and discard source line 6.

- The original build's SASS review records CCTL.E.RML2 between the target store and load in core_B. No such instruction is
recorded for core_A.

- The checker examples are manually adapted instruction fragments.
- The historical SASS belongs to the original experiment build, not to a compilation of these adapted fragments.

## 7. Evaluation

We tested whether the checker could distinguish three situations: a program that should receive a warning, a program that should not receive a warning, and an input the checker does not support.

The tests focused on what happens between discarding a memory region and reading it again. We checked whether writing new data to that region correctly removes the warning, and whether rewriting only part of it still produces a warning for the remaining bytes. We also checked repeated reads and repeated discards.

All 21 automated tests passed. These tests checked the analysis logic, the interpretation of input instructions, and the messages shown to the user.

We also ran six examples to demonstrate the tool’s behavior:

| Example | What we tested | Result |
|---|---|---|
| No discard | Reading memory without a preceding discard | No warning, as expected |
| Research case A | Writing a value and then reading it, without a discard | No warning, as expected |
| Research case B | Writing a value, discarding the region, and then reading it without rewriting it | Warning, as expected |
| Partial overwrite | Rewriting only part of the data before reading a larger region | Warning for the part that had not been rewritten |
| Copying a read value | Reading discarded data, copying that value elsewhere, and reading the copy | The first read was flagged, the later read was not, showcasing that the checker does not track how values are copied |
| Unsupported input | Providing a branch instruction, which is outside of the current scope | The checker reported that it could not analyze the input |


All six examples behaved as expected. These results showcase that the checker handles the selected cases according to its design.


## 8. Limitations and Possible Extensions

Currently, the checker tracks discard and overwrite history, not register values. Every supported store clears destination markers regardless of where the stored value came from.

The `copied_readback` example demonstrates this distinction:
the first load is flagged, but storing that value elsewhere clears
the destination's marks, so a later load there is not separately
flagged.

An empty initial state means that no outstanding discard is assumed
at fragment entry. It does not establish that memory is initialized.

Possible extensions include tracking propagated values or supporting
multiple known targets. Branches and loops would require additional
control-flow analysis and rules for combining states.

## 9. Conclusion

The project implements a working static checker for a precisely
defined read-after-discard pattern.

Byte-level tracking allows the checker to distinguish complete
and partial overwrites. Source-line mapping makes its results
traceable to the input fragment.

The implementation demonstrates how an explicit state-transfer rules can support a useful program analysis, hopefully to help developers get more controllable results when using a non-determinsitic output instruction such as **discard**.

## 10. AI Assistance

I use ChatGPT Astra 6 to help with general coding task, and to explain some fundamental knowledge related to GPUs and PTX language.

I reviewed all of the codes and their outputs generated by the AI.

## Project Materials

- README.md: usage and supported scope.
- docs/ANALYSIS_MODEL.md: transfer rules and invariant.
- docs/RESEARCH_CASE_STUDY.md: original research correspondence.
- docs/EVALUATION_RESULTS.md: recorded example outputs.
- references/gpu-discard-experiment/: preserved research materials.