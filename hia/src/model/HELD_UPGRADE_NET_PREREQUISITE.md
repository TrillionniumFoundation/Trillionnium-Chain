# Held upgrade-policy net utility and cost prerequisite

This private module implements the finite signed net-utility sum and
strict per-control margin prerequisite of the unchanged original formal
`UpgradePolicy.evaluate`. It takes one candidate and the four controls in
their original order: current, best_single, mean_merge, pooled. Each
model's held utility is computed from its actual ordinary prediction
record and the immutable label: one for a correct class, zero otherwise.
The caller does not provide utility, a net result, a sign, a score or a
decision. All four cost buckets are explicit for every sample/model and
for each model's allocated fixed overhead: compute, evaluation,
availability, serving. Zero may be declared as a value; it cannot stand
for a verified absence of external cost.

## Private UPNET001 representation

The immutable input is the eight-byte tag `UPNET001`, followed by six
LE64 words: cluster/row count (20–64); conversion numerator and
denominator; margin numerator and denominator; cluster charge cap
(1 to 10^12). The admitted reduced ratios have numerator 0–16 and
denominator 1–16. Conversion is strictly positive; margin is nonnegative.
The utility cap within this narrower profile is one. The header is
followed by five fixed-overhead records, each four LE64 costs in the
order above. The sample sections then begin at byte 216. Each of the
exact 298-byte rows has one LE64 label (0–2) followed by five model
records, each a complete ordinary 26-byte record and four LE64 costs.
The reader verifies signed logit bounds, route range and canonical
lowest-index winning class as in the held-prediction bridge. Every
bucket is from 0 to 10^12 and each per-sample charge sum must not
exceed the declared cap. The frame has no trailing bytes.

The original distributes each model's fixed overhead evenly across all
clusters. For its sum, that allocation cancels the division exactly:
net numerator = (number of correct rows × conversion denominator)
minus (conversion numerator × [the sum of all row charges and all
fixed-overhead charges]). The module subtracts the corresponding model
sums to get candidate minus control. It compares the exact result
against margin × row count, strictly greater; equality does not pass.
Each model's charge is at most 68 × 10^12 in the largest admitted
sample, and the product of conversion numerator and margin denominator
is at most 256; this bounds the signed intermediates below 2^55.

The 80-byte result is row count and common positive denominator, then
four pairs of signed difference numerator (LE64) and strict-margin
observation (LE64 0/1). Returns: 100 malformed frame/policy, 102 short
output, 103 malformed sample or cost. All five model tracks are
validated before writing. Input, scratch and output suffix are always
unchanged; refusals never write public output.

## Verification and non-promotion

The differential loads exact independently pinned formal sources. It
runs the source-pinned unchanged original Rust Cell trainer and linked
Rust ordinary inference, and the pinned formal control constructor on
its typed models and held calibration. Both stock native pipelines
consume their actual CCT-trained and incumbent/dry bytes and the three
originally materialized control models; all five ordinary output streams
match Rust. Explicit inert cost schedules exercise all four cost
categories. These schedules are test inputs, **not measurements of
deployed compute, storage, service fees or complete physical cost**.

The unchanged full formal `UpgradePolicy.evaluate` is invoked after its
actual `freeze_plan` and `begin`. A Python line trace reads its real
per-control `sums` and margin only at the source line **before** its
`_receipt` call, then interrupts the call. No receipt, owner signature,
or authenticated future timestamp is created or passed. The original
object still has the one frozen event and no consumed evaluation rows or
status transition. This is a reference observation of actual arithmetic,
not an authorized receipt or a shortcut around the rest of the policy.

HIA does not compute e-values, authenticated cost provenance, frozen
plan identities, disjoint source IDs, sample independence, future
timing, stale-parent constraints, owner qualification, canary result,
Adopt/NoUpdate, work credit, reward, or production eligibility.
The strict-margin result is only one necessary prerequisite: positive
values are neither permission nor a decision, and a fixture failure is
not an original owner-issued `NoUpdate`.

    python3 -B -m unittest -v hia.tests.test_held_upgrade_net_prerequisite
