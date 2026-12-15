# Current component-graph Worker qualification v10

This is a separately versioned source-domain qualification for the existing
nine-role Worker native composition. It does not add Worker business behavior,
replace the original component graph, modify an old acceptance gate, or infer
runtime acceptance from an older result.

The old v9 qualifier requires its frozen private input closure, including the
complete historical component graph, in its actual producer. A current producer
can add valid HIA includes while leaving every selected Worker input and original
Rust test unchanged. This profile keeps those two real source domains separate.

## Three actual domains

The current producer is a clean genuine commit containing this profile. Its graph
stays on disk unchanged. The historical donor is a separate genuine checkout of
d7624f818394c5d365f5d610dbd125396aa3cf7d. The unmodified v9 package module executes
in that donor and performs the complete original private inventory admission,
native construction and package checks there. The original native source getter
also enforces the frozen graph internally. A fresh Python subprocess therefore
runs that unchanged getter in the actual donor, with its real module paths. Its
complete returned native and transform source maps are checked against the
separate donor snapshot. The current producer then reads and binds its own real
files at the same canonical paths; no source root or old hash is overridden.

The reference Worker is a fresh real checkout of the current producer. The
candidate is its real direct child, created by the unchanged v9 transform.
Exactly seven original files change and thirty-six paths are added. The complete
inverse must recover all seven original identities. The candidate commit and its
actual Git bundle are retained, along with the real parent and full tree change
roster. The original checkout helper records the genuine shared Git object-store
closure for these two local qualification checkouts; it does not fabricate a
commit or rewrite source bytes as a historical projection.

Current and historical snapshots remain independent. All original selected
Worker sources must have the same genuine bytes and Git identity as the donor,
apart from the explicitly admitted additive component graph. For a selected
candidate the actual transformed bytes stay in its snapshot; the recovered
originals are recorded separately.

## Graph extension contract

The current graph is parsed with duplicate-key and non-finite-number rejection.
Canonical comparison preserves JSON scalar types. Every old top-level field
outside includes, and every old include mapping, must remain identical. Added
paths must be canonical relative paths and actual committed sources.

The original producer parser checks every added include closure, function
ownership and Core admission. Its consumed bytes are matched to the real source
snapshot before and after the outer gate and package construction. That check is
source admission, not a claim that every newly added unrelated component has
passed runtime qualification. Reference and candidate retain the producer's HIA
bytes; the original transformed Worker changes are confined to the declared
forty-three paths.

The new package has its own v10 schema. Its sources field contains the actual
current identities. The donor's original source map, unchanged private manifest,
fresh original v9 package and native source map remain separate. The old manifest
and its graph digest are never overwritten.

## Runtime and retained controls

The current package copies only the freshly built native artifacts from the
actual frozen package, after original identity checks. It uses the unchanged
binding generator and unchanged selected Rust builder. The builder continues to
bind every actual current input, all selected sources and every native artifact.

The native roster remains 49 objects and 116 defined globals. The original native
consumer inspector reads the actual final Worker and test executable. There is
no ROOT override and no redirected old import. All phase commands, test rosters,
features, source checks, registry checks, runtime checks, Rustfmt, strict Clippy,
and command deadlines are retained from the original v9 worker.py. The
contract checks the complete frozen phase template and permits only explicit
imports and donor admission arguments to change.

The expected complete suites are:

| Actual phase | Worker unit tests | flush_bounded_runtime | private_submit_stdio |
| --- | ---: | ---: | ---: |
| Reference | 390 | 5 | 5 |
| Selected candidate | 458 | 5 | 5 |

The extra 68 candidate regressions remain the original v9 additions. No tests are
filtered and equal failures do not count as acceptance. Fresh Cargo-emitted
binaries, native inspections, exact complete rosters and original raw test output
are required. A PASS requires both full phases, Rustfmt, strict Clippy, every
source and native interval, the current graph parser interval, and the genuine
fixed-tool interval.

All failures and partial outputs are retained. An old FAIL remains a FAIL; a
fresh result has its own source identities and receipt.

## Running

Prepare the same pinned HIA and Rust environment required by the original v9
gate. In particular, select the actual fixed Hepta checkout, actual E3 compiler
and its SHA256, real Rust binaries, official locked Cargo cache, and a writable
owned TMPDIR. Preserve the original Worker setting CARGO_BUILD_JOBS=2 and set
CARGO_NET_OFFLINE=true. The new tool snapshot records that actual two-job policy;
it does not use the unsigned profile's single-job admission. Missing tools or
inputs fail; there is no successful fallback.

Run from the committed producer:

    python3 -B -m hia.platform.worker_ingress_graph_v10.qualify \
      --expected-head EXACT_PRODUCER_COMMIT \
      --donor /absolute/genuine-d762-checkout \
      --output /absolute/fresh-evidence \
      --target-dir /absolute/fresh-cargo-target

For the existing original CI input receipt:

    python3 -B scripts/ci/run_worker_current_graph_v10.py \
      --inputs /absolute/inputs.json --expected-head EXACT_PRODUCER_COMMIT \
      --donor /absolute/genuine-d762-checkout \
      --output /absolute/fresh-evidence \
      --target-dir /absolute/fresh-cargo-target

The new entry preserves the original 9000-second outer gate timeout. The package,
phase, suite, formatting and Clippy budgets remain unchanged. Workflow routing is
a separate central integration step.

## Scope

The complete original two-phase gate passed on exact producer
`7cc6ca99a3a15c457722d7d09e6ad77621267e02` in public CI run `49585018312`:
400 reference tests and 468 selected-candidate tests, both unfiltered,
with formatting, strict all-target Clippy and all three native ELF inspections.
The unchanged inspector ran in the genuine donor; the candidate retained its
actual current graph and source bytes. The
[original results and independent readback](../../qualification/full-ci-20261215/README.md)
record the generated child, complete source intervals and raw logs.

That acceptance belongs to the exact producer and its generated candidate.
Later changes require their own fresh gate. This source-pair profile does not
move the whole Worker or chain to HIA, retire Rust packages, activate production,
expand service budgets or qualify a new runtime ABI.
