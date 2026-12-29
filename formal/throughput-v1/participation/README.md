# Rejoining a moving prefix

All three modules operate on finite, supplied observations. They cannot decide
membership or change eligibility on a node. One application is to bound how
long an observer took to resume continuous service under an explicit grace
period. This differs from seeing a matching chain head once.

- [Entry criterion](ENTRY.md) describes the earliest admissible suffix and
  a conditional subterm of excluded ready credit.
- [Window measurements](ROLLING.md) derives bounds on a single cumulative
  measure, such as validated bytes, heights or required work.
- `brackets.py` keeps the uncertainty of original publication times in the
  entry calculation. An interval can come from an observed submit and its
  acknowledgment when that ordering has been verified.

## Endpoint calculation

Give the observer nondecreasing views retained through a finite cut T.
Supply one row (a, b, F) per floor with a release p in [a, b]. All three
columns are nondecreasing, and each a is at most b. Use the same time axis
for views, releases and deadlines. Retain the original release intervals
even when they precede a restart. Shift the origin of every time together
to make cuts nonnegative. The caller supplies a nonnegative common grace g.

For any candidate start e, the first cut at which a floor is required is
max(e, p + g), provided p + g is no later than T. Increasing p cannot make
an already satisfactory suffix fail. It postpones the check on a retained
nondecreasing view, or moves the obligation beyond the observation horizon.
Thus the all-b schedule gives the earliest possible start and the all-a
schedule the latest. Treat a missing suffix as positive infinity. The same
monotonicity applies to the minimum grace for a fixed start and the number
of missed deadlines. The count of censored obligations moves in the opposite
direction. These bounds are sharp if both endpoint schedules are feasible.
Unknown correlations or tighter causal constraints can make them conservative.

The endpoints change only where a deadline reaches completion or first passes
T. Taking the union of both sets of integer breakpoints suffices. `frontier()`
omits adjacent equal classifications. A censored floor carries no conclusion
about future service. The code is a small-record reference, with at most
a linear number of breakpoints and repeated scans of the input. It does not
extrapolate a public delay bound from measured maxima.

## Example and tests

From this directory, using Python 3.10 or later, run

```sh
python3 -B -m unittest -q
python3 -B - <<'PY'
from brackets import Publications
study = Publications([(2, 0), (5, 2)], [(0, 1, 2), (3, 4, 3)], 5)
print(study.required_grace(5))
print(study.bounds(2))
PY
```

The returned minimum-grace interval is (2, 3). At grace two, one schedule
permits entry at cut five with the last obligation censored. The other
requires the missing floor by cut five and permits no entry. The finite
oracle tests every ordered interior release on 1,050 small schedules of
completion and interval endpoints, each at six grace values. This is a
conditional analysis of the declared observations. A change of ancestry,
loss of a retained view or clock discontinuity requires a new justification.
