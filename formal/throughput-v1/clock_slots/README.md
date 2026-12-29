# Integer slots with shared content

This small offline planner gives a reference optimum for a frozen service menu. It assigns at most H equal-duration slots. Each slot is either idle or dedicated to a single mode. A mode's charge depends only on its final count. This is appropriate for constant rates with a semigroup property and terminal-only scoring. Joint state feedback, input-conditioned rates, sequential switching cost and order-sensitive outputs require a different model. Logical service units do not measure compute time.

## Content contract

Freeze the ordered modes and the complete content sets they require at the selected version. Include transitive dependencies, configuration and compatible runtime artifacts. Mark only verified local hits as zero. Use a positive missing length for each other distinct object. A missing length entry fails the call. The caller must establish the closure, its availability and its right to use it separately. Changing the version or losing a local hit requires recomputation. Bytes in this model are unique missing payload bytes. Wire overhead, parallel delivery time, retries, memory and per-provider capacity are outside this budget.

## Optimality of [allocate](schedule.py)

For integer charges Cᵢ(k) with nondecreasing first differences, minimize

    sum_i C_i(k_i) + byte_price * bytes(union of active content sets)

with kᵢ ≥ 0, sum kᵢ ≤ H and missing bytes at most the cap. The empty support is always feasible. Condition on each exact support of at most H modes. The union cost is now constant. Give each active mode its mandatory first slot. Each further slot takes the next increment in a sorted list. Merging the lists in increasing order picks a prefix in each and the smallest possible sum for any fixed number of additional slots. Stop at the first nonnegative increment or when the budget is exhausted. Ties at the margin go to the highest mode index first, minimizing counts lexicographically. Comparing all supports then gives the global minimum, including the declared tie order. With m modes and L input content references, time is O(mH + 2^m (L + m + H log(m+1))). The reference accepts at most 12 modes.

## Calibration and rounding

[Hepta's four-mode constant-rate example](https://github.com/TrillionniumFoundation/hepta-private-ci/blob/b46b15eb8009597e4dda0f06fd6603537869bed5/experiments/multimodal_output_portfolio/joint_clock_hcsn_20261228/THEORY_ZH.md) uses K = 55/144, a = 51/160 and z = exp(−a/4). The mean terminal contribution per mode is g(q) = K²(exp(−aq) − z)²/4 with service charge pq. Write u = exp(−aq). Then g″ = K²a² u(2u−z)/2 is positive for q in [0,1] and bounded above by M = K²a²(2−z)/2. For 0 ≤ p ≤ K²a(1−z)/2, each continuous optimum has derivative zero and lies in [0,1/4]. The four coordinates fit the budget.

With no binding content cap or byte price, round each optimum down to a multiple of 1/H. This is feasible. Taylor's theorem bounds its total cost increase by 2M/H². Rounding four exact table entries to a lattice of spacing 1/S contributes at most 2/S for a fixed vector. Comparing two vectors gives an additional 4/S, provided the rounded curves pass the convexity check. Thus the integer optimum evaluated at true charges is at most 2M/H² + 4/S above the continuous minimum. This is an analytic bound for exact rounding. The implementation uses 60 decimal digits and S = 10²⁷. Its numerical checks are finite observations, not certified interval arithmetic.

## Reproduction

Run in this directory with Python 3.11 or later and assertions enabled.

    python3 -B -m unittest -v test_schedule
    python3 -B compare.py

The [tests](test_schedule.py) include 800 seeded instances covering 99,800 feasible slot vectors before filtering by bytes. [The comparison](compare.py) checks 401 evenly spaced prices including both endpoints at each of ten horizons. At H = 1 all 401 prefer idle when full slots are indivisible. At H = 4 and zero price the equal-share terminal state is attained. At H = 16 and H = 64 the maximum observed gaps are about 1.512e−5 and 9.579e−7. These comparisons add an idle option to the indivisible policy. They make no claim about the best continuous feedback policy.

For illustration, four modes share eight units and each requires a further 2, 3, 5 or 8 units. At H = 16 and one quarter of the critical price, a ten-unit cap allows one cold mode. With the shared content and the first private component already verified, three modes run and only eight new units are needed. These are constructed sizes. There is no assertion that a production model can omit other weights or that service reduces a real task loss. This planner has no consensus, admission, reward or runtime authority.
