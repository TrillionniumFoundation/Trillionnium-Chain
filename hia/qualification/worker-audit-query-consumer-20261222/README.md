# Ordinary Worker audit-query native formatting

This commit contains the qualified consumer change and fixed original reports.
The complete raw archive will be published in a later evidence commit. It is
not present in this directory and its assembly is not a completed publication
gate. Original raw reports, process streams, executable artifacts and failed
observations remain in their independent evidence directories.

The selected ordinary Worker uses four HIA row/layout measure-and-emit entries
to format the complete audit-query JSON string before the existing single
print. Validation, file reads, lookup, index validation, normalization,
fingerprint decisions and I/O order retain their original behavior. All
eighteen export fields and three query decorators are preserved. There is no
host formatting fallback, new fixture cap or aggregate u32 output cap.

## Fixed qualified results

| Observation | Result |
| --- | --- |
| Complete Rust suites | 407 default + 444 selected unit tests + 20 integration tests = 871 |
| Strict Clippy / formatting | Both profiles passed |
| Exact ELF integrity refusals | 59 |
| Retained audit CLI / clock observations | 16 / 104 |
| Additional actual query CLI | 96 successes + 40 exact refusals |
| Build profiles | 1 selected, 1 unselected, 8 exact refusals |
| Source guards / native and CLI oracle tests | 108 / 22 |
| Separate standalone tests | 14 native ABI + 2 host-size arithmetic |
| Independent Direct/Selfhost calls | 6,796 calls in 4 tests |
| Qualified source union | 660 formal inputs + 2 reviewed additions = 662 |

All 22 prior decision objects and both clock objects/archive remain unchanged.
There are 26 decision objects: 25 required by ordinary selected artifacts and
26 by unit-test artifacts. Original emission receipts remain
`EMITTED_NOT_EXECUTED`; actual Worker and standalone execution are separately
recorded. Original journal and query input limits remain unchanged.

The first full run remains failed because seven retained flush tests hit real
temporary-storage quota exhaustion. Task-owned recovery archived 31 files
(8,660 bytes) and removed them plus 17 directories while holding protocol
locks. Quota limits were unchanged. A separate correction preserves that the
original receipt's 136 allocation blocks mean 69,632 bytes. The subsequent
complete successful run used identical source/native/clock snapshots and all
ten actual executable images. No qualified product or historical test was
changed for this recovery.

## Committed reports

- [qualification.json](qualification.json): original final v11 report.
- [cli.json](cli.json) and [cli-formal-binding.json](cli-formal-binding.json): actual CLI processes and exact qualified ordinary executable binding.
- [source-index-binding.json](source-index-binding.json): original 662-source snapshot and both-index binding.
- [integrity-controls.json](integrity-controls.json): original 59 ELF controls.
- [profiles.json](profiles.json) and [profiles-formal-binding.json](profiles-formal-binding.json): actual build configurations and Cargo events.
- [prevalidation.json](prevalidation.json) and [migration.json](migration.json): separate source/native and migration scopes.
- [qualification-recovery-binding.json](qualification-recovery-binding.json) and [recovery-unit-correction.json](recovery-unit-correction.json): original failed/successful run binding and explicit units correction.
- [runtime-publication.json](runtime-publication.json): fixed disclosure summary for the independent public runtime tree.
- [report.json](report.json): this commit's publication scope and deferred archive status.
- [evidence-manifest.json](evidence-manifest.json): exact byte identities of the files committed here, excluding itself.

The runtime summary describes 45 real closed qualification/diagnostic jobs:
41 succeeded and four failed. Complete originals remain privately sealed;
the separate public tree contains 43 complete jobs and two selective
disclosures. This commit includes that summary, not those complete raw
streams. Private global temporary inventories and unrelated process details
are excluded. All packaging failures, the historical UNKNOWN launch, the
cancelled packaging job and unexplained missing external intermediate files
remain distinct from qualified product results. No complete archive identity
or raw-stream publication is asserted here.

Whole Worker/chain completion, production activation and retirement remain
unaccepted. Nine global gates remain OPEN, no legacy package is retired,
and eight workers plus the 500 ms journal lock deadline are unchanged.

See the [component contract](../../src/worker_agent/audit_query_native.md)
and [Worker decisions overview](../../platform/worker_decisions/README.md).
