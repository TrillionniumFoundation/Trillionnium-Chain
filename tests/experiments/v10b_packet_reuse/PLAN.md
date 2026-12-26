# Experiment plan for complete packet reads

Use clean V10b sources in an independent disk-backed temporary checkout. Keep the prior three bounded pools, default SQLite settings, all SQL operations, packet grammar, transaction order, arithmetic, parent and error checks. A candidate borrows only already checked transaction slices and proof from a single freshly owned packet instead of further payload copies, and reuses deterministic tag strings within one root calculation. There is no new cross-call cache.

1. Reproduce the 110 remaining late steps in the prior dense trace and itemize the measured clocks. Distinguish inclusive and disjoint observations.
2. Run a 16+64 control and a 128+320 shadow checking every candidate projection against the complete owned path. Require exact current header encoding, all transaction bytes in order, proof bytes, ID, root, all prior native results, checks, counters, pools and recovery. Stop on any functional disagreement.
3. Run 128+320 at 160 ms original then candidate and at 268.867925 ms candidate then original. Use one shared binary and fresh stores. Keep the original six and eight second clocks plus inclusion age and service throughput, with independent packet-only timing sensitivity. Include CPU, memory, unfinished attempts and all regressions. Treat timing effects as sample observations.
4. Keep progress, resource and cancellation semantics unchanged. No profiling mode has production authority.

This is a local plan fixed before building. There is no external timestamp.
