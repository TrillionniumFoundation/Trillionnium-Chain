# When was the first positive confirmation actually observed?

**Of 1,250 live batches, 1,152 had the inclusion block completed within six seconds of packet readiness. For 1,107 of those 1,152 the receiving reader had definitely not obtained the first positive confirmation by that deadline.** Across all batches, 30 confirmations definitely met this deadline, 15 straddled it and 1,205 definitely missed. Measured from the earlier construction of each transfer, all 1,250 batches missed. A later repeat query may still return quickly.

This [follow-up](METHOD.md) uses all 25 request services, 1,250 batch occurrences and 2,540 repeat requests of the [identity ledger](../v10b_identity_ledger/README.md). There are 256 entries per batch but just 50 distinct batches after removing fixture repetitions. The additional six clock trials supply 140 positive observations on their own timelines. They are kept separate. All measurements use the original development inputs, committed blocks and local monotonic clocks. There is no external client submission time, independent live network or production qualification in these observations.

## One concrete example

In timed trial 0 the inclusion height is 129. Setting this packet's ready mark to zero yields the following elapsed seconds.

| Event | Time |
|---|---:|
| Inclusion block completion | 0.502138679 |
| Six-second deadline from inclusion ready | 6.000000000 |
| Height 135 packet ready | 6.105406178 |
| Activation has returned on the receiver | 6.604006962 |
| Positive check complete by | 6.693881390 |
| Application completion after handover | 7.789875773 |
| First ordinary repeat demand due | 12.105406178 |
| Actual repeat service starts | 12.388355113 |
| Current-view reply complete at height 141 | 12.395387317 |

The original score floor at the six-second cut required the equivalent of height 129. The qualified local reader reported height 134. It met the floor and had the included transaction. Height 135 had yet to be released. The repeat itself used 7.032204 ms of local handling but 289.981139 ms from its own due time. Neither interval represents the first-confirmation latency.

## Bounds from the original event order

[The original schedule](../v10b_rolling_catchup/stream.rs.in) produces transfers for block i after the batch start Sᵢ and before the binding mark Bᵢ. The unrecorded local construction time X of any particular transfer therefore satisfies Sᵢ ≤ X ≤ Bᵢ. Rᵢ is the encoded packet ready mark immediately before sending. It follows source admission, activation and control generation. The recorded scheduled time Tᵢ is separate from all three marks.

Let j = i + 6. A negative comparison is recorded at i + 5, then a positive at j with observed work delta 12 and required work 12. On the receiving path, Aⱼ is the mark after the activation call and Vⱼ follows state verification and comparison of the scheduled confirmation responses. Thus the first positive result observed through that call lies at F in [Aⱼ, Vⱼ]. The application completion mark Cⱼ follows Vⱼ and includes any handover. The activation operation itself is bracketed by trace fields 11 and 12. First possible ledger visibility, a returned confirmation result, completion of the comparisons and application completion are separate events.

For a start in [s₀,s₁] and an end in [e₀,e₁] the elapsed interval is [e₀ − s₁, e₁ − s₀]. In particular,

* F − X is in [Aⱼ − Bᵢ, Vⱼ − Sᵢ].
* F − Rᵢ is in [Aⱼ − Rᵢ, Vⱼ − Rᵢ].
* F − Rᵢ equals (Rⱼ − Rᵢ) + (F − Rⱼ). The release gap is 6p + (Rⱼ − Tⱼ) − (Rᵢ − Tᵢ), where p is the period. The two packet delays may differ.

For the 25 requested services p is at least one second. The observation necessarily comes after Tⱼ = Tᵢ + 6p. Even a precisely scheduled service cannot meet a six-second confirmation deadline from the **planned inclusion slot** under those conditions. The stronger conclusion about actual construction requires the recorded bounds. Across the 25 services the minimum possible F − X was bounded below by 6,298,965,872 ns. Starting at inclusion packet readiness instead can yield less than six seconds, since that clock starts later.

For comparison the producer captures its own control on j after Bⱼ and by Rⱼ. Its age relative to Rᵢ has the conservative interval [Bⱼ − Rᵢ, Rⱼ − Rᵢ]. This control is matched by the receiving reader. It is a separate, earlier event.

### First-positive age bounds

The count order is **definitely within / indeterminate / definitely late**. A deadline is inclusive. For each rank, sort the lower bounds and upper bounds independently and take the same nearest rank from each. Monotonicity of order statistics guarantees enclosure even when observations depend on one another. Displayed interval endpoints round outwards to milliseconds. Repeating each interval 256 times gives the same nearest-rank bounds for transfer occurrences because every batch has equal size. The last line applies only to producer control.

| Start or event | 6 s | 8 s | Median s | p95 s |
|---|---:|---:|---:|---:|
| Batch start | 0 / 0 / 1250 | 378 / 27 / 845 | 8.704–8.792 | 14.785–14.882 |
| Transfer creation | 0 / 0 / 1250 | 378 / 45 / 827 | 8.679–8.792 | 14.606–14.882 |
| All transfers built | 0 / 0 / 1250 | 394 / 29 / 827 | 8.679–8.710 | 14.606–14.703 |
| Inclusion packet ready | 30 / 15 / 1205 | 494 / 30 / 726 | 8.315–8.401 | 14.104–14.202 |
| Successor packet ready | 1112 / 4 / 134 | 1183 / 2 / 65 | 1.421–1.517 | 8.014–8.111 |
| Source control from inclusion ready | 366 / 289 / 595 | 1184 / 66 / 0 | 5.899–6.396 | 7.597–8.007 |

For the original six-second **scheduled block** metric, 1,117 inclusion blocks and 1,068 positive observation blocks completed by their respective scheduled deadlines. The deadlines differ by 6p. After any handover, just 30 positive observation blocks completed within six seconds of Rᵢ. Within eight seconds of Rᵢ the completed count was 425 versus at least 494 with a positive check by that time. [Per-batch statuses](records/positions.tsv) preserve every occurrence, including late blocks.

## What the unchanged participation checker establishes

The [reader](restore_times.py) reproduces each original report and the extended participation documents. On the same streams it recomputes the strict greedy selection with the [earlier pacing implementation](../v10b_pacer_delivery/intervals.py). The older study's 20 records do not enter the measurements. This check uses the 128-height historical prefix at nominal spacing, then the actual producer ready times. The window covers the last six- and eight-second cuts. We require agreement on selected height, time, score floor and active reader set with the original V10b checker, including its HOLD_NO_GO result. Nine streams exceeded the original one-second binding condition and have no projection. All 25 remain in the timing ledger.

| Allowance from Rᵢ | Eligible streams | Selected heights | With transfers | Own block verified | Sixth packet not ready | Positive within / unknown / late | Verified block but definitely no first positive by cut |
|---|---:|---:|---:|---:|---:|---:|---:|
| 6 s | 16 | 202 | 134 | 132 | 113 | 4 / 0 / 130 | 128 |
| 8 s | 16 | 159 | 110 | 110 | 7 | 47 / 3 / 60 | 60 |

At the six-second cuts, 130 of the 134 selected inclusions had a declared active reader at or above the inclusion height. Of those, 126 definitely lacked the positive read by then. At eight seconds the corresponding counts are 109 and 60. The checker counts paced work credits. It has no rule promising that an included transaction acquires six more successors by that same deadline. Changing the allowance reselects the paced heights. For comparisons on exactly the same targets use the preceding 1,250-batch table.

[Selected cuts](records/cuts.tsv) show the equivalent floor height, highest active reader height (zero means absent), two block markers, classifications of successor activation and first positive, whether the successor was still unreleased and whether the selected height also carries a positive check on an earlier inclusion. Empty selected blocks stay in the ledger with −1 for inapplicable questions. In both TSVs the classification codes 0, 1 and 2 follow the count order above. In positions, block and sixth use their own scheduled deadlines, block_ready uses inclusion readiness through inclusion completion, start and creation use the earlier batch and individual origins, ready and after_sixth use Rᵢ and Rⱼ. The last column uses eight seconds from Rᵢ. The other columns use six seconds.

## Request age versus confirmation age

An ordinary query is due at D = Rⱼ + 6 s or Rⱼ + 8 s. The additional 40 change queries are due at Vⱼ. The actual start Q and completion E satisfy E ≥ Q ≥ max(D,Vⱼ). The observed age from demand is exactly E − D = (Q − D) + (E − Q). If the first positive is still outstanding when the request comes due, the remaining time to that positive is bounded by [max(0,Aⱼ − D), max(0,Vⱼ − D)]. Waiting may include other causes. By Q the earlier check is already complete.

All 2,540 queries took at most 250 ms from Q. Only 1,415 met 250 ms from D. At the original due times the first positive was definitely available from the prior check in 2,335 cases, indeterminate in six and definitely pending in 199. This refers to earlier observation on this service. Availability of a qualified handle at that instant is a separate test.

| Demand type | Count | ≤250 ms from D | ≤1 s from D | Prior check at D, yes / unclear / no | p95 from X, s | p95 from Rᵢ, s | p95 from D, s | p95 from Q, ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| change0 | 40 | 0 | 20 | 40 / 0 / 0 | 11.589–11.606 | 11.305 | 2.203 | 101.537 |
| current6 | 850 | 425 | 759 | 741 / 3 / 106 | 15.802–15.988 | 15.302 | 3.404 | 97.762 |
| current8 | 850 | 405 | 758 | 793 / 1 / 56 | 16.915–17.085 | 16.500 | 1.816 | 99.486 |
| pinned6 | 400 | 270 | 371 | 371 / 1 / 28 | 14.124–14.211 | 13.611 | 1.296 | 0.222 |
| pinned8 | 400 | 315 | 391 | 390 / 1 / 9 | 15.838–15.865 | 15.511 | 0.696 | 0.214 |

The current groups combine ordinary reads of the timed and change trials. The suffix is the delay in seconds, with zero denoting the actual handover event. Historical delivery copies and checks a retained payload. Its timer does not include the earlier native confirmation. At the six-second demand point the retained record had been handed to the schedule in 371 of 400 cases. At eight seconds it had in 390. The same historical view can be delivered after the tip has advanced. These are reply ages on past observations, never new confirmations.

## Independent clock instrumentation

The [clock study](../v10b_observer_clocks/dualtime.py) wraps each measured answer with two additional marker calls. For the actual positive row, take the upper monotonic edge of the before marker and the lower edge of the after marker. The observer verifies the resulting bracket is nested within [Aⱼ,Vⱼ]. The following separate streams use that tighter interval. Labels give prefix height and period in milliseconds.

| Cohort | Batches | Median F − X in s | Original median width ms | Tightened median width ms |
|---|---:|---:|---:|---:|
| clock-128-1000 | 50 | 8.590–8.694 | 92.996 | 10.986 |
| clock-128-1150 | 50 | 8.599–8.792 | 92.278 | 8.113 |
| clock-16-10000 | 20 | 60.167–60.188 | 7.939 | 3.406 |
| clock-16-1150 | 20 | 7.090–7.136 | 83.985 | 4.016 |

The tighter marks can change classification. In the 1.15-second, 128-prefix trial the eight-second classification from Rᵢ narrows from 19 / 2 / 29 to 19 / 1 / 30. No bracket width is transferred to other trials. The clock study's hypothetical real-time deferrals remain separate from these monotonic durations. No conversion from development timestamps to physical service guarantees is made.

## Reproduction

Use Python 3.11+ from this directory. Keep the previous identity ledger as a sibling. REPO denotes the complete experiment checkout at 1bb0fc2f1819eaddf6698716db53519799e59c72 and SOURCE the public V10b checkout at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c.

~~~sh
python3 -B test_clocks.py
python3 -B confirmation_clocks.py --repo "$REPO" --source "$SOURCE"
~~~

[The offline tests](test_clocks.py) independently enumerate duration classifications, rank bounds and request splits, join every prior batch and verify the retained counts. The [complete replay](confirmation_clocks.py) runs the original collectors, restores the identity ledger, checks timing ancestry and reproduces five output files. The first local comparison serialized integer-keyed height maps in a different order from reloaded string keys. The corrected comparison requires exact equality after JSON key normalization, with the stream byte-digest check unchanged. [Trial](records/trials.json) and [request](records/requests.json) records retain exact nanosecond bounds in minimum, median, p95 and maximum order. Threshold keys for response, wait and outstanding time use milliseconds, other threshold keys use seconds. [Pacing](records/pacing.json) retains both selections. No new native process ran. There is no cross-service clock subtraction, per-client timeline, authenticated clock bound or inference about unseen demand.
