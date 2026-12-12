# Conditional planning for zero-failure tail experiments

This is an additive statistical planning and readback component. Existing
throughput, workload, resource, empirical percentile and production gates are
unchanged. Its output always retains `HOLD_NO_GO`. The numbers below are
mathematical calculations, not new node or public-network measurements.

## Derivation and scope

Fix a failure event, an independent experimental unit, a sample count `n`, and a
one-sided error allocation `alpha` before collection. Under independent,
identically distributed Bernoulli outcomes with failure probability `p`,

`Pr(no failures in n units) = (1 - p)^n`.

For zero observed failures, inversion gives the one-sided Clopper-Pearson upper
endpoint `u = 1 - alpha^(1/n)`. To support a limit `p0` on this event with this
fixed procedure, require `(1 - p0)^n <= alpha`. The implementation finds the
smallest such integer by exact rational comparison, and also verifies a narrow
rational bracket for the reported endpoint. Floating rounding cannot turn a
failing exact comparison into a pass.

At `alpha=1/20`, zero failures in 100 independent units give an upper endpoint
about **2.9513%**, not a 1% population tail guarantee. A 1% limit requires at
least **299** such units; at `alpha=1/100` it requires **459**. With six
predeclared metrics sharing family error `1/20` equally, each uses `1/120` and
needs **477** zero-failure units. The family argument is a union bound and does
not require independence between the metrics. The within-metric IID premise
still requires separate justification.

Neither 299 nor 477 guarantees an experiment will pass. The first actual missed
event makes this zero-failure method inapplicable. Failed, cancelled, censored,
unobserved and late operations must not be removed to form a passing denominator.
An experiment with observed failures needs a predeclared general binomial or
other suitable procedure, not a zero-failure shortcut.

## Evidence boundaries

The input freezes a family identifier, total alpha, all metrics and allocations,
event definitions, planned unit identities, and retained outcomes. Each unit
declares a dependence group. Duplicate observations are rejected. Repeated groups,
unknown outcomes/groups, missing planned units, or a declared adaptive stopping
design withhold the confidence endpoint. Distinct names do **not** authenticate
independence, and a JSON declaration does not authenticate that a plan was frozen.
The report explicitly retains both limitations even when its arithmetic passes.

If a unit is a host/session/campaign rather than an individual request, the bound
concerns that unit's specified event. It must not be relabelled as request p99.
For example, "any scheduled request in one fresh campaign misses its deadline"
defines a campaign-failure event. Hundreds of correlated requests in one such
campaign are not hundreds of independent campaign trials.

Optional stopping, repeated candidate selection and repeated runs until success
invalidate an unadjusted fixed-sample interpretation. They need a preallocated
joint error budget or a separately justified sequential method. The module does
not manufacture an effective sample size, a current native receipt, an operator
independence certificate or a public-throughput qualification.

## Proposed integration

Place the module and tests beside the existing
`formal/throughput-v1/execution_report.py`. Existing report schemas and the
descriptive p95/p99 sample thresholds stay unchanged. Read this report as an
additional statistical projection over a separately authenticated frozen census.

Run its controls with `python3 test_tail_confidence.py -v`. Pass one input JSON
to `python3 tail_confidence.py INPUT.json`. Exit zero means a well-formed report
was computed; the report still says `HOLD_NO_GO`. Invalid input exits nonzero.

The bounded planner returns an explicit unknown when more than 100,000 trials
would be required. Its exact input rationals are limited to 64 bits and it uses
only the Python standard library. These are parser/resource limits, not changes
to any chain consensus parameter or performance threshold.

The 100,000-trial bound is the mathematical planning ceiling. The CLI separately
limits the complete JSON document to 4 MiB, so its retained-observation capacity
is lower and depends on the frozen identities and metadata. A planning result is
not a claim that one input document can hold that many observations.

References: the derivation is elementary Bernoulli inversion; the exact
one-sided construction is the zero-failure special case of Clopper and Pearson,
1934, *The Use of Confidence or Fiducial Limits Illustrated in the Case of the
Binomial*, Biometrika 26(4), 404–413, DOI: 10.1093/biomet/26.4.404. Numerical test
controls independently enumerate small Bernoulli outcome spaces and verify
minimal sample-size boundaries and exact rational root brackets.
