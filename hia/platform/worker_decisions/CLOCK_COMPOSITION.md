# Published Worker clock, decisions and task-state composition

`qualify_clock_composition.py` executes the actual ordinary Worker with the
published clock/decisions selection and native task state together. Its source
must be registered and committed with the clock increment before this full
composition is executed. The later evidence can then be added without changing
any source that the actual run qualified.

The preceding `qualify_composition.py`, `composition_five_entry_roster.json`
and `COMPOSITION.md` are retained byte-for-byte. Their static successes, initial
source-initialization failure and unexecuted fifth/seventh run drafts remain
historical observations. This new entry explicitly handles the clock archive;
it does not modify the old selection guard or monkeypatch the ordinary
single-profile qualifier.

## Exact selection

The ordinary Worker is built with both features:

```text
worker-decisions-candidate,worker-task-state-candidate
```

The two profiles are:

```text
TRNM_WORKER_DECISIONS_PROFILE=selfhost
TRNM_WORKER_TASK_STATE_PROFILE=selfhost
```

Clock is selected by the existing decisions profile. There is no additional
clock environment selector or Cargo feature. The ordinary Worker must emit
exactly the decisions, task-state and log-consumer cfgs. The boundary must emit
exactly the decisions, task-state and clock cfgs. Both actual Cargo build-script
events are checked, including their private output directories and staged
archive bytes.

| Library | Complete objects | Linking contract |
| --- | ---: | --- |
| Pure decisions | 7 | Original zero-import and zero-relocation contract |
| Task state | 1 | Frozen complete object and text; no imports or relocations |
| Platform clock | 2 | Clock adapter with exactly three declared calls, plus the unchanged import-free HIA conversion |

The boundary must stage exactly three static archives. The seven-owner decisions
archive is 129,742 bytes with SHA256
`6a2b9f3411ebfd7485e02a641b3ba2e6eb77aa99537b92701594696d1566f8a0`;
its actual Cargo filename is `libtrnm_worker_decisions_hia_6a2b9f3411ebfd74.a`.
Task state retains `libtrnm_worker_task_state_hia.a`. The first published
composition attempt built all three libraries successfully but its verifier
incorrectly expected the old generic decisions filename. That failed interval
is retained. The corrected verifier binds the exact published archive identity
and its producer's digest-qualified filename; old or different identities are
refused. The clock archive has
8,992 bytes and SHA256
`db6018ba7491f6fe02496a3c04e1f26b895f5d97b97de42ac6d75f70b0a03704`.
Its Cargo library filename includes the corresponding 16-character identity
prefix. An unrelated, missing or additional library is a refusal. The clock's
allowed imports do not change the pure library's validation rules.

## Published reference and source identity

A complete actual clock-increment PASS report and its exact published commit
are mandatory. The driver has no default reference and cannot treat a private
pre-publication result as publication evidence. The independently reviewed
report SHA256 binds the report and its default/selected observations.

The reference must have executed every test in all six ordinary suites, strict
Clippy in both profiles, workspace formatting and all clock comparisons. Every
reference source must match a regular file in the current published checkout.
Pure native and clock snapshots must be unchanged. The clock publication and
its original `owner/build.json` receipt must match the actual qualified native
directory. The full original main, acknowledgement and proof-adapter source
bindings must equal the formal reference.

Every test in the frozen fifth selected roster remains mandatory. The complete
selected roster from the actual successor report then becomes the exact
composition roster: the real Cargo-built executables must discover exactly
those names, and each name must execute. Increasing a count, filtering a test,
or accepting a missing test does not meet this requirement.

The driver requires the current Git HEAD to equal the provided publication
commit, with no tracked difference before or after execution. It initializes
the native toolchain and all retained-source recovery layers before capturing
its source map. Its own tools, tests and documentation are included in that
map. The original legacy verifier and four normal-CLI helper identities are
also fixed independently. All source, native, clock and reference snapshots
must remain identical through the interval.

## Complete linked code and actual calls

The published archives are decoded and their exact members extracted; they are
not rebuilt or replaced. The original five pure object records must still
match the actual fifth Git publication. All seven current pure objects are
checked against the real successor executable observations.

The development Worker, the ordinary Worker produced by `cargo test`, and the
complete Worker unit-test ELF must each contain all ten complete objects.
Their public native entries must be unique and absent from dynamic exports.
The complete code regions must be disjoint, reside in read-only executable
load segments and map to the verified bytes at the actual ELF file offsets.

Clock remains a separately inspected owner. Every adapter instruction is
compared, with only its three declared relative-call fields resolved by the
linker. The actual call edges must lead to `clock_gettime`, the genuine
`wnow_millis_hia` conversion entry and `__errno_location`. The two libc edges
are checked through their actual GNU PLT/GOT relocation identities. The full
6,709-byte conversion text is compared without any relocation exception.

Eleven in-memory controls exercise the actual combined ELF and Cargo evidence:
three task-state text/segment controls, both complete clock texts, each of the
three clock call edges, missing task-state or clock cfgs, and a missing clock
archive. Altered native bytes are never executed. The source-control unittest
also checks preservation of the old roster and refuses incomplete reports,
clock inputs, cfgs, archive declarations and staged bytes. Its explicitly
labelled synthetic parser fixtures are not actual execution evidence.

## Full execution

The three complete ordinary Worker test executables run with the established
external `--test-threads=1` setting. Original internal concurrency, including
the eight-worker journal case, and the 500 ms journal deadline remain intact.
Use an exclusive ordinary-Worker qualification window so unrelated compilation
does not introduce avoidable I/O contention. A failure remains a failure;
there is no retry-until-success loop.

The unchanged task-state normal CLI helpers then run the actual combined
ordinary binary through all 25 processes: eight pull-task cases, three run-once
cases, eight concurrent pulls and one cold reopening, four precedence/inode
cases and one held-lock refusal. Their complete transcript must retain SHA256
`f2bb47b3c70ffdbe31a46f115d168f04aee0929ebbee631d732342e2a2429120`.

The actual combined Worker unit ELF also executes the original 52 clock
vectors. Each observed value or panic payload must equal both the formal
default and formal selected observations, with exactly one realtime clock
acquisition. The existing qualification-only provider supplies timespec/errno
inputs; it supplies no epoch-millisecond result and is not linked into product
archives. Panic source-location equivalence is not claimed.

Strict Clippy runs over all ordinary Worker targets with both features and
`-D warnings`. Workspace formatting uses `--all -- --check`. Every Cargo
operation is offline and locked. This driver has no build-only PASS mode.

## Invocation after the clock increment is published

Use a new private checkout at the real clock publication commit, with the
registered composition sources already present. The actual fifth native
manifest must also be available in the private Git object store. A preparatory
canonical fetch may hydrate that historical object in this new checkout;
the qualification itself need not fetch or modify another checkout.

Configure the existing pinned Hepta source, E3 compiler and Rust 1.95.0
environment. Evidence and temporary directories must be new canonical external
paths; keep the temporary path short for unchanged Unix-domain-socket cases.
The process uses a local umask of `0077` and records the inherited value.

```sh
python3 -B -m unittest hia.tests.test_worker_clock_composition -v

python3 -B -m hia.platform.worker_decisions.qualify_clock_composition \
  --reference-qualification /absolute/formal-clock-qualification \
  --reference-report-sha256 REVIEWED_FORMAL_REPORT_SHA256 \
  --reference-commit PUBLISHED_CLOCK_COMMIT \
  --reference-clock-native /absolute/formal-clock-native \
  --output /absolute/new-composition-evidence \
  --target-dir /absolute/private-composition-target \
  --temporary-dir /absolute/short-new-temporary-path
```

The output retains complete command streams, actual executable identities,
Cargo events and archive staging, complete test rosters/results, linked code
and call inspections, normal CLI transcript, clock observations, integrity
controls and all before/after snapshots. Historical desktop deadline failures
remain available with their original environment identities. A successful new
interval proves this selected composition in its actual environment; it does
not establish default activation, whole-Worker native ownership, performance
parity or package retirement.
