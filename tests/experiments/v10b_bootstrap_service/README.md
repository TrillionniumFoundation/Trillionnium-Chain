# Joining a moving PoN score floor with a retained history

**For one continuously available, eligible branch, a syncing node may enter before it has completed the newest packet. It must still meet that packet's original deadline.** The [V10b participation contract](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/docs/protocol/pon-nakamoto-v1/details/DYNAMIC_PARTICIPATION_V1.md#L79) expressly leaves the time to bootstrap open. This experiment gives an exact finite service test under specified assumptions. It does not authenticate those assumptions.

At the 256-transfer load, a node starting from genesis when block 64 is ready can enter after **5.362 s** in one declared example. It finishes block 64 after **5.409 s**, before the original 6 s deadline. Starting instead when block 96 is ready, it needs **8.241 s** for a sustainable entry even if the original deadline is 8 s. The same receiver cannot be counted by that deadline. Both examples assume 8,000,000 guaranteed payload bits per second, a 100 ms path delay, one independent local service resource and the [finite profile](summary.json) below.

## Finite capacities

The entry objective is to qualify by the original deadline of the most recently released block at request time and remain qualified through height 128. At backlog B the request arrives at release B. The follower starts with genesis, opens the store, and fetches packets 1 through B in order while the branch continues. Every later floor remains due on its original schedule. The scan covers B from 1 to 127, leaving at least one later block in each case.

| Transfers per populated block | Original deadline | Largest B at 8 Mbit/s | Largest B at one tick per packet | Minimum bits/s at B = 64 | Minimum bits/s at B = 96 |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 64 | 6 s | 98 | 124 | 5,038,304 | 7,725,980 |
| 64 | 8 s | 124 | 127 | 3,754,352 | 5,647,909 |
| 256 | 6 s | 69 | 110 | 7,156,504 | 12,013,146 |
| 256 | 8 s | 93 | 127 | 5,331,517 | 8,263,573 |

Each rate threshold succeeds at the reported integer and fails one bit/s below. With positive integer serialization times even an arbitrarily high rate still needs one tick per packet. In the 256-transfer, 6 s example, B = 112 fails even at that limit. More link capacity cannot meet this particular objective with the assumed CPU and storage service. A value of 127 reaches the finite experiment limit. No claim is made about longer histories.

The [earlier FIFO model](../delivery_service_bound/) gives regular delivery bounds for already active recipients. This study adds delayed entry, heterogeneous measured work, a moving floor, the cut at which qualification becomes possible and the residual per-block service allowance.

## Exact admission condition

Use one monotone path of strictly positive score increments. Every block here is a paced output. Its completed, validated and retained prefix is the only way for this follower to reach that score. Time is an integer tick. The request arrives at J and setup costs S ticks. At A = J + S the follower enters the syncing state with the initial valid score. No block receives service before A. The link and receiver are independent, ordered and work conserving. Let rᵢ be release time, dᵢ the original service deadline, xᵢ link occupancy, P a path delay that does not occupy the link, eᵢ the earliest eligible time, and yᵢ local service. Initial link and local completion times are both A.

```text
Lᵢ = max(Lᵢ₋₁, rᵢ) + xᵢ
Gᵢ = max(Lᵢ + P, eᵢ)
Cᵢ = max(Cᵢ₋₁, Gᵢ) + yᵢ
```

A proposed entry at q ≥ A can sustain membership through the last original deadline exactly when **Cᵢ ≤ max(q, dᵢ) for every i**. For dᵢ < q, the score is due at entry. For dᵢ ≥ q, the participant inherits the unchanged deadline. A completed view at the deadline is processed before that tick's floor update. Thus any i with Cᵢ > dᵢ forces q ≥ Cᵢ. Every other i imposes no additional restriction. The earliest permissible cut is the maximum of A and all such late completion times, with A alone if there are none. An observer cannot erase an already missed obligation by moving an earlier entry after the fact. This is a prospective decision using a declared service schedule. A cut after the evidence horizon gives no within-window entry.

Unroll the last recurrence with a common additional cost u ≥ 0 on every local packet. The result at i is the maximum over j ≤ i of

```text
Gⱼ + sum(yₖ for j ≤ k ≤ i) + (i − j + 1) u.
```

This follows by separating a new busy period at i from continuation of the preceding period. The initial local time is no greater than the first gate. Subtract each base term from max(q,dᵢ), divide by its number of packets and round down. The smallest quotient is the largest admissible integer u, or a negative infeasibility witness. For B = 64 at load 256 and a 6 s deadline, the fixed rate permits **49,118,078 ns per packet** of uniform extra local cost. This includes all later inherited deadlines. One more tick on every packet fails. The [implementation](bootstrap.py) also exploits monotonicity in link rate. Faster serialization cannot increase a completion time by either recurrence.

These equivalences apply to the stated path and exact service schedule. If the terms are valid upper bounds instead, the same test is sufficient. A failed upper-bound test alone cannot prove a real participant late. Alternatives with other qualified branches, preloaded state, partial snapshots, different service order or non-retained views require a separate argument.

## Link to the original evidence

The input consists of four [V10b history runs](../v10b_history_scaling/) and six [direct serial controls](../v10b_confirmation_overlap/) on identical histories at their respective loads. The replay verifiers restore the exact raw observations. In all ten processes AuthenticatedV1 admission plus activation consumed more elapsed time than the corresponding Legacy producer operations. The receiver interval ranged from 4.196 to 5.931 s across the 128-block runs. This identifies the heavier of those two observed stores only.

Each height is charged the elapsed time between application marks less the four disjoint producer intervals for signing, construction, local admission and activation. The final interval includes the remaining online tail. This assigns all codec, receiver, checks, probes, due observations on both owners and other online overhead to local service. Setup charges the measured combined open time. The profile excludes final close, restart, recovered packet and final requery intervals. The original runs still had to pass those checks. This allocation is deliberately broader than receiver-only admission. These were ordinary in-memory handoffs. **No joining node, live transport link or production deadline was measured.**

We first took the pointwise maximum of two original runs per load. The next three direct runs exceeded those values at 15 of 384 heights for load 64 and 5 of 384 for load 256. The largest excesses were 7.755 and 1.407 ms respectively. The profile used for the scenario then takes the maximum over all five runs per height. It is a synthetic vector assembled from measurements, with no independent guarantee. The 128 local charges sum to 6.160 s and 7.724 s, with opening costs 10.200 ms and 9.965 ms.

One model tick is one ns. A hypothetical release occurs every ten seconds. The one-second binding-to-ready allowance and 6 or 8 second original deadlines satisfy the strict pacing inequality. Serialization costs the ceiling of the encoded packet length in bytes multiplied by eight and one billion divided by the payload rate. All preceding packets remain accessible after join. No additional queues, eligibility waits, release jitter or loss are included. The target spacing in [development settings](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/config/pon/devnet-v1.json) is not a guarantee of interarrival times.

## Original checker and remaining obligations

[The bridge](cohort.py) pins six V10b source inputs. At each feasible selected minimum rate it constructs two positive traces, qualifying at the earliest computed cut and exactly at the original deadline. The [unchanged checker](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/dynamic_participation_v1.py#L247) accepted all 56 finite records. It processed 514 events and 128 original maturities per record, including the qualification tick. Every earlier floor applied to the producer alone and every floor from B onward applied to both participants. A score offset of one satisfies the initial model field, with the native two-unit increments. Only the producer binds tasks. The zero entry debt in these records follows from no pending entrant production. The model uses one declared resource unit per producer task and makes no physical calibration. The [receipts](cohort.json) retain exact input and report digests.

**HOLD_NO_GO remains unchanged.** The [joint register](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/7f00287d4b0a1a6af9bc55d33b002afc1de5556c/formal/pon-nakamoto-v1/joint_consensus_qualification.py#L192) still needs authenticated bootstrap, entry and carried resource debt, actual availability, service guarantees, clock mapping, departure behavior, continuing retention, all relevant branches and native proof coverage. No prefix, chain growth, quality, finality or production eligibility is established.

## Reproduction

From the repository root use Python 3.11+ with the original public sample directories. Supply a read-only V10b checkout for direct reproduction of the formal bridge. The independent tests cover 3,072 small integer schedules with explicit tick-by-tick service, all proposed entry cuts in the bounded cases and the first infeasible extra-service tick.

```sh
bash scripts/project-preflight.sh
d="$PWD/tests/experiments/v10b_bootstrap_service"
python3 -B "$d/bootstrap.py" | cmp - "$d/summary.json"
python3 -B "$d/cohort.py" "$V10B" | cmp - "$d/cohort.json"
python3 -B "$d/test_bootstrap.py" --source "$V10B"
```

Running the tests without `--source` omits direct execution of the source-pinned cohort checker.
