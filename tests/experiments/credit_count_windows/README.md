# From a conditional credit floor to a block-count floor

The same 80-block credit trace gives **43, 54 or 60 blocks** under three
different premises. The difference is the set of intervals on which an
assumed two-thirds credit share must hold. None of those premises has
been established on a live or development chain here.

The [joint register](../../../formal/pon-nakamoto-v1/joint_consensus_qualification.py)
separates credit quality, block-count quality and business service. This
study supplies a deterministic conversion conditional on the exact measured
weight vector and a stated family of credit guarantees. It does not
classify any participant. It gives no common-prefix, agreement, stability,
growth, inclusion, activation or failure-probability result.

## Data and distinctions

[Six native runs](../confirmation_work_windows/README.md) give three
distinct development histories. Each pair of owners has identical tip and
credit observations. We keep one vector of 80 positive integer required
credits per pair. For a block i let w(i) be its observed credit and x(i) an
**unobserved** binary label. The intended application would require a
separate proof that x(i) identifies a qualifying block and that all
intervals are stable under the declared scope. The calculation itself
works for any fixed binary property.

For a listed interval I the premise is

    q × sum of w(i)x(i) in I ≥ p × sum of w(i) in I.

We ask for the smallest total number of labels equal to one over the
**whole observed vector** compatible with all specified premises. Three
different interval families are used.

1. Only the full interval of length 80.
2. Every contiguous interval of exactly L positions, including overlapping
   windows. There is no premise on the final partial group by itself.
3. Every contiguous interval of length at least L.

The first two families are generally incomparable. On the constant trace
with L = 6 the second premise permits 52 qualifying blocks, whereas a
whole-interval two-thirds premise requires 54. The third includes both.
Do not choose the largest result without proving its stronger premise.

## Results for a two-thirds premise

| Trace | Total credit | Range only, full interval | Exact full interval | Disjoint length 6 | All length 6 | Disjoint lengths ≥ 6 | All lengths ≥ 6 |
|---|---:|---:|---:|---:|---:|---:|---:|
| even | 160 | 54 | 54 | 52 | 52 | 60 | 60 |
| pulse | 224 | 40 | 43 | 52 | 54 | 59 | 60 |
| graded | 192 | 40 | 48 | 52 | 53 | 59 | 60 |

For pulse, 32 blocks of weight four contribute 128. The assumed full
threshold requires at least 150, leaving 22 units or eleven more blocks
of weight two. With L = 8 on that trace, disjoint fixed-length bounds
give 56 and the simultaneous calculation gives 59. In [27 combinations](results.json)
of three histories, three illustrative credit fractions and three widths,
the overlapping calculation improved the disjoint bound in 13 fixed-width
cases and 14 minimum-width cases. Reused histories are not independent
trials. The values 1/2, 2/3 and 3/4 are arithmetic examples only.

## Derivation

**Weight range.** Equation 13 of the [work contract](../../../formal/pon-nakamoto-v1/WORK_SCALE_SECURITY_CONTRACT_V1.md)
uses only w_min and w_max. Multiply its fraction by the segment length and
round up. It is valid with a full-segment premise.

**Exact single interval.** For any k positions, their total credit is at
most the sum of the k largest weights, and that sum is attainable. The
first k whose sum times q reaches p times the total credit is the exact
count floor for this interval. Integer comparisons preserve equality even
at large magnitudes.

**Disjoint lower bound.** For the first h positions either no retained
interval ends at h, or a last such interval starts at h−s+1. Maximize the
previous bound at h−s plus the exact bound on that interval over allowed
sizes s and the option of skipping h. Induction gives the maximum sum for
a disjoint family. It can miss implications of overlaps. Adding every
window's floor would count some labels repeatedly and is unjustified.

**Exact overlapping bound.** For length at least L it suffices to check
all lengths L through 2L−1. An interval of length at least 2L splits into
a first interval of length L and a remainder of length at least L. The
integer excess, the left side minus the right side of the premise, is
additive. Repeated splitting proves sufficiency. For the exact-width
family only length L is checked.

Let S be the largest checked length, clipped at the history length.
At a prefix boundary [the solver](bounds.py) stores only the minimum
running count for each suffix of S−1 labels, or the entire prefix when
shorter. Extending a prefix by a binary label closes just the windows
ending at the new position. All their excesses can be checked from that
suffix, the new label and the fixed weights. Discard inadmissible
extensions and retain the smaller count for equal new suffixes. Any two
prefixes with the same suffix have identical feasible continuations.
Keeping the smaller count therefore cannot raise the minimum. Induction
from the empty prefix proves the returned minimum is exact. The solver
returns only a count and a state count. It consumes no participant keys,
network data, consensus strategies or probability model.

Work is O(n S 2^S) and memory O(2^S) in the unit-cost arithmetic model.
The implementation limits S to 16. This is an offline finite check. For
larger widths the disjoint bound remains usable at lower precision.
If choosing intervals or the branch is data dependent, any probability
statement would additionally require simultaneous coverage for the
selection rule. No such probability is supplied or composed here.

## Recheck

```sh
set -eo pipefail
d=tests/experiments/credit_count_windows
python3 -B "$d/test_bounds.py"
python3 -B "$d/evaluate.py" | cmp - "$d/results.json"
```

Python 3.11 or later and the preceding public experiment are required.
The test independently enumerates all binary labels for each of 3,210
small weight, width and fraction combinations, checking every actual
length in the minimum-width family without the reduction above. It also
checks equality, scaling, invalid inputs, the state-width limit and all
27 saved conditional results. Native credit totals are read back through
the earlier verifier. No assumptions in the joint register are changed.
