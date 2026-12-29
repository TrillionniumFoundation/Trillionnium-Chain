# Pricing a binary tree of fixed-coordinate readout summaries

This off-chain experiment minimizes application response bytes for a **fixed**
partition of observations. A leaf or intermediate summary travels to a fresh
parent once. The final root stays local. Every edge uses the current 16 KiB
single-request Cell transport, the 16-byte family `fixed-qr-readout` and
separate layout identities for the two experiments. No shared chunks, prior
cache, retries, failed attempts or colocated edges enter the model. With chunk
reuse the result is a budget for cold independent edges and can select a
different tree from a cache-aware planner. Request headers, lower layers, RTT,
publication, disk, numerical work, evaluation and authority are outside the
objective. Depth bounds count merges along a path, without a latency claim.

Run from this directory on Python 3.10 or later. No extra packages are used.

```sh
python3 -B -m unittest -v
python3 -B planner.py --full 5 37 49 65 160 932 6246
python3 -B planner.py --full --depth 3 5 37 49 65 160 932 6246
python3 -B planner.py 5 37 49 65 160 932 6246
```

The CLI assigns consecutive IDs. Pass a sequence of disjoint nonempty row
sequences to `optimize` for interleaved data. Leaves in the output are
zero-based input indices. The exhaustive subset model allows up to 11 leaves.
Use `--ordered` for up to 128 leaves, restricting the in-order traversal to
the given order. Inputs are bounded to 2^20 unique nonnegative int64 rows.
The native transport's own limits must be checked separately.

## Why the objective is computable from row identity

For n rows, let m = min(n,49) and z = m(m-1)/2. The experimental full frame
is a 64-byte little-endian header `<8sIIII32sd` holding magic `TRIALQR1`,
n, m, d=49, v=10, a 32-byte coordinate label and the squared residual.
It is followed by n sorted, distinct int64 IDs, m by d binary64 R and m by v
binary64 projected targets in row-major order. Only finite matrices with
structural zeros below the diagonal are eligible. This describes a frame
contract. The codec cannot establish provenance or the truth of a fit.

The packed experiment uses magic `STUDYQR2`, followed by the same header
fields and one little-endian uint32. Zero selects the literal row table.
Otherwise this word counts maximal (start, length) int64 pairs, selected
only for a strict size reduction. The next ceil(z/8) bytes contain one
sign bit per lower entry in row-major, low-bit-first order. Unused bits
are zero. Upper rows, including the diagonal, and all targets follow.
Every omitted word was either positive or negative zero. Its bit and its
position reconstruct it uniquely. The residual and retained words are copied
as bytes. Decode re-encodes to check the form. Validate actual membership and
the coordinate label against the expected subtree before use.

If r is the number of runs, full length is 64 + 8(n + 59m). Packed length is
68 + min(8n,16r) + ceil(z/8) + 8(59m - z). For each pair of consecutive IDs
in the union one run boundary disappears, so r equals n minus the number of
included adjacencies. Counting each pair by its endpoint shard mask handles
both adjacent IDs in one shard and IDs that only become adjacent after a merge.

A length L incurs c = ceil(L/16384) chunks, c+1 connections and
L + 238 + 45c response bytes. The fixed contribution is 5 framing bytes,
16 family bytes, five 32-byte identifiers, 48 other manifest bytes and
one 9-byte response header. Each chunk adds a 36-byte descriptor and its
own 9-byte header. Reconcile this budget with
[actual cache accounting](../../../scripts/fetch_cell_batch.py) on a real run.

## Optimality and limits

For one leaf the internal cost is zero. For each feasible unordered split
of S into A and B, sum their optimal internal costs at remaining depth minus
one and both edge prices. The new depth is one plus the larger child depth.
Minimize responses, then connections, then depth. Retain the first split on
ties. Every full binary tree induces exactly one such split up to reflection.
Edge prices depend only on child membership. Replacing a subtree with an
optimum under its budget cannot increase any earlier objective or break the
depth budget. Induction on leaf count proves the recurrence. Ordered mode uses
the same proof over interval cuts. Without a binding depth cap the number of
split comparisons is O(3^k) for k leaves or O(k^3) in ordered mode. A depth
cap can add up to k distinct budgets per group. The tests independently
enumerate permutations and parenthesizations and use real serialized lengths.

For contiguous shards of at least 49 rows every ordered packed edge is
13,951 bytes and a 14,234-byte response. Any other arrangement has at least
one run on every edge. The ordered solution therefore attains the global
byte lower bound of (2k-2) times 14,234 here. A different layout, loss,
rank-dependent compression, dynamic partition or content reuse needs a fresh
argument. Equal byte budgets do not imply equal floating-point merge order.

These formats do not replace any signed domain, on-chain schema, training
receipt or runtime. These helpers authorize no adoption, credit or settlement.
