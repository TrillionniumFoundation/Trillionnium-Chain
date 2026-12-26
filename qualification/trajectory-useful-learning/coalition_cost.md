# Why removal scores do not generally add to the improvement

[Exact integer and rational implementation](coalition_cost.py) · [Basis checks and exhaustive order comparisons](test_coalition_cost.py)

Take an externally established finite set N of sources with a common initial model. For every subset S, v(S) counts successful whole requests on exactly the same consumer panel after a deterministic model update with S. Failures can be represented by their negative counts. Higher must mean better. This assumes the table entries are trustworthy. A missing counterfactual cannot be recovered just by validating an algebraic identity.

Write h(T) for the subset Möbius transform of v. Invert one coordinate at a time by adding back entries with that bit absent. Thus v(S) is the sum of h(T) for T contained in S. Put Hₖ equal to the sum of h(T) for sets of size k. Then

$$
U=v(N)-v(∅)=\sum_{k\ge1} H_k,\qquad
L=\sum_i [v(N)-v(N\setminus\{i\})]=\sum_{k\ge1} k H_k.
$$

A term survives removal of i in the difference exactly when its set contains i. Summing counts that term once per member. Consequently removal scores are budget balanced **exactly when** the sum of (k−1)Hₖ is zero. Additive effects suffice. Higher orders can also cancel. For example a two-source term of 2 plus a three-source term of −1 has zero excess.

For a uniformly random arrival order, term T first appears at the last member of T. Every member has probability 1/|T| of being last. Thus source i has mean marginal value equal to the sum of h(T)/|T| over sets containing i, and these means sum to U. The implementation also recomputes it with |S|!(|N|−1−|S|)! orders per predecessor set S. Both calculations are exact. This is the Shapley accounting convention under the chosen order distribution. It does not prove strategic resistance, independence, genuine demand or realized use.

If scores can be transferred without friction, final rewards must be nonnegative, and each i must receive at least its removal score lᵢ, any external amount s≥0 must satisfy U+s≥Σ max(0,lᵢ). Conversely the vector of these lower bounds is feasible once that inequality holds. The minimum external amount is therefore max(0,Σ max(0,lᵢ)−U). This includes covering an existing aggregate deficit before paying anyone. No group participation constraints or external transaction costs enter that calculation.

## Installation order

For several consumers define d(S) as the largest nonnegative loss relative to each consumer's own empty baseline. Put B(∅)=0. The best attainable maximum loss through all prefixes ending at S is

$$
B(S)=\min_{i\in S}\max\{d(S), B(S\setminus\{i\})\}.
$$

Every order has a last member i. Removing it yields the lower bound. Appending it to an optimum order for the predecessor attains the corresponding maximum. This does not require positive marginals. The verifier distinguishes an acceptable final subset, a sequence never below the starting baseline, and a sequence with no loss on any individual transition. For the latter, only predecessors already reachable and weakly improved for **each** consumer qualify. Selection uses the entire table and is an offline bound, not a causal online policy.

After project preflight run from this directory. Test cases are synthetic, including all single-basis terms up to six sources and 25 randomly generated three-consumer tables with all 120 orders checked independently. Inputs are limited to twelve sources to bound the verifier cost. The module issues no payments.

~~~sh
python3 -B -m unittest test_coalition_cost
~~~
