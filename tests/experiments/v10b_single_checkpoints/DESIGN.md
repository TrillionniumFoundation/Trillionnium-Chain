# Switch-boundary checkpoint plan

A previous local run alternated two static classifiers every eight accepted rows. Persisting a 257-coordinate input sum on each row reduced projection work but increased logical payload and yielded conflicting full campaign times. This follow-up registers two schedules and three implementations of the same whole-prefix semantics. All historical quality data have been seen. No further fitting or choice of a service policy will be based on these runs.

## Scope and schedules

Restore exactly the same 1,962 unlabeled inputs, file contexts, original model artifacts and 258-file archive order as v10b_cumulative_single. There is one serialized writer per fresh SQLite WAL and FULL synchronous application store. Every fresh row still calls the original inference function. Retain each receipt and all original readback checks. No upstream acceptance rule, chain state or network is involved.

On the fixed schedule change generations after each block of eight accepted rows within a file. On the variable schedule the block lengths cycle through 4, 12, 6 and 10 in this order, also averaging eight over a complete cycle. A block here is local to one file. The active static classifier alternates between the original 5,400-step matched single and 120-step pooled model. No old answer is revised. Repeat the previous row after every actual cutover, the current row every 32 global acceptances, and the first and latest rows on each of four reopens.

## Identical new-row semantics

On each transition at offset t compute new-model scores on every input before t, then include the current input. Compare three methods.

* Scan reads the full stored prior input range and projects each input under the new matrix.
* Fold reads the identical full range and projects its sum once.
* Boundary stores one record per file only at a cutover. The record contains the offset p and the 257-dimensional sum of inputs with offsets strictly below p. At the next transition, take that sum plus the stored range from p through t − 1, project once and advance the checkpoint within the transaction of the new row. The first cutover begins at implicit p = 0.

All three preserve every receipt. Checkpoint storage has one distinct table from ordinary progress. No read or write of the checkpoint table is needed on a steady row. Account for extra checkpoint payload, tail reads, writes and full audit reads separately. Do not charge any saved replay work if required by the verifier.

## Restart and observation

Use distinct Linux worker processes for the ranges ending at 512, 1,024, 1,536 and 1,962 accepted rows. Finish with a fresh audit-only process. On each restart re-open the existing database, recompute and check the entire retained input history, original single predictions, accumulated output decisions, all progress and any checkpoint. Compare with the independent receipt record. Preserve process exit, launch, close, re-open and audit work in the end-to-end wall clock. An operating-system cache flush or power cut is outside scope.

Use two complete passes in paired order on new databases. In pass one run fixed scan, fold and boundary, then variable boundary, fold and scan. In pass two reverse these six assignments. Interleave at the declared restart boundaries. Keep each database exclusive to one assignment. Count every accepted row and duplicate, every ordinary and recovery read, and every migration projection. Report results per schedule and order. The primary comparison is total elapsed worker launch-to-exit time of boundary versus scan, summed across the five worker slices for a given schedule and pass. Separately compare boundary versus fold to isolate switching from persistent checkpoint overhead. No machine throughput extrapolation or speed threshold.
