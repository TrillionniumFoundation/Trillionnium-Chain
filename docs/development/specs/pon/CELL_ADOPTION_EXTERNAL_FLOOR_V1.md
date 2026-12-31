# Independently retained Cell adoption floor V1

This is a candidate implementation specification, supplementary to the
[sole development plan](../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
It does not create a new development plan or grant publication, consensus,
task execution, FinalUse, payment or production authority.

The existing [local TCA1 adoption owner](NODE_LOCAL_CELL_ADOPTION_V1.md) remains
the only local decision/catalog owner. Its TCA1, TAD1 and TAS1 schemas are
unchanged. A separately provisioned custodian retains an exact TAS1 floor
through the existing checkpoint persistence engine.

## Implemented boundaries

| Component | Responsibility |
| --- | --- |
| `trnm-checkpoint-types::CellAdoptionFloorV1` | Exact TAS1 import/export and a separately versioned carrier |
| `CellAdoptionFloorAuthorityV1` | Typed facade over the existing checkpoint lease, path identity, append, sync, head repair and replay engine |
| `UnixCellAdoptionFloorStoreV1` | Concrete bounded Unix client; no interchangeable boolean success callback |
| `CellAdoptionFloorBindingV1` | Explicit enrollment, actual retained floor load, and reconciliation of an already committed real TCA1 receipt |
| `PftAdoptionUseV1` | Required input to both existing selected PFT computation paths |
| Native task/FinalUse owners | Continue to authorize their own original operations and effects; floor matching creates no such authority |

The full comparison is scope + immutable policy digest + revision + selected
complete-version commitment + history digest. Checking only a model root or
revision would omit necessary identity/history information. A rollback to an
older model is still a new TCA1 decision with a higher revision and new history.

## Namespaces and exact interoperability

The legacy whole-node V2 record is not a suitable container for a Cell floor.
No authority journal, application state or effect root is fabricated.

| Format | Magic | Fixed bytes | Meaning |
| --- | --- | ---: | --- |
| Floor carrier | `TRNMCAF1` | 288 | Configured scope and exact TAS1 fields |
| Journal namespace | `TRNMCAH1` | 144 | Explicit scope/policy enrollment, including an otherwise empty journal |
| Journal event | `TRNMCAJ1` | 693 | Sequence, exact expected/target floors and predecessor/current integrity digests |
| Sibling crash head | `TRNMCAA1` | 84 | Local crash-repair observation, never an independent recovery expectation |
| External journal pin | `TRNMCFX1` | 180 | Enrolled namespace, complete record count and journal root |

The wire uses `CF1R`/`CF1S`, version 1, within the original bounded framing
and timeout implementation. The old `CP2R`/`CP2S`, `CJ1R`/`CJ1S`, whole-node
record, journal, head and external pin codecs remain separate. Cross-profile
decoding and access are refused.

The carrier contains the existing variable-length TAS1 bytes without changing
their fields or optional-root meaning: 141 bytes for no selected version,
205 bytes for a selected version. Canonical re-encoding must recover the
original bytes exactly. The carrier's reserved slots and absent-root slot
have one encoding. Decoding checks shape and integrity; it does not attest
who produced the snapshot or whether the underlying decision was valid.

The first CAS can enroll only the actual TCA1 initial shape (revision zero,
no selected version and the original policy-derived initial history). A
subsequent CAS requires the complete current expected value, the same
namespace, revision + 1 and changed history. This is a CAS shape check,
not validation of arbitrary clients' local computations or decision histories.

The profile permits at most 1,025 journal records: one enrollment and the
existing maximum of 1,024 decisions. A policy may impose a smaller bound,
which its real TCA1 owner continues to enforce. No eviction/reset extends
the namespace after exhaustion.

## Provisioning and cold recovery

First provision a private custodian namespace explicitly:

```bash
trnm-cell-adoption-floor-v1 register-new /private/floor.sock /private/floor.log SCOPE_HEX32 POLICY_HEX64
```

The scope and full policy digest come from independently configured owner
identity, not peer-decoded permission. The existing engine enforces private
canonical directories, file identities, exclusive leases, complete live
journal validation and failure poisoning. The Unix socket owner keeps its
original separate listener lease. Registration refuses existing storage,
including residue from incomplete provisioning.

A protected caller uses an actual newly created TCA1 owner:

1. `binding.enroll_initial(&mut owner)` audits the real initial snapshot and
   explicitly enrolls it at the already provisioned custodian.
2. Later recovery calls `binding.load_recovery_floor()` and supplies that
   result to `CellAdoptionOwnerV1::open`.
3. Missing, mismatched or unavailable custody refuses recovery/use. It never
   substitutes the local DB, a sibling file, an empty floor or a new namespace.

The custodian itself retains its original stricter cold-restart contract:

```bash
trnm-cell-adoption-floor-v1 journal-checkpoint /private/floor.sock /independent/floor-pin.bin
trnm-cell-adoption-floor-v1 reopen /private/floor.sock /private/floor.log /independent/floor-pin.bin
```

An export is create-only and must be authenticated and retained outside the
custodian journal's rollback domain. The exact count/root/namespace are
checked before local head repair. Missing storage, a shorter log, a changed
same-length history or an unknown newer tail refuses cold recovery.

A successful CAS does **not** automatically retain the newest full-journal
pin in another fault domain. If the custodian crashes after CAS but before
independent retention, an older pin rejects the newer tail. This design
preserves the refusal; no local head or unauthenticated export is promoted
into a new recovery expectation. Durable distributed pin custody and its
operational failure recovery remain external obligations.

## Commit, acknowledgement and recovery order

The ordering is local commit, external confirmation, then dependent use:

1. The original TCA1 `decide` audits and atomically commits its local decision,
   selected state and receipt.
2. `binding.reconcile_committed(&mut owner, original_request_id)` queries the
   existing audited receipt view. The receipt must be current in that same
   committed snapshot. A stale historical receipt cannot activate old state.
3. If the custodian is at the receipt's exact `before`, advance to its exact
   `after`. If it already equals `after`, report that observation without
   another append. A missing floor, a third value or an unmatched multi-record
   tail refuses. The binding does not synthesize decisions or catch up an
   arbitrary history.
4. A CAS error is an unconfirmed outcome. Preserve the original request ID.
   Reconcile by fresh load and the same real receipt; do not generate a new
   operation or roll back history to hide an uncertain reply.
5. Actual selected model computation performs its own fresh checks.

If the receipt query returns None, that means only that the ID was absent in
one committed read snapshot. An in-flight writer can still commit later.
None does not authorize a new ID. If the original decision must be retried,
retain its exact original parameters and use the existing owner's replay/CAS
semantics.

The custodian cannot independently prove the local SQLite COMMIT or receipt
provenance. The real binding calls the actual TCA1 owner first; access to
advance the namespace must remain limited to that protected caller. A client
with permission to submit arbitrary canonical floors is outside that trust
boundary.

## Actual selected computation

Both `predict_selected_pft` and
`PftResidentSelectedReadoutV1::predict_selected` require
`PftAdoptionUseV1 { selection, recovery }`. There is no optional or always-true
floor parameter.

Inside the existing `with_selected_manifest_guard` transaction, each path
loads the real custodian and requires exact TAS1 equality before parsing or
model computation. It repeats the load after numerical prediction and before
returning the readout. Because the last custodian read can block, the original
resource/permission callback is checked again after that I/O. Its original
ResourceBoundary refusal remains in force. An error at either point refuses the result; the resident
path also clears its retained model through its original error cleanup.

The SQLite writer reservation excludes writers sharing that database. It
does not exclude a different process holding another legitimate copy of its
history from advancing the external custodian. Therefore the claim is
**entry and return-point verification**, not continuous global freshness.
A result can become stale immediately after the last check. Returned
metadata/prediction remains a historical observation, and the caller must
retain its original task, resource and FinalUse guards around any later effect.

The after-readout consumption adapter is unchanged. Neither its receipt
builder nor its M12 admission point is used as a substitute for this
before-compute recovery check. The underlying pure numerical loader/core
remain numerical libraries; they do not become authorized model execution.

## Cost and qualification limits

There are two concrete custodian reads for each successful selected readout.
The original owner audits remain in place, including full bounded TCA1
history/catalog checks and complete custodian journal checks. The append,
fsync, head publication and live identity checks have not been replaced with
cache-only acceptance. This profile does not establish qualified TPS,
distributed model throughput, censorship resistance or consensus finality.

Private socket access and trusted configuration are administrative trust
assumptions. A socket path is not host attestation. An existing configured SSH
Unix-socket forward may carry this protocol in a disposable two-host
experiment; that transport must be authenticated and its endpoint protected.
Two directories on one host are not independent fault domains. Even two
hosts do not establish arbitrary joint-rollback recovery or independent
global pin custody by themselves.

## Reproducible local checks

Run from the repository root, with the actual candidate metadata present:

```bash
bash scripts/project-preflight.sh
cargo test --manifest-path trillionnium/Cargo.toml --locked --offline --release -p trnm-checkpoint-types --lib
cargo test --manifest-path trillionnium/Cargo.toml --locked --offline --release -p trnm-checkpoint-store --lib -- --test-threads=1
cargo test --manifest-path trillionnium/Cargo.toml --locked --offline --release -p trnm-pon-node --lib pft_fresh_current_tests:: -- --test-threads=2
```

The authored Node controls use a real custodian subprocess, actual TCA1 disk
state and two real SIGKILL cut points. They also test a copied-history owner
advancing the same custodian while the original SQLite guard is held.
Subprocess entry tests are deliberately ignored as top-level cases and invoked
only by their controlling tests. An environment-denied socket, failed child,
missing metadata or compiler error is retained as failed/unexecuted evidence,
never relabeled as a successful negative test.

These checks cover a bounded candidate composition. They do not constitute
whole-system proof, release approval, deployed remote custody, Hepta adoption
completion or model-quality validation.
