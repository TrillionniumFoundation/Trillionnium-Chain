# Version checkpoints at application block boundaries

**Checkpointing reduced total worker wall time against the row-at-a-time scan in all four paired comparisons.** The reduction was 4.7% and 7.9% at fixed intervals, 6.3% and 14.6% at variable intervals. A simpler optimization that summed all prior feature vectors before projecting was faster than the checkpoint design in one fixed-interval run. Slice-level variation was large. This is evidence of a smaller migration workload and a conditional local improvement. It does not establish a persistent speedup, a consensus change or a transaction rate.

[The plan](DESIGN.md) prespecified two schedules, three implementations, complete checks on every restart and launch-to-exit timing. It follows the [previous experiment](../v10b_cumulative_single/README.md) where saving an extra 1,028-byte vector on every row failed to improve end-to-end wall time consistently. No old timing observation is used as a control. No task, control or model was selected on the basis of the new measurements.

## Same behavior, less repeated work

An application block consists of consecutive inputs in a single file under one generation. The fixed schedule changes generations every eight rows. The variable schedule repeats 4, 12, 6 and 10 rows. Both alternate the original 5,400-step matched single and 120-step pooled model, starting with the matched single. Only the next new prediction uses the new generation. When a model returns it gets a distinct generation and never replaces an older answer. Every new input still calls [the original single-model inference function](../../../formal/pon-nakamoto-v1/model_contract.py). These are exposed public routing tasks. No streaming result enters the original stateless E3 verifier as an accepted model or reward.

At offset t let W be the current effective static matrix. The target score before handling x_t is the sum of W x_j for 0 ≤ j < t. The [three implementations](checkpoint.py) have the same required outputs.

* **Scan** fetches every previous vector in order and projects each under W.
* **Fold** fetches the same vectors, adds them and projects the sum once. This isolates arithmetic savings without persistent auxiliary state.
* **Boundary** retains the last switch offset p and S_p, the sum of inputs strictly before p. On a switch it reads offsets p through t − 1 in order and computes S_t = S_p + sum of the retrieved vectors. It projects S_t once. A file starts with p = 0 and S_p = 0. The transaction writes a new checkpoint only at a switch.

Distributivity gives W S_t equal to the scan result in exact arithmetic. After processing the current input, all three retain the same current score including W x_t. The checkpoint remains at the start of this generation. This convention ensures that the row at p appears exactly once in the next tail. By induction, the interval between switch offsets bounds the tail. The worker checks contiguous offsets and the precise previous boundary. Index, receipt, progress and checkpoint updates commit together in WAL with FULL synchronous. Ordinary rows leave the separate checkpoint table untouched. Returning a duplicate checks task identity, owner, input bytes, generation and original answer and causes no update.

The proof assumes an unchanging feature representation, an identical ordered stream, a trusted local transaction store, integer arithmetic and a single static linear class matrix per generation. With the original 32,768-row bound, each signed input coordinate sums to at most 262,144 in absolute value. Each score is bounded by 4,415,091,638,272. The test uses 32-bit signed input sums and 64-bit signed scores. Different embeddings, nonlinear layers, a changed file sequence or a per-row router do not inherit the equivalence.

## Total time and component costs

All 60 workers exited successfully. The [launcher](measure.py) serialized them on a shared Linux workspace filesystem. Each assignment uses a new SQLite 3.55.0 store and five fresh Python 3.12.16 processes. The first four end after 512, 1,024, 1,536 and 1,962 accepted rows. The fifth is an independent full restart and duplicate check. Six assignments are interleaved at each slice boundary, then repeated in reverse order on fresh stores. Each measured total sums the five spawn-through-wait intervals for that assignment. It includes interpreter and fixture loading, database work, close and process exit. It excludes time while other assignments run and the separate reference calculation.

| Schedule and pass | Scan wall s | Fold wall s | Boundary wall s | Boundary / scan | Boundary / fold | Boundary CPU s |
|---|---:|---:|---:|---:|---:|---:|
| Fixed, forward | 9.872 | 10.187 | 9.405 | 0.953 | 0.923 | 4.534 |
| Fixed, reverse | 6.707 | 6.136 | 6.177 | 0.921 | 1.007 | 3.715 |
| Variable, forward | 11.327 | 12.630 | 10.616 | 0.937 | 0.840 | 5.035 |
| Variable, reverse | 7.580 | 6.572 | 6.476 | 0.854 | 0.985 | 3.650 |

The boundary-to-scan whole-process CPU ratios were 0.892, 0.968, 0.904 and 0.841 in table order. CPU includes user and system time from Linux wait4. The largest observed worker high-water resident size was 32,596 KiB. This includes Python and the loaded example archive. It cannot isolate database cache size or establish a production node memory bound.

| Schedule and pass | Scan migration ms | Fold migration ms | Boundary migration ms | Boundary steady s | Boundary complete switch s | Boundary full audits s |
|---|---:|---:|---:|---:|---:|---:|
| Fixed, forward | 308.182 | 112.235 | 83.965 | 5.720 | 0.609 | 1.492 |
| Fixed, reverse | 211.840 | 83.920 | 47.129 | 3.043 | 0.311 | 1.380 |
| Variable, forward | 345.027 | 167.423 | 60.701 | 6.413 | 0.733 | 1.550 |
| Variable, reverse | 240.465 | 94.969 | 51.728 | 3.325 | 0.425 | 1.242 |

Migration is nested inside the complete switch call. It includes reading prior features, projecting and any checkpoint statement. It excludes the containing transaction commit. The audit timer begins after database open. Startup, close and the duplicate timer remain in full elapsed totals. Raw clock triples retain count, wall nanoseconds and process CPU nanoseconds.

A post hoc sensitivity diagnostic keeps the full planned comparison and separately removes each matching slice in turn. Against scan, boundary was faster in 3, 4, 2 and 4 of the five slices respectively. In both forward passes one omitted slice could reverse the total difference. Both reverse passes retained a positive difference under every single omission. Against fold, no comparison retained that property. The largest steady-time difference cannot be attributed to the checkpoint algorithm alone because steady requests make no checkpoint calls. The four pairings use the same archive, two orders and one host. They do not support an independent sampling model.

## Read amplification and bytes

Each campaign retains 1,962 unique inputs in 258 file contexts. The maximum file length is 94. Fixed campaigns include 161 switches and 230 duplicates. Variable campaigns include 185 switches and 254 duplicates. Each arm under a given schedule receives exactly the same commands. Differences in switch and repeat counts matter when comparing schedules.

| Per complete campaign | Fixed | Variable |
|---|---:|---:|
| Scan and fold prior row reads | 3,664 | 3,522 |
| Boundary prior row reads | 1,288 | 1,236 |
| Maximum switch read count before → after | 88 → 8 | 86 → 12 |
| Scan projections at switches | 3,664 | 3,522 |
| Fold and boundary projections at switches | 161 | 185 |
| Checkpoint writes / successful prior checkpoint reads | 161 / 100 | 185 / 103 |
| Additional checkpoint reads across four cold audits | 140 | 199 |
| Full-scan feature payload bytes | 941,648 | 905,154 |
| Boundary tail feature payload bytes | 331,016 | 317,652 |
| Added checkpoint write bytes | 165,508 | 190,180 |
| Added checkpoint read bytes during switches | 102,800 | 105,884 |
| Added checkpoint read bytes during cold audits | 143,920 | 204,572 |
| **Net logical payload bytes saved** | **198,404** | **86,866** |

For switch offsets t_1 through t_m in one file, the prior row counts are sum(t_j) for a full scan and t_m for boundary. The second result telescopes over disjoint intervals with t_0 = 0. The longest boundary read is at most the largest generation length. No checkpoint is needed for a file with no switches. Conditional on unchanged checks, a checkpoint improves total feature payload exactly when the prior rows avoided exceed four times the number of checkpoint writes and successful checkpoint reads including audits. Each input occupies 257 bytes and each checkpoint vector 1,028. Key, offset, SQL and page costs are excluded from that equality.

### Cold restart remains a full audit

The restart processes receive no retained application memory. Each independently reads all earlier raw records, checks every original prediction and reconstructed cumulative decision, verifies all progress and recomputes each checkpoint from the retained features. The independently generated receipt digest includes the task, position, generation and two answers. All methods have the same digest after each slice. The fixed final digest also equals the earlier study. A planned application restart retains operating-system caches and does not simulate a power cut.

Each campaign still reads 5,034 historical receipts and 715 progress rows across four complete audits. The last restart alone reads 1,962 receipts and 258 progress rows, plus 61 fixed or 82 variable checkpoints. The maximum prior row count at one switch does not bound recovery. The common audit cost includes 1,293,738 input bytes and 5,034 extra calls to original inference. An additional audit of the final database costs another 62,708 or 84,296 checkpoint bytes relative to scan. Keeping everything else fixed, the logical byte savings stay positive for at most three additional full fixed audits or one additional full variable audit.

Main database size sampled immediately before close rose from 794,624 bytes to 880,640 fixed and 909,312 variable. Maximum sampled combined database, WAL and shared-memory file size rose from 4,910,608 to 4,972,000 and 5,000,672 bytes. This extra storage coexists with fewer logical payload bytes moved. There are no physical device I/O counters.

## Reproduce

Keep the same sibling studies as [v10b_cumulative_single](../v10b_cumulative_single/README.md). Set REPO to the local public checkout containing the pinned formal sources and original and V10b Git objects. Set WORK to a new private directory on the local filesystem under test. The collector restores the real artifacts and writes an unlabeled fixture. Linux, Python 3.11 or newer, NumPy and the original ledger dependencies are needed for full reproduction.

~~~sh
python3 -B test_checkpoint.py
python3 -B verify_cuts.py
python3 -B ../v10b_cumulative_single/collect.py --repo "$REPO" --fixture "$WORK/input.data" | cmp - ../v10b_cumulative_single/outcomes.json
python3 -B test_checkpoint.py --fixture "$WORK/input.data"
python3 -B measure.py --repo "$REPO" --fixture "$WORK/input.data" --work "$WORK" > "$WORK/new.json"
python3 -B verify_cuts.py --observations "$WORK/new.json"
~~~

[The reference](reference.py) independently enumerates generation boundaries and uses exact matrix products on the accumulated inputs. [The verifier](verify_cuts.py) recomputes the per-file costs, complete arm counts, ratios and sensitivity. [Tests](test_checkpoint.py) include 2,560 schedule lengths and small persisted interleaved restart boundaries. The first test invocation imported a sibling verifier with the same filename. The local verifier now has a distinct name. The measured worker was unchanged.

[Observations](observations.json) store the declared forward six-arm order repeated for each of five slices followed by the reverse order repeated for each of five slices. The launcher checks each process reply against its schedule and slice digest and retains that common digest once under reference. Sample elapsed and cpu_ns are whole-process nanoseconds. Size triples are database, WAL and shared-memory bytes. Fresh timing values can differ. No private environment paths or service inputs are embedded.
