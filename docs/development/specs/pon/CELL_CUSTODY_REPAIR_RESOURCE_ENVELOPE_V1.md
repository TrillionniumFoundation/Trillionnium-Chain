# Cell Custody Repair Resource Envelope V1

## Scope and native entry point

M09 exposes a read-only, conditional resource account for one existing
`CellVersionCustodyContinuationV1`. The implementation is
[custody_resources.rs](../../../../trillionnium/crates/trnm-data-availability/src/cell/custody_resources.rs);
the ordinary native cases are in
[custody_resources_tests.rs](../../../../trillionnium/crates/trnm-data-availability/src/cell/custody_resources_tests.rs).
The original [custody continuation contract](CELL_CUSTODY_CONTINUATION_V1.md)
continues to own observation, renewal and recovery decisions.

`assess_version_custody_repair_resources(continuation, policy, expected_policy)`
returns `CellVersionCustodyRepairEnvelopeV1` or refuses. The caller obtains
`expected_policy` independently from its resource owner. Computing this pin
from an untrusted supplier's policy does not establish that owner's approval.
The returned object borrows and exposes both original inputs. It creates no
reservation, payment, storage capability, repair dispatch or persistent record.

## Identity and finite declaration

`CellCustodyRepairResourcePolicyV1` binds the exact 64-byte version commitment,
32-byte model and environment custody policy IDs, and observed block height.
Each original replica has exactly two profiles, in slot order: Model, then
Environment. Each profile binds its original replica index, store ID, operation,
contract commitment and repair owner. Every one of those 32-byte component IDs
must match the original continuation or its original observation pin. This
binding does not independently authenticate the observer, physical resources or
the resource owner's administration.

The policy declares 1–64 distinct nonzero 32-byte resource IDs, in strict byte
order. Each resource has a finite `u64` capacity in declared byte-work units.
Zero capacity is valid. There are 2–32 component profiles, corresponding to
1–16 original replicas. Every profile has 1–8 strictly ordered, distinct charges
whose resource IDs appear in the resource table. Every declared resource is
referenced by at least one profile. A charge has a `u16` payload multiplier in
1–1024 and a `u64` nonnegative fixed charge. A policy has at most 256 charges.
Version, both custody policy IDs and all component identity fields are nonzero.

Shared physical capacity must use the same resource ID throughout this
declaration. Distinct arbitrary IDs do not prove physically independent pools.
The policy ID does not commit a separate observation digest or the resulting
recovery actions; the function consumes the actual borrowed continuation at
the pinned version, policies and height.

## Canonical policy ID

`CellCustodyRepairResourcePolicyV1::id()` validates the declaration, then hashes
the following unpadded byte sequence with SHA-256. Its fresh 38-byte domain is
ASCII `trnm.cell-custody-repair-resources.v1` followed by one NUL byte. The
notation `\0` denotes that byte, not two printable characters. Digests and the
version commitment are copied as raw fixed-width bytes; every integer below
uses little-endian encoding.

| Order | Field | Width |
| --- | --- | ---: |
| 1 | Domain including final NUL | 38 bytes |
| 2 | Version commitment | 64 bytes |
| 3 | Model policy ID, environment policy ID | 32 bytes each |
| 4 | Observed height | `u64`, 8 bytes |
| 5 | Resource count | `u16`, 2 bytes |
| 6 | Each ordered resource: ID, capacity | 32 + 8 bytes |
| 7 | Component count | `u16`, 2 bytes |
| 8 | Each ordered component: replica index, tag | 2 + 1 bytes |
| 9 | Its store, operation, contract and repair-owner IDs | 4 × 32 bytes |
| 10 | Its charge count | `u16`, 2 bytes |
| 11 | Each ordered charge: resource ID, multiplier, fixed charge | 32 + 2 + 8 bytes |

Tags are Model = 0 and Environment = 1. For R resources, C components and
`k_c` charges per component, the hash input length is
`178 + 40*R + sum_c(133 + 42*k_c)` bytes. The maximum is 17,746 bytes;
the implementation streams these fields into the hasher. This is an internal
canonical hash input, not an implemented wire decoder or a new stored schema.
The returned policy ID uses all 32 SHA-256 output bytes.

The ordinary fixed-width golden case has R = 2, C = 2 and two charges per
component. Its 692-byte input has policy ID
`0adedc54aad39613451c818b710807595032f068d9a7a6ec2efd647a45969dc0`.
An independent Python encoding and the actual native Rust case agree. This
new policy use is outside the existing 31-path/19-use hash semantic inventory
and 21-path PQ lifetime correspondence. Updating an existing export-file pin
does not extend those inventories or grant quantum security qualification.

## Conditional demand and shared-pool arithmetic

Let B_c be the original complete component payload byte count. Set q_c to 1
exactly when that component's original recovery action is
`ReconcileThenRestore`; otherwise set it to 0. For each declared charge on
resource j, let m_cj be its multiplier and f_cj its fixed byte-work charge:

```text
w_cj = q_c * (m_cj * B_c + f_cj)
D_j  = sum_c w_cj
H_j  = max(K_j - D_j, 0)
E_j  = max(D_j - K_j, 0)
```

An unlisted component/resource pair contributes zero to this declaration's
matrix. It does not assert that an unlisted physical resource is free.
All multiplication, demand addition and conditional payload addition are
checked `u64` operations. Overflow refuses the assessment and leaves both
inputs intact. The two final subtractions implement the stated nonnegative
headroom and deficit definitions. For every returned row,
`D_j + H_j = K_j + E_j` over mathematical integers, and H_j and E_j cannot both
be positive. These are accounting identities, not in-code unchecked sums.

Identical resource IDs are summed once across all original model/environment
components and replicas. For the native fixture, one model/environment pair
has complete payloads 651 and 217 bytes. Shared charges `2*651+3` and
`217+1` give demand 1,523 per missing replica. Two replicas demand 3,046 from
one capacity-3,000 pool, exposing deficit 46 even though each separately
declared capacity-900 store fits its 868-byte charge with headroom 32.
The payload counter sums independently charged complete components; it is
neither the version's unique chunk union nor measured physically missing bytes.

For a conditional real-cost interpretation, require that every resource used
by each q_c = 1 covered copy is represented by the declaration and that its
actual nonnegative cost a_cj satisfies `a_cj <= m_cj*B_c+f_cj`. Then
`A_j = sum_(c:q_c=1) a_cj <= D_j`. A zero deficit bounds only that covered
work against the declared capacity under those assumptions. Prior
reconciliation, observations, readback, other recovery states and renewal
need separate costs or a corresponding deduction from K_j. The function
does not measure or prove these hypotheses. A positive deficit does not prove
that actual repair is impossible; a zero deficit does not prove completion,
availability, schedulability or affordability.

## Original obligations and remaining work

The envelope retains the original continuation and every lease, observation,
recovery decision, renewal decision and owner. `last_new_repair_height` remains
the last height for admitting a new repair under the original contract; it
is not a completion deadline. Heights are not wall-clock service guarantees.
Only `ReconcileThenRestore` contributes a conditional full-copy charge. Other
non-`None` recovery actions contribute to
`other_unresolved_recovery_components`, and the original decisions remain
available through `continuation()`.

Renewal duties are neither counted nor costed by those recovery counters.
Healthy native observations at height 43 retain four `SponsorUnconfirmed`
renewal duties even when both recovery counters and copy demand are zero.
No result extends a lease, reuses expired permission or replaces the original
sponsor/funding checks.

Independent assessments can declare the same capacity again, including across
versions. There is no exclusive reservation ledger or spent-capacity owner in
this API. Durable cross-version capacity allocation, complete measured costs,
funded execution and renewal, actual repair service and independent operator
availability remain separate implementation and qualification obligations.
The native evidence covers seven selected ordinary methods, not the full
workspace suite, a network campaign, public PoN consensus, long-term custody,
model efficacy, a PQ theorem or release acceptance. Existing HOLD, false and
null qualification fields keep their original values.


## Retained source and historical qualification

This method document retains the original bounded research scope from
`728e813b9900dedf448ed0be2a083cc34afbb70d`. The maintained ordinary source still contains its
explicit storage API or example owner, with separately reviewed current
source and functional gates. Any quoted original performance, resource or
host observation remains tied to its original source, binary, inputs, and
host; it is not newly executed, inherited as a current qualification,
or promoted to production authority. The original raw observations are
retained only through their historical source identity.
