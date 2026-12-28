# Budgeted source order for a single local switch

[The planner](source_order.py) chooses one ordering for all missing keys in
[TSF1](STAGED_FETCH.md). Inputs are the distinct keys missing from the owner
and the stage, the positive remaining limits, and a caller-provided bit mask
per key. A set bit i predicts that source directory i has the exact bytes.
For a fresh campaign pass its limits unchanged. If nothing needs fetching,
the switch can proceed without this optional planner. Ordering has no effect
on release authority or the owner's full ordered readback.

For a chunk k let S(k) be its nonempty source set. Before trying the next
directory, let U contain all untried directories. The first matching source
has not yet been encountered exactly when S(k) is a subset of U. Thus this
position in the order charges one probe and size(k)+1 bytes for each such
key. Summing these charges over the directory positions gives the first-hit
cost even though the implementation loops over keys first. Precompute these
two sums by the subset recurrence. After bit i, each entry includes masks
obtained by dropping any of the processed bits, once each. Trying every
permutation and discarding only prefixes already over budget finds the
minimum reserved bytes among feasible orders. Probe count and the order
tuple break ties. All costs are nonnegative.

With m keys and n directories the work is O(m + n 2^n + n n!) and additional
space is O(m + 2^n + n). The existing limit n <= 8 gives at most 40,320
orders. This is a serial estimate with fixed, accurate source coverage.
Coverage discovery, interruptions, overlapping calls, timeouts, prior
debits, incorrect predictions, and physical disk and network I/O are outside
the prediction. Do not use a failed plan as evidence of global unavailability.
Always pass the resulting directory order to Stage.switch, which independently
enforces all limits and checks bytes. Do not silently replenish a budget.

Run from the repository root with Python 3.10 or newer.

```sh
python3 -B -m unittest discover -s scripts/cell_transition -v
PYTHONPATH=scripts/cell_transition python3 -B scripts/cell_transition/modelcheck/check_serial.py scripts/cell_transition/modelcheck/observations.json
```

The first command includes [an independent enumeration](test_source_order.py)
of 343 coverage maps under four budgets, an eight-directory tie and a real
two-directory switch. Two 16,384-byte chunks are in one directory and one
1-byte chunk in the other. Probing the latter first costs 5 probes and
65,542 reserved bytes. Probing the former first costs 4 and 32,774. Both
controls read back the full 131,076-byte version. The second command compares
32 serial outcomes using the prior finite model with real journal operations.
These are local fixture checks only.
