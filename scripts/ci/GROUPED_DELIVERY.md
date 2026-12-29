# Equal-size striped delivery

The scheduler uses one distinct share role per lane. Pass the same block length for every transmitted share. The input masks describe currently reachable providers after cached share identities have been removed. Each demand is the number of additional distinct shares needed in that stripe. Delivery uses independent concurrent lanes. Every active lane pays its startup and control overhead once. An unavailable assignment returns None.

For a deadline T, the maximum number of shares on lane j is the largest nonnegative k satisfying

```
delay[j] + ceil((k * share_bytes + control_bytes) * 1e9 / bytes_per_second[j]) <= T
```

An unused lane incurs zero cost. The planner groups identical (mask, demand) pairs. A group of m stripes requiring q shares contributes m*q units from the source and capacity m to each usable lane. Lane sink capacities use the deadline formula. Every valid assignment induces an integral flow. To unpack a full integral flow, lay out each lane's units consecutively on a circular list of m stripe indices. At most m consecutive units belong to a given lane, so no stripe receives that lane twice. Exactly q full rotations allocate q different shares to each stripe. Feasibility is monotone. Integer bisection gives the earliest finish time.

`grouped_delivery.schedule` optimizes the finish time. `minimize_roles.minimize_roles` preserves it while minimizing charged lanes. This second priority matters when several assignments have equal duration. The second pass enumerates only smaller candidate supports up to the baseline lane count. A finite budget limits candidate masks examined. Check the returned certification flag. When the budget is exhausted the original time-optimal answer is returned and the second objective remains unproven. Unrestricted enumeration can be exponential.

```sh
python3 -ISBO scripts/ci/test_grouped_delivery.py
```

The functions only produce offline plans. They do not open network connections, choose a coding scheme, authorize a provider, estimate availability or change protocol parameters. Cases where share sizes differ require a separate planner. No deployment or performance measurement is implied.
