# Can a bounded local link reverse the sparse update result?

**Both edit layouts reversed between 16 and 128 MiB/s.** The sparse file finished first in all 12 low-cap pairs and the direct original-piece path finished first in all 12 high-cap pairs. At 48 MiB/s direct won all six neighboring-edit pairs. With distributed edits each path won three. The previous model correctly indicated the broad trade-off. Its estimated crossover rates are still unsuitable as hard switching thresholds.

This experiment runs the **same prior executable** against the unmodified M09 library of V10b **7f00287d4b0a1a6af9bc55d33b002afc1de5556c**. A standalone Python relay shapes the unchanged BEP52 TCP byte streams between the test's own worker processes. All sockets use ephemeral IPv4 loopback on one Linux host. No interface, kernel or system clock settings were changed.

## Fixed prediction and observed times

The [plan](plan.json) fixed two edit layouts, three aggregate byte rates, an uncapped relay control, six repetitions and a signed prediction before the formal run. Its SHA-256 is `d021816485afc0e7022517f2e0d48099ee866ad86fab81fd0e91988f7b0e1e91`. The previous [unpaced comparison](../cell_v10b_sparse_updates/README.md) measured median extra costs of 107.109 ms for packed and 277.538 ms for spread. The earlier simple model subtracts the presumed extra serialization time saved on the new link, using 4,201,791 and 16,808,212 saved application bytes respectively, less an assumed 484 bytes for the separate metadata and pins. It predicted crossovers of 37.408 and 57.755 MiB/s. Inputs were frozen locally without a public timestamp service.

The table reports six paired repetitions per row. The difference is the median of sparse minus direct within each round. A negative value favors sparse. Predicted differences use the configured cap in the earlier formula. The uncapped row uses the prior estimate without a new rate term. Both paths traverse the relay even in that control. Query and readback clocks include new worker startups and exits.

| Edits | Cap MiB/s | Direct median ms | Sparse median ms | Predicted difference ms | Observed difference ms | Observed range ms | Sparse wins |
|---|---:|---:|---:|---:|---:|---:|---:|
| Packed | 16 | 791.21 | 661.92 | −143.31 | −130.94 | −181.33 to −98.11 | 6/6 |
| Packed | 48 | 626.87 | 660.05 | +23.64 | +34.65 | +15.92 to +115.68 | 0/6 |
| Packed | 128 | 559.21 | 651.41 | +75.81 | +91.16 | +73.37 to +116.96 | 0/6 |
| Packed | Uncapped | 535.69 | 644.82 | +107.11 | +102.47 | +73.11 to +132.14 | 0/6 |
| Spread | 16 | 1,531.18 | 875.28 | −724.28 | −652.61 | −668.49 to −628.29 | 6/6 |
| Spread | 48 | 839.23 | 886.26 | −56.40 | −0.46 | −38.63 to +56.26 | 3/6 |
| Spread | 128 | 656.58 | 869.90 | +152.31 | +214.41 | +179.24 to +258.31 | 0/6 |
| Spread | Uncapped | 606.70 | 854.02 | +277.54 | +253.91 | +195.27 to +287.88 | 0/6 |

For spread at 48 MiB/s, the six within-round differences were −0.93, +0.01, +56.26, +46.21, −38.63 and −35.78 ms. The middle two differences average to −0.46 ms. Subtracting the separate arm medians would instead give about +47.02 ms because the separate sorts discard the pairing. The verifier reports eight matching median signs, but the spread result at 48 MiB/s is effectively unresolved. An observed sign change between tested settings does not imply a unique or stable threshold. Existing software costs can overlap serialized transfer. The earlier model assumed a fully additive penalty.

For this update strategy, favor sparse transfer on a demonstrably constrained path when the receiver retains the parent. When both paths are close, include publisher effort, reconstruction CPU and observed local variation in any selection policy. The middle-cap case illustrates why moving the policy straight from a computed bandwidth threshold would be premature.

## Effective application transfer rate and CPU

Rates below are **measured** over each relay's active interval, from receipt of the first nonempty segment through completion of the final nonempty write. They count total forwarded bytes in both directions once. They include application pauses between bursts and any relay queueing. The 662-byte exchange especially reflects handshake and worker latency. It cannot characterize a saturated link. CPU columns separate aggregate native child user plus system time during the update from CPU time in the single relay thread. Paired values are direct / sparse medians.

| Edits | Cap MiB/s | Observed MiB/s | Worker CPU ms | Relay CPU ms |
|---|---:|---:|---:|---:|
| Packed | 16 | 14.48 / 0.181 | 555.99 / 655.15 | 9.70 / 0.55 |
| Packed | 48 | 36.66 / 0.147 | 552.87 / 654.20 | 7.51 / 0.50 |
| Packed | 128 | 70.42 / 0.147 | 538.83 / 645.34 | 6.30 / 0.59 |
| Packed | Uncapped | 131.21 / 0.171 | 541.80 / 637.37 | 4.12 / 0.45 |
| Spread | 16 | 15.09 / 0.148 | 655.40 / 869.23 | 38.35 / 0.62 |
| Spread | 48 | 41.08 / 0.195 | 614.84 / 876.04 | 26.61 / 0.53 |
| Spread | 128 | 79.76 / 0.168 | 605.55 / 862.94 | 19.93 / 0.54 |
| Spread | Uncapped | 118.42 / 0.197 | 620.90 / 848.29 | 14.49 / 0.47 |

Direct packed receives 4,197,967 bytes and sends 4,486 through one flow. Direct spread receives 16,791,198 and sends 17,676 across two simultaneous Base suppliers sharing the same byte allowance. The sparse update receives 511 and sends 151 through one flow. All four fresh target members then use the local cache. Native owner ledgers, actual source calls, per-flow admission and per-flow writes must agree. Receiver and sender application bytes describe opposite sides of the same stream. Each byte contributes one service charge.

The auxiliary metadata and trusted owner pins were prepositioned locally under the original fixture rules. The 484-byte term remains in the **prediction only** for fidelity to the prior calculation. The measured relay carried just the peer exchanges. The original application checks include the real cost of preparing the auxiliary file and validating its declarations. Local process arguments, standard output, prior provisioning, TCP/IP and kernel queue bytes have no assigned service charge. Worker startup, control and waits during the update still count toward elapsed time.

## Controlled workload

The starting parent has four 4 MiB Base pieces and three small dependencies. Each arm starts from fresh source and destination stores. Independent original transfers from five local providers populate the parent. Native V3 verification, close and reopen, and the all-element typed read establish that parent before timing. The two treatments differ in how they obtain a given generation-3 child.

- Packed increments four adjacent F32 values at indices 100 through 103. One original piece must change. Spread increments four values at 200 + 1,048,576k for k from zero through three. All four original pieces must change.
- Direct requests the original missing pieces from their actual holders. Sparse creates the original 168-byte auxiliary file anew, checks for the parent, transfers it via native BEP52 and reconstructs original pieces. The application verifies parent and target chunks against their own BEP52 bindings and pinned TCV2 declarations. Only complete original pieces enter the receiving cache.
- The unchanged consumer reopens the target through the four original V3 member calls, spends the full verification allowance and rechecks all 4,193,278 F32 input and output values through local CTS1. Update time includes all steps from the treatment decision through verified output, inventory and worker exits. The initial verified parent and the subsequent source-free repeat have separate clocks. Every example keeps the original operation budgets and the same checks as the previous study.
- The launcher removes source stores and any separate auxiliary metadata. A fresh consumer must repeat the complete original read without a provider. This confirms clean process reuse of retained original bytes under the supplied local declarations.

Within each of six rounds the launcher rotates the four cap levels and varies the layout order. Direct and sparse are adjacent. Each starts exactly three of the six pairs for each layout and cap. This is a descriptive experiment with a small paired sample. No population confidence or latency bound follows from the observed ranges.

## Relay implementation

[relay.py](relay.py) listens only on 127.0.0.1. Upstream ports are read from the study's own serving children. One thread handles one or two flows. Each connection has two directions. Only the relay's own sockets use TCP_NODELAY. The original Rust programs keep their previous behavior.

The relay admits at most 16,384 bytes from each readable socket at a time and limits aggregate queued data to 524,288 bytes. It assigns each nonempty segment a due time in FIFO order across both directions and all flows. If the segment arrives at time t and has length n, its due time is max(t, previous due time) + ceil(n × 10⁹ / R) nanoseconds, where R is the aggregate bytes per second. With no cap the charge is zero. No write begins before its due time. Delayed scheduling can bunch ready writes. Waiting for traffic earns no service credit.

The logs store actual local endpoints, transmitted and admitted counts, number of positive reads, queued-byte peak, first and last offsets, cumulative service charge, idle time, last write overrun, maximum write overrun and relay CPU. The checker independently bounds aggregate charges between the ceiling for the entire exchange and that ceiling plus fewer than one nanosecond per segment. Active time must equal charged service plus idle time and final overrun. This validates the aggregate accounting. Detailed packet traces and intermediate timestamps are outside the retained evidence.

The 96 timed updates relayed 504,303,624 application bytes. Summed update time was 73.531 s. Worker CPU totalled 64.387 s and relay CPU totalled 0.784 s over those updates. The full trial clocks including setup, starting transfers and final offline reads summed to 235.874 s. Across the 1,224 native child processes and 600 application-level peer sessions, including the unshaped parent requests, receivers recorded 2,115,829,512 RX bytes and 2,279,520 TX bytes. The physical loopback connections to the two relay legs are counted as one application session per original peer here. All 96 parent acquisitions, 96 updates and 96 post-removal reads passed. The typed callbacks checked 1,207,664,064 F32 output elements across those repeated synthetic releases.

## Reproduction

Keep the prior [sparse update](../cell_v10b_sparse_updates/README.md) and its public sibling dependencies unchanged. From this directory use Python 3.11 or newer. The first command runs offline and reconstructs the earlier predictions from the prior unshaped records. The second adds a local checkout check for all 322 candidate inputs and the public helper fragments.

```sh
python3 -B audit_pairs.py
python3 -B audit_pairs.py --candidate "$V"
```

A new trial uses the prior study's Linux Rust 1.95.0 build and recorded observations. After its fresh replay, retain V, W and deps and use fresh output paths. No new native build is required.

```sh
set -eu
nice -n 10 python3 -B paced.py --candidate "$V" --deps "$deps" \
  --prior "$W/updates" --work "$W/sparse" --out "$W/paced"
python3 -B audit_pairs.py --candidate "$V" --deps "$deps" \
  --prior "$W/updates" --work "$W/sparse" --records "$W/paced"
```

Fresh builds can have different hashes. The checker binds a replay to its own recorded build while keeping the published prediction fixed. The recorded experiment used nice 10, a requested 110% CPU quota and 2 GiB cap. It required at least 384 MiB free on /dev/shm. A preliminary smoke run covered three individual transfers. The formal cohort retained all planned pairs. Each records/round-*.txt is one base64-encoded zlib-compressed JSON array. Worker and relay durations are nanoseconds except for cpu_us. A cap of zero denotes the uncapped relay.

The result applies to this process layout, fixture, local volatile storage and application-layer serialization policy. It supplies no measurement of actual WAN paths, independent operator service, packet loss, host loss, deployment policies, CPV4, Hepta FinalUse or model quality.
