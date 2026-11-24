# Research Case Study: Store, Discard, and Load

## Purpose

This case study connects the checker to two kernels from the prior
GPU discard experiment: core_A and core_B.

The checker identifies whether a load reads bytes that have been
discarded and not subsequently overwritten.

## Source Materials

Original source commit:
bfbafe0e7c1a1f6691d77f9d027ae2f5ae1f5f60

Files preserved in this repository:

- references/gpu-discard-experiment/src/wave1.cu
- references/gpu-discard-experiment/evidence/SASS_REVIEW_zh-TW.md
- references/gpu-discard-experiment/evidence/wave1_20261031_v2_build/sass.txt

## Adaptation

examples/research_A.ptx and examples/research_B.ptx are manually
adapted from the original CUDA inline PTX.

Each instruction occupies one line. The target address is represented
by %rd1, the incoming store value by %r2, and the load result by %r1.

The fragments preserve the relevant target-memory operations and
membar.gl instructions. They omit the surrounding CUDA program,
including allocation, initialization, kernel launch, and result storage.

They are checker inputs, not compiler-generated PTX modules.

## Case A: Store Followed by Load

Relevant operation sequence:

    store -> load

There is no discard in the fragment, so the load encounters no
discard marks.

Expected checker exit code: 0.

This result means no discard-related warning under the model.

## Case B: Store, Discard, Then Load

Relevant operation sequence:

    store -> discard -> load

The store precedes the discard. The discard marks all 128 target
bytes, and no later store clears the marks before the load.

The load reads four bytes at offset zero.

Expected diagnostic:

- Load line: 8
- Affected byte offsets: [0, 1, 2, 3]
- Related discard lines: [6]
- Exit code: 1

membar.gl does not clear discard marks in the analysis.

## Historical SASS Evidence

The original build review records a target store and load in core_A,
with no CCTL.E.RML2 instruction.

For core_B, it records:

- 0x40: STG.E.STRONG.GPU
- 0x90: CCTL.E.RML2
- 0xe0: LDG.E.STRONG.GPU

Fence-related instructions also appear between these operations.

This evidence connects the original inline PTX case to instructions
present in the original binary. The SASS belongs to that historical
build, not to a new compilation of the adapted fragments.

## Interpretation

The warning identifies an intentionally exercised read-after-discard
pattern in the research kernel.

The checker does not predict the value returned by the GPU.

The analysis assumes a single target, a single thread, appropriately
ordered accesses, and no concurrent interference. It tracks memory
overwrite history, not register-value propagation.

## Reproduction

Run from the repository root:

    python3 check_ptx.py examples/research_A.ptx
    python3 check_ptx.py examples/research_B.ptx
    python3 -m unittest -v test_checker_core test_ptx_parser test_cli

Expected results:

- Case A: no warning, exit code 0.
- Case B: warning at line 8, exit code 1.
- All existing tests pass.