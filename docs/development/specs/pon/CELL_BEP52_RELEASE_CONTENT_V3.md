# Complete BEP52 release content owner V3

Status: opt-in candidate component. This specification does not qualify a model
product, persistent availability, current authorization, consensus or release.
The sole development plan remains
[the existing development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).

## Identity and scope

`CellBep52ReleaseContentPlanV3` joins the complete original
`CellBep52ReleasePlanV2` to `CellVersionContentV2`. The transport version is
constructed from the content record's exact complete `CellVersionManifestV1`.
Every canonical manifest in the model/environment union has exactly one original
storage-to-BEP52 binding. Missing, duplicate and foreign bindings are rejected.

The new local profile is `cell-bep52-complete-release-content-v3`. Its commitment is:

```text
SHA512(
  "TRNM/Cell/Bep52CompleteReleaseContent/v3\0"
  || transport_plan_v2.commitment()  // 64 bytes
  || content_v2.commitment()         // 64 bytes
)
```

The consumer obtains this complete expected V3 root independently from its real
authority before cache/socket effects. A peer's root, magnet, signed hint or a
new consumer-side capture does not provide that independent authority. TCV1,
TCV2, CBM2 and the old V2 release commitment retain their original encoding and
meaning. This local component introduces no signed wire field or stored schema.
Any future signed/persistent integration needs its own explicit version/domain.

Strong content uses the unchanged
[TCV2 byte domains](CELL_FULL_CONTENT_V2.md):

```text
chunk   = SHA512("TRNM/Cell/ChunkContent/v2\0" || u32_be(length) || bytes)
payload = SHA512("TRNM/Cell/PayloadContent/v2\0" || u64_be(length) || ordered_bytes)
```

The old SHA-256 IDs remain locators and original integrity checks. Hashing their
declarations alone does not verify the actual bytes under the strong domains.

## One admitted owner

`CellBep52ReleaseContentSessionV3` is non-cloneable. It privately retains one
original V2 transport engine and one cumulative complete-content read session.
It exposes no legacy/fresh-budget inner accessor and performs no default switch.
All member attempts and retries share the original absolute deadline, operation,
cancellation latch, connection/message/actual-wire reservations and refused-peer
set. The private V2 object's legacy readback is not a second spendable ledger.

`CellBep52ReleaseContentLimitsV3::release` preserves V2 transport and readback
admission: complete union at most 16 GiB/4,096 chunks, at most 1,024 connections,
8,500,000 messages and eight complete readback attempts. The network byte caps,
request-timeout bounds and at most one-day original deadline remain unchanged.

The additional member-work limits require enough allowance for one complete
union and cap the owner at 8 times the maximum 512 member manifests, 16 times the
maximum complete-release payload bytes and 16 times its maximum chunks. Each
member attempt reserves `2 * member.size` bytes and `2 * member.chunks` before
the first cache/socket access, as well as one attempt. These cover the existing
explicit prepare and final cache payload passes, including all-cache calls.
Failure, cancellation and cache hits do not refund the reservation. A failed
admission does not increment attempts or perform I/O.

These reservations are conservative logical work bounds. They are not physical
SQLite I/O, all hashing CPU, process RSS, kernel buffers or TCP/IP measurements.
Received invalid data still consumes the original wire reservations. Hashing and
SQLite remain cooperatively checked operations, not hard-real-time preemption.

The owner is in-memory and its operation ID is caller-supplied. Durable
cross-owner/restart admission is a separate service responsibility; this
component cannot stop an independently authorized caller from constructing a
different owner with another reservation.

## Member acquisition and complete observation

Every V3 acquisition calls the actual
`fetch_cell_bep52_storage_parallel_with_content_v2` entry with the pinned complete
TCV2 record and the original mutable peer engine. Exact manifest membership is
checked before effects. Cache and wire chunks receive original SHA-256/BEP52 and
TCV2 SHA-512 checks before acceptance; complete ordered member payload hashes are
checked before member completion. One peer uses the same strong entry.

Member completion is not a complete-version observation. `verify_complete`
re-reads the entire canonical model/environment union even when members were
previously fetched or already cached. It prechecks all remaining complete-scan
bytes/chunks/attempts before passing the unique read session to the scanner,
preserving V2's pre-I/O budget-refusal counter behavior. Once the scan is
reserved, a partial/unavailable/corrupt scan retains its full charge.

The complete scanner performs its own manifest, legacy payload, TCV2 chunk and
full ordered payload checks. A crate-private additional validator checks each
original binding's BEP52 subtree against the same actual chunk slice. It can
only reject; it cannot substitute digests, replace the scanner or skip members.
The existing public V2 scanner uses no additional validator and preserves its
checkpoint sequence. A strong content check alone does not validate a separately
declared, potentially incorrect BEP52 mapping.

The private `CellBep52ReleaseContentReadbackV3` is constructed only after all
actual bytes pass and the original current/control check succeeds again. It
contains the scanner's private verified observation, plan/operation identity,
usage snapshot and a private allocation identity for this owner instance. Two
owners with the same caller-supplied operation ID and root cannot interchange
readbacks. Sharing this identity does not clone state or allowance.

## Current, cancellation and final sealed objects

Every public operation checks the original cancellation latch/deadline and the
saved V3 pin, then verifies the supplied loader contexts against the exact full
version. The contexts are the caller's asserted current view. This method does
not query a registry, withdrawal journal, evaluation owner or FinalUse service.
Passing an old context again cannot make it a fresh authorization.

On Linux, `verify_sealed_version` additionally requires this exact owner's
private complete readback and two actual `CellSealedLoaderBundleV1` objects: one
model and one environment. Complete closure values, all declared files and each
private post-seal actual payload SHA-512 must agree. The original peer control
checkpoint runs at each sealed file boundary and before the paired result.
Swapped roles, two model bundles and another owner's readback are rejected.

`VerifiedCellBep52ReleaseSealedContentV3` retains typed borrows of these exact
immutable objects. Consumers use the returned sealed FD/readers instead of
reopening unrelated paths. The private sealer already applies immutable kernel
seals and fully re-reads the actual FD before recording its payload digest; an
untrusted caller cannot supply an arbitrary digest as a sealed object.

This batch accepts already-created snapshots. It does not create them, combine
their per-call limits into a global snapshot budget, account for duplicated FD
or mappings, load a device, sandbox a loader or execute Hepta. Such preparation,
resource ownership and FinalUse stay with the actual resident/execution owner.
Later mutable-cache changes cannot alter existing immutable FDs, but must still
make a new cache readback fail when declared content is no longer available.

## Required evidence and retained boundaries

The retained tests cover complete real nine-member TCP acquisition, strong full
model/environment readback, Linux actual resident/sealed objects and independent
reads of the exact returned FDs. Negative controls preserve valid metadata
admission while independently changing environment chunk/payload or BEP52
mapping claims. Additional controls cover missing environment, cache loss after
acquisition, failed retry charges, pre-I/O budget refusal, finite all-cache work,
current context, real refused-peer persistence and cancellation/deadline after
actual checked bytes. Old V1/V2 behavior and scanner controls remain regressions.
Executed results belong to the exact-source evidence record; test source alone
does not assert a pass.

The [storage network acceptance gates](CELL_STORAGE_NETWORK_ACCEPTANCE_V1.md)
remain separate. No 72-hour/three-domain custody or repair result, independent
provider guarantee, true model execution, current selection/withdrawal proof,
service-wide quota, whole-chain post-quantum statement or consensus qualification
follows from one successful content acquisition and observation.
