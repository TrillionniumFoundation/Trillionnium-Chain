# Existing W1 prepared paths: completed Colab CPU observation

The [complete original Colab output packet](colab-result-original.tgz) records one real execution comparing three existing W1 producer APIs on the same inputs and challenges. It retains all **13 original outer members**, including the complete original **40-member Desktop build packet**, 57 raw JSONL rows, commands, stdout/stderr, environment, observer, runner and reported distributions. No members were removed or split.

The result provides a concrete calibration correction: the generic generator cost is not representative of all existing legal producer paths. In this allocation, preparation reused for eight challenges reduced the observed producer cost. This does not establish a minimum over algorithms, a nonce-search cost, a guaranteed service rate, quantum work security or network throughput.

## Source, program and experiment

- Production source baseline: `358568c4b1c409bb6aea861235f0a465dca8cc5d`. The original APIs are [generic / PreparedTask](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work.rs) and [legal FullLimb](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/358568c4b1c409bb6aea861235f0a465dca8cc5d/trillionnium/crates/trnm-crypto-primitives/src/pon_work/legal_attempt.rs).
- The executable is the existing Desktop release build documented in [README.md](README.md). Rust/Cargo 1.95.0, original lock/profile, no extra feature/profile flags, 2,915 unchanged tracked-source hashes and the 29-member / 186-package resolved graph are retained in its embedded provenance. Colab did not compile it.
- The runner fetched the exact input packet at commit `81ebfd0edda1668a5bf80860e650b15ac3c1f05f` and checked its full SHA-256. Observer SHA-256 is `7863b9a90518fa3207ef264e580660258f1de0a15604ce5234ce4fbc7b4278de`; ELF SHA-256 is `95ce6afb23777d345755451a9f94649355f24193533a45ea528df8c67803cf3f`.
- Recorded environment: Linux x86_64, Intel Xeon CPU at a reported 2.20 GHz, two logical CPUs, no GPU kernel. Timers measure wall time and actual calling-thread CPU; they do not measure total process CPU.
- Selector: `--fixed-valid-paths-v1`. The native command returned 0 in **0.41601084999996374 seconds**, including warmup, audit and output work. That subprocess duration is separate from individual phase timers and provider allocation / collection time.
- Fixed public parameters: `n=64`, `r=8`, `q=4294967291`, seed `20261219`, 49,188 proof bytes and an all-`ff` target. There is no nonce search.

There is one retained warmup material cohort and four measured material cohorts. Each cohort fixes A/B and uses eight different public Header challenges. The three API arms execute in cyclic order. For each challenge, the observer checks equality of the three resulting proof byte strings, then performs **one** original full verification on that equal set. Across warmup and measurement this is 40 sets, 120 generated proofs and 40 full verifications. Measured generation statistics contain 32 calls per arm; those calls are not assumed to be independent material samples. The four distinct setups are the unit for the amortized lifecycle comparison.

## Generation calls and shared full verification

Values below are milliseconds. Warmup is excluded and retained in the raw packet. Sample p95 uses nearest rank `ceil(0.95 * 32)`, the 31st sorted value; it is descriptive, not a population confidence bound. Generation includes returned-proof allocation, but its subsequent destructor is measured separately.

| Operation, 32 measured calls | Wall median | Wall sample p95 | Calling-thread CPU median | CPU sample p95 |
| --- | ---: | ---: | ---: | ---: |
| Generic generation | 3.5821535 | 3.960741 | 3.583717 | 3.920258 |
| PreparedTask generation | 1.442396 | 1.889853 | 1.443265 | 1.863005 |
| Legal FullLimb generation | 1.3449645 | 1.554218 | 1.3459795 | 1.556629 |
| Original full verification, once per equal three-proof set | 1.736495 | 1.876690 | 1.7375505 | 1.865541 |

The legal FullLimb arm also performs its own ticket calculation. Its implementation, allocation and materialization behavior differ from PreparedTask. The comparison does not isolate preparation as the only cause of the difference, and no measured work has been subtracted to make the arms artificially identical.

## Producer lifecycle, with actual eight-call preparation reuse

For each material cohort and arm, the recorded lifecycle is:

`constructor + eight generation calls + eight returned-proof drops + producer teardown`.

The total is divided by **eight actual calls** before comparing cohorts. Generic has no separate producer constructor in this experiment; common A/B generation and task identity are not zero and are reported outside this producer lifecycle. All four cohort values are retained below so that the unit of replication is visible.

| Cohort | Generic wall ms/proof | PreparedTask wall ms/proof | Legal FullLimb wall ms/proof |
| --- | ---: | ---: | ---: |
| 1 | 3.697253375 | 1.6182065 | 1.4984165 |
| 2 | 3.734378875 | 1.670793875 | 1.504108125 |
| 3 | 3.643127125 | 1.482879375 | 1.438154125 |
| 4 | 3.577777125 | 1.467685875 | 1.374404875 |
| Median of four cohorts | **3.67019025** | **1.5505429375** | **1.4682853125** |

The corresponding median calling-thread CPU costs are 3.6675234375, 1.5486981875 and 1.4668824375 ms/proof. Computing `generic total / arm total` within each cohort and then taking the median gives wall ratios **2.361242** for PreparedTask and **2.507991** for legal FullLimb; CPU ratios are 2.362316 and 2.502651. These paired ratios are not calculated by dividing two marginal medians.

Preparation has been paid once per eight challenges, not treated as free or assumed reusable without limit. A different reuse count, input availability contract, memory pressure or invalidation schedule requires its own execution and accounting.

## Costs outside that producer subtotal

The raw records separately measure common material generation, task identity, Header construction, Header challenge generation, full verification, verified-result destruction and shared-material teardown. They also retain producer setup, each proof destructor and producer teardown. Common costs and the full verification are not replicated three times in the producer subtotal. Audit comparisons, JSON construction/output, allocation outside each timing region, process startup and provider work are not an asserted complete end-to-end cost of one arm.

Calling-thread CPU includes clock-reading overhead; it does not include other threads or imply total process CPU. Comparing this within-run result with another allocation's millisecond values does not identify an optimization effect. The useful comparison here is between the three paths in the same controlled execution, with the stated shared-work boundary.

## Complete packet and independent readback

| Retained artifact | Bytes | SHA-256 |
| --- | ---: | --- |
| Original complete result `.tgz` | 2,334,588 | `6e5c684025dd1b9d06788cb52691963e7280e3a8b817b0dacab6fc31b9431591` |
| Original outer tar stream | 2,856,960 | `18a595350cbb48e44f8e7143573ab3eea4c536bb08487176a98390f1479db6e7` |
| Raw `samples.jsonl` / original native stdout | 416,458 | `fecfd93acabd87b21f8e28ab8849a363d3fd3449775e976a1b1fa6af527983c4` |
| Embedded complete Desktop packet | 1,918,257 | `56ebf23b19be5279ba0860cdbea51fcc3f62b02e89e634ab74b1ae5563e63954` |

The [representation record](colab-result-representation.json) preserves the exact original gzip and tar identities. The [independent statistics review](independent-statistics-review.json) reconstructs the public material/Header identities and recalculates all recorded phase statistics and per-cohort setup/drop/teardown sums. The [independent archive review](independent-archive-review.json) checks all 13/40 members, manifest hashes, original lock/graph, 2,915 source identities and the retained ELF. These are independent readbacks of the real observation, not a second native execution by the reviewers. Proof equality and full verification remain the original source-bound native observations; raw timing readback is not a new proof-system validation.

The original inner build record still correctly says `native_measurement_run=false`: it describes construction of the executable before this later Colab run. The outer observation records the later execution separately. The public packet omits the private scheduler collection receipt; no provider account, kernel allocation endpoint or scheduling authorization record is published here.

**Scope remains bounded:** a source-bound comparison on fixed public material, one allocation and four measured material cohorts. There is no all-algorithm lower bound, successful nonce-search rate, network TPS, model-training throughput, guaranteed service curve, post-quantum acceptance, node admission or production qualification. The 13 joint consensus obligations and 18 unknown parameters remain open.
