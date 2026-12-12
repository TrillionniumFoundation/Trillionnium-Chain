# M12 cold restart: logical journal identity is not physical incarnation

**Finding:** the unchanged M12 V2 SQLite format and V3 recovery commitment
contain no durable unique **physical store epoch** distinct from the logical
history. B63 held main-file custody and the V3 logical witness binding protect
different boundaries.

## Original contract

- [V2 exact schema and owner](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2.rs).
  Admission requires the fixed application ID, user version 2, exactly the two
  exact STRICT tables and no other non-internal schema object. The singleton
  contains configuration, `journal`, sequence and root. Initialization uses
  `randomblob(32)` for `journal` once; subsequent history chains this same
  value into event roots. It identifies an independently initialized logical
  journal; copying the store copies the identity too.
- [V3 recovery context, point and fence](../../../trillionnium/crates/trnm-service-settlement/src/native_generation_budget_v2/recovery_checkpoint_v3.rs).
  The context commits the encoded configuration and `journal`. The checkpoint
  commits that context, event count plus one and the validated event root.
  The transient read/write fence compares this checkpoint; it is not another
  stored identity. Neither digest contains a path, an inode, a distinct store
  incarnation, or a per-open exclusive lease.
- [Node's V3 witness gate](../../../trillionnium/crates/trnm-pon-node/src/store/async_w1_generation_v2/recovery_v3.rs)
  and [external binding](../../../trillionnium/crates/trnm-pon-node/src/pq_rollback_witness.rs).
  The caller supplies an independently pinned binding and authority generation.
  The binding includes the V3 logical context, generation and writer/witness
  keys. Cold admission checks the exact current externally witnessed checkpoint.
  This detects a wrong context or older/unwitnessed **logical** head when the
  external trust domain survives. At equal context and head, file identity is
  not an input to those comparisons. That does not establish whether a copy
  can present the writer credential, acquire authority or produce an effect.
- Controller clock/boot evidence and provider identities, where present in
  business events, are replayed logical data; the exact copied event bytes
  retain them and they are not derived from the cold-opened SQLite descriptor.

## Reproduced boundary

Two unchanged Rust writers create separate nonempty disposable histories with
different journal identities. For each, a separate pinned Rust process opens
the original file and returns its full `journal || context || checkpoint`.
After it exits, the fixture keeps the old entry and cold-replaces the **same
pathname** with an exact byte clone on a distinct inode. A new Rust process
returns the same 168 bytes. Each pinned HIA backend independently opens both
incarnations read-only, verifies the whole history and actual close, and
reports the same historical/current statuses for all three roots. A different
independently initialized journal pin still refuses. Neither retained file's
main database bytes change.

No descriptor or anchor stays open across the Rust invocations, and no Node
witness or authority is provisioned by this test. The observed inode difference
is fixture ground truth, not an input to the current recovery APIs. An exact
image cannot contain evidence of which copy was retained; persisting another
local UUID, signing that local UUID, or re-hashing the identical file would be
equally copyable. Saving a bare pathname or Linux device/inode pair is not a
durable incarnation protocol across rename, inode reuse, restore and mount
changes, even though the sampled pairs distinguish these particular fixtures.

## Smallest compatible future boundary (not implemented)

Keep the V2 tables, event hash and V3 logical checkpoint unchanged. Introduce a
new explicitly versioned **external owner-admission record**, in the current
witness/authority domain outside the SQLite backup. At minimum bind the
existing V3 binding/context and expected exact checkpoint to a monotonic
admission epoch, the exclusive writer/session principal and explicit revocation
or supersession. Introduction must be an authenticated, explicitly authorized
compare-and-swap from the independently pinned current authority, never a local
first-open increment or automatic adoption of a backup. A future opt-in owner
version must require that admission on cold start and validate/fence it before
emitting an effect or updating its external checkpoint. It must fail closed
if the current authenticated record is unavailable; V2/V3 unguarded fallback
would defeat the new boundary.

That record can distinguish *authorized admissions* and fence revoked or
concurrent sessions only under its external authority assumptions. It cannot
identify the approved physical copy from bytes alone. If that property is
required, the authority must also bind a separately trusted non-copyable
storage/instance credential or controlled storage object reference to the
admission and prove custody at the relevant I/O boundary. B63's sampled
main-file evidence does not implement that protocol, bind sidecars, or prevent
post-sample replacement. No schema migration, enrollment, retry permission,
write authorization, or production switch is introduced here.
