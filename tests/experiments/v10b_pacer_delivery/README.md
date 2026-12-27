# Which paced outputs did a reader actually check by their deadlines?

**Two archived readers met their declared score floors before they even began to admit the corresponding selected blocks.** The difference matters for the [dynamic participation and complete delivery obligations](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/joint_consensus_qualification.py#L192-L200). A score observation alone cannot establish service of a given identity.

## Two observations from the same local clock

At a six-second service allowance, the two saturated single-CPU runs below each had two selected live outputs. The second selected output raised the required score to the equivalent of height 130, independently of its actual height. In both cases the reader was declared active, the deadline fell inside the measured window, and the original finite score checker accepted the record. The result holds both with continuous visibility and with an explicit departure and reentry.

| Run | Selected height | Minimum height | Declared reader height at deadline | Seconds until admission even began | Seconds until completion |
|---|---:|---:|---:|---:|---:|
| s5 | 192 | 130 | 184 | 1.125353 | 1.281106 |
| s6 | 183 | 130 | 178 | 0.577667 | 0.749710 |

The measured joining reader uses a serial path. Without an admission call it could not have activated that output through this path. This conclusion does not depend on how much of a late acknowledgement was overhead. For eight seconds both readers verified both selected outputs inside the measured window. In s6 **6 of 80** ordinary live releases still finished late under the same release clock. Thus the selected identities alone do not account for every release either.

## What was counted

The inputs are [twelve shared-quota streams](../v10b_quota_handoff/) and [eight streams with five handovers](../v10b_repeated_switch/) at [the evidence commit](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/20cdfdda42d4e3f8d89980a192fb24e3458fb3fd). The experiments were separate. Each stream is evaluated independently. The 20 main streams contain 1,344 live blocks and retain their original release and observation times. The three original pilots are verified but excluded. The source is [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c).

The original adapters assume a one-second binding-to-ready allowance, a declared available source, one bookkeeping resource unit per binding, an initial score of one and two units of work per block. The historical 128 releases are declared ten seconds apart. The live clock uses the actual ready mark immediately before send. The live binding interval starts after transfer construction. These are development declarations, with no authenticated physical-time or network guarantee.

One single-switch and seven repeated-switch runs exceeded the binding allowance. [The results](fixed.json) keep their durations and all-release misses and leave their participation projections undefined. For the remaining twelve streams we use the [original earliest sustainable score cuts](../v10b_quota_handoff/entry.py) for each generation, including all earlier maturities. A reader can be absent at a deadline even after it finishes its initial history. Each switch either retains visibility by assumption or explicitly removes the generation at departure and requalifies the next generation after the recorded checks. The unchanged finite checker confirms the active set at every selected deadline. All 48 fixed declarations retain its HOLD_NO_GO result for native qualification.

| Delay | Reader assumption | Selected live obligations | Absent | After window | Before admission | In progress | Checked |
|---|---|---:|---:|---:|---:|---:|---:|
| 6 s | Continuous | 47 | 22 | 2 | 2 | 0 | 21 |
| 6 s | Explicit departures | 47 | 23 | 2 | 2 | 0 | 20 |
| 8 s | Continuous | 42 | 19 | 5 | 0 | 0 | 18 |
| 8 s | Explicit departures | 42 | 20 | 5 | 0 | 0 | 17 |

Each row counts obligations across the same twelve records. The rows are alternative declarations and must not be added. An absent reader is counted first. A declared active reader after the last live completion is counted as outside the measured window. Extending the checker window cannot prove retention until that maturity. Remaining rows use [the actual receiver marks](../v10b_rolling_catchup/stream.rs.in) at indices 10, 13 and 14.

* A is immediately before the admission call. A deadline strictly before A is definitely too early for that reader.
* V follows successful activation, state and ledger checks and all scheduled response comparisons. A deadline in [A,V) is inconclusive for the underlying verification instant. V by the deadline establishes completion of those local checks.
* C follows any planned handover on that step. This is the application completion metric, including any recovery overhead. It differs from the block or transfer's later consensus status.

## Exact delay bands

[The interval calculation](intervals.py) considers a continuous reader ready by the first live six-second maturity, with the same one-second binding bound G. This retains seven streams. Eight were already outside G, and five others had not completed startup by that first deadline. For this question only, retain the original declared view through every pending maturity. Timing comparisons tell when the local work was observed. They cannot establish the retention of that view after the last measured completion.

Write R for increasing live release times and D for an integer allowance from six to eight seconds. All historical outputs are paced and the first live output is always eligible under the strict separation rule. Number the selected live outputs p₁, p₂, … in order. Subsequent selection is the first release with R[pⱼ₊₁] > R[pⱼ] + G + D. This is the [declared participation rule](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md#L57-L93).

For fixed selected identities, every skipped output k following pⱼ requires D ≥ R[k] − R[pⱼ] − G. Only the last skipped one is needed, including after the final selection. Every next selected identity requires D ≤ R[pⱼ₊₁] − R[pⱼ] − G − 1. These inequalities are necessary. They are also sufficient by induction on the next greedy selection. Their intersection with the requested domain is the exact closed integer interval for that selection. Starting at the first tick after each interval enumerates all selections without scanning billions of ticks.

On this single increasing path, each selected live output adds exactly two to the floor. The j-th maturity requires a local view through the j-th live block. The continuous adapter records that view at C[j]. Consequently the four thresholds for a fixed selection are

| Bit | Minimum D | Meaning when satisfied |
|---|---|---|
| F | max over j of C[j] − R[pⱼ] | Every declared score is sufficient |
| A | max over j of A[pⱼ] − R[pⱼ] | No deadline strictly precedes the admission mark |
| V | max over j of V[pⱼ] − R[pⱼ] | Every selected local verification mark is on time |
| C | max over j of C[pⱼ] − R[pⱼ] | Every selected application completion is on time |

Equality counts as on time. The checker resolves maturities after events at that tick. C implies F since pⱼ ≥ j and completions are ordered. C also implies V and A. A alone proves no successful service.

Increasing D moves each surviving pⱼ weakly later by induction and can remove a suffix of selections. Thus the F threshold cannot increase. In contrast the identity-specific thresholds can increase. In s6 an allowance of **6,946,492,290 ns** selects heights 129 and 187. Both complete on time. At one more tick the second selection changes to height 188. Its completion needs 6,999,862,981 ns and the declared score still passes. This is exact integer accounting on a fixed record, without claiming nanosecond measurement accuracy. Binary search on selected packet success can skip a feasible interval.

[The compressed results](bands.json) cover all 2,000,000,001 allowances separately for each of the seven streams. Each band gives its endpoints, selected heights and the four thresholds in F,A,V,C order. Consecutive ticks with identical bits are coalesced. The 89 bands receive 178 endpoint checks from the original source-pinned checker. The endpoint digest commits to the ordered list of tick, checker input digest and output digest. The checker verifies the declared score path. The identity-specific comparisons are independent calculations.

## Finite check and scope

[The independent clock simulation](finite.py) handles arrivals, view completion, eligibility and maturity tick by tick. It covers 20,736 combinations of four-release streams and binding allowances, or 165,888 stream-delay cases. Its 82,432 maximal selection intervals match both the selection list and all four gates. The 321 transitions from successful to late selected completion all changed identity. They are enumeration counts, not probabilities.

A three-release example suffices. Use relative releases (0,3,4), pre-admission marks (0,3,7), completion and verification (1,4,8), and G = 1, after an already paced history. At D = 1 the first two are selected and on time. At D = 2 the first and third are selected. The second score is present but the third release's admission mark is later than its deadline. With at most two releases the selected set can only lose the second as D rises, so this particular reversal is impossible.

This is a finite test for a positive-weight ordered branch in one local development process. It does not authenticate producer coverage, the live cohort, resource costs, all branch visibility, an independent transport service, or production progress. It does not alter or reject the conditional floor proposition. The practical addition for future evidence is to retain each original selected output identity and deadline alongside the declared floor, reader generation, admission, completion and coverage end. Native joint qualification remains **HOLD_NO_GO**.

## Reproduction

Use Python 3.11+ and a complete checkout with the sibling experiments. The test restores the original observations, reruns the earlier qualification reports, tests the interval theorem and reproduces both JSON files byte for byte. By default it checks the six source digests in the current repository. An optional path reads the separate pinned candidate directly.

```sh
python3 -B test_pacer.py
python3 -B test_pacer.py --source "$V10B"
python3 -B finite.py
```

No native compilation, retiming, new hardware observation or network operation is required.
