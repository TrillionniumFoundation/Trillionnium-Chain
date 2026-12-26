# Native HIA binary co-occurrence counts

[Plan and wire format](hsc_plan.md) · [Source](hsc.hepta) · [Build and reference](hsc.py) · [Test cases](hsc.json) · [Times](hsc_cost.json)

The input is a list of sorted lists of active binary features with one label per row. The first pass checks header, total length, per-row extents, labels, column order, range and final intercept. A valid row with r entries occupies 4 + 2r bytes. There are at most 16,384 rows with at most 655 entries each. All index arithmetic here is bounded on the pinned 64-bit target. No output is touched before the last row has been checked and the buffer length matches exactly.

The second pass clears 442,780 bytes and visits each active pair i ≤ j once per row. There are 655−h entries in triangle row h. Therefore the byte address of pair (i,j) is twice the sum of the lengths of earlier rows plus twice (j−i), which simplifies to i(1309−i)+2j. The very last pair occupies bytes 429678 and 429679. The address of feature i with label y is 429680+20i+2y. For i=654 and y=9 this ends at byte 442779. Strict order and a single label imply each count increments at most once per input row and fits a 16-bit unsigned integer. Combining several buffers requires widening the counters. A revision of the feature selection itself requires new counts on the new column IDs.

The pinned native compiler emitted a shared object of 21,352 bytes. Two runs reproduced the same case metadata, output digests and compiler provenance. Eight valid cases compare every byte against row lists, including a fully dense row and a maximum batch. Sixteen refusals preserve the output sentinel. The existing separate worker checked the input, guards, scratch and unused suffix. A cap of 16,384 rows does not bound latency tightly because the number of pair visits is quadratic in each row length. In the first execution all 24 cases through one isolated worker took 1.141 seconds and building took 0.251 seconds. The JSON exchange supplies independent byte-level tests and is not a serving transport. This is arithmetic qualification, with no production or reward decision.

Use the repository, toolchain and native compiler pinned by [the source loader](hia_residual_probe.py). The build uses the stock native backend on Linux x86-64.

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B hsc.py "$CHAIN" "$HEPTA" "$COMPILER" "$TMPDIR/hsc-timing.json" | cmp - hsc.json
python -B -m unittest test_hsc test_hgm test_hgm_block
~~~
