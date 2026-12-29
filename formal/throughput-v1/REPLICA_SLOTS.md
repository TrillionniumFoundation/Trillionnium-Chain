# Whole-release capacity under a fixed set of offline domains

This offline study extends the [throughput observations](README.md) with a
planning question. If up to k domains are offline before a fetch starts,
how many discrete windows suffice for a complete release? Its placements
are hypothetical. The source data supply the number of jobs for each member
and the pinned release identity. No peer has been contacted. No custody,
availability, authentication, installation or production decision follows.

## Assumptions

Each job consumes one full slot, including a short tail. Use pre-reserved
equal slots or pad the budget to the worst case. The receiver admits R jobs
per tick. Each of n independent domains admits r_i jobs per tick, after any
known shared bottleneck is charged. A job can come from any one listed
holder. Domains and capacities stay fixed after the initial outage is known.
All jobs can be fetched in any order, with no per-link or precedence limits.
There is one receiver. Jobs do not include discovery, retry, repair, decode,
provenance, model loading or validation costs. A tick has no measured duration.

## Exact test and construction

Let D(S) count jobs whose entire holder set lies in S. For a budget T, require

* number of jobs at most R times T
* for every S, D(S) at most T times the sum of rates in S after discarding
  its k largest rates (or all rates if fewer than k)

Necessity follows by taking those largest domains offline. For sufficiency,
fix any outage F with at most k members. For a subset of jobs J, let U be the
union of their surviving holders. Every job of J is counted by D(U union F).
Removing F discards at most the largest k rates there, so J fits into T times
the surviving capacity of U. Hall's marriage theorem applied to the expanded
domain slots gives an integral assignment. Group jobs by assigned domain,
concatenate and stripe cyclically over T ticks. Each domain and the whole
receiver then differ by at most one job across ticks. Empty demand takes zero
ticks. Positive demand with zero surviving capacity has no feasible window.

[replica_slots.py](replica_slots.py) accumulates D by a subset sum transform,
O(jobs + n 2^n) time and O(2^n) counts, bounded to 16 domains. The independent
constructor searches for an augmenting path when a domain is full. Its
output names one eligible domain per job and the scheduler returns the
original job indices per tick. It accepts at most 65,536 jobs. Large jobs
require a separate plan, never an extrapolated whole-release pass.

## Reproduction

From this directory with the original pinned 44 observation files present:

```sh
python3 -B -m unittest -v test_replica_slots test_cell_model_metrics test_useful_task_metrics
python3 -B replica_slots_study.py
```

The [study](replica_slots_study.py) calls the existing historical reader.
The input [manifest](../../evidence/pon-throughput-20261108/cell-model/input-manifest.json)
has SHA-256 `9e3c64afcd03bb17ac8746d1146a98c78d214000ccaf71ed2aed0ea96a6a3d25`.
There are 11 members, 269 chunk positions and 272,190,131 payload bytes.
One member accounts for 257 positions. A job is a (member, ordinal) pair.
All pair policies store 538 replica slots. Triples store 807. Actual space
per domain, available throughput and real independence have not been inferred.

For masks 3,5,9,6,10,12 in that order, rotate pairs by whole member or by
chunk. The weighted policy repeats each pair as often as the product of its
two integer rates, interleaving repetitions. Triples rotate the omitted domain.
The receiver rate is 12. Each cell lists minima for 0 / 1 / 2 unavailable
domains. A dash means some outage prevents complete retrieval indefinitely.

| Placement | Rates 3,3,3,3 | Rates 1,2,4,5 |
| --- | --- | --- |
| Pair per member | 43 / 86 / — | 43 / 129 / — |
| Pair per chunk | 23 / 30 / — | 23 / 45 / — |
| Weighted pair per chunk | 23 / 30 / — | 23 / 39 / — |
| Triple per chunk | 23 / 30 / 45 | 23 / 39 / 90 |

At rates 1,2,4,5, losing the largest domain leaves 7 slots. The weighted
layout attains the lower bound ceil(269/7) = 39 here. That heuristic has
no general optimality guarantee. With two losses, three copies per job are
necessary for uncoded replication. Code reconstruction needs different
constraints. These results cannot replace a prescribed full-replica policy.

The [tests](test_replica_slots.py) independently enumerate 3,960 small cases
and check assignments and deadlines. The study verifies 70 feasible schedules
including every static outage up to each requested limit. Every finite
nonempty case also fails one tick earlier on a witness outage. For an
impossible case the positive-demand zero-capacity cut is the certificate.
The same data can occur across several scenarios.
