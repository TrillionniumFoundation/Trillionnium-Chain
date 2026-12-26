# Native Cell / Task computation bridge qualification

This evidence qualifies the narrow, read-only Task binding at source
`dad8dd0f3c000ef935cd30368dee5400478b3a57`, executed with runner
`28a76e469272ee091aae31efdaae87f9e83fcad6`. It preserves the preceding failed
qualification as a separate observation. No new native test or benchmark is
executed by the independent readback in this directory.

## Original executions

| Observation | Run / job | Fixed head | Actual outcome |
| --- | --- | --- | --- |
| Initial qualification | [46647326863](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46647326863) / 142641923285 | `43353489487166866e3fd9cdcaf46c104f33c865` | Bridge 9 passed, 1 failed; later 28 native cases, rustdoc and Clippy did not run |
| Corrected fork fixture | [46677431698](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46677431698) / 142749079024 | `28a76e469272ee091aae31efdaae87f9e83fcad6` | All 38 retained native cases, one private-type compile-fail rustdoc and strict Clippy passed |

Both runs are attempt 1. The later run is a new immutable source epoch, not a
rerun or a replacement of the initial failure. The correction changes only the
reorganization fixture to create an actually heavier fork; equal or lighter work
does not select the proposed tip. Production fork choice, original begin,
generation, current-parent, expiry and replay fences remain the tested behavior.

## Complete case denominators

| Scope | Passed | Failed | Ignored | Filtered out |
| --- | ---: | ---: | ---: | ---: |
| Task-bound Cell observation unit group | 10 | 0 | 0 | 1575 |
| Original funding unit group | 12 | 0 | 0 | 1573 |
| Complete native Cell integration target | 12 | 0 | 0 | 0 |
| Complete native Task integration target | 4 | 0 | 0 | 0 |
| Private observation compile-fail rustdoc | 1 | 0 | 0 | 5 |

The unit binary lists 1585 tests. Only the two stated unit groups were executed.
The original Cell and Task integration targets were executed without test-name
filters. This is **not a claim that every workspace test ran**. The exact names
and original case lines are checked in [QUALIFICATION_READBACK.json](QUALIFICATION_READBACK.json)
against [EXPECTED_CASES.json](EXPECTED_CASES.json).

The full strict command was `cargo clippy --locked --manifest-path
trillionnium/Cargo.toml --workspace --all-targets --all-features --target-dir
/home/runner/work/_temp/cell-task-target-clippy -- -D warnings`. It exited zero
using its separate fresh target. The original Rust 1.95 toolchain, Cargo graph,
lockfile, formatting, source-negative controls (43), qualification-reader
controls (3), sole-plan/source checks (58) and independent arithmetic controls
(29) were retained.

## Source and binary identity

The six original source before/after records agree on commit
`28a76e469272ee091aae31efdaae87f9e83fcad6`, tree
`3388467378df7223188491891ebd55c6ca716971`, 41843 tracked entries and
3999651803 verified tracked bytes. These are the actual full hosted checkout
checks. The separate Mac preparation checkout was a genuine shallow/sparse
checkout, and is not described as having read every omitted source blob.

The original compiler records bind three freshly built default-feature targets
to their exact source paths. Their ELF SHA-256 identities are retained in the
complete ZIP and [success-native-artifacts.json](success-native-artifacts.json).
**The ELF bytes themselves were not uploaded or archived.** The native target
and Clippy target were separate.

## Original custody

| Archive | Bytes | SHA-256 | Members |
| --- | ---: | --- | ---: |
| [original-failure.zip](original-failure.zip) | 141895 | `87fdbcc96733e10ffd04069c057da1cfdf5e5ed42ebd90752ade3c84f5297a5d` | 51 |
| [original-success.zip](original-success.zip) | 153280 | `2e855c8b2e590aaa3ee8caac4db777e59d3164f785884b14aa01e49af8614a39` | 75 |

The success ZIP contains 1267933 uncompressed bytes. Both ZIPs are complete
original artifact bytes, not reconstructed selections. The full original job
logs are [original-failure-job.log](original-failure-job.log) and
[original-success-job.log](original-success-job.log). The original failure's
report records `native_cases_passed=0` because that field was assigned only after
a complete group passed; the raw failure log records the nine actual passes and
one failure. Both values remain unchanged.

The independent [read_original.py](read_original.py) was executed once against
these existing Mac originals; it did not run native binaries, request network
data or edit repository source. Its exact output and durable process result are
[READBACK_STDOUT.log](READBACK_STDOUT.log) and [READBACK_PROCESS.json](READBACK_PROCESS.json).
The script retains its original absolute execution paths for provenance. The
[manifest](MANIFEST.json) identifies all published payload bytes. Full account
API responses remain in private operator custody. The public actor information
is only an explicit login/id projection; it is not represented as the complete
account response.

## Authority and remaining scope

The [source specification](../../docs/development/specs/pon/NATIVE_CELL_TASK_COMPUTATION_DEV_V1.md)
continues to limit this bridge to a source-bound observation of a verified
calculation. A result can be recomputed or reused without proving a fresh worker
execution or independent useful work. The two SQLite owners are not one atomic
FinalUse authority. Current parent, real time and owner state still need their
original revalidation.

These results do not authenticate physical CPU/GPU/teacher/remote cost, prove
independent utility or old-task retention, authorize payment, activate a
production protocol, or close main integration. The later additive M12
`open_existing` source and its four new controls are outside this tested commit
and remain **NOT_RUN** at this checkpoint.

Only an independent evidence branch is published for this record.
[WORKFLOW_TRIGGERS.json](WORKFLOW_TRIGGERS.json) records all 37 inherited workflow
blob identities and their triggers. No inherited push selector matches the
evidence branch; no PR or workflow dispatch is created. The old pressure and
scheduling work remains paused, and no test gate is disabled or relabeled green.
