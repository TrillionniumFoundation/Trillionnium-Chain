#!/usr/bin/env python3
"""Exact current V4 source continuation of immutable V2 and V3.

The original independently bound previous V2 (512 limit) and V3 (539 exact
rows) remain unchanged. V4 admits only the finite exact reviewed current
path/blob delta with separate externally supplied digest. The complete
original private historical corpus validator, source overlay scope and all
HOLD/authority/production refusals remain unchanged. Real prior aggregate
ancestry is required here; a later provider squash publication is a separate
exact-tree provenance operation and is not a false ancestor or fallback.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_pq_current_source_successor_v3 as v3

v2=v3.v2
original=v3.original
require,canonical,sha=v3.require,v3.canonical,v3.sha
strict_json,exact_fields,digest=v3.strict_json,v3.exact_fields,v3.digest
safe_source,SuccessorError=v3.safe_source,v3.SuccessorError
HEX40,HEX64=v3.HEX40,v3.HEX64
HISTORICAL_CORPUS_COMMIT,HISTORICAL_CORPUS_BLOB=v3.HISTORICAL_CORPUS_COMMIT,v3.HISTORICAL_CORPUS_BLOB
REVIEWED_PREDECESSOR_BLOB,PROVIDER_PROFILE=v3.REVIEWED_PREDECESSOR_BLOB,v3.PROVIDER_PROFILE
NEW_FORMAL_SOURCE_PATHS,NEW_FORMAL_CONFIG_PATH=v3.NEW_FORMAL_SOURCE_PATHS,v3.NEW_FORMAL_CONFIG_PATH
NEW_RETAINED_HOST_SOURCE_PATHS=v3.NEW_RETAINED_HOST_SOURCE_PATHS
NEW_CURRENT_HOST_LOCK_BLOBS=v3.NEW_CURRENT_HOST_LOCK_BLOBS
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS=v3.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS=v3.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS=v3.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS
NEW_W1_RECEIPT_FORMAL_BLOBS=v3.NEW_W1_RECEIPT_FORMAL_BLOBS
NEW_JOINT_LIFETIME_FORMAL_BLOBS=v3.NEW_JOINT_LIFETIME_FORMAL_BLOBS
NEW_NATIVE_CREDIT_FORMAL_BLOBS=v3.NEW_NATIVE_CREDIT_FORMAL_BLOBS
NEW_REVOCATION_FORMAL_BLOBS=v3.NEW_REVOCATION_FORMAL_BLOBS
NEW_MM3_QUALIFICATION_BLOBS=v3.NEW_MM3_QUALIFICATION_BLOBS
SCHEMA="trnm-pq-current-source-successor-v4"
REVIEW_SCHEMA="trnm-pq-current-source-successor-review-v4"
MANIFEST="config/pon/pq-current-source-successor-v4.json"
REVIEW_LEDGER="docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V4.json"
PREVIOUS_V2=v3.PREVIOUS_V2
PREVIOUS_V3={
    "commit":"91fa7f9b46085e0de5ac86ec05570e65043acc80",
    "tree":"37483d09be1a5fb0226342cddecd39bbbab1e890",
    "manifest_blob":"9de7a58896ec8554eee33c6476857b9e2f6cd162",
    "manifest_sha256":"96f4b6ddd1f2d31d1bb5b942fb2d29523c78b0efc49017386542314f48c5ec7c",
    "review_blob":"baf88a8fddab2c6000846951bf90faf102316c54",
    "review_sha256":"9d0cfe56cdf19dcb99c110ffe4812cc07b5d1ee28f80ae07b5f1a795e2ce3526",
    "current_delta_sha256":"520504246ae2026ff01d2ecc85b01a03ffe581a14a978150410adb26da499bdf",
    "exact_entry_count":539,
}
# Final reviewed exact V4 path roster and donor blob identities, not a
# generic new source family allowlist. The two V4 checker/test self paths
# are independently bound by the manifest and separately supplied delta hash.
NEW_MM3_REPLAY_QUALIFICATION_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py": "fddfb4b1d40b052de30bfbc754503003698ae70f",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py": "d1e310330c30c5337da435c65c9666e0faa21451"
}
CURRENT_DELTA_PATHS = frozenset([
    ".github/workflows/cell-learning-business-readback.yml",
    ".github/workflows/cell-learning-local-decision-readback.yml",
    ".github/workflows/chain-hepta-closure-candidate.yml",
    ".github/workflows/codeql-analysis-export.yml",
    ".github/workflows/codeql-real-exact-source.yml",
    ".github/workflows/cpq1-full-content.yml",
    ".github/workflows/pon-baseline-diagnostic-readback.yml",
    ".github/workflows/pon-branch-encoding-acceptance.yml",
    ".github/workflows/pon-budget-controls.yml",
    ".github/workflows/pon-budget-counterfactuals-v3.yml",
    ".github/workflows/pon-cloud-build-inputs.yml",
    ".github/workflows/pon-credit-envelope.yml",
    ".github/workflows/pon-fixed-host-root-f0.yml",
    ".github/workflows/pon-history-stage-diagnostic.yml",
    ".github/workflows/pon-learning-outcome-composition.yml",
    ".github/workflows/pon-legacy-reorg-cost-20261104.yml",
    ".github/workflows/pon-model-parent-acceptance.yml",
    ".github/workflows/pon-native-campaign-qualification.yml",
    ".github/workflows/pon-native-fullpath.yml",
    ".github/workflows/pon-next-architecture-security.yml",
    ".github/workflows/pon-original-large-state-cpu.yml",
    ".github/workflows/pon-original-quarter-core-feasibility.yml",
    ".github/workflows/pon-original-workspace-large-state-cpu.yml",
    ".github/workflows/pon-owned-process-cleanup.yml",
    ".github/workflows/pon-pq-system-continuation.yml",
    ".github/workflows/pon-priority-acceptance.yml",
    ".github/workflows/pon-recent-batch-acceptance.yml",
    ".github/workflows/pon-smollm-hosted-once.yml",
    ".github/workflows/pon-throughput-evidence.yml",
    ".github/workflows/pon-w1-qrom-closure.yml",
    ".github/workflows/pon-w1-qrom-implementation.yml",
    ".github/workflows/pon-w1-qrom-proof-chain.yml",
    ".github/workflows/pon-w1-transparent-profile.yml",
    ".github/workflows/pon-w1-work-security.yml",
    ".github/workflows/pon-work-time-contract-v1.yml",
    ".github/workflows/release-finality-reference.yml",
    ".github/workflows/trnm-required-baseline.yml",
    "config/pon/model-runtime-transformers527-cpu-candidate-v3.json",
    "docs/development/LLM_RUNTIME_527_ISOLATED_RESEARCH_V3.md",
    "docs/development/specs/pon/BUDGET_COUNTERFACTUAL_GENERATIONS.md",
    "docs/development/specs/pon/CELL_BEP52_MEMBER_SCHEDULE_V1.md",
    "docs/development/specs/pon/CELL_BEP52_PARTIAL_SOURCE_V1.md",
    "docs/development/specs/pon/CELL_BEP52_PEER_V1.md",
    "docs/development/specs/pon/CELL_CUSTODY_REPAIR_RESOURCE_ENVELOPE_V1.md",
    "docs/development/specs/pon/CELL_READY_BATCH_OBSERVATION_V1.md",
    "docs/modules/M12_SETTLEMENT_TECHNICAL_SPEC_V1.md",
    "docs/protocol/pon-nakamoto-v1/ECONOMICS.md",
    "docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md",
    "docs/security/BUDGET_OWNER_TWO_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/CLEANUP_TWO_PQ_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/CURRENT_V4_PRIOR_PUBLIC_PAYLOAD_METADATA_SCOPE_20261226.json",
    "docs/security/DIRECT_PINNED_FAULT_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/FINAL_TWO_ORDINARY_HEPTA_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/FIVE_ACTION_TWO_RESEARCH_ONE_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/FIVE_ORIGINAL_ORDINARY_DA_ANCESTRY_SCOPE_20261226.json",
    "docs/security/ORIGINAL_4922_7631_F793_ANCESTRY_SCOPE_20261226.json",
    "docs/security/THREE_DOCS_TWO_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py",
    "scripts/ci/check_ci_contract.py",
    "scripts/ci/check_pq_current_source_successor_v4.py",
    "scripts/ci/check_repository.py",
    "scripts/ci/ci_job.sh",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/.github/workflows/pon-budget-controls.yml",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/.github/workflows/pon-budget-counterfactuals-v3.yml",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/scripts/ci/test_pon_budget_counterfactuals_v3.py",
    "scripts/ci/model-runtime-527-cpu-requirements.txt",
    "scripts/ci/project_boundary.py",
    "scripts/ci/run_pon_budget_counterfactuals_v3.py",
    "scripts/ci/test_ci_contract.py",
    "scripts/ci/test_codeql_retention.py",
    "scripts/ci/test_pon_budget_counterfactuals_v3.py",
    "scripts/ci/test_pq_current_source_successor_v4.py",
    "scripts/ci/test_project_boundary.py",
    "scripts/ci/test_repository.py",
    "scripts/llm_base_material_527_v3.py",
    "scripts/test_llm_base_material_527_v3b_torch.py",
    "scripts/test_model_runtime527_candidate.py",
    "trillionnium/crates/trnm-data-availability/examples/cell_artifact_transport_v1/README.md",
    "trillionnium/crates/trnm-data-availability/examples/cell_two_host_snapshot_v1/README.md",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
])
EXACT_DONOR_CURRENT_BLOBS = {
    ".github/workflows/cell-learning-business-readback.yml": "2742203ea32c7138e377935bc9a3c3090db68e1b",
    ".github/workflows/cell-learning-local-decision-readback.yml": "d43ad746d8ed25b4e3c3f3745314250f8be144cd",
    ".github/workflows/chain-hepta-closure-candidate.yml": "10f1cff023be5b6351841742608921662d254f60",
    ".github/workflows/codeql-analysis-export.yml": "d587b26907d4ae65c4e27c25cfb436b57a927e51",
    ".github/workflows/codeql-real-exact-source.yml": "44f3ee26b6ba46e1c736a125fac718a18705d6f2",
    ".github/workflows/cpq1-full-content.yml": "a6b145de99c071962011c79bc933acdfac30ab04",
    ".github/workflows/pon-baseline-diagnostic-readback.yml": "b3a7f79c6fa44bcec09242f4a7ac532a0f7a9eef",
    ".github/workflows/pon-branch-encoding-acceptance.yml": "80643dbbd7f027527674e4654c224cfd5e70197c",
    ".github/workflows/pon-budget-controls.yml": "446cc895d14bb27d8ac42416c2bf406ae28f2429",
    ".github/workflows/pon-budget-counterfactuals-v3.yml": "b376e45c0a9200d33d3470f4db7d448da2de6d8d",
    ".github/workflows/pon-cloud-build-inputs.yml": "82a077aab08e8ef8e738922e38dc5225d105c543",
    ".github/workflows/pon-credit-envelope.yml": "f12eef90c4da232fa0b863c5fc381b8aad47227c",
    ".github/workflows/pon-fixed-host-root-f0.yml": "57c744c2f814d9d160e91445b8487caa4eba3c5a",
    ".github/workflows/pon-history-stage-diagnostic.yml": "81dc976f2517e6cde0d8abc4b4ada28ae90ffa4a",
    ".github/workflows/pon-learning-outcome-composition.yml": "5425378667e9994a688f01d0076163d5374c1932",
    ".github/workflows/pon-legacy-reorg-cost-20261104.yml": "58c442b9b88666912b5438f7dea28fae1c233039",
    ".github/workflows/pon-model-parent-acceptance.yml": "8303f892def9cb574cb172d2c5f8cd3991f04410",
    ".github/workflows/pon-native-campaign-qualification.yml": "5b8287c865fe731ddfa9fbb7ed2fc7c928201aae",
    ".github/workflows/pon-native-fullpath.yml": "1ec3d96b13b4ce3f28fb30654e64af4efd37737f",
    ".github/workflows/pon-next-architecture-security.yml": "213adaf7a88a11ccd562fce69722d62e791c15f4",
    ".github/workflows/pon-original-large-state-cpu.yml": "5771fc278efd8b0305132be09d55f37dcb45b6a6",
    ".github/workflows/pon-original-quarter-core-feasibility.yml": "15e6a2af86858cc6b3fa627987981b6482094582",
    ".github/workflows/pon-original-workspace-large-state-cpu.yml": "0d005faed561dbd2e328438530bcaf21467a7bc7",
    ".github/workflows/pon-owned-process-cleanup.yml": "3c2fcc2c74bce94407706f3f09235e12913dda99",
    ".github/workflows/pon-pq-system-continuation.yml": "df04d57966ef42c8346f3592e19173d3c6f32f85",
    ".github/workflows/pon-priority-acceptance.yml": "08db8ba655d375f7e773f77e151d83cfde0c664f",
    ".github/workflows/pon-recent-batch-acceptance.yml": "8189257097f27bca66d820ac380c27ba17f8fae6",
    ".github/workflows/pon-smollm-hosted-once.yml": "13cfbe80160fe6548704bb08f28ff8e5c98da9f8",
    ".github/workflows/pon-throughput-evidence.yml": "739015cbe9a58d32f04fb60b30220ed90af2c730",
    ".github/workflows/pon-w1-qrom-closure.yml": "eb9dfb76ecdc8d9c93641a503b5579ec1aa363c4",
    ".github/workflows/pon-w1-qrom-implementation.yml": "54acf8ac49c182aecca7b618bde166a7c0d5bf3a",
    ".github/workflows/pon-w1-qrom-proof-chain.yml": "2c1e97cf94851f0f74dfb14b15a76759c25d5032",
    ".github/workflows/pon-w1-transparent-profile.yml": "23466e881d683d7f0412d5deb2b60304e7c81fd8",
    ".github/workflows/pon-w1-work-security.yml": "d56ed2b6a62eaf906fb35fdadd8c350ce25a2fa6",
    ".github/workflows/pon-work-time-contract-v1.yml": "045b19ccad5ea24b92606a176cc482385d90b98d",
    ".github/workflows/release-finality-reference.yml": "7846a5bfff4cc41d79d6088b1ce4b631f73a9052",
    ".github/workflows/trnm-required-baseline.yml": "30c8b3f2c3f1e4880dee279d15d2b0ae659fe527",
    "config/pon/model-runtime-transformers527-cpu-candidate-v3.json": "699596d1f8ece318214af64b54260c906e13b41a",
    "docs/development/LLM_RUNTIME_527_ISOLATED_RESEARCH_V3.md": "9464a5bb5f9597f18e4f732d434575f120597a9e",
    "docs/development/specs/pon/BUDGET_COUNTERFACTUAL_GENERATIONS.md": "75fe12d310ffcfdefafed021fa491c6b72b77faf",
    "docs/development/specs/pon/CELL_BEP52_MEMBER_SCHEDULE_V1.md": "5f1b0755b155f7033263c59267cd40e20061b099",
    "docs/development/specs/pon/CELL_BEP52_PARTIAL_SOURCE_V1.md": "7a322115178aa24a508232c03e2ee3d8ea643fa6",
    "docs/development/specs/pon/CELL_BEP52_PEER_V1.md": "f9fc3bb9cb15989ccb6c24cc02c05bea5a778a25",
    "docs/development/specs/pon/CELL_CUSTODY_REPAIR_RESOURCE_ENVELOPE_V1.md": "c32dcb4ac4113a0edb77708f40b2f8e553840b1d",
    "docs/development/specs/pon/CELL_READY_BATCH_OBSERVATION_V1.md": "df2563987f400c4bc724b15fc3f45f708efe5277",
    "docs/modules/M12_SETTLEMENT_TECHNICAL_SPEC_V1.md": "6e8cb881e0d38f493cfe28c84c31f56377f594c5",
    "docs/protocol/pon-nakamoto-v1/ECONOMICS.md": "4c88d6b2f186deb0267e361d85fba10222666f29",
    "docs/protocol/pon-nakamoto-v1/details/CELL_P2P_V1.md": "fa1f48364be7aede308b2f0a566d1373faf18a00",
    "docs/security/BUDGET_OWNER_TWO_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "df44abe0ec6e33c79181588c564873a4b4ebb678",
    "docs/security/CLEANUP_TWO_PQ_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "2f81fe1c1280f0a2fdfed8fb5244d1892ce2ebac",
    "docs/security/CURRENT_V4_PRIOR_PUBLIC_PAYLOAD_METADATA_SCOPE_20261226.json": "99a4df5e07f6480de176260419fbadfdf4ffb4f3",
    "docs/security/DIRECT_PINNED_FAULT_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "1d8887fba827fda0e969f33e22ba5a4ce18cfc27",
    "docs/security/FINAL_TWO_ORDINARY_HEPTA_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "5dc44eb30b07c3d4b9dd376e2a26cd6cd383690b",
    "docs/security/FIVE_ACTION_TWO_RESEARCH_ONE_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "ac2a7e8a872aa05f221eedf3dae187ee874d3227",
    "docs/security/FIVE_ORIGINAL_ORDINARY_DA_ANCESTRY_SCOPE_20261226.json": "c518e6a16fc6119143dff3b7185992f08f8971bd",
    "docs/security/ORIGINAL_4922_7631_F793_ANCESTRY_SCOPE_20261226.json": "7d5dfc33592c2cebfa4f1a3b0b95b4105216ee8c",
    "docs/security/THREE_DOCS_TWO_UTILITY_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "1e47f3d902172f5b06c049f620ed0fa1392e4cdf",
    "qualification/decentralized_learning_20261205/cell_relation_cost/compare_packing.py": "fddfb4b1d40b052de30bfbc754503003698ae70f",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_comparison.py": "d1e310330c30c5337da435c65c9666e0faa21451",
    "scripts/ci/check_ci_contract.py": "4c6ff6ad7cb00a01ab5622826ceae318690a6d6e",
    "scripts/ci/check_repository.py": "cc91071735cffac2cb47beb7bec83070220ed235",
    "scripts/ci/ci_job.sh": "ad582851d4f3cf5c6f329752f5273198afd75454",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/.github/workflows/pon-budget-controls.yml": "34c3cc234a14147056ea47b35b2b01187fa2ad72",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/.github/workflows/pon-budget-counterfactuals-v3.yml": "715b03dc654e25bd59fd96b1844403b835a2c452",
    "scripts/ci/fixtures/pon-budget-counterfactual-v3/original-88d8/scripts/ci/test_pon_budget_counterfactuals_v3.py": "4238d9fb79addd0244fa73a853c23a7eaf8d7431",
    "scripts/ci/model-runtime-527-cpu-requirements.txt": "057f4d2edd5d4559aa6717a5c9bef2316d7c04ac",
    "scripts/ci/project_boundary.py": "81e93fc769a69bcb4fb5262720cad49f09ced7b9",
    "scripts/ci/run_pon_budget_counterfactuals_v3.py": "c4860e5e07ef7fbbb3640c69ee01a50ffc275d00",
    "scripts/ci/test_ci_contract.py": "d35ad666d3459973c9e6898cb9ed4f9000e2185b",
    "scripts/ci/test_codeql_retention.py": "aec1ac4ed325acc0895e5929d42c00019b98dbff",
    "scripts/ci/test_pon_budget_counterfactuals_v3.py": "99587295f9adc791a8b2d7fdd53d704842f06b6f",
    "scripts/ci/test_project_boundary.py": "289b4fa0735b25f0fd658b44dd970e6324910875",
    "scripts/ci/test_repository.py": "158cace161114c68a82fd1a124888c8251440cca",
    "scripts/llm_base_material_527_v3.py": "0e7b662f2b379c6b46dbfc367e243144db93a522",
    "scripts/test_llm_base_material_527_v3b_torch.py": "dda3326d6ea26a4f5d5ca0fb173d45f0acfc2a13",
    "scripts/test_model_runtime527_candidate.py": "b147eba94ed78b2b46a908c7a01063d8f719ce87",
    "trillionnium/crates/trnm-data-availability/examples/cell_artifact_transport_v1/README.md": "69379fdc30586ca6c35017a7c49b15b1400a610c",
    "trillionnium/crates/trnm-data-availability/examples/cell_two_host_snapshot_v1/README.md": "4cccf7b9681c162740d7fa462b5362a77441f5a0",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "52f4aa1984ada069d5b52abf37de6204276217e1"
}
MAX_ADVANCEMENTS = 603

def _validate_current(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification","previous_v2","previous_v3","current_delta_sha256"), "successor")
    require(manifest["schema"]==SCHEMA and manifest["status"]=="research-only-hold-no-go",
            "unsupported current successor status")
    require(manifest["historical_corpus_commit"]==HISTORICAL_CORPUS_COMMIT
            and manifest["historical_corpus_blob"]==HISTORICAL_CORPUS_BLOB
            and manifest["predecessor_corpus_blob"]==REVIEWED_PREDECESSOR_BLOB,
            "historical/predecessor identity changed")
    for key in ("reviewed_source_commit","reviewed_source_tree"):
        digest(manifest[key],HEX40,key)
    require(canonical(manifest["provider_contract"])==canonical(PROVIDER_PROFILE),
            "unreviewed current canonical provider profile")
    q={"historical_corpus_qualified":False,"whole_chain_pq_qualified":False,
       "cryptographic_acceptance":False,"production_activation":False,
       "public_projection_substitutes_original":False}
    require(canonical(manifest["qualification"])==canonical(q),"qualification promotion")
    require(predecessor.get("schema")=="trnm-pq-cross-branch-corpus-v1"
            and predecessor.get("status")=="research-only-hold-no-go",
            "invalid predecessor HOLD corpus")
    pins=predecessor.get("pinned_blobs");required=predecessor.get("required_paths")
    require(type(pins) is dict and type(required) is list and set(required)<=set(pins),
            "invalid predecessor roster")
    diff,new=manifest["source_advancements"],manifest["new_coverage_paths"]
    require(type(diff) is dict and type(new) is dict and len(diff)+len(new)==MAX_ADVANCEMENTS
            and not set(diff)&set(new), "invalid successor path roster")
    require(set(diff)<=set(pins) and not set(new)&set(pins),
            "old pin omitted or replaced by new-path declaration")
    # This isolated opt-in scope is complete or absent, never a partial claim.
    # All pre-existing formal pins still follow the original frozen rule below.
    selected_formal = set(new) & NEW_FORMAL_SOURCE_PATHS
    require(not selected_formal or selected_formal == NEW_FORMAL_SOURCE_PATHS,
            "incomplete isolated new formal source coverage")
    require((NEW_FORMAL_CONFIG_PATH in new) == bool(selected_formal),
            "isolated new formal source/configuration correspondence differs")
    selected_retained_host = set(new) & NEW_RETAINED_HOST_SOURCE_PATHS
    require(not selected_retained_host or selected_retained_host == NEW_RETAINED_HOST_SOURCE_PATHS,
            "incomplete distinct retained-host source coverage")
    for group in (NEW_CURRENT_HOST_LOCK_BLOBS, NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS,
                  NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS, NEW_TAIL_CONFIDENCE_FORMAL_BLOBS,
                  NEW_W1_RECEIPT_FORMAL_BLOBS, NEW_JOINT_LIFETIME_FORMAL_BLOBS,
                  NEW_NATIVE_CREDIT_FORMAL_BLOBS, NEW_REVOCATION_FORMAL_BLOBS,
                  NEW_MM3_QUALIFICATION_BLOBS, NEW_MM3_REPLAY_QUALIFICATION_BLOBS):
        selected = set(new) & set(group)
        require(not selected or selected == set(group),
                "incomplete exact new-only reviewed source group")
        for path in selected:
            require(type(new[path]) is dict and new[path].get("new_blob") == group[path],
                    "exact new-only reviewed source blob differs")
    require(bool(set(new) & set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS))
            == bool(set(new) & set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS)),
            "current utility and attribution scopes must be reviewed together")
    digest(manifest["review_ledger_sha256"],HEX64,"review ledger identity")
    exact_fields(review,("schema","reviewed_source_commit","reviewed_source_tree","rows","receipt_index"),"review")
    require(review["schema"]==REVIEW_SCHEMA and
            review["reviewed_source_commit"]==manifest["reviewed_source_commit"] and
            review["reviewed_source_tree"]==manifest["reviewed_source_tree"],
            "review/source identity mismatch")
    rows=review["rows"]
    require(type(rows) is dict and set(rows)==set(diff)|set(new),"unreviewed/extra path")
    receipt_index=review["receipt_index"]
    require(type(receipt_index) is dict and 0<len(receipt_index)<=MAX_ADVANCEMENTS*8,
            "missing/excessive independent receipt index")
    for identity,record in receipt_index.items():
        digest(identity,HEX64,"receipt identity")
        exact_fields(record,("kind","scope","tested_source_commit","log_sha256",
                             "observation","limitations"),"receipt contents")
        require(sha(canonical(record))==identity,"receipt contents differ from bound identity")
        require(record["kind"] in ("actual-test-log-digest","test-observation-without-raw-log",
                                   "manual-static-delta-review"),"unknown validation evidence kind")
        require(type(record["scope"]) is str and 10<=len(record["scope"])<=300,
                "invalid receipt scope")
        if record["tested_source_commit"] is not None:
            digest(record["tested_source_commit"],HEX40,"tested receipt source commit")
        if record["kind"]=="actual-test-log-digest":
            digest(record["log_sha256"],HEX64,"actual raw log digest")
        else:
            require(record["log_sha256"] is None,"non-log observation cannot claim raw log digest")
        for key in ("observation","limitations"):
            require(type(record[key]) is str and 10<=len(record[key])<=4000,
                    "missing receipt observation or limitations")
    used_receipts=set()
    merged=dict(pins)
    for path,pin in sorted({**diff,**new}.items()):
        require(safe_source(path) or (path in new and path in
                (NEW_FORMAL_SOURCE_PATHS | NEW_RETAINED_HOST_SOURCE_PATHS
                 | set(NEW_CURRENT_HOST_LOCK_BLOBS) | set(NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS)
                 | set(NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS) | set(NEW_TAIL_CONFIDENCE_FORMAL_BLOBS)
                 | set(NEW_W1_RECEIPT_FORMAL_BLOBS) | set(NEW_JOINT_LIFETIME_FORMAL_BLOBS)
                 | set(NEW_NATIVE_CREDIT_FORMAL_BLOBS)
                 | set(NEW_REVOCATION_FORMAL_BLOBS) | set(NEW_MM3_QUALIFICATION_BLOBS)
                 | set(NEW_MM3_REPLAY_QUALIFICATION_BLOBS))),
                "non-current-source/evidence advancement refused")
        exact_fields(pin,("old_blob","new_blob","review_row_sha256"),"path binding")
        digest(pin["new_blob"],HEX40,"new Git blob")
        digest(pin["review_row_sha256"],HEX64,"review row identity")
        require(pin["old_blob"]==pins.get(path) and pin["new_blob"]!=pin["old_blob"],
                "wrong original pin or unchanged advancement")
        row=rows[path]
        exact_fields(row,("path","old_blob","new_blob","origin_commit",
                          "source_diff_sha256","review_scope","review_notes",
                          "validation_receipts"),"review row")
        require(row["path"]==path and row["old_blob"]==pin["old_blob"] and
                row["new_blob"]==pin["new_blob"] and
                sha(canonical(row))==pin["review_row_sha256"],
                "review row not bound to exact path identities")
        digest(row["origin_commit"],HEX40,"review origin")
        digest(row["source_diff_sha256"],HEX64,"exact source delta")
        require(row["review_scope"]=="current-source-identity-and-bounded-review",
                "unsupported review scope")
        require(type(row["review_notes"]) is str and 20<=len(row["review_notes"])<=4000,
                "missing path review explanation")
        receipts=row["validation_receipts"]
        require(type(receipts) is list and 0<len(receipts)<=32,"missing validation receipts")
        for r in receipts:
            exact_fields(r,("scope","sha256"),"validation receipt")
            require(type(r["scope"]) is str and 10<=len(r["scope"])<=300,"invalid receipt scope")
            digest(r["sha256"],HEX64,"validation receipt digest")
            require(r["sha256"] in receipt_index and
                    receipt_index[r["sha256"]]["scope"]==r["scope"],
                    "unbound or mismatched validation receipt")
            used_receipts.add(r["sha256"])
        merged[path]=pin["new_blob"]
    require(used_receipts==set(receipt_index),"unused review receipt")
    result=dict(predecessor)
    result["pinned_blobs"]=merged
    result["required_paths"]=required+sorted(new)
    historic=predecessor.get("native_network_owner_slice_v2")
    require(type(historic) is dict and
            historic.get("canonical_provider")==PROVIDER_PROFILE["historical_provider"],
            "historical provider contract identity differs")
    candidate=dict(historic)
    candidate["canonical_provider"]=PROVIDER_PROFILE["current_provider"]
    result["native_network_owner_slice_v2"]=candidate
    require(all(result[k]==predecessor[k] for k in predecessor if k not in
                ("pinned_blobs","required_paths","native_network_owner_slice_v2")),
            "predecessor semantic declaration changed")
    require({k for k in historic if historic[k]!=candidate[k]}=={"canonical_provider"},
            "non-provider historical contract field changed")
    require(all(merged[p]==oid for p,oid in pins.items() if p.startswith(("evidence/","formal/","qualification/"))),
            "historical pin substituted")
    return result




path_blob_roster=v3.path_blob_roster


def delta_map(prior_manifest,current_manifest):
    prior,now=path_blob_roster(prior_manifest),path_blob_roster(current_manifest)
    require(set(prior)<=set(now),"previous v3 reviewed path omitted")
    return {p:{"previous_blob":prior.get(p),"current_blob":blob}
            for p,blob in now.items() if prior.get(p)!=blob}


def validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
                       prior_v3_manifest_raw,prior_v3_review_raw,manifest,review,
                       expected_current_delta_sha256):
    """Require the exact immutable prior V2/V3 and finite V4 source delta."""
    require(type(prior_v3_manifest_raw) is bytes and type(prior_v3_review_raw) is bytes,
            "previous v3 raw identity required")
    require(sha(prior_v3_manifest_raw)==PREVIOUS_V3["manifest_sha256"]
            and original._git_blob(prior_v3_manifest_raw)==PREVIOUS_V3["manifest_blob"]
            and sha(prior_v3_review_raw)==PREVIOUS_V3["review_sha256"]
            and original._git_blob(prior_v3_review_raw)==PREVIOUS_V3["review_blob"],
            "previous v3 frozen manifest/review differs")
    require(v3.MAX_ADVANCEMENTS==PREVIOUS_V3["exact_entry_count"],
            "previous v3 original exact bound changed")
    pm,pr=strict_json(prior_v3_manifest_raw),strict_json(prior_v3_review_raw)
    old_effective=v3.validate_successor(predecessor,prior_v2_manifest_raw,prior_v2_review_raw,
                                        pm,pr,PREVIOUS_V3["current_delta_sha256"])
    require(len(path_blob_roster(pm))==PREVIOUS_V3["exact_entry_count"],
            "previous v3 exact roster differs")
    require(manifest.get("previous_v2")==PREVIOUS_V2 and manifest.get("previous_v3")==PREVIOUS_V3,
            "previous frozen envelope identity differs")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v4 delta digest")
    require(manifest.get("current_delta_sha256")==expected_current_delta_sha256,
            "external exact current v4 delta identity differs")
    effective=_validate_current(predecessor,manifest,review)
    delta=delta_map(pm,manifest)
    require(set(delta)==CURRENT_DELTA_PATHS,"partial, extra, or substituted current v4 delta roster")
    require(sha(canonical(delta))==expected_current_delta_sha256,
            "exact current v4 path/blob delta differs")
    for path,blob in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"]==blob,"explicit current donor blob differs: "+path)
    require(all(effective["pinned_blobs"][p]==oid for p,oid in old_effective["pinned_blobs"].items()
                if p not in delta),"unreviewed prior effective byte changed")
    require(all(review["rows"][p]==row for p,row in pr["rows"].items() if p not in delta),
            "unchanged prior v3 review row substituted")
    return effective


def inspect(root,expected_head,expected_tree,expected_manifest_sha256,
            expected_review_sha256,expected_current_delta_sha256):
    root=Path(root).absolute()
    digest(expected_head,HEX40,"trusted expected head")
    digest(expected_tree,HEX40,"trusted expected tree")
    digest(expected_manifest_sha256,HEX64,"trusted current v4 manifest digest")
    digest(expected_review_sha256,HEX64,"trusted current v4 review digest")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v4 delta digest")
    metadata=v2.git_metadata;safe=original._safe_regular
    # These are real ancestry checks on the qualified archive/PR head,
    # never a claim that a later linear squash commit has the same ancestry.
    for prior,module in ((PREVIOUS_V2,v2),(PREVIOUS_V3,v3)):
        metadata(root,"merge-base","--is-ancestor",prior["commit"],expected_head)
        require(metadata(root,"rev-parse",prior["commit"]+"^{tree}").decode().strip()==prior["tree"],
                "previous historical source tree differs")
        for path,key in ((module.MANIFEST,"manifest_blob"),(module.REVIEW_LEDGER,"review_blob")):
            require(metadata(root,"rev-parse",prior["commit"]+":"+path).decode().strip()==prior[key],
                    "previous frozen committed metadata differs")
    raw2m,raw2r=safe(root,v2.MANIFEST),safe(root,v2.REVIEW_LEDGER)
    raw3m,raw3r=safe(root,v3.MANIFEST),safe(root,v3.REVIEW_LEDGER)
    predecessor_raw=safe(root,original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw)==REVIEWED_PREDECESSOR_BLOB,
            "predecessor corpus working bytes changed")
    manifest_raw,review_raw=safe(root,MANIFEST),safe(root,REVIEW_LEDGER)
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(review_raw)==expected_review_sha256,
            "external reviewed v4 manifest/review digest mismatch")
    predecessor,manifest,review=map(strict_json,(predecessor_raw,manifest_raw,review_raw))
    require(manifest["review_ledger_sha256"]==expected_review_sha256,"review ledger identity mismatch")
    effective=validate_successor(predecessor,raw2m,raw2r,raw3m,raw3r,
                                 manifest,review,expected_current_delta_sha256)
    selected=v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)
    provider=v2.current_provider_lock(root)
    observed=original._check_manifest(root,effective,expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"]=="HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    require(all(safe(root,path)==raw for path,raw in
                ((original.REL_MANIFEST,predecessor_raw),(v2.MANIFEST,raw2m),(v2.REVIEW_LEDGER,raw2r),
                 (v3.MANIFEST,raw3m),(v3.REVIEW_LEDGER,raw3r),(MANIFEST,manifest_raw),(REVIEW_LEDGER,review_raw))),
            "metadata changed during complete verification")
    require(v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)==selected,
            "private overlay/source identity changed during original verification")
    return {"schema":"trnm-pq-current-source-successor-check-v4",
            "status":"PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
            "tested_commit":expected_head,"tested_tree":expected_tree,
            "private_original_overlay_paths":len(selected),
            "manifest_sha256":expected_manifest_sha256,"review_ledger_sha256":expected_review_sha256,
            "current_delta_sha256":expected_current_delta_sha256,
            "previous_v2_manifest_sha256":PREVIOUS_V2["manifest_sha256"],
            "previous_v3_manifest_sha256":PREVIOUS_V3["manifest_sha256"],
            "previous_v2_bound":PREVIOUS_V2["maximum_advancements"],
            "previous_v3_exact_bound":PREVIOUS_V3["exact_entry_count"],
            "current_source_advancements":len(manifest["source_advancements"]),
            "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
            "current_delta_entries":len(CURRENT_DELTA_PATHS),
            "original_corpus_unchanged":True,"original_complete_validator":observed,
            "explicit_current_provider":provider,"historical_semantics_qualified":False,
            "independent_review_identity_supplied_externally":True,"review_owner_authenticated_here":False,
            "production_activation":False,"whole_chain_pq_qualified":False,
            "public_projection_substitution_used":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--expected-head",required=True)
    p.add_argument("--expected-tree",required=True)
    p.add_argument("--expected-manifest-sha256",required=True)
    p.add_argument("--expected-review-sha256",required=True)
    p.add_argument("--expected-current-delta-sha256",required=True)
    a=p.parse_args()
    try:
        result=inspect(a.root,a.expected_head,a.expected_tree,a.expected_manifest_sha256,
                       a.expected_review_sha256,a.expected_current_delta_sha256)
    except (SuccessorError,original.IntegrityError,OSError,subprocess.SubprocessError,ValueError,
            KeyError,TypeError,RecursionError,UnicodeError) as exc:
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V4","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0

if __name__=="__main__":
    raise SystemExit(main())
