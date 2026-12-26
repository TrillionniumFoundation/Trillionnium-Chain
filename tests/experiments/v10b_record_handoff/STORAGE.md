# Storage venue amendment

The first memory-backed smoke test passed with 393 exact shadow reparses and 19,968 complete record reads. The long shadow then stopped at generated observer line 538 during node admission with SQLite SystemIoFailure 778, a disk I/O error. The process failed before producing a replay receipt. The cause is unassigned. No performance comparison or consistency claim follows from that attempt.

Repeat the entire [fixed plan](PLAN.md) on a disk-backed volume using fresh directories and the same binary, trial order, spacing and checks. Perform the short control again before any long stage. Treat these new stages as a single separate series. Preserve the original smoke receipt and failure record. Do not combine volumes or substitute partial timings.

This amendment precedes the disk-backed series. It has no external timestamp.
