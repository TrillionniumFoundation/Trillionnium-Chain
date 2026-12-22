# Complete Worker audit display consumer — 2026-12-22

The actual selected Worker delegates optional schema, provider, model and
adapter normalization to the existing HIA display-label kernel. The complete
raw UTF-8 values retain their None/Some distinction at the borrowed-buffer
boundary. The returned canonical schema feeds the original shared v2 metadata
and fingerprint calculation as well as the display field. The other output
fields, original journal ownership, rendering and index creation remain with
their existing owners.

The label semantics preserve Rust Unicode edge trimming and printable ASCII.
Provider and adapter labels retain the original 64-byte ceiling; model labels
retain 128 bytes. Schema aliases retain ASCII normalization to llm.v1/llm.v2.
These are output-domain rules; no one-MiB or seventeen-MiB raw-value ceiling
was introduced. A successful None is distinct from a native refusal. Native
refusal propagates and does not invoke a Rust normalizer fallback.

## Executed acceptance

| Check | Actual retained result |
| --- | --- |
| Default Worker | 407 unit tests plus 10 integration tests |
| Selected Worker | 428 unit tests plus 10 integration tests |
| Complete Rust execution total | 855 |
| Strict Clippy and workspace formatting | Both modes PASS |
| Retained audit CLI | 16 invocations |
| Original clock observations | 104 across both modes |
| Exact ELF integrity refusals | 29 |
| Additional actual display CLI | 32 successful processes |
| Actual build-profile checks | 10: one selected, one off and eight refused |
| Original-source guards | 73 tests in the retained prevalidation |
| Native/display CLI oracles | 22 tests in the retained prevalidation |
| Independent Rust ABI harness | 8 tests under the separately retained boundary scope |
| Complete source union | 600: 598 formal inputs, the profile helper and the reviewed migration registration |
| Decision archive roles | 16 members; ordinary roles require 15 and unit-test roles require 16 |
| Whole-chain migration inventory | 1,100 HIA files, 558 source units, 242 foundations and 26 original packages accounted for |

All fifteen previous decision objects and the separately bound clock objects
and archive remain unchanged. Native and clock build receipts retain their
original EMITTED_NOT_EXECUTED state; the later formal v7 report supplies actual
ordinary Worker execution qualification. The independent eight-test ABI
harness is separate from the 855 formal Rust executions and is not substituted
for ordinary Worker qualification.

## Actual export coverage

Eight fixture families cover ASCII duplicates, optional aliases, Unicode/length
boundaries, a near-journal-limit input and one wide value for each of schema,
provider, model and adapter. Each fixture was executed under both profiles in
both JSONL and Markdown mode. All eighteen exported fields and the index bytes
are compared with the original complete output. Canonical schema effects on
derived provenance are included.

The wide raw fields contain 17,829,889 bytes. The near-limit journal contains
67,104,768 bytes under the retained 67,108,864-byte journal bound. The complete
source.raw and ingress.jsonl copies are both retained for every fixture. These
are real Worker processes using byte-exact copies of the two ordinary
test-profile executables from formal Cargo events. They are distinct from
unit-test executables and from synthetic oracle processes.

## Evidence and source binding

- [report.json](report.json) records the scoped result and immutable evidence identities.
- [qualification.json](qualification.json) preserves the complete formal v7 report.
- [cli.json](cli.json) preserves all 32 actual display CLI observations.
- [cli-formal-binding.json](cli-formal-binding.json) binds both CLI executables and 24 source inputs to formal qualification.
- [source-index-binding.json](source-index-binding.json) preserves the original 600-source snapshot/integration binding.
- [integrity-controls.json](integrity-controls.json) retains the 29 exact ELF controls.
- [profiles.json](profiles.json) preserves all ten actual build-profile cases.
- [profiles-formal-binding.json](profiles-formal-binding.json) binds those cases to actual formal Cargo events.
- [migration.json](migration.json) preserves the current migration report.
- [prevalidation.json](prevalidation.json) preserves the original 73 source guards and 22 oracle checks.
- [evidence.tar.xz](evidence.tar.xz) contains all original input trees, real ELF artifacts, raw command streams, all actual CLI fixtures, both source-capture attempts, independent boundary/semantic/inverse evidence, complete runtime history and preceding publication history.
- [evidence-manifest.json](evidence-manifest.json) covers every archive member and the archive bytes.

The final formal/integration parent is
b28b0943f2be21e8381c51f5b986bfb9d9fb3835. All 600 source bytes agree with the
retained snapshot and actual main index. The two additional inputs beyond the
598 formal sources are the actual profile helper and explicitly reviewed
migration registration. The commit is bound again after commit, before the
exact-commit Markdown gate and ordinary GitHub push. Earlier independent
boundary and source-preparation receipts preserve their original parents and
phase flags; those historical receipts are not rewritten as final qualification.

## Preserved execution history

The precommit runtime archive contains 23 closed actual jobs: 21 succeeded and
two failed. The archive documents its reserialized API status/read JSON
representation. All 161 original runtime metadata files, including actual
request environments and exit witnesses, and all 46 stream files retain their
byte-exact originals. The first semantic-label run
failed because it omitted the explicit compiler environment. The first final
source capture omitted the reviewed migration registration from its union and
raised KeyError before the first main-worktree write; its already existing
capture files remain intact. The corrected source capture extends the evidence
union while preserving qualified source bytes and the existing qualification.
The auxiliary first runtime-sealing attempt also remains visible: its reader
treated the API log_bytes object as a scalar and failed. Its original script,
API observations, seven runtime metadata files and raw logs are retained in
attempt-r1 and excluded from the fixed 23 qualification-job counts.

The separate historical label-review r2 launch
1a29d6e8e47-d253-9b5f remains UNKNOWN. Its exact request was future-fenced as
retired_unobserved; an independent read-only probe observed a not-found,
inactive/dead unit, zero process identifiers, no matching cgroup members and
no intended r2 output directory. The original retirement response and
quiescence evidence are retained. This does not prove that the historical
workload never ran. No empty workload stream or successful historical result
is fabricated, and that UNKNOWN is excluded from the 23 closed-job counts.

All nested manifests are included. Only the outer evidence manifest excludes
itself. The complete archive was really unpacked into a fresh private directory
and each file was read back against its byte length and SHA256. No formal
qualifier, native build, Cargo suite, CLI case, profile case or oracle test was
rerun while packaging. Original source, historical evidence and prior
publication artifacts were not rewritten.

Whole-Worker native completion, whole-chain native completion, production
activation and package retirement remain false. All nine global gates remain
open and no original package is accepted for retirement. The original
eight-worker concurrency and 500 ms journal deadline remain unchanged.
