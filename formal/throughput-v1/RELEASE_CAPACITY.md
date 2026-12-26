# Reserving a complete version across live suppliers

Run `python3 formal/throughput-v1/release_capacity.py` and
`python3 formal/throughput-v1/test_release_capacity.py` from a checkout containing
the original Cell input bundle. This offline calculation only proposes upload
assignments. It cannot select, authorize or install a version.

## Exact decision under fixed assumptions

A consumer has already verified a release descriptor and any local chunks.
Each missing chunk j may be served by any one peer in its nonempty live set
A(j). Each peer i needs d(i) integer ticks to upload one reserved slot, works
serially and starts immediately. Peers proceed in parallel. All slots have the
same size, including partially filled tails. There is no receiver contention,
retry, propagation delay, proof verification, startup or disk cost in this model.

For a proposed finish time t, peer i has floor(t / d(i)) slots. For each subset
S of peers let D(S) count chunks whose entire eligible set lies in S. Feasibility
is equivalent to D(S) ≤ sum of slot counts over i in S for every S.

* Necessity follows because these chunks have no other suppliers.
* For sufficiency, replace each peer with its available slot copies. For any set
  U of chunks take S to be the union of their eligible sets. Then |U| ≤ D(S)
  and the slots of S are exactly the neighbors of U. Hall's marriage theorem
  supplies a matching. Serial order within each peer realizes this assignment.

A subset sum transform computes D. Integer binary search finds the first
feasible tick. An augmenting path matcher supplies the actual owner for each
missing chunk in input order. A deficient subset at the previous tick certifies
optimality. A zero mask records the uncovered indices and blocks the plan.
An empty request means zero upload reservations. It conveys no load latency.

The cut calculation costs O(n 2^n) per tick checked and O(2^n) storage for n
peers. The matcher uses at most n levels of recursion and O(n m²) time for m
requests. The solver is capped at 12 peers and 4096 slots. Use a flow solver or
coarser scheduling for larger populations. The regression oracle enumerates
all assignments for 12,288 four-job input cases independently of the cuts.

## Replayed geometry with illustrative placements

The original bundle reader checks 44 records for the 11-member, 272,190,131-byte
release. We reuse only its geometry. The 269 one-MiB reservations include tails.
Verifying the eight base members in advance leaves three adapter files totaling
1,011,315 bytes. The scenario does not download the original weights.

Each slot has three eligible peers. Peer durations in milliseconds are
1000, 500, 250, 125, 200 and 100. The three failure domains are pairs (0,1),
(2,3) and (4,5). Clustered placement alternates peers {0,1,2} and {3,4,5}.
Spread placement cycles through all eight choices of one peer per domain.
Both layouts have the same replication count and nearly identical counts
per peer. Simulated minimum cold reservation times are in seconds.

| Layout | All online | First domain down | Second down | Third down |
| --- | ---: | ---: | ---: | ---: |
| Clustered | 19.50 | 33.75 | 45.00 | 19.50 |
| Spread | 9.00 | 10.00 | 17.00 | 19.50 |

The second-domain outage leaves the clustered odd and even chunks with
different service pools. The slower pool must serve 135 slots at 1 and 2
slots per second. At 44,999 ms it can serve only 133. A global bandwidth
sum would miss that restriction. The result depends on the specified layout
and rates. Neither layout establishes live provider independence, a WAN speedup,
an upper bound on real transfer time, or actual model use. A receiver cap,
shared bottlenecks and changing replicas require additional constraints.
