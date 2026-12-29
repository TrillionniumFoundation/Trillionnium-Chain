# Resume a complementary P-mode file

This standard-library helper takes already approved output records from the
`trnm-data-availability` example `piece_ledger`. It has no I/O. The caller
still verifies whole pieces at target positions, manifests, pins and exports
using the native reader. Run `python3 -ISBO test_piece_resume.py` in this
directory.

```python
from piece_resume import plan, reconcile

before = plan(version_row, checked_indices)
# Supply before.queues to the three striped sources in peer order.
# Read an independent, closed-store snapshot using the same approved header.
next_read = plan(version_row, reopened_indices)
added_bytes = reconcile(before, successful_put_indices, next_read)
# After independent full materialization and byte equality:
complete = plan(version_row, reopened_indices, number=1, export=export_row)
```

Indices are zero based within a single member. The export ordinal is one
based. Derive checked indices separately for each target even when content
overlaps. A closed epoch assumes a single writer, distinct leaves in the
file, no eviction and no concurrent imports. A change of version requires a
new plan. A receipt for a successful put is not itself a readback.
`fetch` means the plan contains missing positions. `check_export` requires
independent full readback. Only `exported` carries the matching export
receipt. No state activates a release.

The three queues preserve ascending source order. `wire` has the visit
record's order of sent bytes, received bytes, message count and request
count. Fully retained members use zero peers. `batches` gives a feasible
optional ordering with a commit barrier between steps, one request per
active source per step and at most two 16 KiB pieces in flight or pending.
The actual receiver may interleave these queues asynchronously. This
ordering does not establish a time bound.

If the queue lengths sum to N and their maximum is M, the fewest such
steps is max(M, ceil(N/2)). Both terms are necessary. At each step choose
the two longest nonempty queues, or the only remaining queue. For a bound
T, any queue of length T must be chosen since there can be at most two,
and the remaining total is at most 2(T-1). A single remaining queue also
fits by induction. This is a minimum over barrier steps for one file only,
with no contention or deadline model. It does not count real round trips.
