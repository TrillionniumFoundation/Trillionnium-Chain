# Live confirmation, telemetry rejection and a separate wait4 pair

**In the independently checked wait4 pair, leasing completed the full workload sooner but delivered fewer transfers within six seconds.**

Every attempt compares the original and leased readers using fresh development processes with **both ledgers on tmpfs**. The [first plan](PLAN.md) and the [separate process accounting plan](WAIT4.md) define the two measurements. The earlier [disk-backed smoke result](../v10b_live_leases/) has its own observations. The two disk-based long-run launchers stopped before starting either long case, so those long disk measurements remain unavailable. No disk timing enters the pair below.

The public source is [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). Both arms use the [same isolated live library](../v10b_live_leases/setup_lease.py), [same caller](../v10b_live_leases/generate_lease.py) and native test profile with Node optimization level three, debug assertions and overflow checks. The executable hashes agree. Each process opens fresh local development namespaces for the producer and authenticated joining reader. Code compilation uses the previously created library. The caller executable, its scratch directory and each SQLite ledger are under one dedicated tmpfs work directory. The [launcher](run_tmpfs.py) checks the filesystem before starting each arm and samples temporary usage roughly once per second with a 2 GiB stop threshold. Samples are observations, not an allocator or kernel limit.

## Workload and acceptance

Begin with 128 historical blocks. Offer 320 further blocks at 160 ms planned spacing. Each group of 16 contains ten blocks with 256 distinct transfers each and six empty blocks. Keep actual releases and arrival queues. The original live schedule has no admission pacing gate in this pair. Node checks, both commit sites, consensus work, depths, native inputs, observation budgets and recovery comparisons remain in force.

The control runs first. For eligible cached history walks within live receiver admission and activation it calls the original body through a progress counter. The candidate counts and forwards the same callbacks. It additionally leases four prepared SQL handles per walk and clears bindings after each use. Every query still binds its original parameters, reads from the current transaction and checks the actual rows. Neither rows nor handles flow to the next walk. No future key list is supplied. The [sibling tests](../v10b_live_leases/native_tests.py) separately compare cancellation and rollback on the same source. These new two live processes both run to completion.

Both processes in each pair require one pending result after five blocks and one positive confirmation after six, with the required accumulated work. Four application handovers check one confirmed and six pending batches before and after each transition. The application checkpoint format changes from version one to two. The verifier compares all original return identities, checkpoint tags, callback counts, arithmetic charges and 52 non-time owner fields by height and phase. The progress counters preserve totals per phase. They do not encode every callback's individual timestamp. The final reopen compares the complete local state and all 71,680 distinct transfers.

## Rejections and the separate accounting rule

[Attempt A](rejected_a/) and [attempt B](rejected_b/) each reached successful native exit in both arms. Each leased run violated the original readback condition requiring the final VmHWM sample to be at least as high as every earlier one. The first discrepancy occurred at height 375 with 199,620 KiB versus a final 199,452 KiB. The second occurred at height 378 with 197,528 KiB versus a final 197,360 KiB. Both discrepancies were 168 KiB. [Replaying the original verifier](rejected.py) reproduces each rejection from the exact stdout bytes. The two medium receipts retain their last running status because final readback failed. Neither pair is accepted under the original criterion.

The [diagnostic audit](diagnostic.py) keeps that verdict and separately compares native results and timing. It checks all 321 original resident samples individually, including the last one, and requires each to be positive and below 2 GiB. It records the maximum of these samples separately. Source comparison enforces the unchanged checks on every other field. No raw value, earlier criterion or Rust source is edited to obtain the diagnostic tables.

A [third independent pair](wait4/) changes only parent-side observation. [The parent](run_wait4.py) waits for the exact Rust child using Linux wait4 and records its own resource usage receipt, with the child's exit code and stdout digest. It uses temporary output files and a 5 ms polling sleep in both arms. [The launcher](pair_wait4.py) runs both arms before offline checking. The child binary, workload, order, compilation identities, original native checks and timer samples stay the same. The outer wall clock includes parent-side polling and collection overhead. No comparison combines arms from different attempts.

The [Linux proc status manual](https://man7.org/linux/man-pages/man5/proc_pid_status.5.html) describes VmHWM as an imprecise resident high-water figure. This does not diagnose the cause of either discrepancy. [wait4](https://man7.org/linux/man-pages/man2/wait4.2.html) reports resource accounting for the selected child. [ru_maxrss](https://man7.org/linux/man-pages/man2/getrusage.2.html) is in KiB on Linux. The two readings have different collection paths and may share kernel accounting. They are not independent physical instruments. [cgroup v2 memory.peak](https://docs.kernel.org/admin-guide/cgroup-v2.html) covers a group and its descendants over its accounting interval. No group was reset, isolated or measured. Neither process RSS nor sampled temporary file sizes establish a group memory peak.

## Measurements, kept separate by attempt

Each arm processed every one of the 320 live offers, including 51,200 newly confirmed transfers. The same 52 non-time fields and pool samples agree at every height and stage within each pair. Each arm made 960 full history calls and forwarded 1,119,680 progress callbacks. The candidate logged 1,386,080 ordered projection reads with 3,840 statement checkouts across those calls. The number of logical reads, depth and work conditions did not change.

The first four rows below are diagnostics of **rejected** attempts. They cannot supply a passing control or candidate for the later measurement. The six-second column counts distinct transfers confirmed within six seconds of scheduled inclusion. The step column counts blocks whose live check completed more than six seconds after that block's own scheduled release.

| Attempt | Path | Nested history s | Live span s | Confirmed/s | Within 6 s | Late steps | Process CPU s | Whole wall s |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| [A rejected](rejected_a.json) | Original | 62.907 | 79.554 | 643.58 | 26,880 | 139 | 137.510 | 112.914 |
| A rejected | Leased | 57.166 | 73.500 | 696.60 | 29,184 | 122 | 126.725 | 104.214 |
| [B rejected](rejected_b.json) | Original | 59.220 | 75.127 | 681.52 | 28,160 | 129 | 128.029 | 105.278 |
| B rejected | Leased | 56.231 | 72.740 | 703.88 | 30,720 | 113 | 123.417 | 103.147 |
| [C wait4](wait4.json) | Original | 63.239 | 80.312 | 637.51 | 27,136 | 137 | 135.271 | 112.297 |
| C wait4 | Leased | 61.715 | 78.769 | 650.01 | 25,600 | 144 | 136.653 | 112.031 |

**Only attempt C passed both original final-sample checks.** It also passed separate child usage accounting. Overall confirmation throughput was 1.96% higher in the leased arm, while confirmed transfers meeting the six-second inclusion deadline fell by 1,536. The corresponding timely rate fell from 337.88 to 325.00 per second. Eight-second timely counts fell from 30,720 to 29,440. Starting instead at the actual inclusion release gives 27,392 and 25,856 within six seconds. Process CPU rose by 1.02%. The direction of the timely-count and CPU differences changed from the two rejected attempts. A sustained benefit is unproven.

The earlier time windows help explain the split. History time rose from 7.843 to 8.026 s over heights 129–208 and from 12.852 to 13.087 s over 209–288. Over heights 289–368, 57 steps missed the deadline in the control and 64 missed it in the leased arm. All 80 steps in the final period were already late in both. Their history times dropped from 24.012 to 22.383 s. A shorter final drain time cannot recover deadlines missed earlier. Scheduled inclusion-to-confirmation median latency rose from 4.593 to 5.178 s even though the 95th percentile fell from 26.653 to 25.528 s. Both arms still observed 22,920,460,160 logical packet bytes and checked 1,783,600 delta rows across admission and activation.

| Attempt C quantity | Original | Leased |
|---|---:|---:|
| Admission interval | 47.429 s | 46.578 s |
| Activation interval | 24.470 s | 24.135 s |
| Largest sampled VmHWM, also final | 202,540 KiB | 203,284 KiB |
| Direct wait4 ru_maxrss | 197,996 KiB | 199,056 KiB |
| User CPU | 116.950 s | 117.595 s |
| System CPU | 18.321 s | 19.058 s |

The direct child maximum was lower than the largest VmHWM observation in each arm. Both collection methods reported a larger number on the leased arm. Neither method establishes an exact allocator peak. Directory usage peaked at a sampled 115,348 KiB in this attempt. See the [process receipts](wait4/) for the full readings.

## How to read the comparison

The measured span starts at the first scheduled new block and ends at the final checked live answer. Deadline counts for transfers start at each inclusion's original scheduled or actual release and end after its qualifying confirmation and any handover. The separate block metric measures completion from that step's own scheduled or actual release. Do not treat an inclusion as confirmed on arrival. Whole-process CPU and wall time include both owners, setup and final checks. The process peak is read from Linux VmHWM and excludes the full separate storage charge of tmpfs.

History time is nested in admission and activation. These intervals include other work and the intermediate observation. Static receipt totals use the [original accounting definitions](../v10b_live_leases/analyze_lease.py). [FIFO reconciliation](wait4-mix.json) independently reproduces the full timeline for each measured case. Four factors represent initial availability and releases, observed history cost, the rest of owner cost, and remaining service. The other 14 time substitutions are conditional calculations. They do not identify causes. The original case and the leased case are the only measured combinations.

The arms in each attempt ran sequentially on a shared machine in one order. Host load, storage cache and scheduling can change between them. This comparison cannot separate all of those effects or establish a repeatable improvement. SQLite transaction commit, close and reopen on tmpfs provide process-level visibility evidence. They cannot demonstrate persistence through power loss or estimate a physical storage device's latency. These are local transfers with fixed development clocks and no training, quality or external model-use denominator. Production qualification remains unchanged.

## Conditional service requirement

[The queue check](queue_bound.py) applies the [existing monotone FIFO calculation](../v10b_live_leases/checkout_bound.py) to each wait4 arm separately. It uses only measurements from this pair. The four main loop projections require `15h+4` requests per live step. For h greater than one, the alternative uses four statement checkouts per walk, twelve per step. This gives a scale `N_i=15h_i−8` with a total of 1,382,240 units. It measures the difference in checkout counts between paths. It makes no assumption that this many additional removable checkouts remain on the candidate.

Keep that run's prefix, true releases and all non-history service times fixed. Cap any hypothetical history savings on step i by the lesser of its history timer and `b N_i` nanoseconds. The model applies the entire allowed reduction on every step and checks the resulting earliest possible completion times. A monotone search finds the minimum integer b consistent with all the deadlines, or reports impossibility even with the entire history cost removed mathematically. At any smaller cap, a violating interval certifies that this form of improvement alone cannot meet every deadline. [The results](queue_bound.json) give the intervals for inclusion clocks at six and eight seconds. No executed walk removed any checks.

For attempt C the observed aggregate history-time difference divided by the scale is about 1,102 ns per unit. This quotient includes host and timing variation. It provides no per-step guarantee. Holding all the other original measurements fixed, the minimum integer cap consistent with clearing every six-second scheduled-inclusion deadline is 23,855 ns per unit on the original trace. Applying the same normalization to the already leased trace would require a further cap of 21,362 ns per unit. Both failed intervals at one unit below those thresholds run from height 295 to 448. This is evidence against relying on a small uniform checkout saving alone to clear this backlog.

## Reproduction

Use Python 3.11+ with sibling experiments present. The offline commands reconstruct every original process output, check the isolated source if supplied, repeat the first two rejections, compare the measured data streams, recalculate the conditional bound and reject thirteen inconsistent variants.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_live_leases_tmpfs"
python3 -B "$d/verify_tmpfs.py"
python3 -B "$d/test_tmpfs.py"
python3 -B "$d/rejected.py" --folder "$d/rejected_a"
python3 -B "$d/rejected.py" --folder "$d/rejected_b"
python3 -B "$d/queue_bound.py" | cmp - "$d/queue_bound.json"
python3 -B "$d/queue_bound.py" --finite
python3 -B "$d/verify_tmpfs.py" --source "$V10B"
```

For native reproduction use the [sibling instructions](../v10b_live_leases/README.md) to build the isolated library, with a detached V10B reference checkout, separate disposable COPY and successful Cargo JSON stream STREAM. Keep Linux, Rust 1.95.0 and locked offline dependencies. TMPFS points to an executable tmpfs parent with sufficient capacity. The separate run below retains the new output outside the archived evidence.

```sh
set -eu
trial=$(mktemp -d "$TMPFS/child-usage-XXXXXXXX")
dest=$(mktemp -d "$TMPFS/pair-archive-XXXXXXXX")
TMPDIR="$trial" python3 -B "$d/pair_wait4.py" --root "$COPY" --reference "$V10B" \
    --cargo-json "$STREAM" --out "$trial"
python3 -B "$d/verify_tmpfs.py" --source "$V10B" --pack "$trial" --dest "$dest/wait4"
```

To repeat the original launch, use [run_tmpfs.py](run_tmpfs.py) with the same four arguments as pair_wait4.py and a new empty private trial directory. The original runner stops on its first failed offline receipt. Retain that entire trial and never substitute a single new arm.
