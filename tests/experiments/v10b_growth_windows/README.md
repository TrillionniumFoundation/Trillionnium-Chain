# How much signed growth fits in a wall-clock window?

**The development reference created 65,533 accounts by signed transfers in 10,856.265199211 service seconds.** That is 6.0364 transfers per second averaged over one finite job. Every full hour within that job contains reports covering at least 12,284 new transfers. The times of the underlying activations are much less certain. Even an assumed 6 s cap on progress reporting delay supports only a 4,352-transfer lower bound in an arbitrary hour. The recording supplies no such cap.

This is an offline audit of the completed 25% CPU tmpfs run at [V10b 7f00287d](https://github.com/TrillionniumFoundation/Trillionnium-Chain/tree/7f00287d4b0a1a6af9bc55d33b002afc1de5556c). It reuses one service, one development ledger and one final export. There is no new execution, replica, hardware comparison, production qualification or receipt of a customer submission. The earlier disk-full run remains a separate outcome.

## What actually changed?

The [service transcript](../v10b_growth_metering/record_tmpfs.json) includes 16 active population reports at heights 16 through 256 and a separate export report after recovery at 257. The audit matches the exported native JSON digest to both the [current-root check](../v10b_growth_metering/root_tmpfs.json) and the [historical walk](../v10b_growth_readback/tmpfs.json). Both report the same 439,197,696-byte SQLite database digest, tip and root. The old [walker](../v10b_growth_readback/walk.py) checked the parent path, all 257 transitions, the retained snapshots and reversal. This replay consumes its archived rows. It does not reopen a raw database or independently verify the history from block bytes.

| Quantity | Result at 257 | Meaning |
|---|---:|---|
| Accepted and active synthetic transfers | 65,533 | 255 × 256, then 252 and 1. Four senders with aggregate nonce increment 65,533 |
| Permanent accounts | 65,537 | Four initial accounts plus one fresh recipient per transfer |
| Other current keys | 25 | Five base keys and twenty immature rewards |
| Logical changed account keys summed across blocks | 66,558 | 65,533 recipients plus 1,025 sender changes, counting each key once per height |
| Other changed keys summed across blocks | 751 | 257 issuance updates, 257 reward insertions and 237 reward removals |
| Transfers with at least six successors | 64,256 | Heights 1 through 251. The other 1,277 fall short of the depth condition |
| Customer admission, work-qualified observations, delivered confirmations, provider service and training updates | unknown | No such records are joined to these transactions |

The [fixture](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store/growth_reference_tests.rs#L241-L379) constructs, admits and activates packets locally. The last activation pauses before publication, then recovers on reopen. A second reopen checks equality. Counting admission, recovery and the second read separately would duplicate work. The h257 export adds **one** active transfer and moves **256** earlier transfers across the simple depth screen. The [actual observation logic](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-pon-node/src/store.rs#L6990-L7086) additionally checks membership, ancestry, time, required work and freshness. A depth screen sets a ceiling of 5.9188 distinct potentially confirmed transfers per service second through that terminal tip. Observed positive receipt throughput remains unknown. A later query could cover older transfers, so new depth crossings in a short window do not even bound the number of replies in that same window.

### Ledger reconciliation

The source index in [sources.json](sources.json) binds the devnet and ledger profiles, [wire encoding](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-protocol/src/pon_wire.rs#L277-L299) and [fee application](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L1974-L2002). A tag-1 envelope is 159 + 40 = 199 bytes. The two packet framing bytes per item do not enter the envelope fee. Each transaction moves one development unit and charges 100 + 199 × 1 = 299 units.

[The per-height audit](heights.tsv) independently reconstructs rewards from post-state totals. Write L(h) for locked rewards, R(h) for new reward and n(h) for the fresh accounts. Set R(h) = 0 for h ≤ 0. The [reward rule](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs#L3526-L3547) and twenty-height maturity imply

    R(h) = L(h) − L(h−1) + R(h−20) = 1,000 + 299 n(h)
    Balance(h) − Balance(h−1) = R(h−20) − 299 n(h)

Both equations hold at every height. Gross sender debits total 19,659,900 including 65,533 principal and 19,594,367 fees. Fees and 257,000 issuance produce 19,851,367 reward units, of which 18,377,928 have matured and 1,473,439 remain locked. Final account balances of 38,783,561 plus locked rewards equal 40,257,000 issued. The producer is already a sender at every affected height, including the single transfer from sender 0 at the boundary. Logical delta entries do not measure physical writes. These development units do not establish external revenue, storage payments or provider break-even.

## Evidence visible within the service interval

All windows are (s, s + D] in integer nanoseconds with 0 ≤ s ≤ T − D. T includes start-up, the boundary interruption, both reopens and wrapper time through service completion. The final report is seen at 10,855.873985162 s. The service ends 0.391214049 s later. The 262.695261201 s from the 256 report to the final report include more than the last activation.

| Window seconds | New signed transfers reported, min–max | Native range if progress lag ≤ 6 s |
|---:|---:|---:|
| 6 | 0–4,096 | 0–7,936 |
| 60 | 0–4,096 | 0–7,936 |
| 160 | 0–8,192 | 0–12,032 |
| 800 | 0–16,384 | 0–20,224 |
| 1,800 | 4,096–24,576 | 256–28,416 |
| 3,600 | 12,284–36,864 | 4,352–40,704 |

[Window records](windows.json) contain the minimum, earliest minimizing start, maximum and earliest maximizing start in that order for each metric and duration. Starts are nanoseconds. Each extremum has its own witness. The native ranges use only ordered timestamps and an explicit observation-delay assumption. The 6 s value is an illustrative lag cap on the first 16 markers, unrelated to a customer deadline or six-successor depth. The recovery report only gives a latest time. No upper lag bound was measured. With no such bound, all six listed durations give a native range of 0–65,533 in this information model. The extrema describe information lost to aggregation. They need not be physically achievable by this processor.

The shortest duration covering 4,096 or more newly reported transfers at **every feasible start** is 1,534.589437733 s. Under a 6 s progress-lag cap the corresponding native duration is 2,479.196460105 s. A 3,600 s native floor of 8,444 hinges on a cap of **248,176,080 ns or less**. Increasing that cap by a single nanosecond permits a floor of 4,352. The time between marks 208 and 256 is 3,599.751823920 s. A slightly earlier completion of 208 lets a window beginning there exclude 256. In the loose model 223 may already be complete at the start and only 240 is then forced at the end. This discontinuity comes from missing timestamps. It gives no evidence of a sudden change in actual throughput.

The practical follow-up is to timestamp active publication at source for each height and separately timestamp the cold recovery, marker receipt and customer reply. Keep sender and transaction identities with the confirmation queries and record the fresh tip and work result. Such events would tighten the temporal bounds and enable an actual customer denominator. Neither faster log polling nor packet timestamps alone establish it.

## Why these bounds are exact for the stated information

Each block h has a nonnegative weight and cumulative total W(h), with W(0) = 0. Timestamps are positive integers, nondecreasing within the trace. Equal timestamps are allowed. For the observed process all heights in a report arrive at its timestamp. For the latent process the latest completion U(h) is the first report timestamp at or after h. The earliest E(h) is the largest of 1 and all previous or equal ordinary report times minus the chosen lag cap. The final export never raises E. Both sequences are monotone. These are precisely the per-height constraints induced by ordering and the stated report intervals.

Let L(t) count heights whose U is at most t and H(t) count heights whose E is at most t. For e = s + D the tight interval is

    [max(0, W(L(e)) − W(H(s))), W(H(e)) − W(L(s))].

For the lower endpoint, place the first H(s) heights as early as allowed and the remainder as late as allowed. For the upper endpoint, place the first L(s) at their latest and all later heights at their earliest times strictly after s, using max(E, s + 1). These assignments preserve order and meet the deadlines. Only E, U and those values shifted by −D can change the counts as s increases. [The sweep](intervals.py) evaluates these points and both domain ends.

For a target K > 0, take each possible prefix i and let j be the first index with W(j) ≥ W(i) + K. Set F(i) = U(j) if j exists and T + 1 otherwise. Use E(0) = 0. The shortest sufficient duration is the maximum of F(i) − E(i) over all prefixes, provided the full trace suffices. For each start s, its largest possible prefix is H(s), so the required finish can only increase with that prefix. A prefix becoming available at E(i) forces either enough later work by E(i) + D or exclusion of that start by extending past T. Coincident prefixes are covered by the largest one. This proves necessity and sufficiency including the terminal partial batch.

[The inverse calculation](lag_frontier.py) fixes D and K. Each prefix requires E(i) ≥ F(i) − D. For i > 0, if the right side exceeds 1, the latest preceding ordinary report P must satisfy lag ≤ P + D − F(i). An absent report or a negative limit makes the target impossible. Prefix 0 separately requires F(0) ≤ D. The smallest remaining cap binds. [Frontiers](frontier.json) include the deciding prefix and a direct scan on either side of each finite boundary.

## Scope of the four release commands

Selector indices refer to the sorted 638-entry union of module evidence and applicability tests. They are independent of [shell line numbers](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/scripts/ci/ci_job.sh#L505-L535).

| Shell line | Selector index | Required scope and evidence |
|---:|---:|---|
| 510 | 463 | Preallocated full-key boundary, refund, re-entry and branch recovery. Named log checked at 511 |
| 516 | 539 | Ordinary genesis through 65,537 permanent accounts and cold reopen. Log checked at 517, fresh independent current-root readback with minimum 65,537 at 518–520 |
| 525 | absent | Seeded 65,520 accounts through 65,552, full-state comparison, 35 witness accounts, fewer than 4,096 copied nodes, 1,024 point reads, 64,000 witness bytes and 128 working keys, zero expanded witnesses. Zero-balance nonce preservation, reopen, branch switch and reopen. Log checked at 526, nonempty non-symlink native JSON at 527–528 |
| 533 | 454 | Complete account verification comparison with eight alternating pairs per state and cold reopen. Log checked at 534 |

Each Rust command requires a fresh log, offline locked release, exact ignored Node library test, uncaptured output and one test thread. The last three also require a fresh export path. [Source reader](growth_sources.py) checks the shell commands and paths, source function locations, devnet constants, registry and relevant Git blobs. Index 525 itself names an unrelated stale-context test. These neighboring gates have different starting states and acceptance conditions. The completed 539 record does not satisfy the bounded-witness case, the whole serial quality job or hosted workflow qualification.

## Reproduce

Run from this folder with Python 3.11+ and the sibling experiments present.

```sh
python3 -B growth_windows.py
python3 -B lag_frontier.py
python3 -B test_windows.py
python3 -B growth_windows.py --repo ../../..
```

Only the last command needs a local repository with the pinned V10b Git objects. It disables lazy fetching and reads the explicit object IDs regardless of checkout. In a standalone scratch copy replace the final argument with that repository's location. Archived [results](summary.json) pin all three inputs. The [independent tests](test_windows.py) enumerate 1,956 weighted lag cases, 14,748 feasible placements and 5,804 target and lag checks over up to four heights and four ticks, including missing intermediate reports, repeated timestamps, trailing time and zero-weight increments. They also check receipt identities and per-height conservation.
