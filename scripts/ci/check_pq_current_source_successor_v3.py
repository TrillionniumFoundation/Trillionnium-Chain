#!/usr/bin/env python3
"""Explicit v3 current source continuation of the immutable v2 envelope.

The original v2 checker, strict 512-entry limit, prior manifest and review
remain independently usable at their exact recorded historical source. V3
does not edit those files or treat v2 as a fallback for current source. It adds
only the finite reviewed exact source delta, binds the caller-supplied digest
of every changed path and blob, and executes the same entire original private
validator with the new current map. Historical raw and frozen source remain
required, and all qualification, authority and production flags remain false.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys
import check_pq_current_source_successor as v2

original = v2.original
require, canonical, sha = v2.require, v2.canonical, v2.sha
strict_json, exact_fields, digest = v2.strict_json, v2.exact_fields, v2.digest
safe_source, SuccessorError = v2.safe_source, v2.SuccessorError
HEX40, HEX64 = v2.HEX40, v2.HEX64
HISTORICAL_CORPUS_COMMIT, HISTORICAL_CORPUS_BLOB = v2.HISTORICAL_CORPUS_COMMIT, v2.HISTORICAL_CORPUS_BLOB
REVIEWED_PREDECESSOR_BLOB, PROVIDER_PROFILE = v2.REVIEWED_PREDECESSOR_BLOB, v2.PROVIDER_PROFILE
NEW_FORMAL_SOURCE_PATHS, NEW_FORMAL_CONFIG_PATH = v2.NEW_FORMAL_SOURCE_PATHS, v2.NEW_FORMAL_CONFIG_PATH
NEW_RETAINED_HOST_SOURCE_PATHS = v2.NEW_RETAINED_HOST_SOURCE_PATHS
NEW_CURRENT_HOST_LOCK_BLOBS = v2.NEW_CURRENT_HOST_LOCK_BLOBS
NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS = v2.NEW_ORDINARY_UTILITY_QUALIFICATION_BLOBS
NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS = v2.NEW_UTILITY_ATTRIBUTION_FORMAL_BLOBS
NEW_TAIL_CONFIDENCE_FORMAL_BLOBS = v2.NEW_TAIL_CONFIDENCE_FORMAL_BLOBS
NEW_W1_RECEIPT_FORMAL_BLOBS = v2.NEW_W1_RECEIPT_FORMAL_BLOBS
NEW_JOINT_LIFETIME_FORMAL_BLOBS = v2.NEW_JOINT_LIFETIME_FORMAL_BLOBS
NEW_NATIVE_CREDIT_FORMAL_BLOBS = v2.NEW_NATIVE_CREDIT_FORMAL_BLOBS
SCHEMA = "trnm-pq-current-source-successor-v3"
REVIEW_SCHEMA = "trnm-pq-current-source-successor-review-v3"
MANIFEST = "config/pon/pq-current-source-successor-v3.json"
REVIEW_LEDGER = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V3.json"
PREVIOUS_V2 = {
    "commit": "f75653064f39ad954fff69477589c82ded9c86db",
    "tree": "0480ff44b29cea352cc5c528435a3a62d224a89b",
    "manifest_blob": "ea10109f75841d421ef4ba1983f9998b9318a1ef",
    "manifest_sha256": "5e70a418edd9e969fd8bd9f6dad2d1d0a6394fb6e91f47e9e9862f99401956ae",
    "review_blob": "ce6accddbe111d43accd85ace3027b35bfdfe284",
    "review_sha256": "2e3eb4e31784cc6c2ab3e8188b889bffb2d6cd27efd02e9dac8d7ed0cec4f848",
    "maximum_advancements": 512,
    "entry_count": 462,
}
# Source checkpoint final literal finite scope. This includes the two new
# validator/test paths, which are bound by the independent caller delta hash
# rather than an impossible recursive self hash.
NEW_REVOCATION_FORMAL_BLOBS = {
    "formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md": "2f7040a8f29de1118576cba675caf09153c2e00d",
    "formal/source-revocation-dag-v1/README.md": "135a92d5f474f9c0d989e938697673388e72ff0f",
    "formal/source-revocation-dag-v1/benchmark_model.py": "730630273d22c97e68b3d66dfde02ee3187308d4",
    "formal/source-revocation-dag-v1/build_cloud_task.py": "40700cff1bc1ff031e103b47c69c7992a1261cd7",
    "formal/source-revocation-dag-v1/capsule_manifest.json": "69095ad7d49ba53a854eaccbd0397b42afb6e17f",
    "formal/source-revocation-dag-v1/check_finite_record.py": "55322af161b8a448a95bc6935a180d49af55a88e",
    "formal/source-revocation-dag-v1/cloud_task.py": "849d81f169d45dbc2f01515d021027f7de95f36c",
    "formal/source-revocation-dag-v1/oracle.py": "064620cee0bd753faca891ebf3885a443aa64e16",
    "formal/source-revocation-dag-v1/reference-model.schema.json": "68db9dfae180aaf7c13cb41fce822231df43f2b9",
    "formal/source-revocation-dag-v1/revocation_model.py": "81a1e8eef51d3892a3e7f0fbfdbbbfe799b23947",
    "formal/source-revocation-dag-v1/run_validation.py": "aadedbac2ad8cd8689a983455a16fee3549f5525",
    "formal/source-revocation-dag-v1/test_finite_record_metadata.py": "7678644a3067a6dd33c2a158f1f7ca605d71d9da",
    "formal/source-revocation-dag-v1/test_revocation_model.py": "43e1934dc057ab89bee711c531b9955fb68425e5",
    "formal/source-revocation-dag-v1/verify_retained_colab_v1.py": "6820d10e44a90399c9a1e063326b85938a1d2a22"
}
NEW_MM3_QUALIFICATION_BLOBS = {
    "qualification/decentralized_learning_20261205/cell_relation_cost/packed_dense.py": "d6825ee0f41ed5bcc6125b1cfa7d8e20c0ea34da",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_dense.py": "befa534ea179726153ba71300cdacdc822b18950"
}
CURRENT_DELTA_PATHS = frozenset([
    ".github/workflows/pon-owned-process-cleanup.yml",
    ".github/workflows/pon-w1-qrom-closure.yml",
    "config/pon/current-fixed-probability-joint-support-continuation-v2-20261226.json",
    "config/pon/pft-raw-statistics-profile-v1.json",
    "config/pon/w1-qrom-closure-current-required-tests-v2.json",
    "docs/development/CLUSTERED_NET_USEFULNESS_V1.md",
    "docs/development/CLUSTERED_NET_USEFULNESS_V2.md",
    "docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V1.md",
    "docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V2.md",
    "docs/development/STORAGE_R8_BOUNDED_SCHEDULING_V1.md",
    "docs/development/STORAGE_R9_BOUNDED_READINESS_WAIT_V1.md",
    "docs/development/STORAGE_R9_IDLE_WAIT_OBSERVER_EXPERIMENT_V1.md",
    "docs/security/BEFORE_V4_THREE_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/NEGATIVE_FUNDED_SEQUENTIAL_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/ORIGINAL_981_EXPERIMENT_ANCESTRY_SCOPE_20261226.json",
    "docs/security/RECOVERY_DISTRIBUTED_RECEIPT_TWO_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/RETAINED_PANEL_E88_572_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "docs/security/TIMING_OWNER_TWO_ORIGINAL_ANCESTRY_SCOPE_20261226.json",
    "formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md",
    "formal/source-revocation-dag-v1/README.md",
    "formal/source-revocation-dag-v1/benchmark_model.py",
    "formal/source-revocation-dag-v1/build_cloud_task.py",
    "formal/source-revocation-dag-v1/capsule_manifest.json",
    "formal/source-revocation-dag-v1/check_finite_record.py",
    "formal/source-revocation-dag-v1/cloud_task.py",
    "formal/source-revocation-dag-v1/oracle.py",
    "formal/source-revocation-dag-v1/reference-model.schema.json",
    "formal/source-revocation-dag-v1/revocation_model.py",
    "formal/source-revocation-dag-v1/run_validation.py",
    "formal/source-revocation-dag-v1/test_finite_record_metadata.py",
    "formal/source-revocation-dag-v1/test_revocation_model.py",
    "formal/source-revocation-dag-v1/verify_retained_colab_v1.py",
    "qualification/decentralized_learning_20261205/cell_relation_cost/packed_dense.py",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_dense.py",
    "scripts/ci/bounded_process_current.py",
    "scripts/ci/chain_hepta_qualification.py",
    "scripts/ci/check_ci_contract.py",
    "scripts/ci/check_current_probability_joint.py",
    "scripts/ci/check_pq_current_source_successor_v3.py",
    "scripts/ci/ci_job.sh",
    "scripts/ci/project_boundary.py",
    "scripts/ci/run_pon_budget_controls.py",
    "scripts/ci/test_bounded_process_darwin_current.py",
    "scripts/ci/test_bounded_process_darwin_transition_current.py",
    "scripts/ci/test_chain_hepta_qualification.py",
    "scripts/ci/test_ci_contract.py",
    "scripts/ci/test_current_probability_joint.py",
    "scripts/ci/test_pon_budget_controls.py",
    "scripts/ci/test_pq_chain_claim_guard.py",
    "scripts/ci/test_pq_current_source_successor_v3.py",
    "scripts/ci/test_pq_lifetime_current_v2.py",
    "scripts/ci/test_project_boundary.py",
    "scripts/dev_circuit_evaluation.py",
    "scripts/dev_clustered_usefulness.py",
    "scripts/dev_loop_identity.py",
    "scripts/dev_paired_performance_readback.py",
    "scripts/dev_retained_panel_ledger.py",
    "scripts/experiments/authenticated_update_v1/README.md",
    "scripts/experiments/authenticated_update_v1/analyze.py",
    "scripts/experiments/authenticated_update_v1/run.sh",
    "scripts/experiments/authenticated_update_v1/shard.rs",
    "scripts/experiments/authenticated_update_v1/test_analyze.py",
    "scripts/experiments/package_transfer_v1/README.md",
    "scripts/experiments/package_transfer_v1/corpus.py",
    "scripts/experiments/package_transfer_v1/design.json",
    "scripts/experiments/package_transfer_v1/fit.py",
    "scripts/experiments/package_transfer_v1/score.py",
    "scripts/experiments/package_transfer_v1/test_corpus.py",
    "scripts/experiments/package_transfer_v1/test_score.py",
    "scripts/experiments/storage_r8_native_runner.py",
    "scripts/experiments/storage_r9_idle_wait_analysis/continuation_r8_independent.py",
    "scripts/experiments/storage_r9_idle_wait_analysis/independent_r7_recompute.py",
    "scripts/experiments/storage_r9_idle_wait_analysis/test_r9_idle_wait_analyze.py",
    "scripts/experiments/storage_r9_idle_wait_analyze.py",
    "scripts/experiments/storage_r9_idle_wait_native_runner.py",
    "scripts/pft_raw_statistics_readback.py",
    "scripts/qualify_hepta_retained_panel.py",
    "scripts/qualify_retained_panel_ledger.py",
    "scripts/study_clustered_usefulness.py",
    "scripts/test_dev_circuit_private_receipt.py",
    "scripts/test_dev_clustered_usefulness.py",
    "scripts/test_dev_clustered_usefulness_v2.py",
    "scripts/test_dev_frozen_evaluation_identity_fresh.py",
    "scripts/test_dev_hepta_head_owned_fresh.py",
    "scripts/test_dev_loop_identity_fresh.py",
    "scripts/test_dev_paired_performance_fresh.py",
    "scripts/test_dev_retained_panel_growth.py",
    "scripts/test_dev_retained_panel_ledger_inputs.py",
    "scripts/test_dev_retained_panel_mixture.py",
    "scripts/test_dev_retained_panel_rationals.py",
    "scripts/test_pft_raw_statistics_readback.py",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/rarity_positive.rs",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs"
])
EXACT_DONOR_CURRENT_BLOBS = {
    ".github/workflows/pon-owned-process-cleanup.yml": "cf511c070c74e40cf846696bca6a45aad409fc5c",
    ".github/workflows/pon-w1-qrom-closure.yml": "81624e58951052ede2c77c1022361bcad77f91ef",
    "config/pon/current-fixed-probability-joint-support-continuation-v2-20261226.json": "b381e61df87957db7e484e2d0a799ad86a18dc07",
    "config/pon/pft-raw-statistics-profile-v1.json": "938c8ee9831e2cdf709bb189de43c20b5266d97d",
    "config/pon/w1-qrom-closure-current-required-tests-v2.json": "87aebf5c956e09cc1740e0ddded3ec31ad2eed01",
    "docs/development/CLUSTERED_NET_USEFULNESS_V1.md": "b332162479e23c0bc0873adc0e8624b2165dbd5f",
    "docs/development/CLUSTERED_NET_USEFULNESS_V2.md": "2a35991999ff8e00d2daf7752c4b299723244ccf",
    "docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V1.md": "176e21670488ded7ff6c74fc74c0ba4b8ae545f5",
    "docs/development/HEPTA_RETAINED_PANEL_CLUSTER_JOIN_V2.md": "5d1eb2756eae9950c1910f2a531485608e8e428e",
    "docs/development/STORAGE_R8_BOUNDED_SCHEDULING_V1.md": "5a2b8985062f28cb988ee04b1d3495054b29247f",
    "docs/development/STORAGE_R9_BOUNDED_READINESS_WAIT_V1.md": "cd639bb7edb82698aaa2bc49643e4393fb333760",
    "docs/development/STORAGE_R9_IDLE_WAIT_OBSERVER_EXPERIMENT_V1.md": "777e2f4dd303cab5ef6627b1ef4f2237f15d77df",
    "docs/security/BEFORE_V4_THREE_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "1e41d5d2d8112d49b159916170a70f4cf94af2ea",
    "docs/security/NEGATIVE_FUNDED_SEQUENTIAL_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "ea69c5e55da8c1da6a01fad6f3dc17689f41fdba",
    "docs/security/ORIGINAL_981_EXPERIMENT_ANCESTRY_SCOPE_20261226.json": "e7f2537a9c9f33f95aab1c07f88e61174bc79c37",
    "docs/security/RECOVERY_DISTRIBUTED_RECEIPT_TWO_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "ef7f0c6a6e2b24bd563570f704d0ba25a8c9a1fc",
    "docs/security/RETAINED_PANEL_E88_572_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "31cc74df783fff22ce65c21c93ee56a756c057bd",
    "docs/security/TIMING_OWNER_TWO_ORIGINAL_ANCESTRY_SCOPE_20261226.json": "c0387d7a8e9b834f8d70d1530ef87da3919d1d36",
    "formal/source-revocation-dag-v1/DESIGN_AND_PROOF.md": "2f7040a8f29de1118576cba675caf09153c2e00d",
    "formal/source-revocation-dag-v1/README.md": "135a92d5f474f9c0d989e938697673388e72ff0f",
    "formal/source-revocation-dag-v1/benchmark_model.py": "730630273d22c97e68b3d66dfde02ee3187308d4",
    "formal/source-revocation-dag-v1/build_cloud_task.py": "40700cff1bc1ff031e103b47c69c7992a1261cd7",
    "formal/source-revocation-dag-v1/capsule_manifest.json": "69095ad7d49ba53a854eaccbd0397b42afb6e17f",
    "formal/source-revocation-dag-v1/check_finite_record.py": "55322af161b8a448a95bc6935a180d49af55a88e",
    "formal/source-revocation-dag-v1/cloud_task.py": "849d81f169d45dbc2f01515d021027f7de95f36c",
    "formal/source-revocation-dag-v1/oracle.py": "064620cee0bd753faca891ebf3885a443aa64e16",
    "formal/source-revocation-dag-v1/reference-model.schema.json": "68db9dfae180aaf7c13cb41fce822231df43f2b9",
    "formal/source-revocation-dag-v1/revocation_model.py": "81a1e8eef51d3892a3e7f0fbfdbbbfe799b23947",
    "formal/source-revocation-dag-v1/run_validation.py": "aadedbac2ad8cd8689a983455a16fee3549f5525",
    "formal/source-revocation-dag-v1/test_finite_record_metadata.py": "7678644a3067a6dd33c2a158f1f7ca605d71d9da",
    "formal/source-revocation-dag-v1/test_revocation_model.py": "43e1934dc057ab89bee711c531b9955fb68425e5",
    "formal/source-revocation-dag-v1/verify_retained_colab_v1.py": "6820d10e44a90399c9a1e063326b85938a1d2a22",
    "qualification/decentralized_learning_20261205/cell_relation_cost/packed_dense.py": "d6825ee0f41ed5bcc6125b1cfa7d8e20c0ea34da",
    "qualification/decentralized_learning_20261205/cell_relation_cost/test_packed_dense.py": "befa534ea179726153ba71300cdacdc822b18950",
    "scripts/ci/bounded_process_current.py": "5450411ae53b83d17de213a06f4b2412ed2d900c",
    "scripts/ci/chain_hepta_qualification.py": "53398dc261273c0fd1ca93a275086c29380b20a2",
    "scripts/ci/check_ci_contract.py": "ae364e354c2483b3486ea8b64be354c56a238fe2",
    "scripts/ci/check_current_probability_joint.py": "a793affc2161097a4ba709b0998563ba3197459b",
    "scripts/ci/ci_job.sh": "2ff28c0fcc120891e07333df36b3eb90757db424",
    "scripts/ci/project_boundary.py": "1a82f36d55592e553aec2c8c1bedff3eba388e7e",
    "scripts/ci/run_pon_budget_controls.py": "a644a95db1ae359d0d62e36df0fdb6249cdda946",
    "scripts/ci/test_bounded_process_darwin_current.py": "6a069aaab7ca610729a9060235bc184b65319e90",
    "scripts/ci/test_bounded_process_darwin_transition_current.py": "317b9be2bf056e24154ea440caa0b8e4960c0704",
    "scripts/ci/test_chain_hepta_qualification.py": "081a854de2f4cef347aebde0cb334cc620b43946",
    "scripts/ci/test_ci_contract.py": "5dcb123af272f6f61643010bd9fb74576159a1b1",
    "scripts/ci/test_current_probability_joint.py": "2865fafc7c73f3a9c4fd3682b6a0256305cad14d",
    "scripts/ci/test_pon_budget_controls.py": "b0d88dfa55eb24017735b3b8d1a732b25cbf73b7",
    "scripts/ci/test_pq_chain_claim_guard.py": "3a7ea9ee5a9e5e5c8aa0273e37e87895064d7359",
    "scripts/ci/test_pq_lifetime_current_v2.py": "34d7e7707cb665b52135c4fa800be2d632498671",
    "scripts/ci/test_project_boundary.py": "10cc6595e7c1e50de6f429b6c9eedf8c001375f0",
    "scripts/dev_circuit_evaluation.py": "967102696dc4484029dd8b3be91aa4d08a16489d",
    "scripts/dev_clustered_usefulness.py": "59f566d106841363764dcf83ad4dcdb32b0f6d62",
    "scripts/dev_loop_identity.py": "c731e7d8033c3e4278f5f18bafc766516a59de6c",
    "scripts/dev_paired_performance_readback.py": "b22c5c69bc3bdea1f604ea71bbafdf19c613bc07",
    "scripts/dev_retained_panel_ledger.py": "2ce936062e5f18e5c91c861674593d81b5b7c32d",
    "scripts/experiments/authenticated_update_v1/README.md": "865a83fd9b8021fc51a9e3ce9f864005182a1ff9",
    "scripts/experiments/authenticated_update_v1/analyze.py": "c1b16bb166ea5477165e8d658d422b0c587d2c5d",
    "scripts/experiments/authenticated_update_v1/run.sh": "78734dd5794f6cb5ce9b943516ecf2853236bc34",
    "scripts/experiments/authenticated_update_v1/shard.rs": "644abaf59edb3256b918c11f1f89fce848bba211",
    "scripts/experiments/authenticated_update_v1/test_analyze.py": "424119c90c7492e0564791c84f1702eb54612877",
    "scripts/experiments/package_transfer_v1/README.md": "43baba2dfe2775b8950e1e855c3495b7dc6a3c6d",
    "scripts/experiments/package_transfer_v1/corpus.py": "d4ef9b5888a6b8463c04022d54f46ffdbf55ee20",
    "scripts/experiments/package_transfer_v1/design.json": "f7bd5eb17df9b3a645692b93013cae9e0cbca95f",
    "scripts/experiments/package_transfer_v1/fit.py": "57ad627ad126c89e24a0582d26f11711772e9e3f",
    "scripts/experiments/package_transfer_v1/score.py": "ef2d9c465946dd44149b6bde2d4cb69572f454fe",
    "scripts/experiments/package_transfer_v1/test_corpus.py": "821ff7c23dc1a93d48956ef249a1165870fa370e",
    "scripts/experiments/package_transfer_v1/test_score.py": "65a07c82f5154b49a558c31d2930b763c025d49f",
    "scripts/experiments/storage_r8_native_runner.py": "77da1695c97d8643d26d673d949a8333b6b8f390",
    "scripts/experiments/storage_r9_idle_wait_analysis/continuation_r8_independent.py": "fbb0b1d4863366131995ddcadb67ce2dd9bfb78a",
    "scripts/experiments/storage_r9_idle_wait_analysis/independent_r7_recompute.py": "2c61d5ce2e65bf0eb16aa6e842bee4e5fbb20d3f",
    "scripts/experiments/storage_r9_idle_wait_analysis/test_r9_idle_wait_analyze.py": "7733dc003c1dddf8123eb6895043dd486877d4c2",
    "scripts/experiments/storage_r9_idle_wait_analyze.py": "ceba263d8de53b5838eca1c9190e200480f0b39a",
    "scripts/experiments/storage_r9_idle_wait_native_runner.py": "1d382c9b6ae2e8b0352f9a1c46937cb863030140",
    "scripts/pft_raw_statistics_readback.py": "fd95e42ed6c8407df913609afca52c28f6e2f97d",
    "scripts/qualify_hepta_retained_panel.py": "c401a97e069fcc2d10a57d3fe0fe0b1cefeee70a",
    "scripts/qualify_retained_panel_ledger.py": "e599d152eb80478dfb4c58a57ebdda38d642dc5a",
    "scripts/study_clustered_usefulness.py": "8daaf0f8d82f3606dfababf674e1d4837dafef0a",
    "scripts/test_dev_circuit_private_receipt.py": "e7843e8edff784a1a411ef044f50a615e0e55e9c",
    "scripts/test_dev_clustered_usefulness.py": "7b8c4d2c7f75dc09dd68b157ba7f0f3e85acf9d6",
    "scripts/test_dev_clustered_usefulness_v2.py": "6896c980febd70105bb6417acd902fdc0dfe1ccb",
    "scripts/test_dev_frozen_evaluation_identity_fresh.py": "217ef01ad1b4f78ca68eb749f871143ae3cfef67",
    "scripts/test_dev_hepta_head_owned_fresh.py": "72fe80bc34ab86a72f7eb01128e9a81d15723ee0",
    "scripts/test_dev_loop_identity_fresh.py": "9f7d20c67a1500ee043cb5221443947e721c5944",
    "scripts/test_dev_paired_performance_fresh.py": "38a1deb9f7f207167e157277cce4a2e5748b07ba",
    "scripts/test_dev_retained_panel_growth.py": "fa1a86b5fd7d3f13ab0515d69acc9d46b19a21c4",
    "scripts/test_dev_retained_panel_ledger_inputs.py": "af569d4634896cd2112157316cf4e8a8aa24c30b",
    "scripts/test_dev_retained_panel_mixture.py": "0ce5fe4518780d2e4b4b97c51f97e8a3f7aa4ea5",
    "scripts/test_dev_retained_panel_rationals.py": "9d16c68274cb805cf4313ee229277061c4a8c2d0",
    "scripts/test_pft_raw_statistics_readback.py": "501a4cf6a68bac7ba572b4bfaf1d6c6ce33e1c35",
    "trillionnium/crates/trnm-data-availability/src/cell/bep52_storage/peer/tests/window/rarity_positive.rs": "8fd8b1d154adbdb8ab5d569aaede34f192821dc7",
    "trillionnium/crates/trnm-pon-node/examples/support/distributed_source_inventory.rs": "dfd894854b38b45acf57046135046e0ab56f723b"
}
MAX_ADVANCEMENTS = 539

def _validate_current(predecessor, manifest, review):
    """Check structural and exact review correspondence; no source-byte claims."""
    exact_fields(manifest, ("schema","status","historical_corpus_commit",
                            "historical_corpus_blob","predecessor_corpus_blob",
                            "reviewed_source_commit","reviewed_source_tree",
                            "source_advancements","new_coverage_paths",
                            "review_ledger_sha256","provider_contract","qualification","previous_v2","current_delta_sha256"), "successor")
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
                  NEW_MM3_QUALIFICATION_BLOBS):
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
                 | set(NEW_REVOCATION_FORMAL_BLOBS) | set(NEW_MM3_QUALIFICATION_BLOBS))),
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



def path_blob_roster(manifest):
    """Return exact path/blob pairs, independently pinned separately from review."""
    return {p: r["new_blob"] for p,r in
            {**manifest["source_advancements"], **manifest["new_coverage_paths"]}.items()}


def delta_map(prior_manifest, current_manifest):
    prior, now = path_blob_roster(prior_manifest), path_blob_roster(current_manifest)
    require(set(prior)<=set(now), "previous v2 reviewed path omitted")
    return {p: {"previous_blob": prior.get(p), "current_blob": blob}
            for p,blob in now.items() if prior.get(p)!=blob}


def validate_successor(predecessor, prior_manifest_raw, prior_review_raw,
                       manifest, review, expected_current_delta_sha256):
    """Require the immutable prior envelope and complete exact new current scope."""
    require(type(prior_manifest_raw) is bytes and type(prior_review_raw) is bytes,
            "previous v2 raw identity required")
    require(sha(prior_manifest_raw)==PREVIOUS_V2["manifest_sha256"]
            and original._git_blob(prior_manifest_raw)==PREVIOUS_V2["manifest_blob"]
            and sha(prior_review_raw)==PREVIOUS_V2["review_sha256"]
            and original._git_blob(prior_review_raw)==PREVIOUS_V2["review_blob"],
            "previous v2 frozen manifest/review differs")
    require(v2.MAX_ADVANCEMENTS==PREVIOUS_V2["maximum_advancements"],
            "previous v2 original bound changed")
    pm,pr = strict_json(prior_manifest_raw),strict_json(prior_review_raw)
    old_effective=v2.validate_successor(predecessor,pm,pr)
    require(len(path_blob_roster(pm))==PREVIOUS_V2["entry_count"],
            "previous v2 exact roster differs")
    require(manifest.get("previous_v2")==PREVIOUS_V2,"previous v2 identity differs")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current delta digest")
    require(manifest.get("current_delta_sha256")==expected_current_delta_sha256,
            "external exact current delta identity differs")
    effective=_validate_current(predecessor,manifest,review)
    delta=delta_map(pm,manifest)
    require(set(delta)==CURRENT_DELTA_PATHS,
            "partial, extra, or substituted current v3 delta roster")
    require(sha(canonical(delta))==expected_current_delta_sha256,
            "exact current v3 path/blob delta differs")
    for path,blob in EXACT_DONOR_CURRENT_BLOBS.items():
        require(delta[path]["current_blob"]==blob,"explicit current donor blob differs: "+path)
    require(all(effective["pinned_blobs"][p]==oid for p,oid in old_effective["pinned_blobs"].items()
                if p not in delta),"unreviewed prior effective byte changed")
    # Exact unaffected v2 review history remains byte-identical, not a new
    # current claim with a replacement explanation or receipt.
    old_rows=pr["rows"]
    require(all(review["rows"][p]==row for p,row in old_rows.items() if p not in delta),
            "unchanged prior v2 review row substituted")
    # The old frozen formal/evidence maps are also checked by _validate_current;
    # these new-only groups cannot be substituted for any old path.
    return effective


def inspect(root, expected_head, expected_tree, expected_manifest_sha256,
            expected_review_sha256, expected_current_delta_sha256):
    root=Path(root).absolute()
    digest(expected_head,HEX40,"trusted expected head")
    digest(expected_tree,HEX40,"trusted expected tree")
    digest(expected_manifest_sha256,HEX64,"trusted current v3 manifest digest")
    digest(expected_review_sha256,HEX64,"trusted current v3 review digest")
    digest(expected_current_delta_sha256,HEX64,"trusted exact current v3 delta digest")
    metadata = v2.git_metadata
    safe = original._safe_regular
    metadata(root,"merge-base","--is-ancestor",PREVIOUS_V2["commit"],expected_head)
    require(metadata(root,"rev-parse",PREVIOUS_V2["commit"]+"^{tree}").decode().strip()==PREVIOUS_V2["tree"],
            "previous v2 historical tree differs")
    for path, key in ((v2.MANIFEST,"manifest_blob"),(v2.REVIEW_LEDGER,"review_blob")):
        require(metadata(root,"rev-parse",PREVIOUS_V2["commit"]+":"+path).decode().strip()==PREVIOUS_V2[key],
                "previous v2 committed bytes differ")
    prior_manifest_raw,prior_review_raw=safe(root,v2.MANIFEST),safe(root,v2.REVIEW_LEDGER)
    predecessor_raw=safe(root,original.REL_MANIFEST)
    require(original._git_blob(predecessor_raw)==REVIEWED_PREDECESSOR_BLOB,
            "predecessor corpus working bytes changed")
    manifest_raw,review_raw=safe(root,MANIFEST),safe(root,REVIEW_LEDGER)
    require(sha(manifest_raw)==expected_manifest_sha256 and sha(review_raw)==expected_review_sha256,
            "external reviewed v3 manifest/review digest mismatch")
    predecessor,manifest,review=map(strict_json,(predecessor_raw,manifest_raw,review_raw))
    require(manifest["review_ledger_sha256"]==expected_review_sha256,"review ledger identity mismatch")
    effective=validate_successor(predecessor,prior_manifest_raw,prior_review_raw,
                                 manifest,review,expected_current_delta_sha256)
    selected=v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)
    provider=v2.current_provider_lock(root)
    observed=original._check_manifest(root,effective,expected_provider_version=PROVIDER_PROFILE["current_version"])
    require(observed["status"]=="HOLD_NO_GO" and observed["cryptographic_acceptance"] is False,
            "original complete validator did not retain HOLD")
    require(all(safe(root,path)==raw for path,raw in
                ((original.REL_MANIFEST,predecessor_raw),(v2.MANIFEST,prior_manifest_raw),
                 (v2.REVIEW_LEDGER,prior_review_raw),(MANIFEST,manifest_raw),(REVIEW_LEDGER,review_raw))),
            "metadata changed during complete verification")
    require(v2.overlay_scope(root,expected_head,expected_tree,manifest,effective)==selected,
            "private overlay/source identity changed during original verification")
    return {"schema":"trnm-pq-current-source-successor-check-v3",
            "status":"PASS_CURRENT_SUCCESSOR_CONTRACT_HOLD_NO_GO",
            "tested_commit":expected_head,"tested_tree":expected_tree,
            "private_original_overlay_paths":len(selected),
            "manifest_sha256":expected_manifest_sha256,
            "review_ledger_sha256":expected_review_sha256,
            "current_delta_sha256":expected_current_delta_sha256,
            "previous_v2_manifest_sha256":PREVIOUS_V2["manifest_sha256"],
            "previous_v2_bound":PREVIOUS_V2["maximum_advancements"],
            "current_source_advancements":len(manifest["source_advancements"]),
            "new_source_coverage_paths":len(manifest["new_coverage_paths"]),
            "current_delta_entries":len(CURRENT_DELTA_PATHS),
            "original_corpus_unchanged":True,"original_complete_validator":observed,
            "explicit_current_provider":provider,"historical_semantics_qualified":False,
            "independent_review_identity_supplied_externally":True,
            "review_owner_authenticated_here":False,"production_activation":False,
            "whole_chain_pq_qualified":False,"public_projection_substitution_used":False}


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
        print(json.dumps({"status":"REFUSE_CURRENT_SUCCESSOR_V3","reason":str(exc),
                          "whole_chain_pq_qualified":False,"production_activation":False},sort_keys=True),file=sys.stderr)
        return 2
    print(json.dumps(result,sort_keys=True))
    return 0


if __name__=="__main__":
    raise SystemExit(main())
