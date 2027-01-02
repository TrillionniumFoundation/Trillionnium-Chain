# Bridge interface: exact-rational dyadic simplex v1

This is a source/static interface; no scientific API execution occurred while preparing it.

## Imports

from dyadic_simplex_writer import quantize_row, to_record
from dyadic_simplex_verifier import verify_row
from dyadic_simplex_common import DyadicError, BudgetError

## Signatures

quantize_row(anchor, candidate, lower, p, *,
             coefficients=None, delta=None, retention=None) -> Allocation

verify_row(anchor, candidate, lower, p, record, *,
           coefficients=None, delta=None, retention=None) -> dict

to_record(allocation) -> dict

All numerical inputs are explicit fractions.Fraction, not binary64.
The 3 primary vectors and optional coefficient vector have the same dimension 1..32.
p is an int in 1..53; anchor itself must lie on the requested grid.

## Bridge sequence (specification only)

1. Independently bind/recompute current counts and their trustworthy interval.
2. Construct Ctilde and a=Ctilde+c/(1-c)*sum(Ctilde)*anchor exactly as Fraction.
3. Construct lower=max(delta,c*anchor) exactly.
4. Obtain a feasible exact candidate q, e.g. from the separately pinned waterfill API.
5. Invoke quantize_row(anchor,q,lower,p,coefficients=a,delta=delta,retention=c).
6. Serialize with to_record; invoke verify_row with those same exact inputs.
7. Continue only if status=verified; reconstruct actual B from verified units/(1<<p).
8. Use returned exact inner_gap of this saved B, not the unsaved q.
9. Refresh posterior/current counts and current-gap enclosure for any next iteration.

No scientific call in this specification has been executed.
Upstream waterfill/count/bridge limits remain independently applicable; our larger
8192-bit limit does not widen any older 128-/256-bit profile.

## Allocation and report

Allocation.values = tuple of exact saved Fraction values.
Allocation.units = tuple of integers whose sum is 1<<p.
Allocation.binary64_values / .binary64_hex preserve those exact Fractions.
Allocation.inner_gap = Fraction or None.
Allocation.record is a regular mutable dict; use to_record for a detached JSON-safe copy.

Successful reader fields include:
status, request_sha256, p, units, saved_values, inner_gap, feasibility,
probability_contract, receipt, coefficient_statistics_origin_verified=False,
writer_receipt_truth_verified=False, model_quality_evaluated=False,
native_pon_eligible=False, economic_credit=0.

Fraction records use canonical {"n":"signed decimal","d":"positive decimal"}.
saved_values are verified units/D; no parsing through float is required.
probability_contract contains delta, retention, parent_anchor, lower_is_maximum.
With supplied delta/c, feasibility.delta_floor and feasibility.retention are True;
without that optional contract they are None, not implicitly certified.

## Bounds and refusals

Input normalized Fraction numerator/denominator <=8192 bits each.
Each normalized intermediate Fraction has the same limit.
Raw temporary integer limit is 16386 bits.
Per-call bounded helper categories <=100000; record <=1MiB.
Additional record structure/token bounds are in SPEC.md.

Writer raises DyadicError or BudgetError with code/detail/status/category/receipt.
Reader returns refused or budget_exhausted with the same refusal metadata;
unexpected implementation exceptions propagate.
No fallback quantization, precision widening, clipping, refitting or zero-work claim occurs.
Inner gap requires every actual saved component strictly positive.
Pure quantization supports zero components, S=0, S'=0 and V=1.

## Mathematical ownership

The saver does not authenticate a or count origins. The bridge must bind the exact a
constructed from its own accepted Ctilde, c, row mass and anchor; rounding a separately
requires an additional coefficient-error bound.
The saver certifies any feasible q, not q's optimality.
Fixed 53-bit storage does not imply arbitrary epsilon.
Finite-iteration stopping still needs zeta<=epsilon/4 and the applicable eta+tau budget.
