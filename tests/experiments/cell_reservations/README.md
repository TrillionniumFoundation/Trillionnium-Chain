# Reserve complete Cell fetches before connecting

This experiment applies the [complete-request oracle](../../../formal/throughput-v1/RELEASE_ADMISSION.md)
to the [concurrent native transport workload](../cell_contention_profiles/README.md).
The server retains four workers and a response allowance of 789,357 bytes
in both policies. All four clients offer the same cold 256 KiB request.
The baseline starts all four. The admission policy reserves a complete
response for each selected client before any socket is opened. A deferred
client is counted in demand and does not consume network capacity.

## Observations

Across 72 matched pairs, reservations increased the number of complete
publications in every pair. The 144 bursts contained 576 offers. Without
admission, 58 of 288 offers published and 56,833,704 response bytes were sent.
With admission, 216 of 288 published and 56,832,516 response bytes were sent.
All 216 admitted requests completed. The other 72 were deferred. No overload
rejection occurred in either arm. Counting only connections would conceal
that one quarter of offered requests were deferred.

| Transport | Protocol | Start all | Reserve first | Median burst ms, all | Median burst ms, reserved |
| --- | --- | ---: | ---: | ---: | ---: |
| Original | TCQ2 | 0/48 | 36/48 | 569.565 | 747.390 |
| Original | TCQ3 | 0/48 | 36/48 | 621.829 | 823.387 |
| TCP_NODELAY | TCQ2 | 10/48 | 36/48 | 31.835 | 29.950 |
| TCP_NODELAY | TCQ3 | 18/48 | 36/48 | 30.259 | 29.467 |
| Coalesced | TCQ2 | 15/48 | 36/48 | 23.294 | 25.096 |
| Coalesced | TCQ3 | 15/48 | 36/48 | 27.918 | 30.164 |

A burst ends with the last active client result, including unsuccessful
returns. It excludes scheduling, setup, database checks after the native
call and waiting for future admission. A fast failure can shorten a burst.
All four client positions completed nine times per twelve rounds under the
rotating policy. The data do not demonstrate stable long-run fairness,
eventual service of deferred work or latency on a wide-area network.

## Implementation and replay

The prior probe checks actual content, receipts, cache readback and
absence of publication on error. Its trial is reused with three checked edits
to add an admission mask, select clients and set the barrier size. A separate
entry point sets the unchanged server limits. Each round rotates client
priority. The runner alternates policy order, alternates profile order and
uses all six permutations of the three builds twice. It checks four
identical requests with sixteen units, one provider, four workers and
sixteen ticks. Only the selected client set is applied. Native networking
determines actual packet timing and scheduling.

Use Python 3.10+ from the repository root. The first two commands check
the retained runs without a compiler. Rebuilding requires the sibling
experiments, Git, Cargo, a C toolchain, writable temporary storage and
loopback TCP. Omit --offline if locked dependencies need to be fetched.

```sh
d=tests/experiments/cell_reservations
python3 -B "$d"/verify.py
python3 -B "$d"/test_results.py
python3 -B "$d"/run.py --offline --out fresh-cohort
python3 -B "$d"/verify.py fresh-cohort
```

The retained run used rustc 1.95.0, edition 2021, optimization level 3,
and the verified Cargo release libraries from the capacity control,
on shared Linux x86-64 with tmpfs. Their digests are checked against the
earlier control record. The fresh runner builds the same probe and candidate
sources as isolated Cargo examples. Binary hashes and timings can vary.

The experiment assumes exact known response sizes, a cooperative scheduler,
one serving endpoint and no retry or stale inventory. TCQ2 needs 263,108
response bytes and TCQ3 needs 263,119 for this exact fixture. The scheduler
does not enforce quotas on independent clients or install a live service.
Re-evaluate for partial caches, changing inventories, persistent queues,
multiple providers, alternate costs and slow clients before deployment.
