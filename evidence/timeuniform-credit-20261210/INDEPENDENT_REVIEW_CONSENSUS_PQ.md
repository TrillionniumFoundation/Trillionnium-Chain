# Independent review of the conditional time-uniform credit note

Reviewer: consensus_pq. Reviewed the complete note, exact-arithmetic source,
recorded execution receipt and recorded stdout. This review did not rerun the
control and did not execute a chain, cryptographic attack or adversarial model.

## Reviewed identities

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| CONDITIONAL_TIMEUNIFORM_CREDIT.md | 9145 | 4c7b5a947a2e5afe2dc220854766f20f74dff8e5e96be2e6226489e6aeb7bd5f |
| check_timeuniform_credit_exact.py | 5195 | 02f748ebd740817ff8e8ee12a37dd50abbfbb96c40958404b6f14577186e021e |
| ordinary-control.receipt.json | 1057 | bfc8e074bd4cfea62099cca5b9dd01290a660ba1fe4d8c9b0272b1ae889a6495 |
| ordinary-control.stdout | 2385 | 40c13ee753a011cb0bc0809f8afadf8be6003361a74cba0dbac8baae1229bb1c |
| ordinary-control.stderr | 0 | e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855 |

## Conclusion and two precision edits

The derivation and the ordinary finite control are mathematically consistent
under the stated classical conditional Bernoulli model. They can be published
with their existing scope restrictions after explicitly stating that X_i is
F_i-measurable (adaptedness). The phrase "full analysis filtration" conveys the
intended meaning, but adaptedness should be a formal assumption rather than
left implicit.

The opening should identify the previously recorded **fixed-n corollary** of
Freedman, rather than suggesting every earlier Freedman statement was only
fixed-n. The first-crossing Freedman formulation is itself time-uniform under
its predictable-variation and increment conditions. This note contributes a
different exact-normalization construction that does not require a common
deterministic bound on W_i; it does not make Freedman inherently fixed-n.

## Mathematical checks

1. Conditional normalization is exactly one. Each W_i is finite because
   p_i > 0, and fixed finite z > 0 makes the positive denominator finite.
   Nonnegativity and conditional expectation give finite unconditional and
   F_0-conditional means without an additional uniform bound on W_i.
2. The stopped process argument uses only bounded stopping and continuity of
   increasing events. It does not assume an unjustified mean-one identity at
   an unbounded stopping time.
3. The upper/lower log boundaries and the centered cumulant formula have the
   correct signs. The negative lower boundary is not clipped upward, and the
   two-sided error allocation is explicitly required.
4. Countable nonnegative mixtures are valid by conditional monotone convergence
   (or conditional Tonelli). The component threshold 1/(delta*w_j) implies
   mixture threshold 1/delta. Fixed F_0-measurable positive weights summing to
   one suffice; there is no unpenalized post-hoc parameter selection.
5. The predictable z_i extension changes the numerator to a weighted sum.
   The note correctly refuses to reuse the fixed-z unweighted-credit formulas.
6. Conditioning additionally on future adaptive targets would change the
   conditional law; the warning is correct. Selected successful blocks are
   not a substitute for the complete attempt-indexed history.

## Control/source correspondence

The control's probability selection depends only on prior history. Its exact
Fraction enumeration has 4096 leaves, 8191 total nodes, 4095 internal nodes
and 4*4095 = 16380 factor-normalization checks. At the finite horizon it uses
the first threshold-hit value if present and the final value otherwise, which
correctly implements each bounded stopped expectation. Component thresholds
20 and the allocated-grid thresholds 80 are separate statements, and the
mixture threshold is 20. They are not incorrectly reported as a single
unadjusted familywise guarantee.

The recorded receipt binds unchanged source bytes, exit 0, empty stderr, and
the exact stdout identity above. Reported finite crossing probabilities
35240164701/4398046511104 (allocated grid) and
12163014451/1099511627776 (mixture) are both below 1/20. The receipt records
0.6368142909996095 seconds for the one existing run. No additional run was
needed or performed for this review.

## Unchanged boundaries

This review establishes no implemented ticket uniformity, target-history
reachability, useful-compute cost, hardware-efficiency ratio, network delivery,
common-prefix theorem, QROM reduction, security parameter or production
qualification. The finite control is not an infinite-horizon proof. The
original 13 joint qualification obligations remain open; approved profiles
are unchanged. The cited paper was obtained and reviewed by the parent agent;
this independent review checks the explicitly written elementary argument and
the recorded local artifacts, and does not claim a separate retrieval of that
paper.
