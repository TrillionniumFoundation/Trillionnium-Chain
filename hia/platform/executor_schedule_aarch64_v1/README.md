# Executor Schedule: native Linux AArch64

This target executes the existing 57-function Schedule HIA program through
one AAPCS64 entry using the actual caller-provided buffer lengths. It preserves
all three operations, seven strategies and the original typed Rust interface.

## Ordinary selection

Select `hia-schedule-aarch64` with
`TRNM_EXECUTOR_SCHEDULE_AARCH64=aarch64-direct-slices` on a native
`aarch64-unknown-linux-gnu` host and target. The existing
`hia-schedule-native` selects the x86-64 Selfhost implementation. Selecting
both scheduler targets is an error. An inactive ARM feature reads no publication.

## Entry and image validation

The six-word ABI accepts input, output and scratch pointer/length pairs and
returns a `u32`. The entry rejects nonempty null ranges, lengths above
`isize::MAX`, unsigned address wrap and all overlapping nonempty borrowed
ranges before entering Core. Empty ranges never access their pointers.
Live allocations and exclusive mutable access remain caller obligations.

The fixed compiler and shared bounded API remain unchanged. Each build emits
an independent original one-MiB reference and a new actual-slice object.
Every original Core body and other wrapper must remain identical. The original
Schedule has 57 private Core bodies, 16 public wrappers and 516 CALL26
relocations. Only the renamed Schedule entry is public; `abort` and `memset`
remain the original runtime imports.

Executable validation binds every loaded instruction after relocation, all
private functions and runtime PLT/GOT destinations. PIE, RELRO, immediate
binding, non-executable stack and absence of writable executable segments
are required. An unrelocated text substring is insufficient.

## Original Rust comparison

`qualify.py` imports the unchanged Schedule corpus and comparison helpers.
It materializes the original 30-member Cargo closure from commit
`350b9d52cbe33ebdfe728065b0b261e37e7850a3`, tree
`a99e011b83f73024c5cde2a7d7b5837afddc0ecd`, and compiles the unchanged Rust
adapter using native Rust 1.95.0. Complete source bytes, modes and Git blobs
are recorded.

C and Rust run the full corpus; C++ retains the original first-seven and
last-forty case roster. This includes all strategies and operations, malformed
and capacity refusals, version skew, misalignment, canaries, reused buffers
and the 8192-transaction case whose scratch exceeds one MiB.
Only the existing reader high-water correction may differ from original Rust.
The independent repaired model and graph checks still verify every result.

The separate 40-call entry probe covers all range roles, overlap directions,
containment, adjacency, empty pointers, address wrap and `isize::MAX`.
A component probe does not establish the full Rust comparison or ordinary Cargo.

## Source-owned publication

The initial image phase is `UNFROZEN`. The Python publisher and Rust loader
refuse activation until actual complete native qualification supplies the
archive and object identities. There is no fallback or placeholder archive.

1. Commit the complete source candidate normally.
2. Run `qualify --compiler PINNED_HEPTA --output FRESH_EXTERNAL_DIRECTORY`.
3. Run `freeze_image --qualification REPORT_JSON --compiler PINNED_HEPTA
   --rustfmt RUSTFMT --output FRESH_EXTERNAL_DIRECTORY` to prepare two external
   source changes: the Rust loader image constants and `image_identity.py`.
   Install and commit those source changes normally.
4. Run `publish --compiler PINNED_HEPTA --output FRESH_EXTERNAL_DIRECTORY`
   for fresh native qualification and three generated products. `--install`
   installs into the same unchanged source interval. Commit the products normally.
5. Run `qualify_ordinary --output FRESH_EXTERNAL_DIRECTORY --bench`.

Each command is a Python module in `hia.platform.executor_schedule_aarch64_v1`,
for example `python3 -B -m hia.platform.executor_schedule_aarch64_v1.qualify`.
All output directories must be fresh, canonical and outside the repository.

The freezer rebuilds the full ordered native command plan from the committed
qualifier and independently validated linked images. It reads every original
stdin, stdout and stderr byte; rejects omitted, duplicate, extra or reordered
commands; and checks exact argv, cwd, environment and unchanged command budgets.
The actual executable is resolved using each command's PATH and cwd, then bound
by complete bytes and physical file identity throughout qualification and freeze.
All seven original build command records are read separately. The complete
C/Rust/C++ responses are decoded again with the unchanged original helpers,
including the original Rust differential and reader high-water observations.

Publication and source controls must execute all 26 publication and six source
methods. Native object controls retain their original 15 methods. The added
record controls use real filesystem fixtures and make no native execution claim.

The source roster binds every source and mode, compiler commit/tree, Core,
archive and object. Generated outputs are excluded from their own roster.
A simultaneous replacement of archive, manifest and binding is rejected by
the source-owned image constants. The three-file installer preserves conflicting
owner changes during rollback.

The ordinary verifier retains all 18 original loader controls and adds three
for a self-consistent three-product replacement, a binding suffix and a source
mode change. Default and selected executor tests and strict Clippy retain the
original 1800-second per-command budget. `--bench` also checks Bench.

`--with-profile` additionally runs default, Schedule-only, Profile-only and
combined configurations. Both source rosters must include all four actual
build loaders and both publications must be current. Ordinary execution,
Profile co-selection and whole-chain qualification remain separate results.

## Combined Profile source admission

The combined branch retains the actual Profile and Schedule commits as ancestors.
Schedule binds its original 59 sources, all 72 Profile execution sources, and the
independent combined source controls: 106 unique source paths. Both Python and
Rust literal rosters enumerate the same complete set. Native publication outputs
are downstream and are not source-roster members.

The existing `--with-profile` ordinary path retains its default, Schedule-only,
Profile-only, and combined command matrices and original budgets. It additionally
captures and revalidates all three committed Profile outputs, including complete
physical file states, around the ordinary run. The original Profile-only qualifier
does not claim Schedule co-selection.

Both source-owned image identities remain UNFROZEN until actual native
qualification. The two original freeze plans must be prepared from the same
combined source commit and their four source files committed together. Each
original publisher then performs its full actual qualification on the new clean
source commit. Neither the source merge nor these data controls prove native,
ordinary, Bench, or co-selection execution.
