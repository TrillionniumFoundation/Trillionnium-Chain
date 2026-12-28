# Whole members from both data lanes

This is a local reconstruction change inside the existing
[member stream](MEMBER_STREAM.md). It adds no wire format, stored state,
authorization policy, or selection step.

After checking the ordered replies and their declared lengths, the receiver
can interleave data lanes 0 and 1 by assigning two extended bytearray
slices. The new branch requires both data lanes, a zero start and a complete,
even-length member. Query order can be either (0, 1) or (1, 0). For a member
of length 2m, the value at position 2j comes from lane 0 at j, and 2j+1
from lane 1 at j for 0 <= j < m. These disjoint slices cover the output once.

Partial requests, odd sizes and pairs with a parity lane retain the original
loop. The receiver still verifies each complete member before use. The
request count, byte counters, source reads and temporary file policy are
unchanged. This optimization addresses interpreter work only. There is no
guarantee of a speedup for small messages or for transport-bound workloads.

Run the positive tests with Python 3.11 or later, using the standard library.

```sh
python3 -ISB scripts/cell_transition/test_direct_lanes.py
python3 -ISB scripts/cell_transition/test_member_stream.py
python3 -ISB scripts/cell_transition/test_paged_catalog.py
python3 -ISB scripts/cell_transition/test_readout.py
```
