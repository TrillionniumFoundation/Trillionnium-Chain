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
The 37-source roster includes the ordinary binding, caller adapter, and its actual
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
The child-list publication is then emitted against its current 37-file domain.

The composition reader checks all five fixed machine archives, every full member,
each original source roster and physical mode, sealed compiler identity, exact
generated loader binding, and self-hosted receipt scope. Its input union includes
all child-list inputs and every input declared by the five original producers.
Factory paths in retained receipts are locators; portable readback never opens
them. No old guard is relaxed, and the failed old composition remains evidence.

The original six composition test commands and all-five strict Clippy remain
unchanged. Extended qualification additionally records this complete source and
fifteen-output interval before and after execution and runs all fifteen coexistence refusal methods.
The actual Cargo child-list loader tests include both new composition source
leaves, for nineteen cases with eighteen expected refusals. A successful fresh
native emission alone does not claim these ordinary combinations have passed.

## Preserved parallel caller and qualification requirements

The merged source domain keeps the original ordinary caller layout. Its
source guard removes only that exact selected statement and the exact cfg on
the original Rust loop. The restored 1466-byte child scan retains SHA-256
0d5cb1268dbd2f82bb2f970f78a244b0734cac9ef40133d72c4119f38201b6a1.
The original vanished-pidfd check, numeric whole-scan retry, reap and complete
scan functions retain their combined 5160-byte SHA-256
19e624a2ea720fab35ff56942cd9e8202f5dbc82c99474ddc112eb0245a448d3.
The guard preserves the reader bound, NotFound precedence, original deadline,
complete-scan retry and pidfd identity/ownership operations.

The explicit source roster is the complete 37-path union of the two reviewed
callers, including the ordinary binding, both composition leaves, identity
adapter/tests and original consumer workflow. The manifest and Rust loader
must agree on every sorted source row. A future source namespace requires a
separately reviewed extension of this closed domain.

All sixteen original scan/selection tests from the two branches are required
in default and selected all-target runs. Selection also requires both original
concrete-error conversion tests. They retain distinct-task physical scans,
real expired deadlines, reader/NotFound precedence, all Rust whitespace,
precise per-file native call counts and original error order. The caller keeps
its children_selection_tests module; the qualifier requires all sixteen exact
names under that module.

All fifteen existing publication methods remain, with only the explicit source
roster assertion advanced to 37. The parallel scan/ownership mutation method
is added verbatim, bringing that suite to sixteen. All fifteen coexistence
controls remain separate. Complete archive/ELF checks and the six transaction
regressions remain unchanged. Final verification remains inside installation;
safe rollback continues past foreign owners and preserves every failure on
the original exception.

Extended qualification preserves the five single-profile cases, all-five case
and all-five strict Clippy. It adds identity alone, all-six and all-six strict
Clippy with the original command budgets. The actual Cargo loader retains
nineteen cases: one acceptance and eighteen refusals, including six distinct
ordinary source mutations. The nine standalone methods, four profile refusals,
compiler/registry/source intervals and raw streams remain required. Run one
physical Worker qualification per UID at a time with RUST_TEST_THREADS=1.

The preceding source-history v1 remains bound to genuine W14 code and its
finite registry relation; it rejects this merged caller domain. Historical
checks execute from independent genuine parent checkouts. A successor source
namespace binds the finite merged changes and full current inputs before
native publication or ordinary qualification can be accepted.
