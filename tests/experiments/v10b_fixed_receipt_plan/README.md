# Fixed receipt targets and a bounded reporting schedule

**Keep the progress floor, the block identities and the complete release ledger separate.** In the seven archives meeting the original opening and floor checks, every selected target with an observed, present reader met the eight-second local completion grade. Six ordinary blocks still missed it. Changing which outputs count after inspecting the answers overstates service.

This exercise addresses the [dynamic participation and complete delivery obligations](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/joint_consensus_qualification.py#L192-L200). The native qualification stays **HOLD_NO_GO** throughout. All delivery times after local completion are calculated. No broker, network or durable observer ran.

## Freeze once, grade twice

Follow the [V10b declaration](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md#L57-L104) with a one-second binding allowance and an eight-second maturity. Keep the first eligible output, then the first ready output strictly more than nine seconds after the last selected one. Emit its identity and original maturity once, using only releases to date. The declared 128 historical blocks are ten seconds apart. The first live release is eligible in these records.

1. The original score checker uses the opening and replacement times supplied to it. A replacement inherits outstanding maturities. We retain explicit departures and the initial score of one, weight two, declared source availability and one accounting unit per binding. Each selected live maturity j raises the minimum to the score of height 128+j. It need not identify that selected block.
2. For each selected identity keep the reader's attendance at its **original eight-second maturity**. Use the observed qualification and leave interval, closed at qualification and open at leave. An anchor after the last live local completion gets no attendance credit, even when the model extends beyond the recording to evaluate the remaining floor. Six seconds is an earlier service grade for those same identities and that same roster. It says nothing about presence at six seconds.
3. Apply the same attendance test to every ordinary live block as a separate service question. Never substitute a later block for a late one, reset a deadline on entry, or remove an absence. Also report the entire local stream without any membership filter below.

The [earlier pacer experiment](../v10b_pacer_delivery/) showed that varying the maturity itself changes the selected identities. Here the controller never changes that maturity and never delays the declared opening to obtain a better result. Excluding a failed declaration from a qualified subset requires seeing the whole trace. A running observer must retain provisional records and any later deficits. It cannot predict which runs will pass.

## What the archives show

[Twenty ordinary trials](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd/tests/experiments) cover 12 [single switches](../v10b_quota_handoff/) and 8 [five-switch runs](../v10b_repeated_switch/). The earlier reader checks both archives, including the three additional pilots excluded by the original studies. Eight main trials exceed the binding allowance. Five more receive BOOTSTRAP_BELOW_CURRENT_FLOOR. Seven pass their **finite score declarations**, s1, s2, s5, s6, s9, s10 and turn-0. Across all 20, 363 live outputs were ready before initial qualification, 40 during a handover gap and 54 would reach their eight-second cut during a gap. These are separate queries over the same streams.

| Seven eligible trials | Total | Owner absent | After recording | Present in window | Present and timely by 6 s | Present and timely by 8 s |
|---|---:|---:|---:|---:|---:|---:|
| Fixed selected identities | 23 | 1 | 5 | 17 | 15 | 17 |
| All live releases including selected | 432 | 4 | 87 | 341 | 252 | 335 |

* The selected six-second misses are s5 h205 and s6 h196. In s6 both selected blocks finish within eight seconds. All six ordinary eight-second misses are s6 h203 through h208.
* In turn-0, h145, h161, h177 and h193 reach maturity in owner gaps. Only h177 is selected. Its row was locally complete after about 0.60 seconds. The gap still prevents a presence claim. Five selected deadlines outlive the recording, s1 h202, s2 h139, s9 h139, s10 h202 and turn-0 h205.
* Keeping the first output, number of targets and strict spacing, a retrospective optimizer can count 16 and 18 hits at six and eight seconds. Its extra hit in each case comes from turn-0. Dropping even the first and spacing restrictions lets an observer choose 23 of 23 each time. Neither choice satisfies the fixed greedy selection. The optimizer retains the greatest hit count for each last index and length, extending only from strictly separated predecessors. Every admissible sequence has such a predecessor, proving optimality by induction.

## Which costs can move

All 1,344 live steps across all 20 trials remain in order. Each record carries the entire [receiver trace row](../v10b_rolling_catchup/stream.rs.in), including the packet identity and every pending and positive response tuple. C is the step's committed timestamp at index 14, after admission, activation, state checks, scheduled confirmation checks and any handover. It is a local observation mark taken just before trace serialization. The schedule assumes the record is available then. It cannot accelerate native confirmations or prove external use.

Count the 215,040 positive transfer observations in their original trials. The fixture reuses workloads across trials. Each cohort of 256 counts once at its first positive result six heights after inclusion. The pending answers remain in the ledger. Measure both the live block and any newly positive cohort from their own inclusion's requested start T or ready time R. With live index i starting at zero, T is 10 seconds plus i times the trial's requested period. R is the recorded ready mark at index 8. Neither clock restarts at confirmation.

| Local grade | Immediate or timed reports, blocks | Count only, blocks | Immediate or timed reports, positive transfers | Count only, positive transfers |
|---|---:|---:|---:|---:|
| T + 6 s | 524 | 299 | 33,792 | 21,504 |
| T + 8 s | 547 | 391 | 57,088 | 32,512 |
| R + 6 s | 553 | 345 | 41,728 | 25,856 |
| R + 8 s | 668 | 457 | 71,168 | 34,304 |

The table assumes zero reporting overhead. Each grade uses all 1,344 or 215,040 observations, including absent, disqualified and late ones. It makes no claim that the declared reader remained active. Rows overlap and cannot be added.

## A causal minimum number of FIFO reports

The [application plan](PLAN.md) caps a report at 16 consecutive step records, one fixture cycle. There are 72 owner intervals. At a scheduled switch, the verified mark at index 13 closes the previous group before the handover. The switching step becomes available only after requalification and belongs to the new group. The final C closes the last interval. Closing signals are observed as events. No group crosses one.

For each record, keep every applicable deadline d. Ignore d less than C **only for timer selection**, since that bit is already late. Let U be the smallest remaining d, or infinity when all are late. To preserve every original grade a dispatch at t must have C ≤ t ≤ U. Equality is timely. Keep the earliest U among pending records. Flush at that tick, at capacity or on closure, whichever comes first. Process an arrival tied with the alarm before firing it. Continue to report rows even when all their grades are late.

In any one interval a consecutive group is feasible exactly when it fits the cap and the last C is at most the smallest U. The timer takes the longest feasible prefix. A longer one would encounter the capacity bound, the next arrival after the earliest U, or the interval boundary. Replace the start of any feasible partition by this prefix. It consumes at least the first original group. Deleting covered groups and shortening a partially consumed group preserves feasibility and cannot raise the group count. Induction on the suffix proves the online minimum.

Waiting time has a different optimum. For any fixed partition, sending each group at its last C minimizes the sum of record waits. [The offline program](schedule.py) tries each legal last cut and minimizes group count first, then this sum. A single pending record available at tick 1 and due at 4 illustrates the distinction. A second arrival at 4 requires waiting to save a report. A second arrival at 5 makes sending the first at 1 optimal for delay. The controller cannot distinguish both futures at tick 1.

* The timer uses **272 reports** instead of 1,344, preserving every grade and the canonical contents of every row. This saves 79.76% of report envelopes under the model. It delays 1,292 steps, averaging 3.160 seconds over all steps. The offline minimum with 272 reports averages 2.905 seconds.
* Count-only flushing at capacity or close uses 104 reports and loses grades as shown above. No reduction in payload, CPU, disk activity or consensus cost follows from an envelope count.

## Allow time to deliver

[The secondary calculation](RESERVE.md) assumes an independent FIFO exporter takes custody by each closing signal and can finish after it. Its nonnegative lag from logical dispatch through final delivery is bounded by b, including scheduling, queueing, serialization and transport. The bound is hypothetical. Its value is not estimated from deployed hardware.

* For guaranteeing every zero-lag grade, necessarily b ≤ min(d−C) over every originally timely bit. Even immediate reporting can take the entire lag. Immediate reporting also proves sufficiency. Over all 20 traces the tight value is **252,649 ns**, from turn-7 h144 confirming h138 at R+6 s. One more tick loses 256 transfer observations. Within the seven accepted score declarations the minimum is 596,722 ns at turn-0 h158 confirming h152. Both are retrospective diagnostics in archive ticks.
* For preserving what immediate reporting guarantees in the worst case, replace d by d−b before applying the timer. With a voluntary total age ceiling W ≥ b, add the cutoff C+W−b. These transformations reduce to the same feasible-prefix test.
* A stronger follow-up asks for the same result as immediate dispatch at **every matched lag** e in [0,b]. An already late bit remains late. For d ≥ C require t ≤ max(C,d−b). Necessity follows by testing e = min(b,d−C). Sufficiency follows because every e where immediate service meets d is at most that critical e. A narrow positive margin thus forces immediate dispatch. This comparison couples the two policies to identical per-record lag. It cannot establish that grouping has no effect on actual lag.

| Mode | Reports | Latest extra age | Rows arriving after final C | Worst lost R+6 positive transfers |
|---|---:|---:|---:|---:|
| No reserve, 1 ns added | 272 | 22.507 s | 158 | 5,376 |
| 1 ms reserved | 272 | 22.508 s | 158 | 512 |
| 1 ms reserved and W = 1 s | 741 | 1 s | 34 | 512 |
| Same two limits and every matched lag | 741 | 1 s | 34 | 512 |

Losses are relative to zero-lag immediate reporting. The first row also loses other grades. In the last three rows only R+6 transfer observations decline, one cohort each in turn-0 and turn-7. Immediate reporting with that same full millisecond loses both as well. The matched-lag policy saves 44.87% of report envelopes with a worst-lag mean age of 0.618 seconds. Arrival after the live window is a model outcome only. Every native operation, original deadline and final recovery check remains unchanged.

## Reproduction and limits

Run from this directory in a complete checkout using Python 3.11 or newer. The optional source is the separate [V10b checkout](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). The default checks the same pinned source files in this repository.

```sh
python3 -B test_plan.py
python3 -B test_plan.py --source "$V10B"
python3 -B finite.py
python3 -B replay.py | cmp - result.json
python3 -B reserve.py | cmp - reserve.json
```

[The tests](test_plan.py) restore the pinned input archives, rerun the original checker and reproduce [the primary ledger](result.json) and [the lag study](reserve.json) byte for byte. Each primary plan lists generation, first and last inclusive height and dispatch timestamp. Coverage vectors contain fixed hits, spaced hindsight hits, unrestricted picks and all live hits. Grade vectors use the four table clocks for blocks and then the same four for transfers.

The [independent enumeration](finite.py) checks all cuts on 20,000 FIFO cases and 6,000 reserved-lag cases. In 990 of 3,000 paired cases the matched-lag rule needs more reports. A further 10,368 spacing cases compare every eligible subset with the optimizer. These are finite counts. The archives were already known and provide no independent performance holdout. Testing a real exporter would require measuring queueing and delivery, verifying custody across closure and replay, and retaining all over-budget events. No experiment here authenticates a participant roster, establishes a network-wide delivery bound or closes native joint qualification.
