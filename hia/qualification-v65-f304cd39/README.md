# Exact F committed Cargo metadata qualification

Commit `304cd39bde4eca670f2c906be1253cc6b55e14f5` passed the complete local V65 qualification from a fresh, independently materialized checkout.

| Component | Actual execution | Result |
| --- | ---: | --- |
| Original caller and preparation controls | 16 test methods | PASS, no skips |
| Original graph and physical-source controls | 26 test methods | PASS, no skips |
| Two independent complete graph observations | 8 Cargo metadata commands each | PASS |
| Complete historical source authority | 841 bindings | Retained |
| Frozen reader support | 119 source files | Materialized |

The total comprises **42 test methods and 16 Cargo metadata commands**. Both observations agreed on the complete graphs and physical source interval. The 26 control IDs and the 16 caller IDs are recorded in their original reports, together with the raw logs and independently captured graphs.

## Evidence

[The original checkpoint ZIP](chain-v65-f304cd39-formal-checkpoint-5708534238ec.zip) retains 77 original files (22,189,524 bytes before compression). Its SHA256 is `1a0894b4d19bf2f7e93445fb78b4e6832c95c4937f47798ea1d3061aa900b614`. [The publication record](qualification.json) identifies the exact source commit, report hashes and execution scope.

The qualification used 13,059 genuine commit ancestry objects and a finite verified source-object cache. That cache contains the objects required by this qualification; it is not a complete historical tree/blob mirror. Initialization took 1.116 seconds, original source materialization and offline verification took 50.408 seconds, and the formal run took 227.794 seconds on the recorded local host.

The previous unknown-supervisor attempt and subsequent temporary-filesystem quota failure remain recorded. The successful run used a fresh home-directory namespace after checking that the prior writer was inactive. Its reports preserve these earlier outcomes.

## Scope and continuation

This result qualifies the exact committed F Cargo graph and source metadata. Local native execution, physical ARM64 execution, fuzz execution, hosted CI and production activation have separate gates. Subsequent M05, Worker and Node changes require their own complete source-bound execution. This evidence-only publication does not relabel the F run as execution on a later commit.

The active development plan remains [TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md](../../docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
