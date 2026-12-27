# CPU credit, service time and what the progress samples establish

**The local 25% growth control finished in 10,856.265 s. That is 56.265 s longer than the entire 180-minute quality job in the V10b workflow.** Its local 17,200 s cap allowed it to pass. The earlier disk-full result remains a separate failure. The control used a temporary filesystem on one shared machine. No hosted job result follows from this comparison.

A different workload supplies the actual internal CPU receipts. In the controlled 25% trials the dispatches accounted for 7.422 out of 75.947 group CPU seconds across the 12 enclosing selector calls with an owner receipt. Multiplying the group total by the number of owners or treating all 75.947 s as owner charges would give the wrong budget. The two clocks also start at different points.

The [plan](PLAN.md) uses published observations only. [Case records](records/windows.json), [owner and group rows](records/receipts.json), [workflow identities](records/matrix.json) and [reporting delay thresholds](records/reporting.json) retain exact integers.

## Which test establishes which fact?

| Record | Observable | What remains missing |
|---|---|---|
| [Original CPU](../v10b_original_cpu/README.md) | Two default builds, four named tests each, six actual dispatch receipts | Hosted architectures, merge and continuous same-owner demand |
| [Workspace](../v10b_workspace_cpu/README.md) | Four analogous selectors, three dispatch receipts, 69 selected semantic controls, one scale test | Complete workspace execution and sustained CPU qualification |
| [Quota services](../v10b_cpu_quota/README.md) | Three builds, one workspace pilot and 12 controlled services, 52 selector invocations and 39 dispatches | Multiple service demands without recreating the standalone CPU domain |
| [463, preallocated](../v10b_capacity_service/README.md) | 25% service, 24 accepted native packets, two signed transactions, 20 successive height clocks, cold reopen | Internal per-operation CPU flow and a continuously populated transaction workload |
| [539, interrupted](../v10b_capacity_service/interrupted.json) | DiskFull, 12 emitted progress samples through 192, native exit 101, reader exit 1 | Final height, completion, exported readback and cold recovery |
| [539, complete](../v10b_growth_metering/record_tmpfs.json) | 25% service on tmpfs, 65,533 signed transfers, 16 samples through 256, separate crossing and reopen result at 257 | Continuous owner debit, physical disk behavior, individual native height clocks and transport |

The 463 and 539 release executable digest also matches the original default release build. Workloads remain distinct. Index 463 preallocates 65,515 test keys before the measured growth loop. Index 539 creates accounts by transfers from a different initial state. Neither raw control supplies the other workload's customer population. Workspace growth uses a third workload.

### Original acceptance matrix

[The source reader](workflow_scope.py) binds 11 blobs at [7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The following are separate scopes on a pull request.

| Source | Profiles and roles | Original time per job |
|---|---|---:|
| [Large state](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-original-large-state-cpu.yml) | x64 and ARM64 × head and prospective merge × test and supplementary release, 8 cells with the four selectors | 60 min |
| [Workspace](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-original-workspace-large-state-cpu.yml) | Same two architectures and two identities, original workspace test profile, 4 cells | 180 min |
| [Priorities](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/pon-priority-acceptance.yml#L99-L114) | Same four pairs × service-model, state and history. The four state jobs include 463 and further checks | 180 min |
| [Required Rust baseline](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/.github/workflows/trnm-required-baseline.yml#L327-L340) | Ubuntu 24.04 head and prospective merge, each with runtime and quality shards and a separate join | 180 min |

The [quality recipe](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/rust_baseline_shards.py#L26-L50) retains the [serial release commands](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/ci_job.sh#L510-L520). Cases 463 and 539 occur in that order with additional controls. Test and release, sparse and full workspace, host architecture and tested identity must stay separate. The local evidence joined here contains zero hosted executions. Actual hosted job status is outside this sample.

| Local envelope | Wall s | Group CPU s | Throttled periods / periods |
|---|---:|---:|---:|
| 463, passed | 6,911.358 | 1,727.099 | 69,080 / 69,097 |
| 539, passed on tmpfs | 10,856.265 | 2,713.975 | 108,563 / 108,563 |

If the two group CPU demands were unchanged, executing them within 10,800 s would require at least 4,441.073573 / 10,800 = **0.41121 CPU equivalents on average**, even before other work. A nominal 0.25 × 10,800 leaves 1,741.074 CPU seconds uncovered. Holding their separate wall observations fixed and serializing them would take 17,767.623 s. These are conditional arithmetic comparisons. The services included wrapper costs and ran under different co-tenancy and storage conditions. The hosted workflow does not impose this local quarter-core setting. A required CPU average gives no guarantee of completion.

## A 25% external limit and a 0.25 internal refill

The measured cgroup used 25,000 µs per 100,000 µs period with 2 GiB, zero swap allowance, 256 tasks and nice 10. The separate 100% comparison used 100,000 µs per period. Group usage includes construction, validation, assertions and the measurement wrapper within its brackets. The reported period counts give no per-call ordering or lower service reservation. CPU is summed over tasks. Wall time minus charged CPU does not identify waiting or throttling time.

The [local owner](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs#L249-L307) uses integer nanoseconds, a 2 s burst, refill of 250 ms per second, a 100 ms starting reserve and a worker limit of two. With an available meter and settled endpoints free of outstanding reservations, the flow identity on the same epoch is

    end = start + credited − paid − settlement_discard
    credited + discarded_refill = sum floor(elapsed_i / 4)

The second line uses successive forward watermark updates. If the final balance is nonnegative, paid ≤ start + floor(total_watermark_elapsed/4). This necessary inequality can constrain a **single uninterrupted** sequence. For instance, with a full initial account the envelope over ten seconds is at most 4.5 paid CPU seconds, and at most 2.5 if it must end full. A debit can still be refused earlier. Reservation, live worker ownership, completion state, cancellation, other consumers and the business deadline continue to apply. This is an upper envelope for paid debit at such endpoints only.

The [original selector](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/detached_admission/tests.rs#L1035-L1061) creates a standalone full account, binds it, records the deadline, samples it, then starts the dispatch timer. All 48 retained reports begin full, settle all actual owner plus scoped worker CPU with zero outstanding reservations and zero settlement discard, and retain at least the start reserve. For **every report**, 4 × (credited + discarded refill) exceeds dispatch elapsed by 120,743 to 410,847 ns. Even the minimum watermark interval reaches outside the dispatch clock. Treating the dispatch duration as the entire refill interval contradicts those receipts.

| Cohort | Dispatches | Paid CPU range, ms | Idle until full, ms | Largest dispatch plus idle, ms |
|---|---:|---:|---:|---:|
| Original and workspace | 9 | 128.278–473.182 | 385.059–1,419.444 | 1,893.389 |
| 25% pilot | 3 | 489.298–568.863 | 220.241–676.933 | 2,668.728 |
| 25% controlled | 18 | 137.780–575.113 | 50.547–758.851 | 2,872.111 |
| 100% controlled | 18 | 126.662–613.015 | 379.551–1,853.444 | 2,466.911 |

These idle values are a **sufficient one-refill allowance** from the recorded settled state. The watermark can already be older. No such wait was measured. For d positive CPU ns missing and n idle refill updates, the sharp elapsed threshold guaranteeing recovery of d for all splits is 4d + 3(n−1) ns. With at most d−1 earned, elapsed cannot exceed 4(d−1)+3n because each integer remainder is at most three. That last amount is attained by putting d−1 whole quanta in one update and three remainder nanoseconds in every update. One more nanosecond suffices. For d = 0 use zero.

Consequently, all 48 recorded dispatch intervals leave enough room within a hypothetical 10 s period to restore the same account in one idle refill, assuming no unobserved work or additional consumers. That fact does not bound the time from the original caller's deadline setup through receipt, authorize the next request or establish repeatability. No positive worst-case refill progress follows from elapsed time alone with unbounded subdivisions. The separate cold restart path starts at zero. The first scalar reserve needs at least 0.4 s of watermark time. The [continuous startup wait](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/ingress/public_v3/scalar_cpu.rs#L1508-L1535) looks for the full burst, requiring at least 8 s from zero. Scheduling, clipping, deadline and rounding can add time or stop progress. A full standalone fixture cannot substitute for that restart.

## Peak work between progress samples

The [463 control](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/account_archive_prototype/native_store_batch_tests.rs#L477-L566) prints cumulative internal elapsed time from the same origin at initialization and each height through 20. Subtracting those exact marks gives 4,886.580242037 s total, including gaps between phases. Single steps run from 237.910 to 273.401 s. The largest six-step interval is 1,487.985 s. Retaining only positions 0, 16 and 20 would have allowed a six-step peak between 1,305.876 and 4,886.581 s. This deliberate coarsening contains the actual internal result.

The [539 control](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/growth_reference_tests.rs#L241-L275) emits one progress record every 16 heights. The outside observer measures each after emission. The first interval includes startup. Through the 256 mark, 10,593.178723961 s wall and 2,648.212984 s group CPU were observed. Another 263.086475250 s and 65.761809 CPU seconds include the crossing to 257, readback, reopening, results and wrapper work. That entire tail cannot be charged to one height.

These are sharp ranges of the **largest** contiguous window, allowing all nonnegative integer allocations between recorded marks. The wall and CPU extrema are marginal, with separate witnesses. They need not be jointly realizable on a physical machine. Units are seconds, endpoints rounded outward to milliseconds.

| Height span | Peak wall, endpoints only | Peak wall, all marks | Peak group CPU, all marks |
|---:|---:|---:|---:|
| 1 | 41.379–10,593.179 | 79.468–1,271.503 | 19.867–317.875 |
| 6 | 246.352–10,593.179 | 449.968–2,473.197 | 112.491–618.294 |
| 16 | 662.073–10,593.179 | 1,271.502–2,473.197 | 317.874–618.294 |
| 32 | 1,324.147–10,593.179 | 2,473.196–3,599.752 | 618.293–899.932 |
| 80 | 2,648.294–10,593.179 | 5,621.803–6,506.600 | 1,405.435–1,626.633 |
| 128 | 5,296.589–10,593.179 | 7,978.496–8,583.294 | 1,994.594–2,145.789 |

A directly observed *aligned* 16-height interval reaches 1,271.503 s rounded up. A sliding 16-height window can straddle two observed intervals. The six-height row refers to positions in the growth test. It supplies no six-successor confirmation or customer timestamp.

### Why the bounds are tight

Let Sᵢ be cumulative work at index i, nondecreasing with S₀ = 0. Observed anchors are (a,Cₐ) through N. For an upper limit M on every width w, a shorter run extends to a full window. A longer run partitions into ceil(n/w) parts. Thus any run of n increments has allowance g(n) = M ceil(n/w). Define g(n) = 0 for n ≤ 0. Necessity gives Cᵦ−Cₐ ≤ g(b−a) for every earlier and later anchor. The smallest admissible integer M is the largest of ceil((Cᵦ−Cₐ)/ceil((b−a)/w)).

Sufficiency follows from the explicit extension

    Sᵢ = min over a of [Cₐ + g(i−a)].

It is nondecreasing, agrees at every anchor by necessity, and subadditivity of g bounds every increment span. For the opposite extreme take every possible window (i,j], use the last anchor at or before i and first at or after j, and maximize their difference. To attain it, hold the step function at the preceding anchor through i and use the following anchor thereafter. [The solver](window_math.py) builds both witnesses for every result.

For the **conditional FIFO** let one item arrive every p = 10 s at a single serial server. Freeze the elapsed increments as hypothetical service durations. Peak response is the maximum of Sⱼ−Sᵢ−(j−i−1)p for i < j by expanding the queue recurrence. A proposed peak M implies a run of size n costs at most both nM and M+(n−1)p. Use g(n) = M+(n−1)min(M,p) for positive n. The same extension proves sufficiency. The worst extreme uses all intervals and subtracts (j−i−1)p. Maximum waiting carried into the following arrival, including a hypothetical next arrival after the last item, equals max(0, peak response − p).

For the 256-height observation allocation, peak response is between **8,194.305987132 and 8,494.305987132 s**. The corresponding carry is 10 s lower. The lower bound comes from the observed difference between 32 and 256. The upper bound uses a concentration between 47 and 241. The original test did not schedule arrivals that way. Throttling state, final balance and actual per-height work under a different schedule are unknown.

### What if progress was observed late?

Let native marks Xₐ share the same elapsed origin and satisfy Cₐ−d ≤ Xₐ ≤ Cₐ. For a proposed peak limit the least compatible maximum reporting lag is max(0, max over a < b of Cᵦ−Cₐ−g(b−a)). The necessary inequalities follow from the two endpoints. The same extension using C agrees within d by construction, proving sufficiency. [The calculation](reporting.py) also excludes startup by rebasing at the first marker. Setting that first hidden mark to its latest possible time and raising any earlier hidden times to that value cannot increase a positive interval or required lag.

For every height interval between 16 and 256 to take at most six seconds, one needs at least **9,109.594881522 s** of reporting delay somewhere. The 240 intervals between those two observations consumed 10,549.594881522 s on the observer, and 240 × 6 s covers only 1,440 s. No maximum reporting delay was measured. Without a finite bound the observer alone cannot prove the true native peak. New evidence should record start and completion inside each height, match owner watermark age and paid flow to same-epoch repeated calls, log synchronized cgroup samples with bounded read lag, and retain actual queue arrivals, cutoffs, releases, refusals and answers.

## Reproduction

Use Python 3.11+ from this directory. Keep the sibling packages above and their dependencies. REPO points to a local Git object database containing the named V10b revision. All replay commands are offline.

~~~sh
python3 -B test_windows.py
python3 -B replay_clocks.py --repo "$REPO"
python3 -B reporting.py | cmp - records/reporting.json
~~~

Without --repo, [replay](replay_clocks.py) uses the frozen matrix and rechecks the sibling evidence. The [independent tests](test_windows.py) enumerate 20,096 complete cumulative paths with mask choices, 50,992 objective comparisons, 5,776 reporting-lag comparisons and small refill splits. The accounting reader uses the existing stored log validators. There is no new executable invocation of the native test.

In receipts.json, owner_rows use profile, trial, quota, selector, authenticated flag, paid, credited, discarded, left, dispatch, lower bound outside dispatch, sufficient idle and dispatch plus idle. Durations are ns. Trial −1 and quota 0 denote the separate local baseline with no measured quota here. Trial zero is a pilot only for workspace. Service rows use profile, trial, quota, selector, group CPU µs, wall ns, number of dispatches and owner CPU ns. In windows.json, each sampled tuple is height, observer wall ns, group CPU µs. Forcing and attaining identify lower and upper witness endpoints. The interrupted sample terminates at 192. Later CPU and wall time remain in the unassigned tail.
