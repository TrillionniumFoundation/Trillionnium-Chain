# Per-call decoded-context reader: source freeze and bounded comparison

The two-call diagnostic measured exact repeated-byte JSON decoding at 0.109871345 s and 0.009346789 s, 20.8570 percent of the combined instrumented readback time. This passed the prior 10 percent gate. It did not establish stable wall-time proportions or authorize wider optimization.

## Sole implementation change

Execute SHA-pinned copies of the existing strict contract and original vector numerical source in private module namespaces. Leave public modules and the nine product files untouched. A fresh ContextVar value belongs to each verification call. The original task validator still runs completely; only after it returns successfully may the following `unpack` calls reuse already decoded values for identical bytes. Every result, domain, identity, field, budget, matrix, numerical residual, protection, rank and point check remains in the original source. No cache survives the call, including failure. No producer/scalar numerical code is imported by the new reader.

Use a new research schema/profile and explicit cache accounting. For the fixed Update tasks, the expected change is nine decode requests with five actual JSON parses and four post-validation hits, not fewer mathematical checks. The full-data gradient and the protected-anchor SVD remain unchanged. No KKT witness is implemented in this comparison.

## Controls before timing

Run the exact existing seven mathematical/exception groups with the new reader substituted at the fixture interface and its new schema expected. The scalar oracle and error-code comparisons remain unchanged. Add a small check for per-call cache reset, reset after a refused result, and unchanged public decoder/validator identities. Record calls/SVDs and costs for these controls separately. A failure stops the work; no benchmark begins on a failed source.

## Fixed 36-operation comparison

Only the frozen train1000 and protected64 Update tasks are admitted, with the same recorded result bytes, parent, pairs and four query inputs. Each of producer, original vector and new context reader runs one recorded warmup plus five timed repetitions, in one new process with native thread pools limited to one. This totals 36 complete operations: 12 production fits and 24 numerical readbacks. Expected SVD count is 30: 18 producer, 6 original vector and 6 new context reader. Numerical repetitions do not create extra model experiments, utility, payments or consensus credit.

Use the same complete-operation boundary as the previous study: immutable task revalidation and result JSON parsing are inside; producer result and reader receipt serialization are inside. Producer source loading is inside. Initial imports and payload disk reads are outside. Record cold imports separately using fresh-process probes with zero model operations. Every source and input is hash pinned before the run. All source imports/clone construction of the new reader are charged to cold import, never hidden in claimed zero-cost setup.

For each case run warmups in producer/original/context order. Rotate timed order by `(round + case_index) mod 3`. Keep every sample, median, min/max, all warmup costs, fit/SVD/posterior counts, environment, byte sizes and per-call cache counts. Producer output must match the frozen reference bytes. Successful new-reader mathematical metrics must match the original vector receipt for the same fixed task; differences in schema/profile/context-accounting are intentional and explicit.

Set a 300-second hard subprocess timeout and 512 MiB observed peak-RSS budget. Persist start, each operation and failures. No automatic retry, discarded outlier, model selection, new label access or prior-VM timing enters the comparison. Keep diagnostics, controls and comparison as separate cost phases. If the new reader does not improve measured complete-operation cost, report that result without further optimization expansion.
