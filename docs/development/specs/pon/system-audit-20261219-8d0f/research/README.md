# Conditional research materials

This directory preserves three research notes and their arithmetic records for the system audit at Chain commit 358568c4b1c409bb6aea861235f0a465dca8cc5d. The source notes are copied byte for byte. These are conditional mathematical interfaces, not production features, native tests, network experiments, measured failure rates, or mining-cost bounds.

| Material | What it establishes conditionally | What remains open |
|---|---|---|
| [Target-credit note](conditional_target_credit_lemma.md) and [finite-height arithmetic](finite_height_target_envelope.json) | Predictable-target classical ticket compensation, credit envelopes, and an integer retarget bound under a pre-established all-branch height cap. | Native/quantum ticket reduction, complete resource and initial-state bounds, and native consensus reduction. Public tip height is not an all-branch height cap. |
| [RS failure-domain note](cell_failure_domain_derivation.md) and [arithmetic](cell_failure_domain_derivation.json) | Distinct-index availability for one valid RS(6,4) codeword under explicit placement/delivery conditions, plus illustrative probability and capacity arithmetic. | Actual independent failure domains, timely delivery/repair, complete-model availability, and ordinary model loading. |
| [Prequential adoption note](hepta_prequential_adoption_lemma.md) and [scope record](hepta_prequential_adoption_lemma.json) | Conditional bounded-utility, anytime-valid comparisons and an aggregate error budget over adaptive proposals. | Honest future tasks and scoring, the actual disclosure/scheduling filtration, immutable budget accounting, real consumer execution, and prospective model qualification. |

The [RS independent arithmetic record](cell_failure_domain_independent_check.json) retains its original input hashes. The [follow-up review](conditional_derivations_followup_review.md) explains the later RS scope clarification and reviews the prequential disclosure and budget conditions. Its prequential hash precedes the final wording that explicitly limits the telescoping bound to one continuous parent-child lineage; the accompanying current scope record identifies that boundary. These historical review hashes must not be relabelled as hashes of later text.

[manifest.json](manifest.json) records exact bytes and SHA256 for every payload and this index. SHA256SUMS also covers that manifest and excludes only itself. The manifest makes no production qualification claim. No Hepta private source is included. Existing 13 open joint consensus obligations and 18 unknown parameters are not closed or populated by this package.

See the [system audit index](../README.md) and the [single development plan](../../../../TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md).
