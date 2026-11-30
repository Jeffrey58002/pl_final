A small static checker for reads from memory that has been discarded
and not subsequently overwritten.

This is a Principles of Programming Languages course project built
partly on prior GPU discard research.

The report of this final project is located in docs/FINAL_REPORT.md

## Requirements

- Python 3
- Python standard library only

The checker and its tests do not require a GPU or CUDA installation.

## Usage

Run from the repository root:

```bash
python3 check_ptx.py examples/research_A.ptx
python3 check_ptx.py examples/research_B.ptx
python3 check_ptx.py examples/partial_overwrite.ptx
```

Exit codes:

- 0: analysis completed with no discard-related warnings.
- 1: analysis completed with one or more warnings.
- 2: analysis could not be completed, such as an unsupported input,
  a missing file, or an input with no supported memory operations.

## Supported Input

The current input is a restricted PTX instruction fragment,
not a complete PTX module.

The parser accepts:

- One instruction per line.
- Blank lines and `//` comments.
- `discard.global.L2` covering the entire 128-byte target.
- `st.global.cg.u32` and `st.global.cg.u64`.
- `ld.global.cg.u32` and `ld.global.cg.u64`.
- `membar.gl`.
- Addresses written as `[%rd1]` or `[%rd1 + N]`,
  where N is a nonnegative decimal constant.

The target base register `%rd1` is reserved and cannot be overwritten
by a load. Data registers use the parser's `%rN` convention for
32-bit accesses and `%rdN` convention for 64-bit accesses.

Accesses must stay within the target and satisfy the parser's
offset-alignment checks.

## Analysis Model

The checker assumes:

- One 128-byte target with an appropriately aligned base address.
- A single thread.
- Accesses appropriately ordered according to the modeled sequence.
- No concurrent interference.

The checker does not verify these execution assumptions.

For each byte, the analysis tracks the most recent discard that
has not been followed by an overwrite:

- discard marks bytes;
- store removes marks from overwritten bytes;
- load reports any marked bytes it reads.

The checker also tracks registers (taint tracking):

- a load that reads marked bytes marks its destination register;
- a store from a marked register marks the destination bytes as
  holding a copied value, instead of clearing them;
- a later load from those bytes reports a copied-value warning.

Warnings identify the load line, affected byte offsets,
and related discard lines. Copied-value warnings also list the store lines that copied the value.
## Interpretation and Limitations

A warning identifies a read-after-discard pattern.
Research code may intentionally contain this pattern.

No warning means that this specific pattern was not found
under the supported model. It is not a general correctness result.

Taint tracking covers values copied through registers by the
supported load and store instructions. A register is marked as a
whole, even if only some of the bytes it read were marked.

The `examples/copied_readback.ptx` example demonstrates this:
the first load is flagged as a read after discard, and a later load
from a location overwritten with that value is flagged as a read
of a copied value.

Branches, loops, arbitrary pointer calculations, multiple targets,
and general PTX modules are not supported. Unsupported or malformed
instructions are rejected.

## Tests

```bash
python3 -m unittest -v test_checker_core test_ptx_parser test_cli test_cli_json test_check_case test_render_research_report
```

Tests cover the analysis core, PTX parsing, source-line mapping,
CLI diagnostics, and exit codes.

## Prior Research

Original repository:
https://github.com/Jeffrey58002/gpu-discard-experiment

Selected original materials are preserved in
`references/gpu-discard-experiment/`.

The `research_A.ptx` and `research_B.ptx` examples are manually adapted
instruction fragments from the original CUDA inline PTX.
They are not compiler-generated PTX modules.

Historical SASS belongs to the original build, rather than these
adapted fragments.

## AI Assistance

Implementation and tests were developed with generative AI assistance
and reviewed through step-by-step explanation and local execution.

Section 11 of `docs/FINAL_REPORT.md` documents the model used,
its contributions, and issues identified during review.
