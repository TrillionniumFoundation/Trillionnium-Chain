# How many distinct transfers did 2,540 requests confirm?

**Those requests added zero new transfers.** All 2,540 asked for evidence concerning an already confirmed batch of 256 transfers. They returned 650,240 references to the same 12,800 transfer identities. Across the 25 services that scheduled these requests, the original readers observed 320,000 first confirmations counted once per replay of the fixture. They covered 12,800 unique identities after removal of repeated histories. These correlated local trials supply no estimate of external usage or independent operator capacity.

Using the measured live start through completion of all scheduled replies, the ratio of total logical first confirmations to total elapsed seconds is **134.263 per second**. The corresponding repeat activity is **1.066 batch requests per second**, or 272.823 references per second. Adding references to confirmations would report 407.086 per second and overstate logical progress by **3.032 times**. The result is a retrospective rate on a particular synthetic workload and mix of cadences. Production throughput is unknown.

## Four original studies

The [archive reader](archive_reader.py) runs each original collector in a separate Python interpreter. It verifies the generated harness, original reports and pinned participation checker where applicable. We included all full trials, even ones missing time limits. Three timed pilots, two change pilots and two pinned pilots are checked by the original collectors and excluded from all denominators. The four short clock trials are actual declared measurements and stay in the clock group.

| Study | Included streams | Receiver height range | First live confirmations counting each run | Additional current reads | Historical deliveries |
|---|---:|---|---:|---:|---:|
| [timed](../v10b_timed_readers/README.md) | 9 | 129–208 | 115,200 | 900 | 0 |
| [change](../v10b_change_demand/README.md) | 8 | 129–208 | 102,400 | 840 | 0 |
| [pinned](../v10b_pinned_delivery/README.md) | 8 | 129–208 | 102,400 | 0 | 800 |
| [clock, long](../v10b_observer_clocks/README.md) | 2 | 129–208 | 25,600 | 0 | 0 |
| [clock, short](../v10b_observer_clocks/README.md) | 4 | 17–32 | 10,240 | 0 | 0 |

Clock trials have no additional demand queue. The first three rows give the request trials. In each, 120 blocks were already retained, the prefix reached 128 and 80 new heights followed. The first ten heights of each 16-height cycle include 256 transfers each. The next six provide time to reach the installed policy. Inclusion heights in the 80-height interval are 129–138, 145–154, 161–170, 177–186 and 193–202. First positives occur six heights later. A depth-five negative and a depth-six positive belong to the same transfer. Work is two units per block in this fixture, so six successors contribute 12 units against the required 12. These observations do not give finality or execution authority.

## How the join works

The public archive retains block and answer evidence plus checks performed by the original binaries. It does not publish a flat list of every raw transaction ID. We reconstruct positions and compare evidence instead of asserting a second independent byte-by-byte review of those IDs.

For height h let L(h) = 10 floor(h / 16) + min(10, h mod 16). A populated height h uses the half-open integer range from 256 L(h−1) to 256 L(h). The [fixture](../v10b_node_replay/transfers.rs) maps index i to development account slot i mod 4 and nonce 1 + floor(i / 4). This mapping is injective because i = 4(nonce − 1) + slot. The senders and transfer parameters are fixed in this fixture. This index is a reproducible identity class specific to this fixture. It does not imply that account and nonce alone identify a transaction in general.

The [ledger](ledger.py) requires the same network, genesis, parameters and batch size. At every shared height it requires equality of the block ID, encoded length, packet digest, state and receipts. It enforces exactly one such tuple at each of 208 heights, with distinct block and packet identifiers. The original generated Rust callers derive actual transaction IDs from each encoded transaction and check all IDs, inclusion, observed tip and height, caller time, policy and work. The native set of IDs starts from the entire prefix, extends by successful insertions and has the original asserted cardinality. The live completion set counts only first positives and is reconstructed through each owner change. The saved digests of the completed ID set agree across runs at each corresponding change. The [summary](records/summary.json) lists these digests and the source line anchors for all four generated callers. In the timed caller, for example, lines 643–645 pass the prefix identities forward, line 689 constructs the next batch, lines 968 and 1020 extend the uniqueness check and line 1030 counts first positives.

* The 25 request trials cover the same 50 live batches. Forty-five batches receive 50 requests each. The other five, included at 129, 145, 161, 177 and 193, receive 58 each. Their extra requests are triggered at changes at heights 135, 151, 167, 183 and 199.
* Including both long clock trials adds more timed observations of these identical 50 batches. The four short clock trials add ten batches, included at heights 17–26 with confirmations at 23–32. All those blocks and responses match the corresponding portion of the longer prefix under the same observation clock.
* Across all 31 trials this gives 355,840 logical live completion instances but only 60 distinct live batches, or 15,360 transfers. The union of prefix identities contains 20,480 transfers. Its intersection with the live union contains 2,560. The complete history thus contains 20,480 + 15,360 − 2,560 = **33,280** transfers. Summing final per-stream distinct counts would instead give 919,040. Reopening both stores and checking the final history earns no new completion.
* The 31 traces also have 1,390 live depth-five negatives and 2,070 retained switch observations, including 402 positives. The first progress object aliases the first switch. It is checked once. Producer comparisons, prefix processing, switch checks and end-of-run rechecks are kept separate from additional caller demand.

[Batch ledger](records/batches.tsv) lists the inclusion block, exclusive-stop range, first confirmation height, exposure counts and demand by role. 'first' counts request-trial live occurrences and 'clock' counts additional clock-trial occurrences.

## Request identity is different from response identity

An actual request has study, trial, role, inclusion and delay. A demand template drops the trial and groups the current-view studies together. A response is identified by inclusion, observed block and observation clock within this catalogue, checked against its serialized size and digest. Distinct payloads can serve the same transfer. Identical payloads can serve different requests.

| Use | Requests | Transfer references | Distinct payloads | Same view as first positive |
|---|---:|---:|---:|---:|
| Timed current | 900 | 230,400 | 242 | 184 |
| Ordinary current in change runs | 800 | 204,800 | 181 | 17 |
| At actual changes | 40 | 10,240 | 5 | 40 |
| All current | 1,740 | 445,440 | 302 | 241 |
| Historical | 800 | 204,800 | 50 | 800 |
| Union | 2,540 | 650,240 | 324 | 1,041 |

The 6 s and 8 s requests use the producer's recorded ready mark for the sixth successor. A change request uses that successor's actual verification mark. There are 105 inclusion-and-delay slots. Keeping current and historical demands distinct gives 205 templates. A current read asks the serving owner for its current observed view. A pinned read copies and checks the saved sixth-successor response and makes no fresh native confirmation call at delivery. The historical/current intersection has 28 payloads, giving 302 + 50 − 28 = 324. Repeated payload lengths sum to 655,934,620 bytes, with 83,677,780 bytes across unique payloads. These are local serialized lengths. Actual network traffic was not measured.

In [the view ledger](records/views.tsv) each active demand uses caller time equal to the genesis timestamp plus ten seconds per observed height. Outside active demand, the prefix replay can use the prefix-end timestamp. Across the relevant prefix, live, switch and demand records we found 40 inclusion-and-view pairs with multiple clocks and different digests. Matching by height pair alone would conflate them. This is also why the response digest count cannot replace the transfer denominator.

## Rates with the endpoints held fixed

Periods vary between and within studies. All rates use the sum of counts divided by the sum of the matching durations. Every trial's first live height is scheduled ten seconds after its own monotonic origin. The nominal observation window spans 80 periods from that start for the long trials. 'Offered' divides scheduled transactions by that planned duration. 'At cut' counts only positive batches actually committed by that cut. 'At last' uses the actual last block completion. 'Drained' extends the same start to the recorded completion of all queued requests. 'On time' also requires committing the positive's observation block within its original six-second schedule budget. 'Process' uses the full binary wall time including initialization and recovery. The final two columns use the drained duration and count batches per second and references per second. Other rate columns count first-confirmation instances per second.

| Study | Drained seconds | Offered | At cut | At last | Drained | On time | Process | Requests | References |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed | 796.038 | 160.000 | 133.333 | 146.821 | 144.717 | 100.337 | 59.730 | 1.131 | 289.434 |
| change | 840.957 | 130.612 | 126.694 | 129.487 | 121.766 | 119.635 | 55.418 | 0.999 | 255.709 |
| pinned | 746.382 | 148.837 | 134.698 | 143.451 | 137.195 | 124.505 | 58.230 | 1.072 | 274.390 |
| request_trials | 2,383.377 | 145.985 | 131.387 | 139.782 | 134.263 | 114.715 | 57.814 | 1.066 | 272.823 |

Only 1,125 of the 1,250 batches had completed at the original planned end. Only 2,170 replies were complete then, with 2,217 already due. At the last block commitment 179 requests still needed completion. Dividing eventual successes by a shorter planned interval silently counts work after the cutoff. Dividing 12,800 unique identities by the sum of 25 trial durations answers a different question about repeated coverage. It gives no estimate of fresh sustained demand. Dividing by the sum of query execution times alone drops scheduling, intervening work, readiness and queuing.

Six seconds here is a block deadline. If inclusion is scheduled at time T with period p, its first positive observation block is scheduled at T + 6p. In these request trials p is at least one second and commitment strictly follows scheduled release. No transaction in these fixtures reaches commitment within six seconds of its **own planned inclusion slot**. A positive counted on time under the observation-block budget is compatible with that fact. The earlier verification point puts 1,075 batches inside the block budget, compared with 1,068 using recorded completion after any scheduled handoff.

## A joint service diagnostic on the same batch

[The joined table](records/joined.tsv) has one row per study, trial and live inclusion. The ordinary and change fields are latency classes measured from the actual demand times. Zero means at most 250 ms, one means above 250 ms through one second, two means above one second and −1 means no change demand was scheduled. Every row has two ordinary obligations. Only 40 rows have an additional change obligation.

For each response budget, regular requires the observation block to meet its six-second budget and both ordinary replies to meet the response budget. All adds any scheduled change request. Gate additionally requires the full stream's original startup, block and binding checks to pass. The original gate passed on 11 of the 25 streams. Both rate columns retain the full time of **every** included trial, including failed gates. They multiply qualifying batch counts by 256 and divide by the drained seconds. These intersections are additional retrospective diagnostics. They do not change protocol rules or certify external delivery.

| Study | Budget | Batches | Regular | All | Gate | All / s | Gate / s |
|---|---|---:|---:|---:|---:|---:|---:|
| timed | 250 ms | 450 | 107 | 107 | 0 | 34.410 | 0.000 |
| timed | 1 s | 450 | 271 | 271 | 0 | 87.152 | 0.000 |
| change | 250 ms | 400 | 133 | 119 | 108 | 36.225 | 32.877 |
| change | 1 s | 400 | 389 | 371 | 330 | 112.938 | 100.457 |
| pinned | 250 ms | 400 | 239 | 239 | 136 | 81.974 | 46.646 |
| pinned | 1 s | 400 | 349 | 349 | 199 | 119.703 | 68.255 |
| request_trials | 250 ms | 1250 | 479 | 465 | 244 | 49.946 | 26.208 |
| request_trials | 1 s | 1250 | 1009 | 991 | 529 | 106.444 | 56.820 |

The categories overlap strongly. For 250 ms on 1,250 batches the three marginal counts for commitment, first reply and second reply are 1,068, 695 and 720. Their product under an independence model predicts 342.03 joint matches. The actual joined regular count is 479. With only the three marginals, the joint count can be anywhere from max(0, a + b + c − 2n) to min(a,b,c). The lower bound follows by overlapping failures as little as possible. The upper bound follows by nesting the successes. Both are attainable. For this example they span 0 to 695.

Every one of the 50 origins met the commitment budget at least once. Just 20 met it in all 25 services. When all scheduled replies must also pass, all 50 origins succeeded at least once at either response budget. Zero succeeded every time at 250 ms and only 12 did so at one second. These are empirical counts on the reused fixture, with no independent-sample interpretation.

## Clock boundary and reproduction

The six clock trials use separate external wall samples. A conditional unit-rate clock anchored to the retained prefix would defer 136 of 224 sampled receiver-admission starts, including 66 of 80 in each long run. The two ten-second controls have none. This conditional check is unavailable for the other 25 services. All actual development timestamps still advance ten seconds per height. The nominal offer under that spacing would be 2,560 transfers per 160 seconds, or 16 per second, assuming the same occupancy and timely processing. The accelerated local replay measurements do not establish that wall-clock service level, production eligibility or finality. Original qualification stays HOLD_NO_GO.

The [per-stream ledger](records/streams.json) preserves independent receipt identities and nanosecond endpoints. [Period groups](records/periods.json) separate cadence and prefix size. Zero event counters may be absent on streams with no queue. Counterfactual deferral is only measured in clock trials. The aggregate of all 31 reports carries counts only. It has no combined service rate.

Run from this study directory on Python 3.11+. REPO is the full public checkout containing the four studies and their original dependencies, captured at 1bb0fc2f1819eaddf6698716db53519799e59c72. SOURCE is the V10b public checkout at 7f00287d4b0a1a6af9bc55d33b002afc1de5556c with the pinned participation checker and development parameters.

~~~sh
python3 -B test_ledger.py
python3 -B ledger.py --repo "$REPO" --source "$SOURCE"
~~~

[Tests](test_ledger.py) require only the local records and standard library. They enumerate all 33,280 transfer slots, recompute overlap and request counts, independently join deadlines and exhaust all membership tables with up to five rows and three predicates. The second command regenerates the six result files and compares their exact bytes. An optional fresh output directory is accepted through --out. No Rust code was rebuilt and no new transactions or time samples were generated. The work checks retained evidence and original program semantics. Repeating the original in-process ID and byte assertions would require fresh native runs.
