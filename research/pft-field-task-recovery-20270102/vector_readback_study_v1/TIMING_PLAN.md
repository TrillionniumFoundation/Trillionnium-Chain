# Fixed-workload timing supplement

Written before the real-workload benchmark. The original PLAN and frozen product profile remain unchanged.

## Operation and cost budget

Run exactly four restored, hash-bound tasks in their declared order: selected-field Evaluate; 1,000-row zero-parent Update; fixed compensated-feedback Evaluate; 64-row protected Update. Each of producer, scalar reader and research vector reader receives one recorded warmup and five timed repetitions for each task. This is 72 complete operations: 24 production operations and 48 numerical readbacks. Warmups count as actual work and cost, but are excluded from the five-sample statistics. No new training examples, encoder fit, model choice, quality assessment, validation label or test label is introduced.

The two Update cases imply 12 repeated fits (two warmup, ten timed); the producer is expected to make 18 SVD calls including warmups. The vector protection profile is expected to make six SVD calls; scalar uses no SVD. Instrument actual calls, including posterior block dimensions. Repeated executions test timing/reproducibility of the same already selected operation, and do not earn additional scientific outcomes or PoN credit.

Set native thread-pool environment variables to one before importing NumPy and enforce one thread with threadpoolctl. The total benchmark subprocess budget is 600 seconds; stop on any failed operation, source/result mismatch, or observed peak RSS above 512 MiB. Existing input/work/byte limits remain mandatory. All failure receipts and partial samples persist; there is no automatic retry or replacement of an outlier.

## Complete-operation boundary

Task bytes and result bytes are loaded once outside timing. Each call internally revalidates the immutable manifest and payloads through the unchanged contract. The producer boundary is execute_task, including fresh pinned source loading, array construction, fitting where applicable, full declared query, and result JSON serialization. A reader boundary is verify_result or verify_result_vector followed by canonical receipt serialization; result JSON parsing and independent numerical checks are included. The vector function's own receipt correctly describes serialization as outside its function; this driver adds it inside the complete-operation timer. Payload disk reads, initial module imports, receipt file writes and aggregate statistics are outside these warm timers.

Small wrappers count NumPy/SciPy SVD calls and producer/scalar posterior evaluations without modifying persistent sources or numerical arguments. Their overhead is included. Vector internal accounting records its own posterior blocks, stationarity pass and SVD calls. Producer outputs must match the restored reference result bytes in this fixed environment. Each reader must pass its own declared scope; no acceptance tolerance is changed.

For each case, run warmups in producer/scalar/vector order. For timed round r and case index c, rotate that order by (r+c) modulo three. Record all five samples, median and range. Report sum of component medians as a derived producer-plus-reader estimate, not as a separately observed native pipeline latency.

## Cold imports and JSON boundaries

Before warm operation timing, launch one fresh subprocess for each import boundary: scalar API, research vector API, and producer API plus pinned base/feedback source loading. These import probes perform no fit, field query or scientific verification. Report internal import time and whole subprocess time separately; OS page caches are not cleared, so this is fresh-process Python import rather than storage-cold timing.

After the complete-operation runs, measure four serialization boundaries per task with the same one-warmup/five-timed rule: decode all manifest/payload/result JSON bytes; canonicalize the already parsed producer result; canonicalize the already obtained scalar receipt; canonicalize the already obtained vector receipt. These are JSON-only repetitions with zero numerical verification or SVD calls. They are diagnostic components and are not added again to full-operation totals.

## Interpretation

Only measurements made by this benchmark process are compared. Earlier-VM producer timings and original lost-run costs are excluded. Algorithm/source-level independence is preserved, while NumPy and its linked BLAS/LAPACK implementation are shared with production. The vector SVD rank rule has a separate research profile; it does not replace the frozen scalar MGS admission rule. Successful timings grant no model-quality, actual-consumption, payment, native/HIA or consensus qualification.
