# Interpreting the R6 counters

The experiment compares Q1 and Q64 at the **same peer count and request
window**. Both use the same ready-batch API semantics and new diagnostics.
Each peer still has at most 64 outstanding observer requests, at most one
original 4 MiB chunk buffer, and the same session. Q changes how many existing
nonblocking calls can be made during one visit; it does not increase that
request window or staging capacity.

Let C be attempted data steps and R be serviced peer visits in a successful
fetch. Q1 has C = R. Q64 obeys ceil(C/64) <= R <= C. If most visits encounter
no progress on their first call, they stop immediately and can behave like Q1.
The measured C/R therefore helps establish whether extra service actually
occurred. It does not establish completed frames per visit: headers, partial
bodies and outgoing writes are distinct progress opportunities inside a step.

C itself can change with polling and timing, so the 64-fold visit bound is
conditional on holding C fixed. It is not a predicted 64-fold CPU or throughput
gain. Global round bookkeeping, setup, validation, store latency and scheduling
remain outside the step counter. No total CPU cost or waiting time is inferred
solely from C, R or the largest visit.

For N successful downloaded distinct chunks and K successful store batches,
N-K is an exact count of transactions avoided relative to one successful
chunk transaction per chunk in that invocation. It is not fsync count or time
saved. Q1 and Q64 may both form batches; compare the two actual K values,
without assuming the Q1 behavior will repeat R5's singleton outcome. A largest
batch above one establishes that multi-member ready-set publication occurred
in this bounded workload. It does not establish that batching caused any
throughput difference or that the result applies to another workload.

Report all twelve conditions and both order-specific ratios. The unchanged
window control can expose shared timing variation, but it cannot remove all
confounding on a shared host. Two independent invocations per arm and three
repetitions under each original cumulative owner remain a descriptive
comparison; the repetitions are not six independent owner experiments.
