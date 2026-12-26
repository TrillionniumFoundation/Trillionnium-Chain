# Measured price of skipping synchronized checks

[Plan frozen before the seed](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/4eef3382a569b386117039be413a4e21210893d4) · [single draw](priced_seed.txt) · [five computational shards](priced_shards.json) · [combined records](priced_totals.json) · [proof and controller](priced_checks.md)

**The grid minimizing the upper estimate cost more on the strong simulations.** At 250 label units per synchronization and 0.01 per proxy, putting one check back at 73,728 per reporter reduced the mean bill relative to dense. That adjustment used observations from the earlier study. These are new paired draws for the same conditions. No independent user or external deployment is implied.

Each row covers 640 panels. Columns are ordered dense, minimum upper estimate, then the latter with one middle check. The last column gives the numbers of pairs where the middle schedule cost less or more than dense. The remainder tied. A bad panel has at least one incorrect retained decision in the simulation.

|Condition|Dense bill|Bound bill|Middle bill|Rounds|Bad panels|Middle less / more|
|---|---:|---:|---:|---|---|---|
|Positive|13,384.45|15,170.15|12,985.38|10.62 / 3.10 / 3.56|0 / 0 / 0|389 / 251|
|Reversed|13,631.83|15,184.43|13,242.65|10.80 / 3.11 / 3.62|0 / 0 / 0|375 / 265|
|Inflated boundary|12,575.90|15,062.60|12,567.43|9.99 / 3.02 / 3.40|0 / 0 / 0|306 / 334|
|Fair|890|890|890|1 / 1 / 1|0 / 0 / 0|0 / 0|
|Opposite|94,311.68|94,311.68|94,311.68|6.20 / 6.20 / 6.20|2 / 2 / 2|0 / 0|
|Constant|96,035.21|99,334.59|97,364.59|7.24 / 6.20 / 6.19|2 / 1 / 5|90 / 547|
|Shift|99,063.55|100,195.69|98,411.18|10.24 / 6.22 / 6.22|3 / 4 / 5|91 / 549|
|Invalid audit|—|—|—|5.92 / 3.00 / 3.00|640 / 640 / 640|—|

For positive trials the dense schedule used 6,791.98 paid labels and 393,856 proxies on average. The largest gap delayed the next early stop to 106,496 proxies per reporter, taking 9,026.30 labels and 536,768 proxies. The middle arm used 7,625.28 and 447,104. The mean break-even synchronization fee against dense was 487.747 for the largest gap and 193.470 for the middle arm. These are prices for this sample, not performance guarantees.

The shifted case illustrates a limitation of mean savings. Middle cost more in 549 panels although it saved 652.37 on average. It also changed the decision vector in four panels. Delaying a disagreement check at constant proxy quality took the proxy mean from 82,752 to 367,104. A complete failure of the independent terminal audit invalidated every panel in all three arms.

Each of the 5,120 paired panels uses one potential proxy stream shared across the three arms. The rare within-block cap guard did not abort the experiment. Each shard was replayed on another machine with the same Python version. The entire corresponding records matched. Reruns add no trials. Labels and fees are simulated units. There was no live payment, and the number of barriers does not measure network latency.

After preflight, from this directory use Python 3.14.4 for shards 0, 2 and 3 and 3.12.3 for 1 and 4.

~~~sh
python3 -B priced_summary.py | cmp - priced_totals.json
python3 -B -m unittest test_priced_summary test_priced_trials test_priced_checks test_pilot test_pilot_summary test_randomized_audit
for i in 0 2 3; do python3.14 -B priced_summary.py "$i"; done
for i in 1 4; do python3.12 -B priced_summary.py "$i"; done
~~~
