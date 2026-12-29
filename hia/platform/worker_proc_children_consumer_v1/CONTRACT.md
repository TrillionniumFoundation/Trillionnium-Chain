# Ordinary Worker proc child-list selection

This candidate selects the existing source-bound HIA child-list callable from the real
Worker descendant cleanup path. It does not move procfs I/O or process ownership into
the byte parser.

## Selection and ownership

The feature `worker-proc-children-candidate` and
`TRNM_WORKER_PROC_CHILDREN_PROFILE=selfhost` must be supplied together. The build
loader rejects a missing or unsupported profile, an unsupported native target,
modified inputs, noncanonical archives, and changed archive bytes. There is no
silent parser fallback in a selected build. An unselected build retains the original
Rust loop. The current candidate is Linux x86-64 only.

`child_ids` still reads `/proc/self/task`, checks the original absolute deadline,
admits task-directory names, calls the original bounded reader, and treats a vanished
children file as a changed task snapshot. It merges per-file IDs into the original
cross-file `BTreeSet`. Only the complete byte-file operation changes: selected builds
call the retained HIA parser once per file.

The HIA callable owns whole-input UTF-8 admission, original-order unsigned conversion,
Unicode whitespace, numeric ordering, and per-file deduplication. The original token
loop remains byte-identical in the unselected branch and remains admissible by the
unchanged callable source guard. A later file error still rejects the complete scan;
no partial ownership snapshot can succeed.

The adapter reconstructs concrete `Utf8Error` and `ParseIntError` values from the
retained callable's refusals. Consequently the original complete-scan retry classifier
can recognize integer errors, while UTF-8 and ABI integrity failures are not retried.
The retry loop, sleep, deadline, descriptor ownership, and reap operations are unchanged.

## Publication and qualification

The publisher invokes the unchanged callable producer and validates the resulting
deterministic archive against the retained 55,030-byte machine artifact:
`6ac2935e5cd07495d191b5299415db355dc1ca2c754c15a731da3ec067be04a5`.
The 36-source roster includes the ordinary binding, caller adapter, and its actual
selection tests. The ordinary binding preserves the retained callable ABI and uses
Rust `div_ceil` for the bounded token-capacity calculation. The original standalone
binding and its nine tests remain part of the retained source closure.

The publisher installs two owned files transactionally and verifies all current
inputs again. The archive's existing
independent parser checks the actual member/index and complete ELF structure.

The ordinary qualifier retains the real Cargo all-target tests, strict Clippy,
default and selected CLI images, complete native text inspection, actual Cargo
build-loader refusal controls, profile refusals, and compiler/registry/source
interval checks. Separate tests compare the unchanged Rust operation with the
selected operation, validate typed error order, exercise the full 1 MiB reader
boundary, and observe live, unreaped, and reaped owned children through `child_ids`.

This source candidate is not a qualification receipt. Native publication and
ordinary execution are reported only by actual retained results. Physical AArch64,
whole-Worker acceptance, whole-chain release, and production activation remain
outside this single-parser scope.

## Current composition with five existing native profiles

`coexist.py` invokes the five unchanged current-source `static_build.py` producers
for collector, pipe drain, pidfd, waitid, and group signal. Each producer executes
the real self-hosted compiler and retains its original ABI, full archive-member,
relocation, and source-interval checks. This is a fresh current-source emission;
no current files are projected into a historical tree. The fifteen generated
manifest, archive, and binding products are installed together with rollback.
The child-list publication is then emitted against its current 36-file domain.

The composition reader checks all five fixed machine archives, every full member,
each original source roster and physical mode, sealed compiler identity, exact
generated loader binding, and self-hosted receipt scope. Its input union includes
all child-list inputs and every input declared by the five original producers.
Factory paths in retained receipts are locators; portable readback never opens
them. No old guard is relaxed, and the failed old composition remains evidence.

The original six composition test commands and all-five strict Clippy remain
unchanged. Extended qualification additionally records this complete source and
fifteen-output interval before and after execution and runs nine refusal methods.
The actual Cargo child-list loader tests include both new composition source
leaves, for nineteen cases with eighteen expected refusals. A successful fresh
native emission alone does not claim these ordinary combinations have passed.
