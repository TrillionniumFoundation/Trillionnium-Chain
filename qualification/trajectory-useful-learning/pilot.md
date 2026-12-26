# Spend 128 direct labels first, then test whether a proxy earns its keep

[Two-stage certificate](randomized_audit.md) · [controller](pilot.py) · [bounds](pilot.json). Same five reporters, one optional deletion, binary terminal task and thresholds. The additional checks reduce the proved **expected** bill. Worst-case label count remains 133,340. No source, permission, payment or production setting changes.

## Rules

* Obtain 128 direct outcomes from each reporter. If all twelve orientation tests have frozen, finish.
* Otherwise offer up to 199,249 proxies per reporter in blocks of 8,192 with a shorter last block. Commit X and W before a fresh audit draw with probability 1/64. Reuse audited X for the clean product. At each synchronized check, aggregate counts for every view and freeze independently as before. Stop when all tests are settled.
* If any reporter accumulates at least the published number of audited disagreements at that stamp, switch to clean labels. Also switch if another block could exceed any remaining paid budget, or the proxy horizon ends. A switch never decides a direction. Do not discard adverse observations.
* Fill clean counts in stages at 1,024, 4,096, 8,192, 16,384 and 26,668, always advancing to the first target strictly above the smallest reporter count. A reporter already beyond the target contributes no new observations. Close remaining unresolved directions at the last target. The direct baseline takes exactly these steps after the same pilot, skipping proxies.

All skipping decisions precede the next observed outcome. The supermartingale bounds apply at each checkpoint without a new union cost. The earlier clean potential continuation keeps precisely the same cap and terminal guarantees. A synchronized panel must keep the requisite clean records even when represented by several different views. Each deletion is a decision on retained counts at the published checks. It does not erase the influence of prior participation on scheduling.

## Expected bill

For either true strong orientation assume the conditional proxy-error probability is at most 0.004 at every step. All bounds below condition on the past, including the pilot. At a stamp n on the hypothetical uninterrupted proxy stream use the earlier inverse moments to bound a missed strong enable and a missed close of the opposite orientation. Sum these bounds and multiply by six. Clip to one and take the running minimum. Reaching the next block requires at least one such failure at **each** earlier stamp because a settled direction never reopens. Thus the sum of block lengths times their reach bounds, multiplied by five, bounds expected proxy observations. Divide by 64 for expected audited observations from these blocks, since each block is requested before its coins are drawn.

A switch to direct labels adds at most 133,340 labels. Its probability is bounded by the final reach bound plus two exceptional events.

1. Disagreement. At each trial the probability of an audited mismatch is at most 0.004/64. For count D after n, conditional iteration gives E[2^D] ≤ exp(0.004 n/64). Round the rejection count up so each reporter and each stamp consumes at most 10⁻⁶/(5×25) risk. The grid starts at 28 and ends at 45.
2. Capacity. A switch for lack of space requires that the hypothetical audit total by the horizon is at least 26,668−128−8,192 on some reporter. Bounding the base-two moment by exp(199249/64) gives a union probability below 10⁻⁶.

The [rounded certificate](pilot.json) bounds expected total clean labels by 10,141, with at most 605,907 expected proxy observations. The strong guarantee on errors still applies when the proxy-error condition fails, but these reduced costs need not. At p=1/2, the pilot alone gives a bound on a missed close by the same inverse moment, with clean probabilities (1/2,1/2). A union over twelve tests gives at most 12/10¹⁵ probability of continuing. Hence the rounded expectations are at most 641 clean and one proxy observation even for arbitrary proxy error. The exponential routine uses the positive terms through degree 64 in the reciprocal series and an outward bound past 40.

After preflight, run these commands in this directory.

~~~sh
python3 -B pilot.py | cmp - pilot.json
python3 -B -m unittest test_pilot test_randomized_audit
~~~

The disagreement threshold is independent of the decision threshold. An early test fixture with 28 mismatches caused fallback but did not yet freeze the five views containing the reporter. The retained case uses 48 to test both transitions. This is an offline finite controller. It never checks whether a provider really made the promised independent draws.
