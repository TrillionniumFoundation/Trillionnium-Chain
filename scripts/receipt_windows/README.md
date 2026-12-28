# Readiness windows for a finite receipt trace

Use one Sample for each measured call. The client supplies inclusive outer bounds
around remote work. The worker supplies monotone start and ready readings. Keep
one continuous clock epoch per worker and call ready_bounds separately on each.
Use integer nanoseconds. An observer reading with one millisecond uncertainty
needs a bracket widened by one millisecond on each affected side.

## Contract and proof

Let t_i be successive sorted readings on one worker, with client times x_i.
Assume elapsed time on the client axis is between (1−p) and (1+p) times each
worker elapsed time, p = ppm / 1,000,000. The initial offset is unrestricted.
This permits time-varying drift within the stated bounds. It does not establish
that any particular machine satisfies them. Reboot, clock steps or suspend may
require separate epochs. Even a consistent envelope cannot certify the clocks.

Write [l_i,u_i] for the resulting admissible increment and [a_i,b_i] for the
client bracket. The forward reachable set at i is the intersection of [a_i,b_i]
and [L_(i-1)+l_i, U_(i-1)+u_i]. This follows by induction because the sum of
two closed intervals is their endpoint-wise sum. The reverse pass intersects
the preceding interval with [L_i−u_i,U_i−l_i]. Every surviving value now has
a feasible prefix and a feasible suffix meeting at that value. Empty sets
are inconsistent. The check is equivalent if empty intersections are retained
as inverted bounds until the final pass. An inverted prefix cannot become
nonempty through further intersections at that same index.

For every adjacent pair the final lower endpoints obey both increment bounds.
In particular L_(i-1) ≥ L_i−u_i by backward propagation and L_(i-1) ≤ L_i−l_i
by forward propagation and the inequality l_i ≤ u_i. The analogous inequalities
hold for the upper endpoints. Thus the two endpoint vectors themselves are
feasible, including equal readings. The k-th order statistic is monotone in
each coordinate. Taking the k-th smallest lower and upper times gives tight
extrema over the continuous model before rounding when the separate clocks
can be assigned independently. After rounding, bounds are conservative within
one nanosecond at each end. Additional inter-worker causal constraints may
narrow the interval. Do not subtract two marginal extremes and claim tightness
for a correlated difference.

Sorting 2n observations costs O(n log n) time and O(n) space. A point with
unknown elapsed-rate contract should retain its original observation bracket.
The two-endpoint extremum argument applies only to the stated difference model.
No membership, independent operation, physical transfer delay, service-level
guarantee, finality or participation credit is implied by these calculations.

## Reproduction

From the directory of this text run both commands below with Python 3.10+.

```sh
python3 -B -m unittest -v test_ready_windows
python3 -BO -m unittest -v test_ready_windows
```

The finite checks cover 6,750 three-reading grids, including infeasible sets,
and 3,000 order-statistic cases. In the first grid every bracket is integral
and both accepted increment ranges have integral endpoints. The derivation
above gives integer extrema, so independent integer enumeration suffices
for those inputs. A separate example covers outward fractional rounding.
