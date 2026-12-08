#!/usr/bin/env python3
"""Run the Dot HIA production-parity slices on one complete immutable checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from verify_ci_source import verify

ROOT = Path(__file__).resolve().parents[2]
SUITES = {
    "finality": (
        "test_release_finality_raw_shadow.ReleaseFinalityRawShadowTests.test_actual_locked_node_and_both_native_backends_with_receiver_pin",
        "test_release_finality_availability_votes_order.ReleaseFinalityAvailabilityVotesOrderTests.test_strict_full_availability_serial_order",
        "test_release_finality_public_raw_order.ReleaseFinalityPublicRawOrderTests.test_raw_both_phases_original_public_result",
        "test_release_finality_linked_shadow.ReleaseFinalityLinkedShadowTests.test_linked_native_stages_match_locked_node",
        "test_release_finality_raw_capsule.ReleaseFinalityRawCapsuleTests.test_raw_native_capsule_feeds_public_result_without_host_projection",
        "test_release_finality_availability_first_vote.ReleaseFinalityAvailabilityFirstVoteTests.test_strict_first_signature_without_later_vote_semantics",
        "test_release_finality_availability_order.ReleaseFinalityAvailabilityOrderTests.test_linked_original_signature_precedes_semantically_malformed_commit",
        "test_release_finality_semantic_refusal.ReleaseFinalitySemanticRefusalTests.test_original_classification_after_actual_raw_load_on_identical_frame",
        "test_release_finality_availability_header_order.ReleaseFinalityAvailabilityHeaderOrderTests.test_original_availability_header_short_circuit",
        "test_release_finality_statement_order.ReleaseFinalityStatementOrderTests.test_statement_differential_and_original_public_precedence",
        "test_release_finality_context_order.ReleaseFinalityContextOrderTests.test_context_differential_and_original_public_precedence",
        "test_release_finality_committee_roster_order.ReleaseFinalityCommitteeRosterOrderTests.test_ordered_roster_and_quorum_against_original_rust",
        "test_release_finality_committee_header_order.ReleaseFinalityCommitteeHeaderOrderTests.test_canonical_load_and_original_committee_header_precedence",
        "test_release_finality_load_order.ReleaseFinalityLoadOrderTests.test_original_public_multiple_error_precedence",
        "test_release_finality_public_result.ReleaseFinalityPublicResultTests.test_native_rebound_public_facts_published_only_after_both_phases",
        "test_release_finality_value_exact.ReleaseFinalityValueExactTests.test_original_shape_number_digest_and_values",
    ),
    "settlement": (
        "test_settlement_generation_sqlite_restart_epoch.GenerationSqliteRestartEpochTests.test_cold_same_path_exact_clone_preserves_all_original_pins_not_held_inode",
        "test_settlement_generation_sqlite_transaction_custody.GenerationSqliteTransactionCustodyTests.test_real_writer_keeps_sampled_main_identity_before_and_after_commit",
        "test_settlement_generation_sqlite_custody_v2.GenerationSqliteCustodyTests.test_held_os_anchor_and_actual_sqlite_fd_reject_same_byte_replacement",
        "test_settlement_generation_sqlite_pair_owner_v2.GenerationSqlitePairOwnerTests.test_ordered_pair_commits_together_and_reversed_pair_never_appends",
        "test_settlement_generation_sqlite_pair_semantic_gate_v2.GenerationSqlitePairSemanticGateTests.test_two_genuine_proposals_share_retained_state_and_refuse_reversal",
        "test_settlement_generation_sqlite_init_business_refusal.GenerationSqliteInitBusinessRefusalTests.test_genuine_bind_is_refused_before_append_at_empty_and_prepared_heads",
        "test_settlement_generation_sqlite_initialization_handoff.GenerationSqliteInitializationHandoffTests.test_native_empty_to_owner_first_event_and_atomic_batch_matches_original",
        "test_settlement_generation_sqlite_initialize_v2.GenerationSqliteInitializeTests.test_create_and_empty_format_match_locked_rust_with_durable_ack_cuts",
        "test_settlement_generation_sqlite_reconcile_history_v2.GenerationSqliteReconcileHistoryTests.test_exact_historical_roots_survive_lost_ack_not_corrupt_suffix",
        "test_settlement_generation_sqlite_owner_batch_handoff.GenerationSqliteOwnerBatchHandoffTests.test_owner_v4_publishes_prefix_then_batch_cold_reopens_same_journal",
        "test_settlement_generation_sqlite_batch_reopen_v2.GenerationSqliteBatchReopenTests.test_two_physical_appends_with_fresh_observer_before_result",
        "test_settlement_generation_sqlite_reconcile_append_v2.ReconcileGenerationAppendTests.test_physical_post_commit_ambiguity_absence_and_evolved_head",
    ),
    "state-import": (
        "test_state_import_sqlite_checked_digest.StateImportSqliteCheckedDigest.test_original_path_refusals_precede_open_and_same_path_reads_held",
        "test_state_import_sqlite_commit_ack.StateImportSqliteCommitAckTests.test_real_commit_can_outlive_shortened_ack",
        "test_state_import_sqlite_checked_write.StateImportSqliteCheckedWrite.test_original_all_write_modes_retain_checked_path_and_transaction_behavior",
    ),
    "bench": (
        "test_bench_main.NativeBenchMain.test_actual_missing_split_value_unknown_long_precedence",
        "test_bench_main.NativeBenchMain.test_actual_split_value_unknown_dash_precedence",
        "test_bench_main.NativeBenchMain.test_actual_printable_arguments_after_end_of_options",
    ),
    "worker": (
        "test_worker_pipe_collection_round.WorkerPipeCollectionRoundTests.test_native_order_shared_accounting_and_wait_followup",
        "test_worker_pipe_drain_quantum.WorkerPipeDrainQuantumTests.test_matches_original_drain_on_real_pipes_and_bounded_read_outcomes",
    ),
    "pq-owned": (
        "test_pq_outer_owned.PqOuterOwnedTests.test_genuine_owned_verification_after_outer_decode",
    ),
    "pq-transport": (
        "test_pq_outer_preflight.PqOuterPreflightTests.test_original_protocol_and_both_native_paths",
        "test_pq_outer_envelope.PqOuterEnvelopeTests.test_original_decoder_and_native_output_contract",
        "test_pq_tpq1_header.PqTpq1HeaderTests.test_original_nested_structure_not_authority",
    ),
    "model": (
        "test_upgrade_proposal_budget.UpgradeProposalBudgetTests.test_actual_signed_original_proposal_budget_after_canary",
        "test_upgrade_canary_event_value.UpgradeCanaryEventValueTests.test_exact_event_value_from_native_receipt_and_body_after_strict_binding",
        "test_upgrade_canary_disposition.UpgradeCanaryDispositionTests.test_signed_original_canary_decision_order_without_state_authority",
        "test_upgrade_canary_receipt_binding.UpgradeCanaryReceiptBindingTests.test_original_private_receipt_alignment_after_native_strict_ed25519",
        "test_upgrade_canary_signature_value.UpgradeCanarySignatureValueTests.test_native_signer_signature_digest_handoff_to_strict_verifier",
        "test_upgrade_canary_signing_record.UpgradeCanarySigningRecordTests.test_original_signing_record_and_digest_from_native_canary_body",
        "test_upgrade_canary_body.UpgradeCanaryBodyTests.test_exact_original_signed_canary_body_and_separation",
        "test_upgrade_canary_prerequisite.UpgradeCanaryPrerequisiteTests.test_signed_original_observation_prerequisites_and_atomic_refusal",
        "test_held_upgrade_evalue_prerequisite.HeldUpgradeEvaluePrerequisiteTests.test_genuine_margin_stream_and_all_four_exact_evidence_controls",
        "test_held_upgrade_evalue_prerequisite.HeldUpgradeEvaluePrerequisiteTests.test_original_allowance_with_exact_equality_late_sequence_and_zero_factors",
        "test_held_upgrade_net_prerequisite.HeldUpgradeNetPrerequisiteTests.test_exact_margin_boundary_and_refuses_bad_samples_before_writing",
        "test_held_upgrade_net_prerequisite.HeldUpgradeNetPrerequisiteTests.test_two_stock_held_observations_against_full_original_pre_receipt_cut",
        "test_held_fixed_dataset_value.HeldFixedDatasetValueTests.test_exact_values_and_unchanged_loans_for_invalid_held_rows",
        "test_held_fixed_dataset_value.HeldFixedDatasetValueTests.test_full_formal_frozen_bundle_against_actual_locked_train_and_held_inference",
        "test_cct_ordinary_input_reader.CctOrdinaryInputReaderTests.test_rejects_bad_frame_cross_span_reads_and_out_of_domain_before_publish",
        "test_cct_ordinary_input_reader.CctOrdinaryInputReaderTests.test_true_stock_cct_emitted_parameters_to_locked_original_ordinary",
        "test_cell_train_held_paired_score.CellTrainHeldPairedScore.test_handoff_refuses_wrong_prediction_or_shape_without_writing",
        "test_cell_train_held_paired_score.CellTrainHeldPairedScore.test_independently_assessed_stock_predictions_from_genuine_trained_model",
    ),
    "service-measurement": (
        "test_service_budget_wait4.ServiceBudgetWait4Tests.test_genuine_kernel_wait4_preserves_original_child_measurement",
    ),
    "node": (
        "test_node_history_reorg_publication_events_live.NodeHistoryReorgPublicationEventsLive.test_native_precommit_accept_and_refuse",
    ),
}
CASE_LIMIT_SECONDS = {"finality": 600, "settlement": 600, "state-import": 600, "worker": 600, "bench": 900, "node": 1200, "pq-transport": 120, "pq-owned": 600, "model": 600, "service-measurement": 120}
CHILD = r"""
import sys
import unittest
if sys.flags.optimize:
    raise SystemExit(2)
case = sys.argv[1]
suite = unittest.defaultTestLoader.loadTestsFromName(case)
members = list(suite)
while len(members) == 1 and isinstance(members[0], unittest.TestSuite):
    members = list(members[0])
if len(members) != 1 or members[0].id() != case:
    print("Exact named test is missing or not unique", file=sys.stderr)
    raise SystemExit(2)
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not (result.wasSuccessful() and result.testsRun == 1 and not result.skipped
        and not result.expectedFailures and not result.unexpectedSuccesses):
    raise SystemExit(1)
"""


def observation(path: Path) -> dict:
    with path.open("rb") as stream:
        sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"name": path.name, "bytes": path.stat().st_size, "sha256": sha256}


def execute(case: str, output: Path, seconds: int, environment: dict) -> dict:
    log = output / (case + ".log")
    start = time.monotonic()
    timed_out = False
    with log.open("xb") as stream:
        worker = subprocess.Popen(
            [sys.executable, "-E", "-s", "-B", "-c", CHILD, case],
            cwd=ROOT, env=environment, stdin=subprocess.DEVNULL, stdout=stream,
            stderr=subprocess.STDOUT, start_new_session=True,
        )
        try:
            worker.wait(timeout=seconds)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
            try:
                os.killpg(worker.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            worker.wait()
            if isinstance(error, KeyboardInterrupt):
                raise
            timed_out = True
    return {
        "case": case,
        "exit_code": worker.returncode,
        "timed_out": timed_out,
        "elapsed_seconds": round(time.monotonic() - start, 3),
        "passed": worker.returncode == 0 and not timed_out,
        "log": observation(log),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--suite", choices=tuple(SUITES) + ("all",), required=True)
    parser.add_argument("--output", type=Path, required=True, help="new directory outside checkout")
    args = parser.parse_args()
    if sys.flags.optimize:
        parser.error("optimized Python is not supported")
    output = args.output.absolute()
    if output.resolve().is_relative_to(ROOT):
        parser.error("logs must be outside the verified checkout")
    # Refuse inherited Git redirections, user site packages and disabled assertions.
    for key in os.environ:
        if key.startswith("GIT_"):
            parser.error(f"remove inherited Git override: {key}")
    environment = {
        key: value for key, value in os.environ.items()
        if not key.startswith("PYTHON")
    }
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    choices = tuple(SUITES) if args.suite == "all" else (args.suite,)
    cases = [(suite, f"hia.tests.{case}") for suite in choices for case in SUITES[suite]]
    if len(cases) != len({case for _, case in cases}):
        raise ValueError("qualifying roster has duplicated cases")

    before = verify("head", args.expected_head, root=ROOT)
    output.mkdir(mode=0o700, exist_ok=False)
    receipt = {
        "schema": "trnm.dot-native-slice.v1",
        "expected_head": args.expected_head,
        "suite": args.suite,
        "roster": [case for _, case in cases],
        "source_before": before,
        "source_after": None,
        "observations": [],
        "passed": False,
        "production_activation": False,
    }
    try:
        for suite, case in cases:
            result = execute(case, output, CASE_LIMIT_SECONDS[suite], environment)
            receipt["observations"].append(result)
            print(f"{'PASS' if result['passed'] else 'FAIL'} {case}", flush=True)
        after = verify("head", args.expected_head, root=ROOT)
        receipt["source_after"] = after
        receipt["passed"] = (after == before and len(receipt["observations"]) == len(cases)
                             and all(row["passed"] for row in receipt["observations"]))
    finally:
        with (output / "qualification.json").open("x", encoding="utf-8") as stream:
            json.dump(receipt, stream, sort_keys=True, indent=2)
            stream.write("\n")
    return 0 if receipt["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
