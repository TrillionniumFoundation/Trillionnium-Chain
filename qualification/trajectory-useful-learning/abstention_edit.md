# An exact one-coordinate edit for entire action traces

[Solver](abstention_edit.py) · [Independent enumeration](test_abstention_edit.py)

Use this when a model has a fixed abstention class and a finite action vocabulary. A common bias can correct timing. It cannot change which nonzero class wins. The input is a set of complete traces with observed targets and integer logits under **fixed histories**. No other class, feature, or state is updated. This is an offline qualification calculation. It neither authorizes an update nor establishes the validity of any trace.

## Exact optimum

Let zero denote abstention. For a score vector, choose the smallest index j among the largest nonzero scores, and write g = score[j] − score[0]. After adding an integer b to score[0], ties favor the smallest label. Thus the decision is zero exactly at b ≥ g and j otherwise. Clip all sets to the integer interval [−L,L].

* A zero target yields [g,L].
* A nonzero target equal to j yields [−L,g−1].
* Any other target yields the empty set.

A trace is exactly right if and only if b lies in the intersection of its position intervals. This is either empty or [a,d]. Empty intersections include traces with correct nonzero winners but incompatible abstention requirements. For example, a required abstention at gap 3 and a required action at gap 3 cannot both be correct. This also shows why more correct positions can coexist with fewer complete traces.

For each nonempty [a,d] emit +1 at a and −1 at d+1. Add events at identical coordinates before evaluating coverage. The inclusive prefix sum at t is the number of traces whose left endpoint has arrived less those whose right endpoint has passed. Thus it equals the count correct at t, including both endpoints. Between consecutive cuts the count is constant. Sentinel cuts −L and L+1 ensure there is always at least one segment, even when all traces fail. Project zero onto each segment, choose maximum coverage, then minimum absolute offset, then smaller signed value. This returns the stated optimum, including when L is zero. Repeating with point intervals yields the independent accuracy optimum. The two objectives do not have to select the same offset.

For N positions and M distinct cuts, construction is linear in the number of scores and the sweep uses O(M log M) comparisons and O(M) counters. No derivative is taken. These costs exclude generating logits and verifying provenance. In the worst case the event list can itself be linear in the sample size.

## Merging, withdrawal and limits

For disjoint batches of **whole** traces scored by the same model and vocabulary, addition of signed event maps produces exactly the centralized sweep. Intersect intervals before merging if a single trace spans batches. Summing local optimizers, splitting a trace into separate votes, or dropping negative counters invalidates this argument. If a retained event map belongs to a removed batch, subtracting it once is sufficient for this bias only, provided all remaining scores are unchanged. A change in the underlying representation or in any retained score requires new events. This reference does not authenticate senders, detect duplicate batches, or enforce model identity. Width and domain checks alone do not suffice. Individual events can reveal score gaps.

The sum of per-trace feasibility flags bounds what even an oracle choosing a different b per trace can obtain in this class. The population maximum under one b can be strictly smaller. Optimizing on a test panel gives a retrospective ceiling only. If edited decisions change future observations or tool results, the fixed-history proof is no longer a proof for that rollout.

## Reproduction

From the repository root on the research branch run the project preflight and the local tests.

~~~sh
bash scripts/project-preflight.sh
cd qualification/trajectory-useful-learning
python -B -m unittest test_abstention_edit test_coalition_cost
~~~

The direct comparator builds full perturbed vectors, resolves ties by first occurrence and tries all allowed offsets. Its exhaustive family uses three labels, three values per score, ordered pairs of 81 possible labeled vectors, and four domains. That checks both optima on 26,244 samples, plus separate union, endpoint and invalid-input cases.
