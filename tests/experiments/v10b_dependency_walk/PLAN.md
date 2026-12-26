# Read dependencies under a fixed post-recovery snapshot

Start with the original V10b `v10b_reserved_horizon` driver. Keep its calls, configurations, transfers, native counters, acknowledgements and recovery checks. After the final comparisons, take a separate local read transaction on the recovered AuthenticatedV1 peer. Use its actual active tip, with no archive inputs. Recheck unchanged state once the transaction ends.

Compare a normal native history walk (0), the equivalent instrumented walk getting a cached handle at each original SQL call (1) and the same instrumented walk retaining four prepared statement handles for that walk only (2). Mode 3 records dependencies once as a warm-up using the mode 1 path. No timing claim may include that first probe. No new row retention, no batching across a progress call, no lookup using height. Keep every query, qualification, verification, original graph check and finish. Do not apply the experiment to admission.

Use all six permutations of modes 0, 1 and 2 twice at heights 80 and 448. Compare the paired complete walk wall times. Report slower pairs and the direct comparison of 2 with 0 alongside 2 with 1. Do not substitute statement checkout counts for physical prepares, queries, device I/O, CPU time or full-node throughput. Keep end-to-end process and ordinary service times separate from the extra series.

Require identical progress counts and warmed non-time native counter increments. Check the full trace against the original driver. Check every probe step against the actual descending dependency graph. Reject a changed acceptance result, an omitted call or a counter mismatch. If equivalent retained plans save little or regress, report that result.
