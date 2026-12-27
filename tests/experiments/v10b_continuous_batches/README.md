# Retain six terminal successors and fill the interior

On the same 80-block development horizon, the original 10-of-16 calendar provides 50 transfer batches with six successors. The [caller change](dense.py) places a batch at every eligible height, keeping six terminal blocks free of transfers. With at most one 256-transfer batch per block, a batch at slot j has six successors in a horizon H exactly when j ≤ H−6. Thus 74 is the maximum on this horizon. This is a finite packing bound. It assumes the producer can make a full batch at each eligible slot.

Two separate services on the same host confirmed 74 × 256 = **18,944 fixture transfers per run**, up from 12,800. Both used the same deterministic workload. Do not count their transfers as different customers or sum them into a single throughput result. Each service also checks the prepared 128-block prefix. No prefix transfers enter the numerator.

## Results and clocks

| Run | Blocks | Period, seconds | Batches | Full service transfers/s | Live transfers/s | Misses above 6 s from slot plan |
|---|---:|---:|---:|---:|---:|---:|
| Prior control | 80 | 10 | 50 | 13.808 | 15.984 | 0 |
| First short run | 32 | 1.15 | 26 | 21.123 | 33.167 | 17 |
| First matched cadence | 80 | 10 | 74 | 20.451 | 23.654 | 0 |
| Faster release | 80 | 1.15 | 74 | 23.526 | 27.814 | 65 |
| Second matched cadence | 80 | 10 | 74 | 20.461 | 23.656 | 0 |

Live time runs from the caller's anchor through the last active commit marker. Full service time includes producing the fixture prefix, preparing the joining caller, opening and switching stores and checking the reopened owners. The [prior control](../v10b_wall_confirmations/README.md) shares the source library identities and 25% CPU, 2 GiB and zero-swap service budget. Neither a service start nor the producer's internal construction instant measures an external arrival. Both matched-cadence runs complete the 800 s release plan within the separate 1,100 s cap. They are outside a 500 s horizon.

A block's slot deadline and a batch's six-successor read answer measure different actions. In each 10 s run, the current block's active receipt finished within 3.2 s of its slot plan, but **every first fresh positive response at depth six was observed more than 60 s after constructing its batch**. The first run's measured interval envelope is 60.771–61.592 s, the second about 60.786–61.397 s. The fast 80-block run clears no batch within 6 s either. A short elapsed period does not change the ten-second header cadence or the caller's 120 s allowance.

The [reader](routes.py) uses the interval between producer start and binding as the construction bracket. A wall sample just after the extra read and serialization lies between two monotonic samples. For brackets [a,b] and [c,d], the time to the finish sample lies in [c−b,d−a]. The extra read follows an earlier control query. It measures the first positive freshly timed observation by this caller. It cannot determine the earliest possible positive answer, customer delivery or final settlement. These are local development confirmation views without execution authority.

The added 6,144 transfers per 80-block trial add 1,234,944 packet bytes and 24,797,664 bytes across the fresh response checks, including old and new copies, later reads and reopens. These are serialized local application bytes, without a network transport. The two 10 s runs add 3.709 and 2.735 group CPU seconds over the one prior 10 s control. Sampling order and cache history limit precision. The 48% increase in calendar work does not establish sustainable headroom at the new rate.

## Replay

Review the [prior plan](PLAN.md) and [full timing results](summary.json). Run `python3 -B test_routes.py` here for all four jobs plus the two 80-block controls. Run `python3 -B routes.py` for the derived JSON. [collect_batches.py](collect_batches.py) reconstructs the compressed raw records, verifies their identities and original responses, and reconciles every depth-five and depth-six observation and every reader transition. The two control archives and their dependencies are siblings.

For another local measurement, use `python3 -B repeat.py CHECKOUT STREAM NEW_OUTPUT` with the V10b build and recorded Cargo stream used by the earlier series, then `python3 -B collect_batches.py --archive NEW_OUTPUT NEW_ARCHIVE` and `python3 -B routes.py --folder NEW_ARCHIVE`. Use a fresh tmpfs directory with user systemd controls. Original results remain immutable. Qualification is HOLD_NO_GO.
