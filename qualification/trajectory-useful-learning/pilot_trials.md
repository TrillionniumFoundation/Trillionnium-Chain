# Pilot simulations over five computational shards

[Plan and code](https://github.com/TrillionniumFoundation/Trillionnium-Chain/commit/d89525fd9f9d1bdc5f8de375939d89bfa3f75e03) · [single seed](pilot_seed.txt) · [per-shard outputs](pilot_shards.json) · [cost totals](pilot_totals.json)

For each condition 1,280 panels each simulate five providers. Both strategies use the same 128 direct observations per provider, then separate pseudorandom continuations. Only the pilot is paired. The last two columns count panels in which **any** of the six views departed from the target, under the mixed and direct strategies respectively. Paid and proxy columns are means. One round means one synchronized collection and decision, regardless of how many labels were bought. These are simulation counts, not measurements of real network delays.

|Condition|Paid|Direct-only|Proxies|Mixed / direct rounds|Bad mixed|Bad direct|
|---|---:|---:|---:|---:|---:|---:|
|Positive|6,838.68|91,726.75|396,448|10.68 / 5.19|0|4|
|Reverse|6,816.47|92,129.84|395,360|10.65 / 5.19|0|4|
|Inflated at the boundary|6,315.81|133,340|363,232|9.87 / 6|0|0|
|Fair|640|640|0|1 / 1|0|0|
|Opposite|93,027.22|92,305.50|40,960|6.21 / 5.20|5|9|
|Constant|93,357.45|91,254.23|82,816|7.24 / 5.17|3|4|
|Drift after four blocks|91,840.47|93,051.73|204,800|10.19 / 5.21|9|6|
|Untrusted audit, invalid|3,800.63|133,340|202,336|5.94 / 6|1,280|0|

The positive and reverse cases each used fewer paid labels in all 1,280 trials. Their break-even proxy prices before synchronization cost are 21.412% and 21.579% of a terminal label. Cheap proxies can still add a round-trip penalty. For a price c per proxy and d per synchronized round in terminal units, the exact mixed saving is draws_saved − c × proxy − d × round_delta. The shift case loses even at c=0.01 and d=0. In all three large-error conditions the disagreement cutoff was reached in every trial. Switching preserves the evidence rule but cannot recover the resources already used. The invalid setting illustrates why auditing by repeating the proxy is insufficient. Its costs have no economic interpretation.

The [finite proof](pilot.md) supplies the guarantee. These trials do not establish the error target. Counts were generated with the standard library binomial sampler in floating point. Same-version reruns on different machines returned identical complete aggregate records for all five shards. They add no new samples. The raw file contains no host identities. No user feedback, payment or production state was involved.

After project preflight run the following in this directory. No argument to the summary command aggregates the saved records. A shard number reruns and compares one full record.

~~~sh
python3 -B pilot_summary.py | cmp - pilot_totals.json
python3 -B -m unittest test_pilot_summary test_pilot test_randomized_audit
for i in 0 2 3; do python3.14 -B pilot_summary.py "$i"; done
for i in 1 4; do python3.12 -B pilot_summary.py "$i"; done
~~~

The recorded versions are 3.14.4 and 3.12.3 respectively. The checker requires the exact version for fresh shard comparisons.
