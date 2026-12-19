# Exact held upgrade e-value and attempt allowance

This private reader implements the second necessary arithmetic
predicate of the original formal UpgradePolicy.evaluate before any
authorization. For each of current, best_single, mean_merge, and pooled,
it tests if the cumulative e-value multiplied by the attempt's alpha
reaches the original four-control multiplicity threshold. It consumes
the same actual held prediction/label and complete declared cost
observations as the existing separate native strict-margin kernel.
It does not accept an e-value, a host margin bit, or an allowance
verdict, and performs no policy transition.

## Private UPEV0001 representation

The 48-byte prefix holds UPEV0001 and five unsigned LE64 words:
reduced bet numerator and denominator (positive, each at most 16,
bet at most one), reduced policy alpha numerator and denominator
(positive, each at most 10^9, alpha at most 1/20), and attempt sequence
(1–1024). The rest is the complete UPNET001 immutable frame, with
identical 20–64 cluster count, narrow reduced conversion and margin
profiles, four ordered cost buckets, observed ordinary predictions,
sample caps and held labels. The two frame tags and exact extents are
checked. All five model tracks are validated before any scratch or
output write.

A success writes four LE64 0/1 results in original control order.
Output minimum is 32 bytes; scratch minimum is 2,048 bytes, of which
only the first 2,048 may be modified. Output suffix and input never
change. Status 100 means invalid extent/policy representation, 102
short output or scratch, and 103 an invalid sample/cost. Every refusal
leaves both mutable loans unchanged. Scratch is private; tests observe
its last two products to verify the exact last control cross-product.

## Exact product within unchanged stock bounds

Let N be cluster count, Cn/Cd conversion, Mn/Md margin, Rn/Rd bet,
O complete fixed model cost, A a cluster's complete cost, and U its
held 0-or-1 utility. A common scale gives integers:

    Q = Cd × N × Md
    B = Q + Cn × (cap × N + maximum_fixed_cost) × Md + Mn × Cd × N
    X = (U_candidate - U_control) × Q
        - Cn × ((A_candidate - A_control) × N + O_candidate - O_control) × Md
        - Mn × Cd × N
    factor = (B × Rd + X × Rn) / (B × Rd)

This is the retained original 1 + bet × ((difference - margin) / bound).
The domain gives |X| <= B < 2^54. Numerators are nonnegative (a factor
may be exactly zero) and below 2^59; denominators are positive and below
2^58. The kernel multiplies all integer numerators and the common
denominator exactly and compares:

    product(numerators) × alpha_n >=
    product(denominators) × 4 × alpha_d × sequence × (sequence + 1)

The allowance multiplier on the right is below 2^52; even at N=64
both complete cross-products are below 2^3830. Two fixed arrays hold
1,024 radix-16 digits each (4,096 bits), one nibble per byte. The carry
plus one-digit product stays below 2^63. Checked u64 multiplication and
addition suffice and final carry is necessarily zero. The little-endian
arrays are compared from their highest digits. Equality passes exactly
as in the original strict failure predicate. Unsupported precision or
extent is refused, with no compiler cap change or floating-point fallback.

The differential runs the pinned full original method and interrupts
on its receipt-call line before that function is invoked. It observes
the original Fraction e-values and alpha computed by original begin
and cancel, including 1,023 inert cancelled attempts for sequence 1,024.
Tests include exact equality and both sides of the threshold, a zero
factor, high declared costs, and malformed frames and loans. Both stock
implementations then consume actual five-model held predictions from
the locked Rust training/inference differential; the same bytes feed
the existing native margin kernel. Each e-value and separate margin
bit agrees with the original numbers. Complete cost schedules are
inert fixture declarations, not production physical cost measurements.

No receipt, future timestamp authentication, cost-owner authentication,
stale-parent check, holdout independence, canary, Adopt/NoUpdate, bonus
or production authority is created or inferred. A positive result is
not an evaluation-qualified status.

    python3 -B -m unittest -v hia.tests.test_held_upgrade_evalue_prerequisite
