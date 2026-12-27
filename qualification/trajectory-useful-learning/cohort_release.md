# Review the complete history of proposed group sums

[Plan](cohort_release_plan.md) · [Screen](cohort_release.py) · [Tests](test_cohort_release.py) · [Eight-source scenarios](cohort_release.json)

**Do not approve the per-member omission schedule for sharing.** Every proposed training sum can contain six or more sources and still leave every other source separately determined. Use this check at design time. It never receives training statistics and never grants authorization.

## What the check means

Remove the columns of known contributions from the release matrix M. Rows indicate which sources appear in each requested sum. Two unconstrained source vectors that agree on all released data differ by an element of the null space of M. Coordinate i has one possible value for a fixed feasible transcript exactly when its coordinate vector is orthogonal to that null space, or equivalently when appending the coordinate row leaves the rational rank unchanged. This applies to each additive statistic separately. The program uses exact elimination. It returns an empty list of isolated coordinates for a lone sum with at least two unknown contributors. An empty schedule or a schedule with no unknowns never receives a positive ambiguity flag.

A member receiving the sum over all other members and sums omitting one additional member has a full-rank observation of the other members. All eight recipients fail. Equality of values is not required. Visibility of membership and the release schedule alone suffice to reject that design.

## Stable partitions

Use one fixed partition throughout. A member receives the sum outside its home group, then further sums excluding each other group in turn when at least two other groups exist. Optionally give the all-source sum at the end. Each row is constant on the unknown members of any one group. If two columns coincide, their difference supplies a direction of ambiguity. For this schedule the visible group totals are determined. Each visible group with a single remaining unknown therefore fails the screen. The program checks this characterization against exact rank for every recipient.

| Group size | Final total | Other known members | Isolated unknowns per recipient | Two other groups available |
|---|---|---:|---:|---|
| 1 | No | 0 | 7 | Yes |
| 2 | No | 0 | 0 | Yes |
| 2 | Yes | 0 | 1 | Yes |
| 2 | No | 1 | 0 or 1 | Yes |
| 2 | Yes | 1 | 0 or 2 | Yes |
| 4 | Either | 0 or 1 | 0 | No |

The additional known member is the next index modulo eight. With a final total, protecting even the recipient's group under self-knowledge requires at least three members per group. Three such groups need nine members. Without a final total, four disjoint pairs can support two training stages under the single-recipient linear test. Removing one contributor, changing group boundaries or modeling more known values changes the test. Do not treat a fresh run as permission to ignore a previous release.

Tests cover all 128 release families for three sources and four prior-knowledge sets, joint schedules with individually ambiguous releases, repeated rows, typed bounds and malformed input. A linear ambiguity result says nothing about nonnegative counts, rare categories, outside information, model outputs or the party assembling the sums. Extra access controls and evidence would be needed before any use with personal data. No source totals were released in this exercise.

From this directory after project preflight, run

~~~sh
python -B -m unittest test_cohort_release
python -B cohort_release.py | cmp - cohort_release.json
~~~
