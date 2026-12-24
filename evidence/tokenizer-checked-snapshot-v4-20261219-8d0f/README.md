# V4: one checked tokenizer snapshot at each existing guard

This directory records one completed six-control event and one completed full-model research event. V4 removes duplicate tokenizer serialization **inside each existing state guard**. It retains every guard point, the complete source/loaded-tensor checks, runtime-file checks, two fixed prompts and eight decoding steps per prompt. The original V3 event remains a read-only reference and was not rerun.

The new consumer is an explicitly separate research profile. It does not replace the ordinary Hepta product entry, issue FinalUse, admit a Chain Cell, or establish model-quality, consensus, quantum-security or production qualification. The historical 41/42 tokenizer result and all earlier failed or incomplete events remain unchanged.

## Implementation and trust conditions

[The snapshot API](../../scripts/llm_tokenizer_checked_snapshot_v1.py) accepts the exact `CapturedTokenizerV3` type, executes one actual `check()`, retains immutable contract bytes, computes the existing V3 contract hash, and records the actual state hash. `contract()` returns a fresh decoded dictionary. A saved snapshot grants no future use and is not a cache across guard points.

[The V4 consumer](../../scripts/llm_loaded_decoder_research_v4.py) preserves the prior state evaluation order and every original check. Its state function uses the single checked snapshot instead of independently calling three methods that each performed the same complete tokenizer check. In the successful two-request path, source inspection identifies 38 state calls: initial state, four request boundaries, 32 before/after-forward guards, and final state. At these particular points only, the repeated complete tokenizer checks change from 114 to 38. Constructor checks and the tokenizer operations' own checks remain; this count is a source-level derivation, not a dynamic instruction-count measurement.

The original trusted single-owner model remains necessary: no concurrent writer or arbitrary method replacement is admitted. A frozen Python dataclass is not an operating-system sandbox or protection against hostile memory mutation. Light guards additionally check configuration, aliases, modules, buffers and runtime identity; their entire elapsed time cannot be attributed solely to tokenizer serialization.

The full model uses the same captured source bytes, BF16-to-FP32 parameter validation, actual tied alias checks, config/RoPE buffers, CPU/eager attention, no KV cache, deterministic settings and one thread. The model has 272 unique source parameter records and 273 named parameter entries including the tied alias. The actual FP32 parameter bytes sum to 538,060,032. A parameter root alone is not called the complete execution state.

## Completed events and exact identities

Both events ran against clean Chain `868e9f44e5d9894c0d670393d5a91af304cf01f6`, with the fixed input manifest SHA256 `915fd4248bb77e4f2bc18bf54cb798ec791593cde9466caaf1af4cf188c8ae06`. All 18 source pins were frozen before execution. The fixed existing environment identifies 47 installed distributions and 40 explicit critical runtime files; this is a finite closure, not full Python/OS/memory attestation.

| Event | Actual result | Complete worker wall | Frozen worker limits |
| --- | --- | ---: | --- |
| New snapshot controls | 6 methods; 0 failures, 0 errors, 0 skips | 114.476604067 s | CPU 60 s; wall 120 s |
| New V4 full model | 2 requests; 16 forward calls; 16 generated IDs | 70.641816977 s | CPU 120 s; wall 180 s |

Both retained AS 8 GiB, single-file 4 MiB, FD 256 and core 0 limits, without raising an inherited effective limit. The independent supervisor's deadline began before Popen and covered worker finally, receipt writing, exit and reap. Each worker exited 0, was reaped, had no timeout, and left its owned process group absent. The management transport's larger deadline was not a native budget. This external supervisor addresses the fact that an internal alarm can be swallowed by a test framework or cancelled before final receipt work.

The six methods cover equality with the original readbacks, rejection of backend drift by a new snapshot, independent decoded dictionary copies, rejection of unrelated/subclass types, frozen fields, and fixed encoding with complete-state equality. The controls have 61 source/environment/runtime snapshot rows. The full event has 69 rows, including eight complete model-material records. Each before/after snapshot and the repository HEAD/tree/index/refs/clean state matched exactly. Original V2 fourteen, V3 eight, legacy 42, RoPE 82 and the old full pilot were not rerun.

The original controls result is 34,181 B, SHA256 `7bfa069488af271ed48cc83127f16496a67fe39eda52850b2b4bc72f2d7fd7ad`. The full result is 39,041 B, SHA256 `7cd2d62cbee2fef862683493a591d5eef91e20526645ea06fb3813d0feea185d`; the full observations are 416,762 B, SHA256 `dc680d5ed788720cb3eb3cc71b013ab95a09a3d6546a753c666784ca7608885c`. The full event explicitly binds that actual prerequisite controls result.

## Finite V3/V4 comparison

[The record comparator](../../scripts/compare_loaded_decoder_v3_v4_records.py) recomputes each version's complete contract and state roots in its own domain. V4 intentionally adds `consumer_profile` and `tokenizer_snapshot_api_profile`; these identities remain in the original records and roots. Only after recording their difference does the comparator compare the remaining complete loaded-state semantics. It also compares both requests, prompts, declarations, generated IDs and all 16 original logit-hash records.

All 16 logit hashes and generated IDs matched. Parameters, actual aliases, config/RoPE/buffer state, tokenizer state/contract and runtime closure matched except for the two declared new identity fields. The unchanged parameter record root is `ed00a7e9b8a05b762e7acd527e3addbb667b198bf6164c5604dbe0dc87d17b02`. V4 complete state is `360cd5c7952fd64664e8e53c003c9b9a0aa97e858b779485267e433680c5a669`, and V4 contract is `d0b420cf70cf9aa9c872efe039a00711d47f35048250a5cb2d7969274c649cf4`. These complete roots correctly differ from V3. No model was executed by the comparator or the independent record reader.

## Timing denominators

These are two previously fixed, single events. There was no randomized crossover, repeated sampling or statistical acceleration claim. Source analysis establishes the eliminated duplicate calls; it does not assign every measured time difference to that change.

| Measured boundary, both requests combined | Original V3 event | New V4 event |
| --- | ---: | ---: |
| 16 forward API calls | 2.739642994 s | 2.824072671 s |
| 32 light guards | 20.182474987 s | 8.582972731 s |
| Two complete generation loops | 22.943570881 s | 11.429431578 s |
| Four request full-state checks | 14.835937235 s | 13.554348089 s |
| Two complete requests | 39.568512871 s | 26.703959358 s |

Rows are nested boundaries and must not be added. A complete request includes additional template/tokenizer/state work; the complete worker additionally includes imports, capture, construction/loading, initial/final checks and recording. The light guards account for 75.0954% of the V4 generation-loop time and 32.1412% of V4 complete-request time. V3's corresponding proportions were 87.9657% and 51.0064%; their denominators are distinct.

V4 whole-worker cumulative CPU was 59.092455 user + 2.629931 system = 61.722386 s; peak RSS was 1,665,732,608 B. These are complete process observations, not phase-apportioned CPU/RSS or pure kernel throughput. This evidence supports a bounded implementation improvement under the stated ownership conditions. It does not establish network TPS, concurrent consumer capacity, a statistical speedup guarantee or general quality improvement.

## Complete public representation and provenance

`public-records-v1.tar.gz` is 215,606 B, SHA256 `fa39f397d5d61572d8d2b15520b0d0da8ce214132931190aee37f78f70e66be3`. Its 87 regular members comprise 86 mapped inputs/outputs plus the public representation manifest: **77 mapped members are exact original bytes; nine have only the four declared directory/cache-label presentation substitutions**. No original model-result fields, numbers, roots or hashes are rewritten to simulate an execution in the public paths.

Every regular file in both worker directories and both supervisor directories is included, together with the original empty-directory roster and every member of the expanded 21-member frozen input archive. Three management programs have a `.txt` suffix to mark them as recorded launch sources. Their displayed paths are not a claim that a newly laid-out public environment ran. The frozen contract's preexecution wording is preserved as historical input; this README and `VALIDATION.json` record the later actual events. The four newly published research Python files are exact bytes of the frozen executed/used sources.

The complete private custody archive remains unchanged: 216,288 B, SHA256 `9e0c815ed8274a57faed73a5c90d7388163358eed0b6fba2f57d5c18b802e9c9`, 69 members. The public selection excludes the custody manifest/scope/collector and private scheduling envelopes; it does not claim to reproduce that private archive byte-for-byte. No weights, wheels, private Hepta source, account/endpoint records or owner configuration are published here.

[PUBLIC_REPRESENTATION_MANIFEST.json](PUBLIC_REPRESENTATION_MANIFEST.json) binds every original member identity and its public bytes. [VALIDATION.json](VALIDATION.json) binds the two actual events, finite comparison, supervisor boundaries and independent record reviews. [The Chinese contract](../../docs/development/specs/pon/LLM_CHECKED_SNAPSHOT_LOADED_CONSUMER_V4.md) records the implementation and remaining obligations. Reproduction requires explicit new paths, inputs and execution records; all ordinary-consumer, FinalUse and production flags remain false.
