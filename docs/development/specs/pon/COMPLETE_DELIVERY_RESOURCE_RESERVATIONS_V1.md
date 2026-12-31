# Complete delivery with explicit resource reservations

## Contract

This continues the [complete-delivery service bound](COMPLETE_DELIVERY_SERVICE_BOUND_V1.md).
A dependency graph can place two stages in parallel even when both require
the same CPU. The new reference supplies an explicit order of all users of
each exclusive resource. It does not reserve hardware or change native admission.

Let G=(V,E) be the complete declared DAG with target t, every vertex reaching
t. Retain the earlier residence bound and all its service and clock premises:

\[
d_i(N)=[B_i+(q_i+1)(a_i+b_iN)]/v_i.
\]

Each stage declares resources R_i. For each used resource r, the owner supplies
a permutation pi_r of exactly its users. Different names must denote
independently reservable capacity. Renaming one CPU twice creates no capacity.
Stages requiring several slots need them together; divisible or changing
supply needs its own model.

Each reservation covers the whole residence after augmented predecessors
finish. Other declared stages sharing a slot cannot execute in that interval.
External queue work and preemption must already fit q_i and B_i, and those
commitments must remain valid under this discipline. Isolated-stage timings
do not establish that premise. The order is fixed before admission.

## Construction and theorem

Add edge i -> j for each consecutive pair in every pi_r, forming G_R. Reject
missing, extra or duplicate users, missing or duplicate orders, and cycles.
CPU order a,b and disk order b,a are inconsistent when both stages need both
resources, even though each resource's order alone is a valid permutation.

For accepted G_R define, with empty maximum zero,

\[
F_i=d_i+\max_{j\in\operatorname{pred}_{G_R}(i)}F_j,
\qquad S_i=F_i-d_i.
\]

**Theorem.** The intervals [S_i,F_i) form a feasible reservation schedule for
the declared resources under the contract. Actual delivery respecting G_R
and each residence commitment completes no later than F_t.

**Proof.** A topological order exists. The recurrence gives F_i <= S_j on
every edge i -> j. Each complete resource permutation forms a chain; its
users' intervals are pairwise disjoint. The same inequalities enforce all
original dependencies and simultaneous multiple-slot reservations. For actual
completion C_i, induction gives C_i <= d_i + max C_j <= d_i + max F_j = F_i;
the root case is C_i <= d_i. Thus F_t is an upper bound, not an assertion
that actual latency equals the reserved budget. QED.

The earliest all-worst-duration schedule attains these F_i. Shorter durations
under the same orders cannot finish later. Extra stalls need coverage in the
original residence budgets. A changed order requires another admissible plan
that preserves already-incurred costs and obligations.

With fixed orders each d_i(N) stays affine and nondecreasing. F_t(N) is the
maximum of affine nondecreasing path budgets in G_R. Exact binary search
therefore still finds the largest admissible integer state, recomputing all
resource-augmented paths. This algorithm does not optimize resource orders.

## Omitted-contention example

The following inputs are synthetic, with q=B=0 and v=1:

| Stage | Data predecessors | Budget | Resource |
| --- | --- | --- | --- |
| fetch | none | 10 | network |
| verify | fetch | 5+N | CPU |
| state | fetch | 5+2N | CPU |
| select | verify, state | 1 | CPU |

Ignoring shared CPU gives 16+2N. CPU order verify,state,select gives 21+3N.
Deadline 100 admits N=42 in the former calculation and N=26 in the reserved
plan. At N=42 the latter budget is 147. These demonstrate omitted contention;
they are not measured production capacities or latencies.

## Executed checks and native connection

`scripts/complete_delivery_reservations.py` implements the reference.
`scripts/check_complete_delivery_reservations.py` uses original dependencies
and actual per-resource FIFO lists, starting jobs only when their parents
finish and all required slots are free with that job first in each FIFO.
Slots stay held until completion. This independent event simulator never
constructs G_R or computes a longest path.

It covers all eight forward-edge DAG choices on three work stages plus a
final join, all 64 CPU/disk/both/neither assignments, and every permutation
of each resource's actual users. The first run passed these controls:

| Control | Count |
| --- | ---: |
| Complete resource orderings | 2048 |
| Feasible orderings | 856 |
| Independently deadlocked cyclic orderings refused | 1192 |
| All-worst-duration event runs at three states | 2568 |
| Independently shortened-duration event runs | 20544 |
| State values compared with event-based admission | 9416 |
| Exact fractional-clock reservation-window checks | 856 |
| Malformed, omitted, duplicate or forged input controls | 23 |

The proof supplies the general result; finite runs check implementation.
The scripts bound input to 128 stages and 128 slots and require explicit
empty resource tuples. They reject stages outside the declared target closure.
Checking that declaration cannot prove it covers all real work.

Native instantiation requires actual owners for the complete stage/resource
roster, admitted state and growth limit, enforceable order, and covered queue,
service, pause and clock bounds. One trace can check that run's realized order
and cost. Its maximum alone does not establish those bounds for future runs.
No execution, authorization, settlement or activation authority is granted;
the PoN unknown-parameter and proof-obligation ledger remains unchanged.
