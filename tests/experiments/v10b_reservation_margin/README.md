# Reallocating the six-second queue budget

This is a **post-holdout sensitivity study**. The [320-block holdout](../v10b_reserved_horizon/PLAN.md) found that 92 of the gated receiver's steps exceeded the original 300 ms per ordinary block and 600 ms per handover block. The new external observer reserves 500 ms and 1,000 ms respectively. Thus fewer blocks may remain unacknowledged. The original six and eight second measurement deadlines, entire offered sequence and native validation policy are unchanged. Neither allocation is a production parameter.

The new process has the same Linux development setup, [V10b libraries](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c), 128-block prefix, 320 live blocks on a 160 ms wall-clock schedule, 256 transfers per populated block, six empty successors per period, two application record formats and four clean handovers. The queued work remains in an in-process channel between distinct Legacy and AuthenticatedV1 stores. The [driver changes](margin.py) affect only local reservation amounts and five extra timing marks. No native acceptance rule changes. A shorter smoke test also uses all four handovers.

The verifier compares all shared data with the prior gated process, including packet and receipt identities, serialized progress identities, confirmations before and after every reopen, and final recovery. The 51,200 new first positives and all 71,680 total transfers remain in the accounting. Each positive is classified against the sixth successor's original planned start plus six seconds. Rates use all elapsed time from first plan through last completion, including any final drain. These transfer rates do not measure model updates or external adoption.

## Why the controller can move delay upstream

Let P be the fixed request plan, A the actual start, R the release after production, and C the receiver completion. For each item i define k[i] as the smallest number of completed predecessors whose removal makes the sum of remaining reservations including i at most six seconds. Let C[0] denote the starting baseline for an empty acknowledged prefix and use one-based jobs. For empty initial queues, the prior prefix must already be served when the first live item releases.

    A[i] = max(P[i], R[i-1], C[k[i]]) + e[i]
    R[i] = A[i] + u[i]
    C[i] = max(R[i], C[i-1]) + w[i]

Here e captures wake-up, channel and other launch overhead after the necessary releases and completions. The observed production duration is u and residual receiver cost is w. Each nonnegative residual is fixed in a conditional replay. The [calculator](sensitivity.py) reconstructs both real processes at every release and completion before changing the reservations.

Raising any reservation cannot reduce k. With fixed costs and launch residuals, induction therefore makes every new A, R and C at least as late. This precludes improving the original planned deadlines by increasing local reservations alone under those hypotheses. It can still reduce waiting **after** release. Given actual upper bounds on the residual service costs, the FIFO argument in the [earlier proof](../v10b_reserved_service/) bounds that wait by six seconds. The proof makes no claim that the upper bounds will hold in a later service period.

## Results with both clocks

The two diagonal cases are independent actual runs. The other two preserve the respective donor's production, wake and service residuals, changing only the required acknowledgements. All entries include every scheduled block. The paired numbers are misses out of 320 under the six and eight second budgets respectively.

| Source costs | Reservation ms | Type | Late from plan | Late from release | Peak released | Worst after release | Timely positives/s |
|---|---|---|---:|---:|---:|---:|---:|
| Prior holdout | 300 / 600 | Measured | 150 / 129 | 85 / 0 | 20 | 7.424 s | 327.88 |
| Prior holdout | 500 / 1,000 | Replay | 150 / 129 | 0 / 0 | 12 | 4.482 s | 327.88 |
| New costs | 300 / 600 | Replay | 152 / 133 | 91 / 0 | 20 | 7.186 s | 320.36 |
| New costs | 500 / 1,000 | Measured | 152 / 133 | 0 / 0 | 12 | 4.355 s | 320.36 |

The new measured run waited for credit on 196 requests. At its final planned tick 77 were still upstream, 11 released but incomplete and 232 complete. The worst original plan lag was 30.468 s. All observed receiver steps fit the larger allowances, whereas 103 would exceed the smaller ones under these costs. The actual original and new processes consumed 104.26 and 105.96 seconds of CPU during live service respectively. Their total rates were 630.53 and 628.16 confirmations/s. The new allocation protected the released queue in this test. The immutable plan remained overloaded.

## Where service time went

The new marks separate the previously combined state and confirmation interval into complete, disjoint parts. The [full record](summary.json) gives raw sums per 80 consecutive blocks. The table shows mean milliseconds per block, including empty blocks. An 80-block period includes one full handover.

| Receiver interval | First 80 | Last 80 | Overall | Share |
|---|---:|---:|---:|---:|
| Native admission | 88.842 | 212.447 | 151.848 | 60.65% |
| Native activation | 45.319 | 112.249 | 78.681 | 31.43% |
| Read active | 0.629 | 0.622 | 0.622 | 0.25% |
| State equality | 0.014 | 0.016 | 0.015 | 0.01% |
| State root recalculation | 0.772 | 0.757 | 0.766 | 0.31% |
| Ledger accounting | 0.114 | 0.113 | 0.114 | 0.05% |
| Group and view setup | 0.146 | 0.160 | 0.152 | 0.06% |
| Confirmation checks and ID accounting | 9.903 | 17.848 | 13.829 | 5.52% |
| Post-check and handover | 2.247 | 4.289 | 3.362 | 1.34% |
| Decode and target check | 0.859 | 0.802 | 0.817 | 0.33% |
| Dispatch | 0.081 | 0.176 | 0.153 | 0.06% |

Admission and activation accounted for 92.08% of the receiver cost. Their elapsed times combine native checks, state processing and persistence. Inferring the physical database share requires further native instrumentation. The small separate state-root interval measures the explicit observer calculation only. Any root calculations within admission and activation stay charged to those calls. Even removing the entire external equality and root interval could save only about 0.31% of receiver service at these boundaries. All such checks remain enabled here.

## Reproduction

Use Python 3.11+ and keep all referenced earlier experiments. The [verifier](verify_margin.py) restores the original process outputs and checks both the new and previous evidence. Tests cover 72,224 finite observations of monotonicity and reservation limits and four altered records.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_reservation_margin"
python3 -B "$d/verify_margin.py" "$d/observations"
python3 -B "$d/sensitivity.py" | cmp - "$d/summary.json"
python3 -B "$d/test_margin.py"
```

For fresh measurements use Linux, Rust 1.95.0 and the exact offline library stream and linked bytes described by [the earlier study](../v10b_reserved_service/). The reference with the original allocation stays fixed. New timing and any failed conditions are recorded separately.

```sh
set -eu
export RUSTUP_TOOLCHAIN=1.95.0
work=$(mktemp -d)
for stage in smoke margin
do
    python3 -B "$d/run_margin.py" --root "$V10B" --cargo-json "$STREAM" --out "$work/$stage" --stage "$stage"
    python3 -B "$d/verify_margin.py" "$work/$stage" --stage "$stage"
done
python3 -B "$d/verify_margin.py" "$work" --pack "$work/data"
python3 -B "$d/sensitivity.py" "$work/data"
```

The second run used additional timing marks, separate system load and different outstanding work. The two observations cannot estimate isolated timing overhead or prove a reusable service limit. This study uses no network or real user funds, and no result changes the original qualification.
