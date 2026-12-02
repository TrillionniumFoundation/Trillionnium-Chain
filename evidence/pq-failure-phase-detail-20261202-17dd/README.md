# Bounded PQ failure phase details

This stage preserves the existing typed failure frame and adds a separately
named, bounded diagnostic frame for the latest retained client CAS and service
CAS. It addresses a specific evidence gap: the old failure projection retains
operation totals and typed causes, but drops every operation's phase samples.
It does not change a CAS algorithm, retry, deadline, resource allowance, gate or
acceptance claim. Native Node integration and service qualification remain OPEN.

The base is `7b561a92fea72b8ddd808f2c45658c701e19d5dc`, the published host-capacity
evidence stage. Its earlier queue/toolchain changes and capacity conclusions are
inherited, not revalidated or reclassified by this patch.

## The retained failure and the missing evidence

The original runtime artifact is
[15578140702 from run 46812428103](https://github.com/TrillionniumFoundation/Trillionnium-Chain/actions/runs/46812428103/artifacts/15578140702),
at source `477aa1c7964903dfd47d4effb2270b64f6f57884`.
Its ZIP SHA-256 is
`0f14f47472b6baf291fd547118664220c83a6a532d35941f34bf8c7cd1eb4110`.
The single legacy line extracted from `workspace-tests.log` is preserved
verbatim in [ORIGINAL_FAILURE_FRAME.txt](ORIGINAL_FAILURE_FRAME.txt): 8,547 bytes
including newline, SHA-256
`18e51cfbbb32016567eb16742fbf067f2a17ddaa00fd0f7923d6628eb50cea5a`.

That frame records:

| Owner / record | Observed result | Wall / calling-thread CPU |
| --- | --- | --- |
| Parent `client_cas`, id 8 | `PQ_WITNESS_DEADLINE`, effective budget 249,999,910 ns, no matching receipt | 250,074,186 / 3,152,220 ns |
| Child `service_cas`, id 6 | Accepted, durable CAS committed | 316,620,895 / 1,840,025 ns |
| Child `witness_connection`, id 5 | `witness_write` reports `broken_pipe`, OS error 32 | 318,539,610 / 1,910,461 ns |

The failure projection contains no `phases` arrays. Consequently these totals
cannot attribute the service delay to a specific storage, crypto or scheduler
phase. They also cannot turn the client's timeout into evidence that no durable
operation happened. The original unknown/reconciliation requirement remains.
The old ZIP is not rewritten and its missing phase samples are not recovered.
The retained frame is primary evidence for this table; the ZIP identity and
member identity are also retained in [COMPONENT_INPUT.json](COMPONENT_INPUT.json).

## Source and compatibility boundary

The diagnostic implementation is
[failure_observation.rs](../../trillionnium/crates/trnm-pon-node/src/store/pq_rollback_witness/combined_tests/failure_observation.rs).
Its exact tested source SHA-256 is
`0dd1b76f37e62a786eb45d1d96e81a7be752bd713732ae4bfb6c27707da72e06`.

The old prefix `TRNM_PQ_FIXTURE_FAILURE_V1 `, old profile
`pon-pq-test-unexpected-failure-v1`, field projection, fallback and two existing
test bodies are unchanged. The old frame is encoded, charged and emitted before
this invocation attempts to encode or charge its supplement. The observed
8,547-byte legacy line also survives actual Rust serialization byte-for-byte.
The source comparisons are recorded in [STATIC_BOUNDARIES.json](STATIC_BOUNDARIES.json).

The supplement uses a fresh prefix `TRNM_PQ_FIXTURE_PHASE_DETAILS_V1 ` and profile
`pon-pq-test-failure-phase-details-v1`. It adds no fields to the old frame. This
respects the fresh-namespace boundary in [AGENTS.md](../../AGENTS.md) without
changing any stored, signed or CAS protocol schema. A search of the materialized
`.github`, scripts, configuration, development documents and all retained Rust
crates found the old prefix/profile only in this diagnostic source; this is a
repository observation, not a guarantee about external consumers.

The existing
[preserve_send_error](../../trillionnium/crates/trnm-pon-node/src/store/pq_rollback_witness/combined_tests.rs)
call still invokes the observer only after its existing owned cleanup and still
returns the original operation result. Its independent cleanup log is unchanged.
The existing bounded child snapshot file is read once, with the same exit,
descriptor, identity, size and schema checks. The resulting raw snapshot is
retained only long enough to build the supplement; no second child read is added.

## Exactly what the supplement contains

There are two possible selected records: the highest numeric matching id among
at most eight retained parent records for `client_cas`, and the corresponding
child `service_cas`. Ids remain process-local; they are not distributed operation
identities. The supplement includes the SHA-256 of the exact emitted typed-cause
line, including prefix and newline, so consumers can join it to that frame even
when concurrent stderr output interleaves independent frames.

| Selected record | Fixed phase names |
| --- | --- |
| Parent client CAS | `client_entry`, `challenge_and_body`, `request_sign_including_self_verify`, `before_send_hook`, `before_transport`, `transport`, `reply_context`, `client_reply_verify`, `client_final` |
| Child service CAS | `service_entry_and_storage`, `service_request_context`, `service_request_verify`, `service_read`, `service_cas`, `service_commit`, `service_final_storage`, `reply_sign_including_self_verify`, `service_final` |

For each fixed phase, the only samples retained are unsigned integer `started`,
`completed`, `failed`, `unfinished`, `wall_ns`, `thread_cpu_ns`, `wall_unknown` and
`cpu_unknown`. Missing or non-integer values are null and listed explicitly in
`unknown_numeric_fields`; missing values never become zero. At most 33 source
phases are scanned. Duplicate names are marked `DUPLICATE` and their numeric
values are unknown, rather than choosing one sample. Unknown, truncated and
missing sources/records/phase arrays have explicit statuses. Record/phase scan
truncation is also explicit. An unavailable child produces null child data and
`child_snapshot_available=false`.

Arbitrary phase names, request bytes, signatures and error details are not copied
into the supplement. The original cause stays in the original frame. Fixed
flags say that nested intervals are not additive, a snapshot does not prove
service completion, the observation has no authority and qualification is false.
The phase names and sample layout correspond to the existing
[test_observation.rs](../../trillionnium/crates/trnm-pon-node/src/pq_rollback_witness/test_observation.rs).

## Limits and the concurrency tradeoff

The 16 KiB per-line limit and the single 64 KiB process failure-log counter remain
unchanged. The existing separate observer budget is not borrowed. Encoding a
too-large line or finding insufficient remaining bytes leaves the counter
unchanged. A supplement that does not fit is not emitted; its absence means
unknown phase data. There is no extra fallback marker that could consume a
remaining legacy-frame allowance. The original 250 ms budget is unchanged.

The priority claim is local to one `emit` invocation. Additional phase frames
consume the shared finite process budget and can make **later concurrent failure
frames** reach fallback/exhaustion earlier. This patch does not claim unchanged
global availability of future typed causes. It preserves the present invocation's
legacy frame before trying its supplement, while preserving the total ceiling.
The additional serialization/allocation work is bounded, but is still real work.

## Actual controls and their scope

[COMPONENT_RESULT.json](COMPONENT_RESULT.json) is the exact completed receipt:
installed Rust 1.95.0; one build job; incremental compilation disabled; all six
controls passed, zero failed, ignored or filtered. The offline component build
and test command took 4,113,120,834 ns; libtest reported 0.00 s for the six test
bodies. The final receipt SHA-256 is
`ff26f5c0dbfd3140dfa061515a988217a28692805006f60c42ae49d0ec83c45c`.

The compiled [component.rs](component.rs) consists of five exact source functions,
the exact side enum and four constants, all five actual source tests, and one
additional test using the retained legacy frame. Its SHA-256 is
`021780de1c6d93937a92ab612059cf37c8679b83c5ad2640c8e17b700c9af00f`.

| Control | What it establishes |
| --- | --- |
| Existing typed-cause projection control | Retains typed errors/unknown fields and excludes request data |
| Existing line/counter exhaustion control | No limit increase or counter reset |
| Latest CAS / numeric projection control | Fixed names, latest retained matching id, nonnumeric/null handling, duplicate refusal |
| Missing / truncated source control | Explicit unknowns and eight-record / 33-phase scan bounds |
| Separate frame / shared budget control | Independent namespace, exact cause hash, cause priority, no debit on refusal, exact 16 KiB / +1 boundary |
| Retained actual legacy frame control | Identical original line bytes; ids 8/6 retained; missing old phase arrays remain unknown |

This component does **not** compile or execute the full Node, `emit`, the child
file/Process/Worker owner, native CAS or a pressure scenario. Their qualification
flags in the receipt remain false. No 4-second service target is established.
Full Node integration/strict Clippy and the native service gates remain OPEN.

Two setup outcomes are retained. [INITIAL_SETUP_FAILURE.json](INITIAL_SETUP_FAILURE.json)
records Cargo refusing the initial independent component lock under `--locked`.
[LOCK_NORMALIZATION.json](LOCK_NORMALIZATION.json) records a 54,394,500 ns offline
workspace-only normalization: zero version updates, removing only unused
`sha2-asm`, `cc`, `find-msvc-tools` and `shlex`. All remaining package versions,
registry sources and checksums match the original workspace lock.
[TIMED_OUT_RESULT.json](TIMED_OUT_RESULT.json),
[TIMED_OUT_COMPONENT.stderr](TIMED_OUT_COMPONENT.stderr) and
[REMOTE_JOBS.json](REMOTE_JOBS.json) preserve the subsequent 90-second supervisor
timeout: successful dependency fetch consumed 87,255,048,667 ns, so compilation
had only just begun. The final separate attempt used `CARGO_NET_OFFLINE=true`,
the same source/inputs and target, and a 60-second hard ceiling. No previous
failure was overwritten or relabelled as a pass. An earlier desktop read-only
cache probe still has unknown launch status; it requested no build and is not
counted as completed work.

The local scratch environment changed during this work. The final diagnostic
source, component inputs and every remote test receipt were recovered from the
Mac host by exact SHA-256. The base was recovered from its already published Git
branch. Native controls were not rerun after recovery. Source-map pins were
recomputed and matched the values computed before the environment change.

## Source accounting and review

[SOURCE_MAP_UPDATE.json](SOURCE_MAP_UPDATE.json) records one existing addition's
new Git blob/SHA-256 and the recomputed map/guard pins. The frozen 2,613-path corpus,
65 replacement paths, 34 addition paths, frozen input identities and all HOLD /
false qualification fields are unchanged. The change adds no new runtime source
path. The repository's original 18 current-source negative controls, distributed
inventory check, exact component reconstruction, preflight and whitespace checks
are recorded in [LOCAL_CHECKS.json](LOCAL_CHECKS.json).

The sparse checkout still lacks 1,477 declared paths. Full current-source
correspondence is therefore not claimed. Those missing paths are not removed from
the manifest and no missing-source refusal is bypassed. No broad CI matrix,
workflow dispatch, full Node cold build or native pressure rerun was started for
this diagnostic stage.

To reproduce only the small component, with Python 3.11+ and the already installed
pinned toolchain, first create fresh output:

```sh
python evidence/pq-failure-phase-detail-20261202-17dd/prepare_component.py /path/to/checkout /tmp/pq-phase-component-review
```

The preparer verifies every extracted function/test against the exact source and
the resolved lock against the repository lock. It verifies and copies the exact
retained input files. Its optional `--original-zip` argument additionally checks
the original ZIP/member and single extracted line, if that original artifact is
available. It does not fetch dependencies or compile anything. Then, only if the
required dependencies are cached, run the recorded component runner in an owned
process group with a 60-second external hard timeout:

```sh
CARGO_NET_OFFLINE=true python evidence/pq-failure-phase-detail-20261202-17dd/run_component.py /tmp/pq-phase-component-review /path/to/installed/1.95.0/bin
```

The runner does not enforce its own process timeout; the supervising process
owner must enforce that boundary. The retained remote job receipt records the
actual bound used in this stage. Passing these component controls remains distinct
from executing the unchanged native service qualification gates.
