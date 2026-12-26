# Which joint routing counts identify expected useful work?

For a fixed finite branching circuit and a known whole-session score at each possible pruning, the exact answer is the largest number of maximal nodes in any nonzero coefficient below. This includes scores with negative terms for fees. It applies when the routing lottery is chosen independently of the session. It does not authenticate work, prove consumption, expose unobserved counterfactual outcomes or authorize rewards.

A policy is an ancestor-closed subset T of internal nodes to expand. A counter for a set A reports how often all nodes of A are selected **in the same policy**. Such a counter includes all implied ancestors, so use only incomparable nodes. These are policy choices, not the set of branches visited by a single input. For an actual empirical collection of policies, the same identities give the average of the specified score over that collection.

## Necessary and sufficient order

For each possible expansion set U let L(U) be its maximal members. Write

$$
c_U=\sum_{B\subseteq L(U)}(-1)^{|B|} f(U\setminus B).
$$

The columns indexed by U are the indicators of U being a subset of T. They form a square triangular matrix with unit diagonal when sets are ordered by size. Containment is equivalent to containment of L(U). Substitution of any column indexed by V into the formula gives zero unless V is contained in U. In that case the alternating sum cancels unless V includes all maximal elements of U, which forces V=U. Thus the formula inverts the matrix. In particular,

$$
E[f(T)]=\sum_U c_U P(L(U)\subseteq T).
$$

This proves sufficiency. For any nonzero coefficient with k positive maximal elements, choose uniformly from the even deletions B of those elements or uniformly from the odd deletions. A query involving fewer than k nodes misses at least one of the maximal nodes. Toggling its deletion preserves the query and exchanges the two laws. All lower orders coincide, yet the two scores differ by exactly $c_U/2^{k-1}$. This proves necessity even for nonlinear decoders or adaptive choices of lower-order aggregate queries. It also proves that **each** nonconstant nonzero column is necessary if the only extra information permitted is any other conjunction counter. Indeed the same toggle works for larger conjunctions unless they are impossible within U or include all of L(U). In the latter case any feasible such query has the same ancestor closure U.

A constant score needs no query. If the legal support of the lottery is restricted, linear dependencies can change this answer. Directly measuring the selected policy's terminal outcome is another observation model. The bound is on recovering a known objective from counters, not on all possible messages.

## Finite check

A mask marks bad stops. A trial succeeds exactly when none of the frontier nodes are marked. In a complete tree of depth four, mark nodes 8 through 15. Fix all earlier expansions and mix over deletions from these eight. All counters up to order seven match, while the successful fraction differs by 1/128. There are 677 possible prunings. Including the constant, the dimensions added at successive orders are 1, 15, 71, 166, 207, 146, 58, 12 and 1. A sparse fixed objective can use far fewer than all 676 informative counters.

[Solver](route_moments.py) · [examples](route_moments.json) · [tests](test_route_moments.py). The implementation limits input to 15 internal nodes. It checks inversion on all binary score tables for a three-node internal tree, signed scores, an irregular tree and a separate 677-entry score vector. After project preflight run here.

~~~sh
python3 -B route_moments.py | cmp - route_moments.json
python3 -B -m unittest test_route_moments
~~~
