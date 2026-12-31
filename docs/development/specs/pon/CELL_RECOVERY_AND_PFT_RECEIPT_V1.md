# Cell recovery and PFT receipt composition V1

This increment extends the retained TCA1 adoption owner and M12 consumption
settlement owner. It is a bounded experimental interface and recovery change.
The source baseline is `b5a8c4b0008c5edbda7e9388089b24716eccae2d`.
The existing sole development plan remains authoritative.

## Adoption receipt recovery

`CellAdoptionOwnerV1::query_receipt_view` audits the complete committed journal
in one SQLite Deferred transaction. Its owned result contains the receipt, if
present, and the observed recovery snapshot from that same audit. The ordinary
`trnm-cell-adoption receipt` CLI consumes this pair directly. The convenience
`query_receipt` delegates to the same implementation.

An absent request ID is absent at that observation. A live writer can commit the
same ID afterwards. A caller resolving an uncertain reply retains the original
request ID; absence does not authorize a replacement request. A historical
receipt does not grant current selection or lower the observed recovery floor.
The query appends no decision and consumes no revision. Policy, lease, journal
integrity and recovery-floor failures remain errors.

The native tests use the real owner, SQLite and subprocesses. The parent pauses
a child after decision INSERT, before COMMIT, or after COMMIT, and verifies
SIGKILL followed by cold reopen. An additional control releases the original
paused writer: the earlier view remains `None + old floor`, while a later view
contains the receipt and new floor. Exact retries, conflicting payloads, stale
parents and rollback as an appended event retain their existing rules. Process
death is the tested fault model; host power-loss durability is a separate test.

## Conditional recovery argument

Let `J` be the ordered decision history and `S_n = Fold(P, J)` for the immutable
policy `P`. The original audit checks each complete before/after snapshot,
unique request identity, successor revision, legal action and final stored
state. It also requires the retained floor to occur in the replayed prefix.
Each successful observation raises the process-local floor to the audited
`S_n`. Induction therefore preserves every previously observed complete floor
across later accepted observations by that owner. Returning an older receipt
does not change this statement: the query retains the newly audited floor.

Cold recovery additionally requires independently retained `F_ext`. If the
external owner has retained `S_n`, a database restored before `S_n` is refused.
If it retained only an older prefix, the later missing commit cannot be inferred
from that prefix. A file rolled back with the database is not independent
custody. Synchronizing the required floor before dependent external effects,
and reconciling uncertain synchronization under the same identity, remain
integration requirements of the original external owner.

The current checkpoint-store V2 whole-node record has no opaque TAS1 payload.
Its authority, application and effect roots cannot be invented to populate an
adoption-only record. A typed adoption namespace within that existing owner,
or a genuine whole-owner projection, is required for this connection.

## PFT output and existing M12 admission

The experimental `PreparedPftConsumptionReceiptV1` consumes an actual opaque
`PftSelectedReadoutV1`. The latter can be produced only by the retained selected
model calculation path. Complete TCV identity, model and input descriptors,
numeric output, store identity and the receipt-construction M12 context are
bound into a bounded canonical measurement preimage.

The existing settlement owner constructs an unsigned receipt body from its
fresh snapshot using its original usage, sequence, price and cumulative-charge
rules. This read reserves no sequence or funds. Its transaction is released
before the signing callback. A signer that changes the body is refused. The
bound receipt retains the original signed bytes and execution context for
uncertain-outcome retry. The original M12 `AdmitReceipt` path rechecks the
existing signatures, authority, task, budget, attempt, sequence and CAS rules.
No `Settle` command is introduced.

The experimental resource profile measures completed output rows. Its public
canonical preimage is bounded to 70 KiB and can be retained and cold-read through
the existing Cell content-addressed store. Content identity does not establish
network availability, model quality or independent usefulness. A later model
selection does not relabel the version used by the historical output.

### Task-to-compute provenance remains an integration requirement

`PftSelectedReadoutV1` carries version, selection revision, model descriptor,
input descriptor and prediction. It does not carry the computation-time
`CellExecutionBoundaryV1`. The M12 task/attempt and committed execution context
are bound when a receipt is prepared, after computation.

Consequently this interface accepts a real numeric output observation into an
authorized M12 receipt. It does not establish that the receipt's task originally
authorized that computation, that the work was uniquely performed for that
attempt, or that cached output deserves a new compute reward. The negative
controls prevent substituting task/attempt/sequence in the already bound
receipt; they do not supply the missing original task-to-compute connection.
The next composition must carry the actual existing task and execution owner
through calculation and preserve its live resource, revocation and FinalUse
checks. It must not create a second authority owner or turn a caller-written
identifier into evidence of authorized execution.

## Retained measurements and source identities

The finite state model is `scripts/dev_tca1_recovery_state_model.py`, SHA-256
`ca6508e99e81ae8091cf48db731e4c214d12bbbc0ba36a8d3c13122579c1f8f7`.
The exact program ran on a Colab CPU through the installed HeptaRuntime router.
It exhausted 380,739 states and 3,538,185 transitions over 1,525 legal histories
with two owners, three fixed-chain versions and at most five decisions. The
baseline enumeration took 10.186897948 seconds. The result JSON SHA-256 is
`052352f924844c8e330e1ea454943838851c57126de148348aadc19893352df1`.
The lifecycle was collected and its original runtime released.

Four deliberately altered models omit the recovery floor, fresh snapshot CAS,
writer reservation, or monotone floor update. Their counterexamples take 7, 6,
6 and 6 steps respectively. They are model controls, not four findings against
the retained implementation. Commitments are opaque identities in this model.
The finite domain does not cover arbitrary corrupt bytes, arbitrary nonancestor
database replacement, production capacity, network liveness or economic value.

Before joint source publication, the independently frozen overlays produced
these bounded native observations:

| Overlay on b5 | Exact patch SHA-256 | Native result |
| --- | --- | --- |
| TCA1 receipt, atomic view and crash recovery | `12acab62805ec2a9349820ccfb90a32841ecb962194fc264be5b43df20dacccc` | 34 owner tests and 16 CLI tests passed |
| PFT to M12 composition | `dab299b24f5431d520c4ad41d067444947ffb193b73adb7e15fec7a0ede5ce20` | 13 interface tests passed |

The ignored adoption subprocess entry is executed explicitly by its parent
controls; it is not a skipped recovery acceptance case. Native formatting,
strict scoped library Clippy and preflight passed on the frozen overlays.
Earlier failures and uncertain process observations are retained in their
evidence packages and are not reclassified as successful tests.

These observations bind b5 plus their exact patches. They are not reassigned to
a future joint commit. Joint source and publication-check results are recorded
separately in the V20 review ledger, with their actual source identity and raw
log digest. All historical qualification flags and production activation remain
false. This increment does not establish a complete PoN runtime, a successful
seven-owner Hepta product loop, useful-work rewards or public-network throughput.

## Source publication continuity

The valid V19 metadata head is `9ba0a3103fa9459869c774d0821e5491d46ab20d`.
Its direct child b5 adds exactly four C19 readback documents. V20 binds this
document bridge explicitly, preserving its exact parent, tree, paths and blobs.
The new source checkpoint is a direct child of b5; its final metadata child
changes only the V20 manifest and review ledger. Frozen V2 through V19 files and
receipts remain immutable. The source review is not a cryptographic algorithm
qualification or an independent authenticated release approval.
