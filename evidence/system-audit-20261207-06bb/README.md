# System audit evidence — 2026-12-07 / 06bb

[中文综合审计](../../docs/audit/20261207-06bb-system-audit/REPORT.zh-CN.md) covers completion, PoN, Hepta integration, throughput, versioned P2P weights and post-quantum security. This evidence package belongs to the existing development plan; it grants no production, independent-operator, learning-benefit or whole-chain PQ qualification.

## Source and historical evidence

- [source-snapshot.json](source-snapshot.json) captures immutable a1ec973d source facts, module registry counts, selected blob IDs and SHA-256. [capture_snapshot.py](capture_snapshot.py) reproduces that snapshot.
- [main-ci-observation.json](main-ci-observation.json) records the exact main 59bd6ae workflow run. Three failed jobs are retained. This is historical GitHub evidence, not a new CI run.
- [crypto-candidate-comparison.json](crypto-candidate-comparison.json) compares 27 main cryptographic files with the actual remote a1ec973d candidate. Twenty-one are identical; the six deltas receive semantic review in [LATEST_CRYPTO_DELTA_A1EC973D.md](consensus/LATEST_CRYPTO_DELTA_A1EC973D.md).
- The original monotone-DAA native archive is already committed at [main's retained location](https://github.com/TrillionniumFoundation/Trillionnium-Chain/blob/59bd6ae4223caff6695dc9cf2ee2cdcdc6df5e88/evidence/pon-monotone-daa-20261111/native/native-run-d23488c5-v1.tar.gz), 4,657,951 bytes, SHA-256 6c33da56842862608e365acb7c69d72175538556a2a76b74254f7b0357de9c81. It is not duplicated here. The new reader results, exact commands and 230 input identities are in consensus/daa-replay.

## New executed observations

| Observation | Actual execution and denominator | Scope |
| --- | --- | --- |
| Selection identity | Eight negative subcases fail on original code; related 95-test suite passes with the repair; root independently runs the integrated 95 | Diagnostic and evidence binding only; overall HOLD and production=false remain |
| Cloud W1 | Kaggle and Colab each execute the same 16 preregistered from-zero false-trace cases plus four valid challenge cases | Exact embedded main Python relation, not native Node, WAN, independent operators or work-hardness proof |
| DAA replay | Five model controls and PNH1/PGH2 readers each verify 114 retained full W1 proofs, plus changed-header refusals | New scalar replay of historical bytes, not a new native mining experiment or physical quantum attack |
| Hepta wire | Original extracted Rust serde type and exact original parser dependency versions; nine synthetic schema cases | Decoder boundary only, not full HTTP acknowledgement semantics or daemon integration |
| Wire mutation control | Removing deny_unknown_fields in an isolated mutant makes three extra-field cases wrong and exits nonzero | Tests detect that injected regression; original parser does not contain the mutation |
| Storage | Connection-budget and 300 ms setup red/green; 1,051 DA tests plus 17 separate doctests on the repaired source/original lock; three separately identified 36-row activities | Native local TCP, complete synthetic members, full replicas; no WAN or final updated-lock qualification |
| Upstream proof gate | Original missing-input failure, exact Git-blob hydration, unmodified checker/test rerun | Historical material correspondence and current-use policy; no zk prover/verifier or exploit execution |

Counts overlap across focused, repeated and complete suites. Never sum them into an invented count of independent tests or experiments. Two providers running identical cases are two environments, not 32 independent randomized attack cases.

## Detailed evidence

- [PoN/security audit](consensus/CONSENSUS_SECURITY_AUDIT.md)
- [Cryptographic use table](consensus/CRYPTOGRAPHIC_USE_TABLE.md)
- [PoN assumptions and qualified counterexamples](consensus/PON_SECURITY_ASSUMPTIONS.md)
- [Budget patch and EDQUOT diagnosis, including default-thread 117-pass gate](consensus/storage-review/STORAGE_BUDGET_AND_QUOTA_REVIEW.md)
- [Public/source evidence index](consensus/PUBLIC_EVIDENCE_INDEX.md)
- [Hepta integration and HIA audit](integration/HEPTA_INTEGRATION_AUDIT.zh-CN.md)
- [Exact wire field map](integration/WIRE_FIELD_MAP.json)
- [Native wire experiment](integration/wire-conformance/README.md)
- [Original proof-gate inputs restored and current-use refused](integration/proof-gate/README.md)
- [Cloud execution receipts](cloud/execution-receipts.json)
- [Kaggle original result](cloud/kaggle-result.json)
- [Colab original result](cloud/colab-result.json)
- [Exact cloud script](cloud/cloud_probe.py)
- [Integrated selection test receipt](local/selection-integrated.json)
- [Frozen storage package and original failures](storage/README.md)
- [Storage source/bytes verifier](storage/scripts/verify_delivery.py)
- [HOL-v2 matched-I/O analysis](storage/analyses/hol-v2.json)
- [Goodput figure and all sample points](figures/verified-weight-goodput-v2.svg)
- [Independent setup-state-machine review](integration/storage-review/BT_SETUP_REVIEW.zh-CN.md)
- [Independent dependency-reference review](local/dependency-pin-review/REVIEW.zh-CN.md)
- [Independent current-corpus rebind review](local/corpus-rebind-review/CORPUS_REVIEW.zh-CN.md)
- [Final remote snapshot observation, including separate HIA advancement](remote-head-refresh.json)
- [Supply-chain advisory review, real resolver and before/after scans](supply-chain/SUPPLY_CHAIN_AUDIT.md)
- [Actual JSON semantic differences and original protocol-path comparison](supply-chain/JSON_COMPATIBILITY.md)
- [Latest fixed 34-commit HIA source review](hia-latest-delta/HIA_DELTA_REVIEW.zh-CN.md)
- [First frozen implementation: complete checkout and original gate evidence](full-gates-34890752/MANIFEST.json)
- [Inherited source-pin refusal reproduced on its original base](local/lifetime-correspondence-fix/baseline-refusal.json)
- [Reviewed current-map and descriptor propagation repair](local/lifetime-correspondence-fix/remaining-repair.json)
- [Retained root-register failure and later 52-test pass](local/pin-repair-tests/06-test_pq_root_dependency_register.json)
- [STARK aggregate continuation, original refusal and bounded green controls](w1-route-review/REVIEW.zh-CN.md)
- [Empty failed stdout: unchanged bytes and explicit archive rename](local/empty-json-log-repair/README.md)
- [Shared example warnings and narrow source correction](shared-example-warning-review/REVIEW.zh-CN.md)
- [Independent follow-up source review: 82 finite static assertions](followup-independent-review/CANDIDATE_REVIEW_RESULT.md)
- [Separate original suite outcomes, retained failures and sparse-input recovery](local/pin-repair-tests/README.md)
- [Complete official RustSec tree supplement](supply-chain-full-db-supplement/identity.json)
- [Original complete native-lane failure and same-ELF 35-test environment control](native-gates-34890752/README.md)
- [Actual all-targets serde_json feature unification and its limits](serde-compiled-features-34890752/ACTUAL_FEATURE_UNIFICATION.md)

The frozen storage directory contains 167 manifest-listed files. The manifest
SHA-256 is 34026c3f1ddd7ace99a2da525a5fff2870e1ad172f760b9d113b2cee9045aaa0.
Its verifier checks the three distinct 36-tuple campaigns, source/lock/ELF
identities and 11 evidence-tampering controls, and starts zero native jobs.
The plotted HOL-v2 result is recalculated from the exact 42-line raw log
(two registrations, 36 observations and four source finals), SHA-256
783d8ea8b915418949e99339f2bcda5e3a17d4ff834f48f9602efac2ea13f9d2.
It is not pooled with earlier campaigns. Code, final source graph and later
dependency-upgraded execution retain their own identities and acceptance scope.

The cloud result files are byte-for-byte original artifacts. Operational receipts retain selected status/source/artifact fields and explicitly omit account identities, private notebook references and runtime endpoints. Kaggle's transport wrapper SHA differs from the original source SHA; both are preserved in the receipt. The task-owned Colab runtime was released after collection. No timed continuation automation was created.

## Interpretation and unresolved gates

Exit zero may mean a checker correctly reports HOLD. Correct scalar arithmetic does not establish work-cost hardness, scientific utility, consensus safety or production throughput. A retained historical log is not a new experiment. A complete source graph is not an independent supply-chain attestation.

The current 13 joint-consensus obligations, ordinary Hepta owner integration, future independent learning evaluation, genuine partial-source availability, sustained paid repair, whole-chain PQ composition and PN5 independent-operator campaign remain separate acceptance gates. Report their evidence as available, failed or missing; do not refill budgets, relax windows, recast synthetic data or change qualification flags to close them.

Source-integrity, formatting, Clippy, graph and final implementation test receipts are added after the exact implementation is frozen. Intermediate failures remain in their original attempts.
