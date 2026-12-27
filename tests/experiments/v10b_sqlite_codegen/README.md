# SQLite package code generation and two refused timing pairs

**The local storage and confirmation probes passed. Both timing pairs were rejected. The 320-block holdout was never started.** The original sampled-memory gate failed reproducibly, so the diagnostic time reductions below cannot qualify a throughput improvement.

## From a rejected build to two qualified builds

[The first plan](PLAN.md) attempted to vary only one C translation unit. The original build fence declined the external compiler setting. The [refusal](rejected.json) was preserved. No Node ran with the incomplete layout qualification.

[The revised design](CARGO.md) uses Cargo's built-in package setting `profile.test.package.libsqlite3-sys.opt-level=2` in one arm. The other arm uses its original level 0. Both fresh builds positively qualified the original SQLite 3.54.1 native layout witness. The source ID, all 51 reported compile options, threading mode and the three companion archives match. The actual SQLite object in each static library matches that in the corresponding Cargo rlib. The objects differ between arms. Of 123 compared Cargo artifact records, the profile change affects only the libsqlite3-sys Rust binding and its build script. This trial estimates the combined package effect. It cannot attribute the change exclusively to C code generation.

Both builds keep the original debug assertions, overflow checks, linked observer profiles and all verification paths. Neither enables lease reuse. The [previous Rust-library experiment](../v10b_dependency_profile/) is separate and supplies no timing control here.

## Results by evidence class

**Functional results.** The [qualified owner probe](owner.rs) committed one value per root, rolled back a change, reopened and checked all seven roots per build. The two builds returned the same values and closed without outstanding handles or quarantined state. The [confirmation probe](probe_engine.py) used the original 256 requests originating at height 17. It cancelled at each of 23 callback positions at tip 22, then each of 23 at tip 23. All 46 cancellations and 46 complete retries per build returned the expected typed cancellation or original response bytes. The batch was pending at depth five and qualified at depth six. These probes were separate from timing acceptance.

**Timing refusal.** The ordinary smoke sample used 16 initial and 64 live blocks on tmpfs. Both processes in both trials returned success, processed the same 10,240 live transfers and rechecked 12,800 distinct transfers after reopening. The traces matched on the original 52 non-time counters, pool observations and progress counts, including 39,616 callbacks per arm. Then the stricter readback failed. The [single replication plan](RECHECK.md) reversed order with fresh processes and ledgers and retained the first pair intact.

| Trial and arm | Largest step VmHWM, KiB | Final VmHWM, KiB | Exact-child wait4, KiB | Heights above final | Original check |
|---|---:|---:|---:|---|---|
| First, default | 70,112 | 70,144 | 67,632 | None | Pass |
| First, level 2 | 67,604 | 67,436 | 63,228 | 71–73 | Refused |
| Reversed, level 2 | 67,608 | 67,440 | 64,464 | 71–74 | Refused |
| Reversed, default | 70,012 | 70,044 | 67,608 | None | Pass |

The existing rule checks that every per-step process high-water mark is positive and at most the last sample, itself below 2 GiB. The final sample was **168 KiB below the largest step reading** for each level-2 process. All individual samples and independent wait4 readings were well below 2 GiB. The independent readings do not repair the original failed comparisons. Both instruments concern the process. Neither measures the full cgroup memory peak. The discrepancy starts at the last planned handover at height 71 in both level-2 traces. That timing association does not establish its cause.

**Diagnostics from the refused pairs.** All four raw timing series remain available. No figure below enters a successful performance decision.

| Trial | Combined admission and activation, s | Nested history, s | Total child CPU, s | Live plan to drain, s |
|---|---:|---:|---:|---:|
| First, default | 1.933 | 0.932 | 8.349 | 2.905 |
| First, level 2 | 1.416 | 0.659 | 7.299 | 2.431 |
| Reversed, level 2 | 1.509 | 0.695 | 7.456 | 2.549 |
| Reversed, default | 1.997 | 0.961 | 8.293 | 2.989 |

Combined owner time was lower by 26.73% and 24.45% in the two refused comparisons. Child CPU was lower by 12.57% and 10.09%. Every observed live drain was shorter than six seconds, so the short fixture cannot distinguish a gain in the number of transfers meeting that deadline. Failure of the readback stops the long branch before any work starts. The [prospective holdout calculations](HOLDOUT.md) and full service envelopes have no measured long input. The isolated finite timing algebra still checks 648 service boxes and 2,048 traces.

The next engineering question is why the sampled metric decreased across the final handover window. A separate, transparently specified instrumentation validation would be needed before any prospective timing qualification. The original rule and refusals remain unchanged. Shared-host development timings on tmpfs do not qualify persistent disk, external delivery, long-history throughput or training updates.

See [methods and counting](METHOD.md), [reproduction](REPLAY.md), and the [verified diagnostic record](refusals.json).
