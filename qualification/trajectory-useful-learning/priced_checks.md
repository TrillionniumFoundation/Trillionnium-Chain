# Put a price on synchronized decisions

[Earlier pilot](pilot.md) · [controller and certificate](priced_checks.py) · [exact grid bounds](priced_checks.json). This retains the binary trial law, five reporting peers, six retained views, two observable products per direction, direct pilot, thresholds and per-peer paid cap. Accuracy still requires truthful counts, fresh outcomes, an independently randomized audit after commitment and retention of every selected label. No production or monetary actions are taken.

## Local cap

Start with 128 direct outcomes per peer. Require a first proxy check at 8,192 per peer if still undecided. Publish all later checkpoints before the experiment. Each reporter stops its own collection **as soon as** its cumulative paid count reaches 26,668, including the pilot. When the others meet the requested checkpoint, use the true prefixes including those shortened at the cap. If still unresolved and any reporter is full, finish on the usual direct-only grid, requesting zero from a full reporter. Otherwise keep the original disagreement checks at the selected checkpoints. Every order is decided before the next block and no earlier trial can be removed. The interface rejects truncated reports below the local cap. Totals alone cannot prove that a reporter followed the order.

The earlier supermartingale proof uses predictable inclusion before the next trial, not equal numbers of trials. It therefore survives this local stop. Potential continuation to the clean cap preserves the 0.001 false-enable bound and 0.95 strong power. A capacity switch requires at least 26,668−128 audits by the horizon on one of five hypothetical full streams. Five times exp(199249/64 − 26540 log 2) is below 10⁻⁶. The disagreement guard still allocates the full 25-point grid and costs at most 10⁻⁶ under the conditional 0.004 disagreement bound. These two small probabilities are used only to price the strong case.

## Optimizing an upper bound

Use the earlier inverse-moment inequality for each power k/16 with k from 1 through 32. Replace every inverse power by a verified upper rational using four successive integer square roots at precision 10⁻¹⁸. Substitute those upper values before maximizing over mismatch probabilities. This gives a bound because each actual conditional moment is a nonnegative weighted sum. At a fixed n minimize the exponent over the grid before rounding the exponential outwards. These are concurrent analytic bounds on the same event. No empirical best-of-many test is being selected. Let R(n) be the sum for the two required crossings times six, clipped at one, with R(0)=1. The bound is nonincreasing. The saved table gives the numerator per 10¹⁵ and the two minimizing k values.

A requested block from i to j contributes at most

$$
R(i)\,[5(j-i)(c+1/64)+d]
$$

to expected cost, where c is the proxy price, d the synchronization fee, and one verified outcome costs one. Reaching the block requires at least one unresolved direction on a full hypothetical prefix at i. Local caps can shorten it. Conditional selection at rate 1/64 gives expected audit count equal to expected proxy count divided by 64. The pilot costs 640+d. Add at most $(R(N)+2/10^6)(133340+5d)$ for fallback. This overcharges any overlap. Relax each increasing edge in order, starting from the mandatory first check. The least upper estimate at j is the least predecessor estimate plus that edge price. The test also solves the reversed recursion. This is exact for this cost certificate and these deterministic grids. It is not a claim that the schedule minimizes actual expenditure.

At c=0.01 and d=250, the 25-check grid gives a bound of 19,901. Removing eleven checks that do not lower the rounded reach bound gives 17,151. Both have expected paid count at most 10,014 and expected proxies at most 598,466. The corresponding expected synchronization bounds are 15.612 and 4.612, including possible direct fallback. Late stopping can still miss a cheaper early crossing. A poor proxy can exhaust resources much faster with these large gaps. The clean baseline needs at most six rounds. Real latency includes transport, parallelism, waiting and processing, not just the round count.

After project preflight run in this directory.

~~~sh
python3 -B priced_checks.py | cmp - priced_checks.json
python3 -B -m unittest test_priced_checks test_pilot test_randomized_audit
~~~
