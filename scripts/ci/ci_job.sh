#!/usr/bin/env bash
set -euo pipefail
export RUST_TEST_THREADS="${RUST_TEST_THREADS:-1}"
case "${1:?required job}" in
  repository-truth)
    bash scripts/project-preflight.sh --audit
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_envelope_contract.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_normalized_search_cost.py' -v
    python3 scripts/ci/test_project_boundary.py
    # Immutable dependency inspection keeps all native and production claims false.
    python3 scripts/ci/test_cross_repo_candidate.py -v
    # Synthetic launcher/cache reader controls do not execute or qualify SQLite.
    python3 scripts/ci/test_sqlite_build_requalification.py -v
    # Synthetic acquisition controls retain the current ready and absolute-deadline contract.
    python3 scripts/ci/test_llm_cell_acquisition.py -v
    # Explicit synthetic WAN accounting retains all external qualification flags false.
    python3 scripts/ci/test_pon_wan_evidence.py -v
    python3 scripts/ci/test_pon_decentralization_audit.py -v
    python3 scripts/ci/test_pon_wan_control_domains.py -v
    # A passing HOLD check does not certify whole-chain PQ or PQ-128.
    python3 scripts/ci/test_pq_lifetime_budget.py
    python3 scripts/ci/test_pq_lifetime_current_v2.py
    python3 scripts/ci/pq_lifetime_current_v2.py
    python3 scripts/ci/test_pq_authority_effect_register.py
    python3 scripts/ci/pq_authority_effect_register.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_root_recovery_policy_v1.py' -v
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_effect_readback_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_journal_cleanup.py -v
    python3 scripts/ci/test_pq_root_dependency_register.py
    python3 scripts/ci/pq_root_dependency_register.py
    python3 scripts/ci/test_run_pq_root_native_v3.py
    python3 scripts/ci/test_pq_root_custody_review_v1.py
    python3 scripts/ci/pq_root_custody_review_v1.py
    python3 scripts/ci/test_pq_root_custody_review_v2.py
    python3 scripts/ci/pq_root_custody_review_v2.py
    python3 scripts/ci/test_pq_root_migration_review_v1.py
    python3 scripts/ci/pq_root_migration_review_v1.py
    python3 scripts/ci/test_run_pq_root_continuation_v4.py
    python3 scripts/ci/test_run_pq_root_witness_v5.py
    python3 scripts/ci/test_ci_observation_process.py
    python3 scripts/ci/test_authenticated_suite_count.py
    python3 scripts/ci/test_pq_chain_claim_guard.py
    # Current selected-source mapping retains the historical V1 refusal and all HOLD flags.
    python3 scripts/ci/test_w1_qrom_current_implementation_audit.py
    python3 scripts/w1_qrom_current_implementation_audit.py
    python3 scripts/ci/test_w1_upstream_security.py
    python3 scripts/ci/w1_upstream_security.py
    python3 scripts/ci/test_pq_proof_profile_binding.py
    python3 scripts/ci/pq_proof_profile_binding.py
    python3 scripts/ci/test_w1_qrom_current_ci.py
    # Exact field/source correspondence does not discharge STARK/QROM obligations.
    python3 scripts/ci/test_w1_stark_field_certificates.py
    python3 scripts/w1_stark_field_certificates.py
    python3 scripts/ci/test_w1_stark_route_audit.py
    python3 scripts/w1_stark_route_audit.py
    # Conditional iid counting does not establish the actual transcript distribution.
    python3 scripts/ci/test_w1_fri_ideal_sampler.py
    python3 scripts/w1_fri_query_replay.py --ideal-sampler-law
    # Current lifetime source observation is separate from historical positive replay.
    python3 scripts/ci/test_w1_lifetime_current_observation.py
    python3 scripts/w1_lifetime_current_observation.py
    python3 scripts/ci/test_w1_qrom_closure_current_controls.py
    python3 -m unittest discover -s scripts/ci -p 'test_pq_authority_surface_scan.py' -v
    python3 scripts/ci/pq_authority_surface_scan.py --summary-only
    python3 scripts/ci/test_hash_use_contract.py
    python3 scripts/ci/hash_use_contract.py
    python3 -m unittest discover -s scripts/ci -p 'test_pq_external_rollback_oracle.py' -v
    python3 -m unittest discover -s scripts/ci -p 'test_pq_quantum_daa_scenarios.py' -v
    # Public-input framing only: no seed proof or signature qualification.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_seed_recovery_v1.py' -v

    # Conditional resource/event models retain unknown W1 hardware and protocol gates.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_work_scale_contract.py' -v
    python3 scripts/ci/check_current_probability_joint.py fixed-tests
    python3 scripts/ci/test_current_probability_joint.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_credit_feasibility.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_amortized_cost_potential_independent.py' -v
    python3 scripts/ci/check_current_probability_joint.py fixed-check
    python3 formal/pon-nakamoto-v1/fixed_probability_reuse_probe.py --check
    python3 formal/pon-nakamoto-v1/stateful_tail.py
    python3 formal/pon-nakamoto-v1/test_stateful_tail_snapshot.py -v
    python3 formal/pon-nakamoto-v1/residual_grover.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_fork_witness.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_execution_certificate.py' -v
    python3 formal/pon-nakamoto-v1/mandatory_units_tests.py ContextContractTests QueryCertificateTests -v
    python3 formal/pon-nakamoto-v1/certificate_observability_tests.py -v
    python3 formal/pon-nakamoto-v1/lifecycle_query_tests.py -v
    python3 formal/pon-nakamoto-v1/finite_joint_state_tests.py -v
    python3 formal/pon-nakamoto-v1/test_joint_consensus_boundaries.py -v
    python3 scripts/ci/check_current_probability_joint.py joint-check
    python3 scripts/ci/check_current_probability_joint.py joint-tests
    python3 formal/pon-nakamoto-v1/test_dynamic_participation_v1.py
    python3 formal/pon-nakamoto-v1/test_joint_production_tail_v1.py
    python3 formal/pon-nakamoto-v1/test_joint_lifetime_service_v1.py
    python3 formal/pon-nakamoto-v1/certificate_event_coverage_tests.py -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_oracle_resources.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_network_sim.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_probability_sampling.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_joint_resource_competition_campaign.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_candidate_check_clock.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_adversarial_search.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_posterior_policy.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_quantum_resource_clock.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_oracle.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_marked_domain.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_restricted_oracle.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fast_daa_reference_component.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_parallel_variable_ohie.py' -v
    # Finite ordering and report consistency do not qualify a successor protocol.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_ghostdag_order_reference.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1/experiments -p 'test_architecture_compare.py' -v
    python3 scripts/ci/pq_chain_claim_guard.py
    python3 scripts/ci/check_repository.py
    python3 scripts/refresh_distributed_source_inventory.py --check
    python3 scripts/ci/test_repository.py
    python3 scripts/ci/test_invariants_registry.py
    python3 scripts/ci/test_responsibility_evidence.py
    python3 scripts/ci/test_applicability.py
    python3 scripts/test_dev_attempt_original_controls.py
    python3 scripts/test_dev_runtime_artifact_original_races.py
    python3 scripts/test_dev_paired_performance_fresh.py
    python3 scripts/test_dev_loop_identity_fresh.py
    python3 scripts/test_dev_frozen_evaluation_identity_fresh.py
    python3 scripts/test_dev_circuit_private_receipt.py
    python3 scripts/test_dev_hepta_head_owned_fresh.py
    python3 scripts/test_pft_raw_statistics_readback.py
    python3 scripts/ci/test_ci_contract.py
    python3 scripts/ci/test_ci_execution.py
    python3 scripts/ci/test_capture_chain_hepta_identity.py
    python3 scripts/ci/test_chain_hepta_qualification.py
    python3 scripts/ci/test_chain_system_security.py
    python3 scripts/ci/test_chain_hepta_command_binding.py
    python3 scripts/test_cell_learning_business_economics.py
    python3 scripts/test_cell_learning_business_join.py
    python3 scripts/test_cell_learning_training_no_update_join.py
    python3 scripts/ci/test_pon_daa_head_binding.py
    python3 -B scripts/ci/test_llm_hosted_once.py
    "${TRNM_RUNTIME_RELEASE_PYTHON:-python3}" scripts/test_llm_runtime_release.py
    python3 scripts/ci/test_replay_pinned_native.py
    python3 scripts/ci/test_cross_arch_cost.py
    python3 scripts/ci/test_zero_locality_cost.py
    python3 scripts/ci/test_zero_paired_cost.py
    python3 scripts/ci/test_one_zero_locality_cost.py
    python3 scripts/ci/test_maintenance_cost.py
    python3 scripts/ci/test_work_rejection_report.py
    python3 scripts/ci/test_six_workpackage_native_rosters.py
    python3 scripts/ci/test_w1_full_v2_disposition.py
    # Historical clocks and finite screening do not qualify a proof for block admission.
    python3 scripts/ci/test_pon_proof_latency.py
    python3 scripts/ci/test_w1_proof_latency_readback.py
    # Real signal/deadline controls and provider contracts do not generate a proof.
    (
      w1_contract_out="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/w1-postwin-contracts"
      test ! -e "$w1_contract_out"
      test ! -L "$w1_contract_out"
      mkdir -p "$(dirname "$w1_contract_out")"
      mkdir "$w1_contract_out"
      w1_contract_tmp="$(mktemp -d /dev/shm/trnm-w1-contract-XXXXXXXX)"
      trap 'rm -rf -- "$w1_contract_tmp"' EXIT
      export TMPDIR="$w1_contract_tmp"
      export PYTHONDONTWRITEBYTECODE=1
      python3 -m unittest discover -s scripts/ci -p test_w1_cancellation_handoff.py -v 2>&1 | tee "$w1_contract_out/cancellation-handoff.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_coordinator_contract.py -v 2>&1 | tee "$w1_contract_out/coordinator-contract.log"
      python3 -m unittest discover -s scripts -p test_kaggle_generation_contract_v2.py -v 2>&1 | tee "$w1_contract_out/provider-contract.log"
      python3 -m unittest discover -s scripts -p test_w1_generation_target_v2.py -v 2>&1 | tee "$w1_contract_out/generation-target.log"
      python3 -m unittest discover -s scripts -p test_w1_owner_cancellation_v1.py -v 2>&1 | tee "$w1_contract_out/owner-cancellation.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_kaggle_source_builder.py -v 2>&1 | tee "$w1_contract_out/source-builder.log"
      python3 -m unittest discover -s scripts -p test_w1_owned_generation_runtime_v2.py -v 2>&1 | tee "$w1_contract_out/owned-runtime-reader.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_kaggle_worker_contract.py -v 2>&1 | tee "$w1_contract_out/kaggle-worker-contract.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_postwin_identity.py -v 2>&1 | tee "$w1_contract_out/winner-identity.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_deployment_evidence_binding.py -v 2>&1 | tee "$w1_contract_out/deployment-evidence-binding.log"
      python3 -m unittest discover -s scripts/ci -p test_w1_deployment_comparison_audit.py -v 2>&1 | tee "$w1_contract_out/deployment-comparison-audit.log"
      python3 scripts/test_w1_owned_process_collector_v1.py -v 2>&1 | tee "$w1_contract_out/owned-process-collector.log"
      python3 - "$w1_contract_out" <<'PY'
from pathlib import Path
import re, sys
root = Path(sys.argv[1])
expected = (("cancellation-handoff", 22), ("coordinator-contract", 20),
            ("provider-contract", 11), ("generation-target", 13), ("owner-cancellation", 8),
            ("source-builder", 8),
            ("owned-runtime-reader", 7), ("kaggle-worker-contract", 13), ("winner-identity", 4),
            ("deployment-evidence-binding", 12), ("deployment-comparison-audit", 20),
            ("owned-process-collector", 18))
for name, count in expected:
    text = (root / (name + ".log")).read_text()
    if (re.findall(r"^Ran ([0-9]+) tests in ", text, re.M) != [str(count)]
            or not re.search(r"^OK$", text, re.M) or "skipped=" in text):
        raise SystemExit(f"{name}: all {count} controls must execute without skips")
collector_expected = (
    "ClosedExecGateSignalControls.test_closed_unreleased_gate_defers_term_without_extending_original_kill_threshold",
    "ClosedExecGateSignalControls.test_released_root_or_unconfirmed_gate_keeps_original_term_cleanup",
    "CollectorControls.test_actual_cancel_after_original_deadline_keeps_original_terminal_priority",
    "CollectorControls.test_actual_cancel_before_deadline_keeps_priority_when_cleanup_crosses_it",
    "CollectorControls.test_actual_cancel_reaps_detached_ignoring_descendant",
    "CollectorControls.test_actual_collector_sigkill_is_unknown_even_after_guard_reaps_orphan",
    "CollectorControls.test_actual_double_fork_new_session_root_exits_before_descendants",
    "CollectorControls.test_actual_exec_closes_inherited_fd_and_rejects_direct_shebang",
    "CollectorControls.test_actual_generation_dispatch_worker_exec_chain_is_wrapped_without_status_theft",
    "CollectorControls.test_actual_internal_popen_status_and_external_sibling_are_preserved",
    "CollectorControls.test_actual_original_timeout_reaps_after_root_has_exited",
    "CollectorControls.test_actual_output_limit_is_bounded_and_fails_without_losing_root_status",
    "CollectorControls.test_actual_owner_lost_is_cleaned_without_treating_successful_root_as_success",
    "CollectorControls.test_actual_post_fork_identity_failure_reaps_gated_root_without_exec",
    "CollectorControls.test_actual_root_signal_is_not_translated_to_success",
    "CollectorControls.test_original_clock_gate_and_nonlinux_never_execute_payload",
    "CollectorControls.test_reader_strict_types_identity_clock_and_actual_terminal_binding",
    "CollectorControls.test_real_pidfd_rejects_wrong_birth_and_fifo_reads_do_not_block",
)
collector_text = (root / "owned-process-collector.log").read_text()
collector_observed = sorted(cls + "." + name for name, cls in re.findall(
    r"^(test_[A-Za-z0-9_]+) \(__main__\.([A-Za-z0-9_]+)\.\1\) \.\.\. ok$",
    collector_text, re.M))
if collector_observed != list(collector_expected):
    raise SystemExit("owned-process-collector: exact 18 named original/current controls required")
PY
    )
    python3 scripts/ci/test_pon_w1_preparation_strategy_reader_v4.py
    python3 scripts/ci/test_pon_w1_rank_batch_reader_v5.py
    python3 scripts/ci/test_run_w1_rank_batch_v5.py
    python3 scripts/ci/test_pon_w1_zero_paired_lazy_v1.py
    python3 scripts/ci/test_legacy_activation_tail_diagnostic.py
    python3 scripts/ci/test_run_legacy_reorg_root_abba.py
    python3 -B scripts/ci/test_w1_factorial_native_gate.py
    python3 -B scripts/ci/test_prepare_artifact_upload.py
    python3 -B scripts/ci/test_cell_storage_convergence_ci.py
    python3 -B scripts/ci/test_fresh_rejection_report.py
    # These in-memory counterexamples use unchanged retained inputs, not a new hardware observation.
    python3 scripts/ci/test_pon_w1_budget_readers.py --raw-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-p0-native-54
    python3 scripts/ci/test_pon_public_v3_phase_read.py
    python3 scripts/ci/test_pon_public_v3_policy_read.py
    python3 scripts/ci/test_pon_v3_cookie_cpu_study.py
    python3 scripts/ci/test_run_pon_w1_native_campaign.py
    python3 scripts/ci/test_read_validated_business_goodput.py
    python3 scripts/ci/test_read_failed_native_campaign_zip.py
    python3 scripts/ci/test_read_native_campaign_attempt.py
    python3 scripts/ci/test_pon_w1_cost_matrix_reader.py
    python3 scripts/ci/test_throughput_cost_coverage.py
    python3 scripts/ci/test_rust_source_tokens.py
    python3 scripts/ci/test_collected_unit_empty_v1.py
    python3 scripts/ci/test_collect_pinned_codeql_metadata_v1.py
    python3 scripts/ci/test_codeql_semantic_observations_v1.py
    python3 scripts/ci/test_pon_w1_reused_cost_reader_v3.py
    python3 scripts/ci/test_run_w1_reused_cost_v3.py
    python3 scripts/ci/test_w1_lifecycle_cost_v4.py
    python3 scripts/ci/test_llm_cell_handoff_deadline.py
    python3 scripts/test_llm_cell_release.py
    python3 scripts/ci/test_read_original_native_campaign.py \
      --artifact-dir evidence/pon-upgrade-implementation-20261018/native-rounds/chain-pr327-original-campaign-39694587963 \
      --expected-manifest-sha256 12406cc156e57c130fa14af2b50b386031ec3640ce7f0234ed5bc9f0a700aac3 \
      --expected-head 9e705ccf75b7318dcc4bda4815956f58beb10e72 \
      --expected-tree 521ae87a28060d545979069b189eebbc74a71fd8 --retained-subset
    python3 scripts/ci/test_account_archive_conformance.py
    python3 scripts/ci/test_run_account_execution_conformance.py
    python3 scripts/ci/report_current_implementation.py --check
    python3 scripts/ci/test_work_cost_report.py
    # Retained source and arithmetic controls remain mandatory research-only gates.
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_evidence_scope.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_w1_quantum_native_bridge.py' -v
    python3 scripts/ci/test_w1_risc0_deep_event_audit.py
    python3 scripts/w1_risc0_deep_event_audit.py --repo-root .
    python3 scripts/ci/test_w1_p3_sampling_audit.py
    python3 scripts/w1_p3_sampling_audit.py
    python3 scripts/ci/test_pq_lifetime_composition.py
    python3 scripts/ci/pq_lifetime_composition.py
    python3 scripts/ci/test_pq_content_chain_review.py
    python3 scripts/ci/pq_content_chain_review.py
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fixed_success_query_frontier.py' -v
    python3 formal/pon-nakamoto-v1/fixed_success_query_frontier.py --check
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_cost_tail_transfer.py' -v
    python3 formal/pon-nakamoto-v1/cost_tail_transfer.py --check
    python3 formal/pon-nakamoto-v1/test_quantum_bernoulli_source_audit.py -v
    python3 scripts/ci/test_retained_research_ci.py
    python3 scripts/test_qualification_runtime.py
    ;;
  protocol-contract)
    # Actual offline signatures/SQLite and public fixture arithmetic only.
    # These checks grant no historical ownership, seed-proof or cutover authority.
    PYTHONWARNINGS=error::ResourceWarning python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_account_migration.py' -v
    PYTHONWARNINGS=error::ResourceWarning python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_migration_journal_owner.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_pq_seed_relation_vectors_v1.py' -v
    # Execute root components before the retained Host/control gate.
    # Its failure still vetoes this lane; original commands keep their order.
    # Missing pinned providers fail these mandatory native suites.
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_signatures_native_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_effect_readback_native_v2.py -v
    python3 formal/pon-nakamoto-v1/test_pq_root_recovery_journal_native_v2.py -v
    python3 scripts/ci/run_pq_root_native_v3.py
    python3 scripts/ci/run_pq_root_continuation_v4.py
    python3 scripts/ci/run_pq_root_witness_v5.py
    python3 scripts/ci/run_from_zero_host.py -- python3 scripts/ci/run_from_zero_native.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/from-zero-native"
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --example pon_w1_lifecycle_cost_v4
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives -p trnm-checkpoint-types -p trnm-verification-profiles --all-targets --all-features
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-protocol --all-targets --all-features
    cargo build --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-protocol -p trnm-crypto-primitives -p trnm-mvcc-fee --examples
    TRNM_CONTINUITY_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_vectors")" python3 formal/pon-nakamoto-v1/test_continuity.py -v
    TRNM_CONTINUITY_TRANSITIONS_BINARY="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuity_transition_vectors")" python3 formal/pon-nakamoto-v1/test_continuity_transitions.py -v
    TRNM_PAIRED_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_paired_io")" TRNM_PAIRED_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/paired-work" python3 formal/pon-nakamoto-v1/test_paired_work.py -v
    TRNM_ZERO_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" TRNM_ZERO_WORK_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/zero-work" python3 formal/pon-nakamoto-v1/test_zero_work.py -v
    # Complete MU1 envelopes use the existing full W1 producer and verifier; missing binaries fail.
    MU1_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" MU1_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/mandatory_units_tests.py -v
    # Actual W1 and ML-DSA-65 evidence authenticates declarations, not global resources.
    WLC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" WLC_NATIVE_PQ="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" python3 formal/pon-nakamoto-v1/work_lifecycle_tests.py -v
    python3 formal/pon-nakamoto-v1/work_lifecycle_observe.py --native-work "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" --native-pq "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pq_message_oracle")" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/work-lifecycle"
    LQC_NATIVE_WORK="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io")" LQC_NATIVE_PREPARED="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_zero_io")" python3 formal/pon-nakamoto-v1/lifecycle_query_evidence.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/lifecycle-query"
    TRNM_GROUPED_NATIVE="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_routed_int257_grouped")" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_grouped*.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fresh_work_query_floor_v0.py' -v
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_fresh_work_resource_transfer_v0.py' -v
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-transport proof_admission --all-targets
    python3 formal/pon-nakamoto-v1/test_contracts.py
    python3 formal/pon-nakamoto-v1/test_invariants.py
    cargo fetch --locked --manifest-path trillionnium/Cargo.toml
    cargo build --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --bins --examples
    python3 formal/pon-nakamoto-v1/test_account_archive_oracle.py -v
    python3 scripts/ci/run_account_archive_conformance.py
    python3 formal/pon-nakamoto-v1/test_account_execution_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_state_witness_oracle.py -v
    python3 scripts/ci/run_account_execution_conformance.py
    python3 -B formal/pon-nakamoto-v1/test_gsc2_native_readback_synthetic.py --source-root "$(pwd -P)"
    # Execute two fresh owners and retain complete local views; no world-risk qualification.
    TRNM_NATIVE_OWNER_OBSERVATION="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_observation_v1")" TRNM_NATIVE_OWNER_RECORD_DIR="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge" python3 formal/pon-nakamoto-v1/test_native_owner_score_bridge.py -v
    python3 formal/pon-nakamoto-v1/certificate_observability_evidence.py --native-owner-json "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/native.json" --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-score-bridge/observability.json"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_owner_journal
    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_owner_journal_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal"
    NATIVE_OWNER_JOURNAL_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_owner_journal.py' -v
    python3 formal/pon-nakamoto-v1/native_owner_journal.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/checked.json"
    python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'certificate_composition_tests.py' -v
    python3 formal/pon-nakamoto-v1/certificate_composition_evidence.py --native-run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-owner-journal/run.json" --output-dir "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/certificate-composition"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test native_risk_ledger
    "$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/native_risk_ledger_v1")" "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger"
    NATIVE_RISK_LEDGER_RUN="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" python3 -m unittest discover -s formal/pon-nakamoto-v1 -p 'test_native_risk_ledger.py' -v
    python3 formal/pon-nakamoto-v1/native_risk_ledger.py --run "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/run.json" --output "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/native-risk-ledger/checked.json"
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test qualified_tasks --test protected_ingress --test task_lifecycle --test task_lifecycle_v3 --test task_lifecycle_v4 --test public_evaluation --test public_intake_v2 --test public_cli --test local_mempool --test pool_mining --test public_pool_v3 --test public_pool_cli --test public_v3_observer --test pinned_peer_polling --test ancestry_long_sync --test distributed_roles --test cell_native_v1 --test grouped_fresh_admission_v0 --test grouped_verification_authority_v0
    TRNM_DISTRIBUTED_TEST_BINARY="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/distributed_pipeline" TRNM_DISTRIBUTED_TEST_OUTPUT="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/distributed-conformance-$$" cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test distributed_roles -- --ignored --test-threads=1
    python3 scripts/run_public_v3_service_campaign.py --out "${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}/public-v3-service"
    python3 scripts/test_llm_runtime_pilot.py
    python3 scripts/test_llm_parent_material.py
    python3 scripts/test_llm_runtime_parent_step.py
    python3 scripts/test_llm_runtime_rss_owner.py
    python3 scripts/test_llm_runtime_exit_observation.py
    python3 scripts/test_llm_runtime_stop.py
    python3 scripts/test_llm_inherited_runtime.py
    python3 scripts/test_llm_neural_read_worker.py
    python3 scripts/test_llm_runtime_parent_step_v2.py
    python3 scripts/test_llm_runtime_parent_step_task_v2.py
    python3 scripts/test_llm_python_runtime_contract.py
    python3 formal/pon-nakamoto-v1/test_reward_budget_oracle.py
    python3 formal/pon-nakamoto-v1/test_demand_evidence.py -v
    python3 formal/pon-nakamoto-v1/test_upgrade_policy.py -v
    cargo test --offline --locked --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --test no_gain_fees --test funded_service_contract --test native_demand_evidence --test native_task_operation_v2 --test native_active_anchor --all-features -- --test-threads=1
    python3 formal/pon-nakamoto-v1/test_model_attribution.py
    python3 formal/pon-nakamoto-v1/test_model_evolution_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_model_task_windows_oracle.py -v
    python3 formal/pon-nakamoto-v1/test_work_utility.py
    python3 formal/pon-nakamoto-v1/test_four_propositions_v1.py -v
    python3 formal/pon-nakamoto-v1/test_four_propositions_w1_v2.py -v
    python3 formal/pon-nakamoto-v1/test_w1_execution_receipt_bridge_v1.py -v
    python3 formal/pon-nakamoto-v1/test_shared_cell_operator_v1.py
    python3 scripts/ci/test_shared_material_cost_v2.py
    python3 scripts/ci/test_shared_material_security_v1.py
    python3 scripts/ci/test_shared_material_campaign_v2.py
    python3 formal/pon-nakamoto-v1/test_public_evaluation_lifecycle.py
    python3 formal/pon-nakamoto-v1/test_llm_adapter_contract.py
    python3 formal/pon-nakamoto-v1/test_model_acceptance.py
    python3 formal/pon-nakamoto-v1/test_model_window_history.py -v
    python3 formal/pon-nakamoto-v1/test_native_evaluation_quorum_oracle.py -v
    python3 formal/pon-nakamoto-v1/native_evaluation_quorum_oracle.py
    "${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/continuous_pipeline" "${RUNNER_TEMP:-/tmp}/trnm-pipeline-smoke-$$" 2 4 0 growth protected
    python3 formal/pon-nakamoto-v1/test_evaluation_round.py
    python3 formal/pon-nakamoto-v1/test_evaluation.py
    python3 formal/pon-nakamoto-v1/test_evaluation_bundle.py
    python3 formal/pon-nakamoto-v1/test_artifacts.py
    python3 formal/pon-nakamoto-v1/test_inference_receipt.py
    python3 formal/pon-nakamoto-v1/test_bounded_process.py
    python3 formal/pon-nakamoto-v1/test_kernel_process.py
    python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    python3 formal/pon-nakamoto-v1/test_native_session.py
    python3 formal/pon-nakamoto-v1/test_work_precheck.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_contracts.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_SESSION="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute_session" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_invariants.py
    TRNM_NATIVE_WORK="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_work_io" TRNM_NATIVE_EXECUTOR="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_client_confirmation.py
    python3 formal/pon-nakamoto-v1/test_model_contract.py
    # Complete Cell relation controls are research checks, not native/work-security qualification.
    python3 formal/pon-nakamoto-v1/test_useful_cell_numeric_v1.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v1.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_execution_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_relation_v2_adversarial.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_source_guard_v2.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_multimodal_execution_v3.py -v
    python3 formal/pon-nakamoto-v1/test_useful_cell_multimodal_relation_v3.py -v
    python3 formal/pon-nakamoto-v1/test_lifecycle_cost_v1.py -v
    python3 formal/pon-nakamoto-v1/test_cell_lottery_cost_audit_v1.py -v
    python3 formal/pon-nakamoto-v1/test_service_work_settlement_v1.py -v
    python3 formal/pon-nakamoto-v1/test_work_backend.py
    python3 formal/pon-nakamoto-v1/test_strict_signature.py
    TRNM_NATIVE_MODE=release python3 formal/pon-nakamoto-v1/test_native_execution.py
    TRNM_NATIVE_EXECUTOR="${CARGO_TARGET_DIR:-trillionnium/target}/release/examples/pon_execute" TRNM_EXECUTION_WORKERS=8 python3 formal/pon-nakamoto-v1/test_contracts.py
    TRNM_NATIVE_MODE=release python3 formal/pon-nakamoto-v1/test_interop.py
    TRNM_NATIVE_MODE=release python3 scripts/ci/test_pon_accepted_block.py
    cargo build --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-data-availability --bin trnm-cell
    trnm_cell_handoff_binary="$(realpath -e "${CARGO_TARGET_DIR:-trillionnium/target}/release/trnm-cell")"
    test -x "$trnm_cell_handoff_binary"
    TRNM_CELL_BIN="$trnm_cell_handoff_binary" python3 scripts/ci/test_llm_cell_host_handoff.py -v
    ;;
  fuzz-smoke)
    python3 scripts/ci/test_repository.py
    python3 formal/pon-nakamoto-v1/test_reference.py
    python3 formal/pon-nakamoto-v1/test_native_consensus_reference_v1.py
    python3 formal/pon-nakamoto-v1/test_honest_rate_model.py -v
    cargo test --locked --manifest-path trillionnium/Cargo.toml -p trnm-crypto-primitives fixed_hash_text -- --nocapture
    python3 scripts/ci/run_fuzz_smoke.py
    ;;
  rust-baseline)
    cargo fmt --manifest-path trillionnium/Cargo.toml --all -- --check
    python3 scripts/ci/run_supply_chain.py
    # The full workspace matrix includes both evaluation_sync_observation tests.
    # Run that target once in this matrix; a separate pre-run duplicated over ten
    # minutes of actual sync work and left the hosted 45-minute job incomplete.
    (
      trnm_model_receipt_root="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}"
      mkdir -p "$trnm_model_receipt_root"
      # Export the selected fallback as well as an explicit caller destination.
      # Native fixtures retain full failure reports through this child environment.
      export TRNM_CI_RECEIPT_DIR="$trnm_model_receipt_root"
      export TRNM_MODEL_COMPOSITION_VECTORS="$trnm_model_receipt_root/model-composition"
      test ! -e "$TRNM_MODEL_COMPOSITION_VECTORS"
      test ! -L "$TRNM_MODEL_COMPOSITION_VECTORS"
      mkdir "$TRNM_MODEL_COMPOSITION_VECTORS"
      export TRNM_MODEL_COMPOSITION_RUN_ID="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
      test -n "$TRNM_MODEL_COMPOSITION_RUN_ID"
      printf 'model-composition directory=%s run_id=%s\n' "$TRNM_MODEL_COMPOSITION_VECTORS" "$TRNM_MODEL_COMPOSITION_RUN_ID"
      export TRNM_AUTHENTICATED_STATE_VECTORS="$trnm_model_receipt_root/authenticated-state/native.json"
      test ! -e "$trnm_model_receipt_root/authenticated-state"
      test ! -L "$trnm_model_receipt_root/authenticated-state"
      mkdir "$trnm_model_receipt_root/authenticated-state"
      export TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR="$trnm_model_receipt_root/native-authenticated-state"
      test ! -e "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR"
      test ! -L "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR"
      export TRNM_AUTHENTICATED_MIGRATION_EXPORT="$trnm_model_receipt_root/authenticated-migration"
      test ! -e "$TRNM_AUTHENTICATED_MIGRATION_EXPORT"
      test ! -L "$TRNM_AUTHENTICATED_MIGRATION_EXPORT"
      export TRNM_ACCOUNT_MULTIPROOF_VECTORS="$trnm_model_receipt_root/account-multiproof/native.json"
      test ! -e "$trnm_model_receipt_root/account-multiproof"
      test ! -L "$trnm_model_receipt_root/account-multiproof"
      mkdir "$trnm_model_receipt_root/account-multiproof"
      export TRNM_OBLIGATION_RANGE_VECTORS="$trnm_model_receipt_root/obligation-range/native.json"
      test ! -e "$trnm_model_receipt_root/obligation-range"
      test ! -L "$trnm_model_receipt_root/obligation-range"
      mkdir "$trnm_model_receipt_root/obligation-range"
      export TRNM_ZERO_PAIRED_PREFIX_OUTPUT="$trnm_model_receipt_root/zero-paired-prefix"
      test ! -e "$TRNM_ZERO_PAIRED_PREFIX_OUTPUT"
      test ! -L "$TRNM_ZERO_PAIRED_PREFIX_OUTPUT"
      export TRNM_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/daa-bounds"
      test ! -e "$TRNM_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_DAA_EVIDENCE_DIR"
      export TRNM_JOINT_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/joint-daa"
      test ! -e "$TRNM_JOINT_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_JOINT_DAA_EVIDENCE_DIR"
      export TRNM_MONOTONE_DAA_EVIDENCE_DIR="$trnm_model_receipt_root/monotone-daa"
      test ! -e "$TRNM_MONOTONE_DAA_EVIDENCE_DIR"
      test ! -L "$TRNM_MONOTONE_DAA_EVIDENCE_DIR"
      export TRNM_WORK_SCHEDULE_RESEARCH_DIR="$trnm_model_receipt_root/branch-work-schedule"
      test ! -e "$TRNM_WORK_SCHEDULE_RESEARCH_DIR"
      test ! -L "$TRNM_WORK_SCHEDULE_RESEARCH_DIR"
      test ! -e "$trnm_model_receipt_root/workspace-tests.log"
      test ! -L "$trnm_model_receipt_root/workspace-tests.log"
      cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features 2>&1 | tee "$trnm_model_receipt_root/workspace-tests.log"
      unset TRNM_ZERO_PAIRED_PREFIX_OUTPUT
      python3 scripts/pon_daa_schedule_reader.py --raw-dir "$TRNM_DAA_EVIDENCE_DIR" --expected-report-sha256 "$(sha256sum "$TRNM_DAA_EVIDENCE_DIR/daa-bounds.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/daa-bounds-python.json"
      python3 scripts/ci/test_pon_daa_schedule_reader.py --raw-dir "$TRNM_DAA_EVIDENCE_DIR"
      unset TRNM_DAA_EVIDENCE_DIR
      for trnm_schedule_backend in pnh1-authenticated pgh2-growth; do
        trnm_schedule_dir="$TRNM_WORK_SCHEDULE_RESEARCH_DIR/$trnm_schedule_backend"
        trnm_schedule_digest="$(sha256sum "$trnm_schedule_dir/report.json" | cut -d ' ' -f 1)"
        python3 scripts/pon_branch_work_schedule_reader.py --raw-dir "$trnm_schedule_dir" --report-sha256 "$trnm_schedule_digest" > "$trnm_model_receipt_root/branch-work-schedule-$trnm_schedule_backend.json"
        python3 scripts/ci/test_pon_branch_work_schedule_reader.py --raw-dir "$trnm_schedule_dir" --report-sha256 "$trnm_schedule_digest" -v
      done
      unset TRNM_WORK_SCHEDULE_RESEARCH_DIR
      python3 scripts/pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated" --expected-report-sha256 "$(sha256sum "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated/joint-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/joint-daa-pnh1-python.json"
      python3 scripts/ci/test_pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pnh1-authenticated"
      python3 scripts/pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth" --expected-report-sha256 "$(sha256sum "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth/joint-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/joint-daa-pgh2-python.json"
      python3 scripts/ci/test_pon_joint_daa_reader.py --raw-dir "$TRNM_JOINT_DAA_EVIDENCE_DIR/pgh2-growth"
      unset TRNM_JOINT_DAA_EVIDENCE_DIR
      python3 scripts/pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated" --expected-report-sha256 "$(sha256sum "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated/monotone-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/monotone-daa-pnh1-python.json"
      python3 scripts/ci/test_pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pnh1-authenticated"
      python3 scripts/pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth" --expected-report-sha256 "$(sha256sum "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth/monotone-daa.json" | cut -d ' ' -f 1)" > "$trnm_model_receipt_root/monotone-daa-pgh2-python.json"
      python3 scripts/ci/test_pon_monotone_daa_reader.py --raw-dir "$TRNM_MONOTONE_DAA_EVIDENCE_DIR/pgh2-growth"
      unset TRNM_MONOTONE_DAA_EVIDENCE_DIR
      python3 formal/pon-nakamoto-v1/test_zero_work.py --verify-prefix-export "$trnm_model_receipt_root/zero-paired-prefix" --output "$trnm_model_receipt_root/zero-paired-prefix-python"
      python3 formal/pon-nakamoto-v1/test_model_composition_oracle.py -v
      python3 formal/pon-nakamoto-v1/test_model_composition.py -v
      python3 formal/pon-nakamoto-v1/test_authenticated_state_archive_oracle.py -v
      python3 formal/pon-nakamoto-v1/authenticated_state_archive_oracle.py "$TRNM_AUTHENTICATED_STATE_VECTORS" "$trnm_model_receipt_root/authenticated-state/native.sqlite" --output "$trnm_model_receipt_root/authenticated-state/oracle.json"
      python3 formal/pon-nakamoto-v1/test_native_authenticated_storage_oracle.py -v
      python3 formal/pon-nakamoto-v1/native_authenticated_storage_oracle.py "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/native.json" "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/native.sqlite" --output "$TRNM_NATIVE_AUTHENTICATED_STATE_EXPORT_DIR/oracle.json"
      python3 formal/pon-nakamoto-v1/native_authenticated_storage_oracle.py "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/native.json" "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/native.sqlite" --migration-source "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/source.sqlite" --output "$TRNM_AUTHENTICATED_MIGRATION_EXPORT/oracle.json"
      python3 formal/pon-nakamoto-v1/test_account_multiproof_oracle.py -v
      python3 formal/pon-nakamoto-v1/account_multiproof_oracle.py "$TRNM_ACCOUNT_MULTIPROOF_VECTORS" --output "$trnm_model_receipt_root/account-multiproof/oracle.json"
      python3 formal/pon-nakamoto-v1/test_obligation_range_oracle.py -v
      python3 formal/pon-nakamoto-v1/obligation_range_oracle.py "$TRNM_OBLIGATION_RANGE_VECTORS" --output "$trnm_model_receipt_root/obligation-range/oracle.json"
    )
    (
      trnm_native_receipt_root="${TRNM_CI_RECEIPT_DIR:-${RUNNER_TEMP:-/tmp}/trnm-ci-$$}"
      mkdir -p "$trnm_native_receipt_root"
      test ! -e "$trnm_native_receipt_root/native-capacity-release.log"
      test ! -L "$trnm_native_receipt_root/native-capacity-release.log"
      cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib account_archive_prototype::native_store::batch_tests::native_authenticated_full_capacity_refund_entry_and_pending_reorganization_recover -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-capacity-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-capacity-release.log" --test account_archive_prototype::native_store::batch_tests::native_authenticated_full_capacity_refund_entry_and_pending_reorganization_recover
      test ! -e "$trnm_native_receipt_root/native-growth-reference-release.log"
      test ! -L "$trnm_native_receipt_root/native-growth-reference-release.log"
      test ! -e "$trnm_native_receipt_root/native-growth-reference"
      test ! -L "$trnm_native_receipt_root/native-growth-reference"
      TRNM_NATIVE_GROWTH_EXPORT_DIRECTORY="$trnm_native_receipt_root/native-growth-reference" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-growth-reference-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-growth-reference-release.log" --test store::growth_reference::tests::native_growth_reference_65537_signed_accounts_and_cold_reopen
      test ! -e "$trnm_native_receipt_root/native-growth-reference/readback.json"
      test ! -L "$trnm_native_receipt_root/native-growth-reference/readback.json"
      python3 -B formal/pon-nakamoto-v1/check_gsc2_native_readback.py --artifact-dir "$trnm_native_receipt_root/native-growth-reference" --source-root "$(pwd -P)" --minimum-accounts 65537 > "$trnm_native_receipt_root/native-growth-reference/readback.json"
      test ! -e "$trnm_native_receipt_root/native-growth-v2-release.log"
      test ! -L "$trnm_native_receipt_root/native-growth-v2-release.log"
      test ! -e "$trnm_native_receipt_root/native-growth-v2"
      test ! -L "$trnm_native_receipt_root/native-growth-v2"
      TRNM_NATIVE_GROWTH_V2_EXPORT_DIR="$trnm_native_receipt_root/native-growth-v2" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib store::growth::tests::native_growth_v2_signed_cross_65536_bounded_io_zero_nonce_and_reopen -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-growth-v2-release.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-growth-v2-release.log" --test store::growth::tests::native_growth_v2_signed_cross_65536_bounded_io_zero_nonce_and_reopen
      test -s "$trnm_native_receipt_root/native-growth-v2/native.json"
      test ! -L "$trnm_native_receipt_root/native-growth-v2/native.json"
      test ! -e "$trnm_native_receipt_root/native-account-verification-cost"
      test ! -L "$trnm_native_receipt_root/native-account-verification-cost"
      test ! -e "$trnm_native_receipt_root/native-account-verification-cost.log"
      test ! -L "$trnm_native_receipt_root/native-account-verification-cost.log"
      TRNM_NATIVE_ACCOUNT_VERIFY_COST_DIRECTORY="$trnm_native_receipt_root/native-account-verification-cost" cargo test --offline --locked --release --manifest-path trillionnium/Cargo.toml -p trnm-pon-node --lib account_archive_prototype::native_primitive_tests::native_complete_account_verification_cost -- --exact --ignored --nocapture --test-threads=1 2>&1 | tee "$trnm_native_receipt_root/native-account-verification-cost.log"
      python3 scripts/ci/check_required_native_test.py "$trnm_native_receipt_root/native-account-verification-cost.log" --test account_archive_prototype::native_primitive_tests::native_complete_account_verification_cost
    )
    cargo test --locked --manifest-path trillionnium/Cargo.toml --workspace --doc --all-features
    cargo clippy --locked --manifest-path trillionnium/Cargo.toml --workspace --all-targets --all-features -- -D warnings
    ;;
  external-evidence-contract)
    python3 scripts/ci/prepare_evidence_sources.py
    python3 scripts/ci/test_evidence_sources.py
    python3 scripts/ci/check_repository.py
    python3 scripts/ci/test_repository.py EvidenceBoundaryTests
    python3 scripts/ci/check_pon_evidence.py
    python3 scripts/ci/test_pon_evidence.py
    python3 scripts/ci/check_invariant_evidence.py --historical
    python3 scripts/ci/test_invariant_evidence.py
    python3 scripts/ci/check_completion_evidence.py --historical
    python3 scripts/ci/test_completion_evidence.py
    python3 scripts/ci/check_evaluation_bundle_evidence.py --historical
    python3 scripts/ci/check_client_confirmation_evidence.py --historical
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-native-session-v1
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-native-node-v1
    python3 scripts/ci/check_client_confirmation_evidence.py --historical --evidence evidence/pon-closed-round-v1
    python3 scripts/ci/check_public_readiness_evidence.py --historical --evidence evidence/pon-public-readiness-v1
    python3 scripts/ci/test_public_readiness_evidence.py
    python3 scripts/ci/check_native_node_supplements.py --historical
    python3 scripts/ci/test_native_node_supplements.py
    python3 scripts/ci/test_native_session_evidence.py
    python3 scripts/ci/test_client_confirmation_evidence.py
    python3 scripts/ci/test_evaluation_bundle_evidence.py
    python3 scripts/ci/report_module_evidence.py --format markdown
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-contract-authority-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-native-session-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-native-node-v1/work-cost --historical
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-closed-round-v1/work-cost --historical
    python3 scripts/ci/check_four_priority_evidence.py
    python3 scripts/ci/test_four_priority_evidence.py
    python3 scripts/pon_work_cost_report.py --verify evidence/pon-four-priority-audit-v1/work-cost --historical
    ;;
  *) printf '%s\n' 'unknown CI job' >&2; exit 2 ;;
esac
