# Is there a single omission set supporting the edit?

This companion to the [comparison under missing orders](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/251372722f04c186dfa60707a779b1df952bae07/qualification/cell-routing-20261226/EDIT_GAME.md) lets the omitted orders be chosen first. All methods and all loss coordinates must then use exactly the same retained rows. A single price vector applies throughout. Rejection excludes even a weak tie with all comparators. Acceptance requires one strictly positive integer vector that makes the edit strictly cheaper than each comparator. The algorithm can also return unresolved.

Take two differences of loss totals on the retained rows, R = edit minus ridge and N = edit minus never. When R0 < 0 < N0, no price supported on axis zero alone can favor the edit over never. For any nonnegative price favoring the edit weakly over both, multiply its two gap inequalities by N0 and −R0 respectively and add. This gives

$$
\sum_{j=1,2} p_j (R_j N_0-R_0 N_j) \le 0.
$$

Strict positivity of both determinants therefore excludes all nonzero prices. To prove this simultaneously over any deletion of at most k rows, use the following integer certificate. For axis j let v=(R0,Rj,N0,Nj), D(v)=bc−ad in coordinate order (a,b,c,d). Let T be the sum of all rows and P(v,w)=D(v+w)−D(v)−D(w). For any omitted index set S,

$$
2[D(T)-D(T-\sum_{i\in S} v_i)]
=\sum_{i\in S}\left(2P(v_i,T)-2D(v_i)-\sum_{h\in S\setminus\{i\}}P(v_i,v_h)\right).
$$

For each row, upper bound the final term by summing up to k−1 largest positive values of −P with other rows. Sum up to k largest positive bounds across rows and divide by two, rounding down because D is integral. The result bounds every possible decline. Bound R0 and N0 separately by direct sorting. No independence across rows is needed.

At the first inconclusive size the program tries the high-impact rows, solves for a ratio on the first two axes, then adds a positive third price by scaling. All four strict gaps are verified directly. A failed search or a negative lower bound alone establishes nothing. An exact first size requires positive exclusion certificates below it and an explicit witness of that size. This is a sensitivity calculation. It must not be used to drop unfavorable evaluations or trigger settlement.

Run from this directory after the repository preflight. COUNTS is a user-supplied aggregate with columns and methods defined in [the reader](common_omission.py). Supply the maximum number of omissions as the last argument. Only synthetic rows are included in the tests.

~~~sh
python -B -m unittest test_common_omission
python -B common_omission.py "$COUNTS" 6
~~~
