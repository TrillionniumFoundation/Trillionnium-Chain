# Bounding active delivery lanes at the earliest finish time

`bounded_roles.py` uses the adjacent `grouped_delivery.py` and the Python standard library. The code only computes offline schedules. It performs no retrieval. Use Python 3.10 or newer.

```sh
python3 -ISBO scripts/ci/test_bounded_roles.py
```

Call `bounded_roles(share, overhead, lanes, stripes, exact_limit=10)`. The byte lengths, (bytes per second, startup ns) pairs and (allowed mask, demand) pairs follow the grouped scheduler. Each lane supplies at most one share per stripe. Remove cached identities and reduce the demand before planning.

The result is `((time_ns, masks), report)`, or `(None, report)` for insufficient coverage. The first objective is the earliest possible integer finish time on independent concurrent lanes. At **that same time** the second objective is the minimum number of used lanes. The report gives a proved lower bound and the actual schedule's upper bound. Only equal bounds certify the second objective. Decreasing `exact_limit` from 10 to 0 disables the optional local subset search.

Lane count equals batch count only if all shares from each used lane in this call fit one batch. It equals provider count only with one distinct provider per lane. Uniform control bytes are charged once per active lane. Payload is fixed, so a positive uniform fee makes minimizing lanes equivalent to minimizing logical bytes at the same time. Zero fees leave total bytes unchanged. No cross-call reuse, shared bottleneck, per-piece latency, queueing or measured end-to-end speed is implied.

## Why use bounds?

In the unrestricted family, give each set a lane and each element a stripe needing one of its covering sets. Add a separate mandatory stripe on a delayed lane whose first share fixes a deadline long enough for any set to serve all of its elements. At that deadline the smallest support is one plus the minimum set cover. A general exact polynomial algorithm would therefore solve set cover. The implementation keeps the grouped scheduler's 64-lane bound.

First solve the time objective exactly. Discard zero-capacity lanes at that deadline. Positive-demand stripes with intersecting supports are combined transitively into components. Components use disjoint lanes, so their support bounds add. Use the **global** deadline everywhere. A component solved at its own earliest time may pay for extra lanes.

All lanes in a stripe with exactly as many available lanes as required are mandatory. The effective capacity of a lane is the smaller of its deadline capacity and its number of incident stripes. Count forced lanes once, give them their entire effective capacity and fill any remaining demand with the largest optional capacities. This is a lower bound, as is the largest stripe demand.

If the optional lanes can be ordered by nonincreasing effective capacity with nested, nonincreasing neighborhoods, any later selected lane can be replaced by an earlier unused lane. The replacement accepts every stripe assignment of the replaced lane. Thus a prefix is feasible whenever any support of that size is feasible. Binary search certifies this case exactly.

## General components

Let F(S) be the maximum number of shares deliverable using lanes S, allowing incomplete rows. Let Q be the total demand. For a group with m identical stripes, demand q and mask A, the grouped network has a group capacity mq and a lane-to-group capacity m. By minimization over cuts,

    F(S) = min over lane sets Y of
           sum(cap[j] for j in S outside Y) + sum_groups m * min(q, |A intersect Y|).

For fixed source-side lanes Y, each group independently chooses the smaller cut term. The first term is a sum of directed cut terms on paired membership indicators of S and Y. The second is a truncated count with decreasing increments. Both are jointly submodular. Given minimizing sets Y and Z for S and T, applying the joint inequality to their union and intersection and minimizing again gives F(S)+F(T) >= F(S union T)+F(S intersect T). Thus a lane's marginal contribution cannot increase as S grows. For nonbinding capacities the grouped sum with Y=S gives F directly. Otherwise binary search for an integral partial flow uses the existing grouped feasibility routine.

Greedy starts with the mandatory set M. At step i write R_i = Q-F(S_i), and let d_i be the greatest marginal of any remaining lane. The program evaluates candidates only while their cached upper bound could exceed the best gain. Initial upper bounds are effective capacities. Earlier marginals remain valid by diminishing returns. At selection all remaining upper bounds U_ij are at most d_i. Used lanes have bound zero. The log records [chosen lane, d_i, R_i].

For **any** feasible support O, the optional lanes of O must contribute at least R_i beyond S_i. Consequently the sum of U_ij over optional lanes in O is at least R_i. Counting the largest bounds needed to reach R_i gives a lower bound on the optional count. Do not add the greedy prefix length. Only the mandatory count may be added.

The gains are positive nonincreasing integers. Weight the inequalities by w_i = 1/d_i minus 1/d_(i-1), starting with previous reciprocal zero. All weights are nonnegative. A second lower bound is

    |M| + ceil( sum_i w_i R_i / max_j sum_i w_i U_ij ).

All weights are exact fractions. The numerator telescopes to the number of greedy steps since R_i-R_(i+1)=d_i and the final residual is zero. Each denominator candidate is at most the sum of w_i d_i, bounded by the harmonic number H(d_1). Indeed each later term (d_(i-1)-d_i)/d_(i-1) is at most the sum of reciprocal integers strictly above d_i through d_(i-1). This also gives a worst-case factor H(d_1) for the optional count. The planner keeps the original component schedule if greedy uses as many lanes or more.

An unresolved component of at most `exact_limit` optional lanes is searched by increasing size between the bounds. This is capped at 1,024 subsets per component. With k optional lanes, the greedy path checks at most k(k+1)/2 marginals and each rank uses O(log(Q+1)) flow calls. The cap is fixed, so the whole method has polynomial cost. The report counts second-stage flow calls separately from subset checks. Fewer subset checks alone do not prove a speedup.

## Synthetic checks

* In a 29-lane example one delayed mandatory lane fixes 30 ns. Sixty other stripes each need two of 28 lanes. At that time 24 lanes have capacity one and four have capacity 30. The 120 shares require at least four of those 28 lanes, and the four large lanes suffice. The complete result uses 5 lanes instead of 29, saving 192 control bytes at the same finish time.
* With 64 lanes, 21 independent pairs of stripes each have a shared lane plus a specialist per stripe. Each pair can use its shared lane alone. Counting a final mandatory lane gives 22 instead of 43 at 10 ns. This uses zero subset checks.
* The 13-lane ring illustrates a real gap in the algorithm's bounds. Stripe i needs two of the lanes i plus offsets 0, 1, 2, 5 modulo 12. A mandatory delayed lane fixes 12 ns. The baseline uses 11 lanes, and the algorithm returns 9 with bounds [7,9] and `certified=false`. The test has a separate witness using the six even lanes and the mandatory lane. Each stripe has exactly two even options and each even lane has load four. The capacity lower bound of 7 is therefore attainable. A feasible greedy result can be strictly suboptimal.
