# Choosing Cell pieces before the final source is known

A cheaper first transfer can leave only three distinct pieces by the deadline. In this public fixture a reader with a first-contact budget of **12,669 B** and **12,531 B** of space for unfinished pieces can guarantee recovery from any of the three maintenance schedules. Taking one byte away from either limit reduced the best history-only result to two schedules out of three. A reader given the last source in advance covered all three with 8,446 B and 8,354 B respectively.

The [previous local handoff](../cell_v10b_pipe_handoff/) used a site response containing two pieces. Here the original pair request is retained as a control and a new **local single-piece selector** is tested alongside it. Every selected piece is the original 4,177 B CRS1 object from [V10b](../cell_v10b_passive_replica/). The new selector, capacity advertisements and scheduler are experimental Python application code. No protocol or native release support is asserted.

## Two contacts and one deadline

Three local source processes each hold two distinct slots from the six. A holds 0 and 1, B holds 2 and 3, and C holds 4 and 5. A separate directory process returns the known content's owner observation and currently available labels. All traffic uses local pipes on the same machine. The caller uses the earlier [archived views](../cell_v10b_manifest_lifecycle/observed.json) at times 21, 32 and 799, when both roles were current. The time labels designate the order of the two allowed update contacts. They do not represent elapsed seconds, a running chain or real link rates.

1. A parent reader at 21 loads seven raw groups, the two control lanes and their original piece inputs from A and B. It exits. The 156,478 B parent cache stays available. Each final-site scenario builds this seed once and copies it to 24 fresh case directories before testing the update.
2. At 32, all three sources offer the differing child binding 9. A allows 8,399 B of data frames, B allows 4,223 B and C allows 4,300 B. The independently varied first-contact cap covers the sum across all three. A second limit covers pending payload bytes stored across the process exit. A successful response is checked and synced in that case's directory.
3. Two sources finish normally for maintenance. At 799 a new reader can contact only the remaining site. Its data allowance is 8,399 B. No further time is available for the child. The reader may decline a final request that cannot complete the four distinct pieces. A third reader then reopens the parent, even when the child was incomplete.

The finite carry limit excludes the starting parent files, final contact scratch and completed output. On completion, all four pieces and the new 16,384 B group are stored, raising the final cache to 189,570 B. This requires a separate 33,092 B allowance above the starting parent, including previously stored pieces. A reader that misses the deadline retains its partial files. The experiment counts those bytes as unproductive for this deadline only.

Before each reader dispatch, the controller checks both source and aggregate limits against the framed request and expected response sizes. The ledger reconciles each predicted charge with the actual reply and counts it once. Each stage starts with a current-view check. The source lookup then gives each currently available site a one-byte label and two-byte allowance. No future schedule is in the first directory reply. The offline comparison is explicitly given the future site in a process argument. Its advice is not included in pipe traffic.

## Costs

| Request type | Request B | Response B | Data budget B | Payload retained B |
| --- | ---: | ---: | ---: | ---: |
| D, existing local pair | 41 | 8,358 | 8,399 | 8,354 |
| S, added local single | 42 | 4,181 | 4,223 | 4,177 |

The framing is the preceding four-byte length, operation, fixture time, known ID, site and binding. S adds the selected slot. Two S operations cost 47 B more than one D. The fixed discovery and observation costs are separate from the data allowance. Each run adds 350 + 53 B for the first view and location request, 351 + 47 B for the last, then 351 B for the parent view. The total is 1,152 B. A fresh parent seed, when needed, adds 91,408 B. These are logical endpoint bytes including requests and responses, counted once through a forwarding controller. Staging, copies, command-line options, readiness and returned observer reports are outside this total.

## Exact capacity conditions

Let x be the three counts received by the end of the first contact, and n their sum. No site is a source for a label assigned to another. The first budgets permit xᴬ ≤ 2 and xᴮ, xᶜ ≤ 1. A first choice fits when the sum of the three per-site prices for zero, one or two pieces fits the aggregate cap and 4,177n fits the carry cap. For the caps tested no first contact can complete four pieces.

For final site i the exact condition is

```text
4 − n ≤ 2 − xᵢ   and   price(4 − n) ≤ final allowance.
```

The last contact must add every missing piece from that site's unused labels. If the inequalities hold, one request can do so. Thus the policy that uses only current and past observations must ensure n − maxᵢ xᵢ ≥ 2 to serve all three possibilities. With n ≤ 3 the **only** such count vector is (1, 1, 1). It needs three S frames, three payloads of storage and at least one S at the final contact. This proves the minimum first-contact and carry limits above. It also proves that a pair-only policy cannot satisfy all three schedules under these source caps.

With advance knowledge that A is last, take one label from each of B and C first, then A's pair. When B or C is last, take A's pair first. These plans require first caps of 8,446 and 8,399 B respectively. Knowing only whether A is last suffices to distinguish them. Under the 8,446 B first cap and 8,354 B carry cap no single choice covers all three, so at least two different advice values are necessary for guaranteed completion. No prediction service was measured.

If the **last** allowance drops below 8,399 B but still permits one S, even a reader with advance knowledge needs three pieces first. Covering the case where A is last now requires one first piece from every site. Thus advance knowledge no longer reduces the joint requirement for all three cases. This last sensitivity result is analytical, independently checked on small finite budgets. All physical replays used 8,399 B in the final window.

## Observed outcomes

The pair policy keeps D as the only data operation. Cheap takes the greatest immediately attainable count and minimizes current expenditure, with count-vector order breaking a tie. Coverage chooses the first allocation serving the most possible last sites, then minimizes worst successful total cost and first cost. It knows the set of possible schedules and the final allowance. It receives no information about which one will occur. Offline minimizes total data cost given the future, or abstains if completion is impossible.

| First frame cap B | Pending cap B | Pair | Cheap | Coverage | Offline |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 8,399 | 8,354 | 2/3 | 2/3 | 2/3 | 2/3 |
| 8,445 | 8,354 | 2/3 | 2/3 | 2/3 | 2/3 |
| 8,446 | 8,354 | 2/3 | 2/3 | 2/3 | 3/3 |
| 12,668 | 12,531 | 2/3 | 2/3 | 2/3 | 3/3 |
| 12,669 | 12,530 | 2/3 | 2/3 | 2/3 | 3/3 |
| 12,669 | 12,531 | 2/3 | 2/3 | 3/3 | 3/3 |

Each denominator is three explicitly enumerated site schedules. The outcomes do not estimate probabilities. At the last row the measured choices and actual charges differed as follows.

| Policy | First counts A,B,C | Data frames B, A last | B last | C last | Unfinished payload B across the three |
| --- | --- | ---: | ---: | ---: | ---: |
| Pair | 2,0,0 | 8,399 incomplete | 16,798 | 16,798 | 8,354 |
| Cheap | 2,0,1 | 12,622 incomplete | 16,845 | 16,845 | 12,531 |
| Coverage | 1,1,1 | 16,892 | 16,892 | 16,892 | 0 |
| Offline | 0,1,1 if A last, else 2,0,0 | 16,845 | 16,798 | 16,798 | 0 |

At 12,668 B and three pieces of carry space, coverage instead chooses A's pair, with the same 2/3 completion count as cheap. On the missed schedule this leaves 4,177 fewer unproductive payload bytes. At 12,669 B the extra 47 B relative to the three-piece cheap allocation lets coverage spread the first three labels across sites. Under the fixture assumptions all three later contacts can then supply a distinct fourth label.

Across **72 case histories**, 53 children completed, 19 remained partial and all 72 parent reopens succeeded. There were 216 view checks, 144 location requests, 109 D and 30 S calls. Post-seed endpoint traffic was 1,125,125 B including 1,042,181 B of data frames and 1,035,896 B of CRS1 payload. The 19 unfinished histories held 150,372 B of partial payload. These aggregates sum the equal laboratory cases, including the offline controls. The median process wall intervals were 82.692 ms for the first contact, 95.431 ms for the 53 successful final contacts, 73.808 ms for the 19 deferrals and 87.430 ms for the parent reopens. Timing includes worker startup, local forwarding, normal sync and exit. The imposed deadline is the end of contact two. There is no measured network SLA.

## Evidence and reproduction

The original [pipe reader](../cell_v10b_pipe_handoff/consumer.py) verifies recovered controls, original piece IDs, raw group checks, TCV2 payloads and 15,358 synthetic F32 values per complete model. We reuse these functions and the original parent worker. There is no signed publication, network connection or public peer. The labels are working directories and processes of one operator. Fixture current-state records are inputs. The application does not grant access.

[verify.py](verify.py) independently enumerates 64 possible labeled receipt sets at each of two stages. It checks coverage, cost, online decisions shared by indistinguishable histories, all physical message lengths, decoded outputs and the reopened parent. It also checks the two frontiers over 385 modeled budget triples. The [records](records/) are keyed by final site. Each contains a seed, readiness intervals and one row per cap and policy. The first and last contact records contain result and held slot labels, frames, CPU ns, wall ns and directory bytes. Frames record type, site, request suffix in hex and framed request and response lengths. The fallback row uses the preceding pipe study's schema.

Use Linux with Python 3.11 or newer and keep the pipe handoff and recovery I/O experiments in sibling directories. The runner also uses the public split metadata, owner observations and passive replica. The frozen run used Python 3.12.16.

```sh
python3 -B verify.py
nice -n 10 python3 -B run.py --out new-run
python3 -B verify.py --records new-run
```

Both scripts accept `--experiments PATH` for the original public data experiment root. The runner also accepts `--temp PATH` for a writable local scratch directory.
