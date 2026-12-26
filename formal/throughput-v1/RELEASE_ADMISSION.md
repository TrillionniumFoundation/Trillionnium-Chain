# Reserving complete deliveries for competing receivers

This offline extension to [single-consumer planning](RELEASE_CAPACITY.md) asks
how many whole requests fit a shared response budget and a fixed service window.
It emits one explicit schedule. It does not reserve bytes in a live server,
identify a client, grant access, select a model or prove future availability.

```sh
python3 -B formal/throughput-v1/release_admission.py
python3 -B formal/throughput-v1/test_release_admission.py
```

## Model and decision

The caller supplies ordered requests, missing equal-duration units, the eligible
peers for each missing unit and an exact response-byte reservation per request
independent of peer choice. Include control and inventory bytes. A worker serves
one unit per tick. A receiver can accept one unit per tick. Metadata is charged
to the shared budget but its service time must be reserved separately. There is
no replication during the window. The output does not model retries, connection
limits, nonpreemptible sessions, link sharing, queue times, or disk latency.

The objective maximizes the number of complete requests. Among ties, use the
lexicographically earliest tuple of caller indices. The solver enumerates at
most 4096 cohorts in this order. It accepts at most 12 requests, 8 peers,
12 total workers, 4096 missing units and 4096 ticks. This is a small-instance
reference oracle. Enumeration can be expensive. The tie break does not stop a
large job from starving across windows. A deployment would need authenticated
quotas, admission deadlines, aging and a policy for the deferred set.

For any proposed cohort, the following conditions are necessary and sufficient.

1. The sum of reservations fits the response budget.
2. No receiver needs more units than the number of ticks T.
3. For every subset of peers S, the count of units restricted to S is at most
   T times the number of workers in S. The empty subset rules out missing units.

Necessity follows by counting. The [Hall argument](RELEASE_CAPACITY.md) gives
a supplier assignment under condition 3. Splitting each supplier's assignments
round-robin among its workers bounds each worker degree by T. Place one edge per
unit between that worker and its receiver. This bipartite multigraph has maximum
degree D at most T. Pad the smaller side with isolated vertices, then join spare
degrees on opposite sides by dummy edges until every degree is D. Both sides
have equal total deficits. In a positive regular bipartite graph, k vertices
send kD edges into at least k neighbors. Hall gives a perfect matching. Remove
one matching per tick until degree zero. Dropping dummy edges leaves a schedule
with the required sender and receiver constraints. The byte reservation then
covers the entire selected cohort. Searching in objective order gives an optimum.

## Example and independent checks

With four identical requests for 16 units and 263,119 response bytes each,
a 789,357-byte allowance fits exactly three. If four clients each first draw
820 bytes, three full completions would cost at least 789,357 + 820.
At most two could finish under those conditions. Reserving full requests before
starting service avoids this particular fragmentation in the model.

| Workers | Ticks | Shared allowance | Complete requests |
| ---: | ---: | ---: | ---: |
| 2 | 16 | 789357 | 2 |
| 3 | 16 | 789357 | 3 |
| 4 | 16 | 789357 | 3 |
| 4 | 16 | 1052476 | 4 |
| 2 | 24 | 789357 | 3 |

The independent oracle tries every legal receiver, worker and tick placement for
6,144 small instances. Checks also validate byte limits, missing suppliers, empty
caches and zero demand, exact reservations, receiver exclusivity, heterogeneous
eligibility and the 4096-unit endpoint. A complete reservation still needs a
live byte-verified publication and a separate application-level decision.
