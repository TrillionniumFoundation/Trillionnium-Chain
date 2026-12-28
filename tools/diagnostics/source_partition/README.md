# Whole-batch allocation by source

This small offline tool computes possible train, validation and test sizes.
It is intended for planning before labels or outcomes are examined. It
neither reads samples nor creates a split in the source system.

The input is a JSON array of [batch, source] pairs, one pair per row.
Both identifiers are positive integers. Repeated rows count toward capacity.
The namespaces for batch and source identifiers are separate. A second
input format accepts an object with a precomputed `groups` list. Callers
must supply complete, accurate source equivalence classes before planning.
The calculator cannot infer common ownership from unrelated source IDs.

Run from this directory with Python 3.10 or later. A fully synthetic example
has six rows in three indivisible groups.

```sh
python3 -BO -m unittest test_batch_split
python3 -B - <<'PY'
from batch_split import components, nearest
pairs = [(1, 9), (2, 9), (3, 8), (3, 7), (4, 2), (4, 2)]
print(nearest(components(pairs), targets=(2, 2, 2), radius=0))
PY
```

For a local JSON input, `python3 -B batch_split.py input.json --targets 6 2 2 --radius 1`
searches all three positive bucket sizes within one row of the requested
sizes. The targets must sum to the number of input rows. Add `--fixed-train`
to keep the training size exact and `--equal` to require equal holdouts.
Labels distinguish validation from test. The result reports the first
feasible maximum absolute deviation, counts of ordered assignments, and
one witness per size triple. It prefers the largest smaller holdout source
count, then the largest total holdout source count, then the component masks.
An empty search excludes only the requested box.

## Why the counts work

Treat batches sharing a source as adjacent. Any valid assignment is constant
on each connected component by transitivity. Conversely, an assignment of
whole components never splits a recorded source. For component lengths
w, the coefficient of x^v y^t in the product of (1 + x^w + y^w) counts
ordered assignments with validation size v and test size t. The unused
rows go to training. The integer implementation packs coefficients of x
into fields wide enough to contain 3^n for n components. Descending
updates of the y index reuse only the previous polynomial. Positive
lengths allow truncation at the target degrees.

The witness search enumerates disjoint subset pairs. Equal component sizes
retain their multiplicity. Enumeration can require exponential work. Use
small instances and set a suitably narrow radius. The coefficient counter
can be used directly if no witness is needed. The overlap helper counts
pairs of single holdout candidates before applying the training constraint.

Choose all sizes, exclusions and tie rules before inspecting outcomes.
Shared-source accounting alone establishes neither independent users nor
a fresh task population. No existing test or production requirement is
relaxed by a nearby feasible size.
