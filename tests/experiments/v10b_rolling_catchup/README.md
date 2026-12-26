# Rolling catch-up across an application handover

A fresh AuthenticatedV1 node caught up on a 128-block history, then consumed 16 or 80 new blocks from an independent Legacy producer. Nine separate Linux processes including a shorter smoke test used the same external executable, development settings, linked libraries and [V10b source](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The original Node implementation, target checks, persistence and confirmation decisions were unchanged.

Three findings matter for service planning.

* A six-second finite deadline derived from the first dense trace failed in one of three fresh runs at the fitted interval. Holding arrivals constant, changes in measured service costs were sufficient to account for the miss.
* At a separately chosen 954 ms start interval, both runs reached the first live six-second cut **after the database reopened and before all outstanding responses had been verified again**. Counting this reader at that cut depends on what the application can prove about retained views during the transition.
* Crediting spaced score growth obscures some late packets. The original declared participation checker kept **HOLD_NO_GO** in all 64 projections.

## Native runs

All times below use a monotonic wall clock. Starts are requested production intervals, with actual starts, releases, dequeues and completions recorded separately. The first production starts no earlier than ten seconds after the receiver starts. Zero spacing launches the next production immediately after the previous send. No future live packet is precomputed.

| Stage | Start interval | New blocks | Prefix s | Peak held | Worst live s | Over 6 s | New positives/s |
|---|---:|---:|---:|---:|---:|---:|---:|
| steady | 10 s | 16 | 6.412 | 1 | 0.301 | 0 | 17.06 |
| paced | 250 ms | 80 | 6.702 | 2 | 0.280 | 0 | 643.00 |
| busy | 0 | 80 | 6.695 | 51 | 7.266 | 12 | 1174.65 |
| edge | 61.985919 ms | 80 | 6.760 | 41 | 5.985 | 0 | 1176.06 |
| edge2 | 61.985919 ms | 80 | 6.853 | 41 | 6.396 | 4 | 1132.96 |
| edge3 | 61.985919 ms | 80 | 6.725 | 40 | 5.846 | 0 | 1190.71 |
| renew | 954 ms | 16 | 6.987 | 1 | 0.297 | 0 | 177.66 |
| renew2 | 954 ms | 16 | 6.858 | 1 | 0.317 | 0 | 177.69 |

The smoke test used 16 archived plus 16 new blocks. All other runs recovered the exact [128-block development history](../v10b_history_scaling/). The receiver completed it after six seconds and before eight seconds in each run. It had already caught up before the first new release. **Startup did not overlap new releases** in these measurements. CPU work to build and check the original archive precedes the prefix timer. The producer and consumer use threads of a single process on a shared machine, independent stores, and a bounded in-memory FIFO with space for the entire live suffix. Encoded packet bytes are accompanied by comparison data. There is no transport measurement.

Each 16-block period has ten batches of 256 valid transfers and six empty blocks. Each block adds two work units. The development packet timestamp advances ten seconds per height even when the wall-clock schedule runs faster. In the archive the receiver uses the prefix tip's observation time throughout. During live service both nodes use the same advancing development observation clock. The new source checks its target, makes, admits and activates, reads state and obtains full control responses before release. The receiver checks encoded bytes and target, admits and activates, compares the complete state, recomputes the root, checks ledger accounting and compares serialized confirmation answers at five and six successors. Every shared height across schedules has the same packet, state, receipt and response identities.

A live completion includes the receiver checks and any handover. Peak held counts released packets up to but excluding completion, including service. The busy stage held up to 4,068,588 encoded bytes. This excludes comparison objects and retained history. For the eight long-prefix runs, none of the **live** service intervals exceeded eight seconds. These six and eight second budgets are measurement scenarios from [the earlier bootstrap study](../v10b_bootstrap_service/), with no production deadline inferred.

Each rate divides distinct new first positives by first release to last completion, including idle periods and any final drain. It excludes initial setup and the subsequent terminal recheck. The 144-height runs each ended with 23,040 distinct transfers including 2,560 new positives. At 208 these counts were 33,280 and 12,800. Never add repeats. These rates characterize a local development trace. They do not estimate model training, quality, adoption or a sustainable network rate. A live service interval is distinct from a confirmation wait. For example the steady batches waited 59.75 to 60.25 seconds from local inclusion completion through the sixth successor.

## A finite cost calculation and three held-out comparisons

Let R be a recorded source release, C a fully checked receiver completion, and define w[i] = C[i] - max(R[i], C[i-1]). The prefix has finished before R[1]. The cost includes any scheduling delay after both release and prior completion. Service on one host can depend on the producer.

Expanding the recurrence by induction gives

    C[j] - R[j] = max over i <= j of (sum(w[i..j]) - (R[j] - R[i])).

For fixed costs and uniform releases the deadline D requires every singleton cost at most D. If so the least nonnegative integer spacing is

    max(0, max over i < j of ceil((sum(w[i..j]) - D) / (j-i))).

Each suffix is necessary and the maximum suffices. At six seconds the busy trace gave 61,985,919 ns, leaving a modeled 21 ns margin. At eight seconds it gave 36,669,464 ns. The [calculator](service.py) tests the boundary and its predecessor for each trace and checks every observed recurrence. A new process with the fitted **start** spacing has variable release spacing and variable costs.

| Trace | Equal releases, busy costs | Actual releases, busy costs | Equal releases, new costs | Observed worst |
|---|---:|---:|---:|---:|
| edge | 5.999999979 s | 5.998 s | 5.987 s | 5.985 s |
| edge2 | 5.999999979 s | 5.995 s | 6.401 s | 6.396 s |
| edge3 | 5.999999979 s | 5.993 s | 5.853 s | 5.846 s |

Only the last column is measured directly. These substitutions establish sensitivity and provide no causal separation of the underlying resources. The busy producer released 80 packets across 3.631 seconds and the receiver finished after 10.897 seconds from first release. A finite deadline can be met with a growing queue. Long-run service requires separate bounds on all later arrivals and work, including increasing history cost.

## Application ownership and the first live maturity

At height 135, one batch at height 129 is positive and six batches are pending. The receiver checks all seven responses on demand and writes query identities, work and full response bodies to a 4,038,520-byte application file. It syncs the new file, renames it and syncs the directory. It clears live batches and credited live IDs, closes Node and reopens the same database. It verifies active state, rereads the saved data, restores the outstanding requests, repeats all seven full response checks and rebuilds the one live credit set. Production continues during this ordered operation. In busy, two new packets became ready between departure and renewed eligibility. No repeated response is counted twice. At the terminal tip both owners close and reopen, read every block, compare active state and recompute all final answers.

This is a planned application transition inside a live process. Prior history IDs, control responses and the clock remain in memory. Application ownership is separate from the native activation generation, which remains at height 135 through the reopen. There is no partially executed request, process loss, power-loss recovery, external payment or protocol upgrade.

Let S be the start spacing, A the first live release and L and Q the departure and fully checked return at height 135. Define l = L - A - 6S and u = Q - A - 6S. This preserves measured launch error and service delays inside the offsets. At D = 6 s the first maturity falls in the gap exactly when

    6S + l <= D < 6S + u.

For fixed offsets the inclusive integer range is floor((D-u)/6)+1 through floor((D-l)/6). The intersection from paced and steady is [947,108,780, 962,303,312] ns. A planned 954 ms trial and a repeat used this interior value. The worst fitted departure allows 49,819,873 ns of upward shift. The earliest fitted return allows 41,347,325 ns downward at integer resolution. The smaller bound controls the two-sided margin. Tests check one nanosecond beyond it. These conditional bounds hold only for offsets within that envelope.

| Trial | Maturity after leave | Maturity after reopen | Remaining to checked return |
|---|---:|---:|---:|
| renew | 45.595 ms | 1.982 ms | 63.650 ms |
| renew2 | 53.053 ms | 5.156 ms | 79.458 ms |

## Declared participation and limits

[The adapter](membership.py) invokes the unchanged [V10b checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/dynamic_participation_v1.py). It checks the six pinned input sources. It replays the eight long-prefix runs with two delay scenarios, two ownership declarations and two window endings. Historical release times are **declared** every ten seconds. Live binding starts just before packet creation. Real release and service observations are added to the history clock. The model uses a one-second binding budget, score one at genesis, weight two, a declared available source and one bookkeeping resource unit per binding. None authenticates physical cost or proves global availability.

* In a continuous declaration the reader is assumed to retain the previous checked view until the new one is fully verified. This is a premise requiring independent support.
* In a renewal declaration it leaves after saving progress, joins a second session at reopen and qualifies only after full replay of the handover. The reader is absent at the six-second h129 cut in both 954 ms runs and present at the h137 cut. Under continuity it is counted at both cuts. No deadline is reset.
* The measured-stop window ends with the final live completion. Twelve of 32 declarations retain an explicit censored deadline. The other 32 extended windows conditionally hold verified views through the last selected maturity. These extra intervals are assumptions. All 64 cases keep production activation off.

The checker credits only releases strictly farther than the binding plus delivery budgets from the preceding selected release. In busy the sole selected live block was h129. Its deadline matured with the required score even though twelve subsequent packets exceeded six seconds. The [cohort record](cohort.json) and [all-packet summary](summary.json) must be reviewed together. This experiment neither establishes general chain growth, common prefix or chain quality nor closes the joint qualification.

## Verification and replay

Use Python 3.11+ with the neighboring experiment directories intact. Set V10B to an unmodified checkout at the revision above. The [verifier](verify_stream.py) restores original process output bytes from shared history and independently compressed pieces, checks each receipt digest and checks the shared history and all overlapping live data. The tests cover 10,890 small FIFO cases, 60,192 membership boundary cases and four changed observation records.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_rolling_catchup"
python3 -B "$d/verify_stream.py" "$d/observations"
python3 -B "$d/service.py" | cmp - "$d/summary.json"
python3 -B "$d/membership.py" "$V10B" | cmp - "$d/cohort.json"
python3 -B "$d/test_stream.py" --source "$V10B"
```

For fresh runs use Linux, Rust 1.95.0 and the matching locked offline test-profile Cargo JSON stream and linked bytes described in [the earlier observer](../v10b_confirmation_overlap/). The script compiles only an external observer. All stages use independent temporary stores and the same blank initial state. The pinned edge interval stays fixed on a new host. The summary reports whether the busy trace reproduced the original threshold. New timings and any missed budgets must be kept as observed.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
for stage in smoke busy steady paced edge edge2 edge3 renew renew2
do
    python3 -B "$d/run_stream.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_stream.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_stream.py" "$work" --pack "$work/data"
python3 -B "$d/service.py" "$work/data"
python3 -B "$d/membership.py" "$V10B" --folder "$work/data"
```

The nine independent receipts are [under observations](observations/). The first attempt to verify a new-stage archive before its receipt existed stopped as required. Once the native job finished, every restored stdout and receipt was compared byte for byte with its original. An initial test of the two-sided margin used only the departure endpoint. The corrected test checks both endpoints and the exact limiting side.
