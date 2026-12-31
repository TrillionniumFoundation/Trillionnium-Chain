"""Exact v9 current Oracle suite selection; historical source/tests stay intact."""
from __future__ import annotations
import hashlib
import unittest
from pathlib import Path
from hia.tools.component_partition import flatten, replace_cases, select_cases

OLD_LOCK="1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
CURRENT_LOCK="7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
OLD="hia.tests.test_oracle.OracleNativeTests."
CURRENT="hia.tests.test_oracle_current_v2.OracleNativeTests."
M05_OLD="hia.tests.test_m05_local_pool_policy.M05LocalPoolPolicy.test_standalone_original_policy_and_native_rollback"
M05_CURRENT="hia.tests.m05_local_pool_policy_current_v2.M05LocalPoolPolicy.test_standalone_original_policy_and_native_rollback"
SNAPSHOT_OLD="hia.tests.test_node_resource_snapshot_fold.NodeResourceSnapshotFold."
SNAPSHOT_CURRENT="hia.tests.node_resource_snapshot_fold_historical_current_v2.NodeResourceSnapshotHistoricalCurrentV2."
SNAPSHOT_ADMISSION="hia.tests.test_node_resource_snapshot_fold_live_pair_current_v2.NodeResourceSnapshotLivePairCurrentV2."
WORKER_VALUE_OLD="hia.tests.test_worker_journal_value_validate.WorkerJournalValueValidate."
WORKER_VALUE_CURRENT="hia.tests.test_worker_journal_value_validate_current_v2.WorkerJournalValueValidateCurrentV2."
WORKER_VALUE_METHODS=(
    "test_depth_duplicates_and_first_error",
    "test_number_range_rounding_and_lexical_precedence",
    "test_one_call_selfhost_input_above_journal_capacity",
    "test_private_workspace_and_short_buffer_contract",
    "test_scalar_container_grammar_and_positions",
    "test_strings_utf8_surrogates_and_error_order",
)
WORKER_VALUE_CURRENT_METHODS=tuple(sorted((*WORKER_VALUE_METHODS,
    "test_current_invalid_utf8_completed_string_and_escape_position_order")))
SNAPSHOT_METHODS=("test_actual_original_projection_and_atomic_borrowed_buffers",
                  "test_lock_pair_refuses_staged_unstaged_and_committed_mixed_inputs")
SNAPSHOT_ADMISSION_METHODS=("test_actual_current_tracked_lock_pair_and_historical_fixture_are_distinct",
                            "test_actual_track_mode_symlink_hardlink_and_missing_lock_refuse",
                            "test_actual_tracked_staged_unstaged_and_unknown_pairs_refuse")

METHODS=(
    "test_01_original_source_graph_and_retained_roster",
    "test_02_source_ids_full_unicode_trim_control_and_as_str",
    "test_03_constructor_sorting_original_order_duplicate_and_error_precedence",
    "test_04_original_hash_framing_options_order_and_error_values",
    "test_05_policy_all_checks_temporal_u64_and_first_error_order",
    "test_06_full_signed128_saturating_unsigned128_deviation",
    "test_07_observed_labels_cardinality_and_all_report_methods",
    "test_08_counter_wrapping_and_actual_checked_overflow_traps",
    "test_09_report_consistency_short_circuit_and_classified_conservation",
    "test_10_typed_transport_invalid_utf8_truncation_ranges_and_trailing",
    "test_11_exact_capacities_and_atomic_output_refusal",
    "test_12_serde_all_six_public_types_roundtrip_order_defaults_and_duplicates",
    "test_13_serde_ignored_any_unknown_fields_unicode_and_unbounded_skip_stack",
    "test_14_serde_full_numeric_domain_decimal_exponent_and_negative_zero",
    "test_15_serde_seeded_mutations_and_typed_representation_refusals",
    "test_16_real_timeout_missing_executable_and_setup_failure_records",
    "test_17_changed_actual_artifact_rejected_before_native_call",
    "test_18_real_class_teardown_artifact_failure_cannot_report_pass",
    "test_19_large_source_sorting_duplicate_first_error_and_cardinality",
)

def route(suite,root):
    lock=Path(root)/"trillionnium/Cargo.lock"
    if lock.is_symlink() or not lock.is_file():raise ValueError("Missing exact Oracle current lock input")
    digest=hashlib.sha256(lock.read_bytes()).hexdigest()
    if digest not in (OLD_LOCK,CURRENT_LOCK):
        raise ValueError("Unreviewed current Oracle workspace lock")
    cases=list(flatten(suite))
    ids=[c.id() for c in cases]
    if len(ids)!=len(set(ids)):raise ValueError("Duplicate actual discovered test identity")
    for prefix in (OLD,CURRENT):
        actual=[x.removeprefix(prefix) for x in ids if x.startswith(prefix)]
        if tuple(sorted(actual))!=METHODS:
            raise ValueError("Historical/current Oracle method roster differs")
    omitted=CURRENT if digest==OLD_LOCK else OLD
    selected=[c for c in cases if not c.id().startswith(omitted)]
    if len(cases)-len(selected)!=len(METHODS):raise ValueError("Oracle route removed unrelated tests")
    if ids.count(M05_OLD)!=1 or M05_CURRENT in ids:
        raise ValueError("Historical M05 original policy method roster differs")
    replacements={}
    if digest==CURRENT_LOCK:
        # The new standalone M05 module is deliberately not auto-discovered.
        # Replace exactly one corresponding old role using its actual current ID.
        current=list(flatten(unittest.defaultTestLoader.loadTestsFromName(M05_CURRENT)))
        if [x.id() for x in current]!=[M05_CURRENT]:
            raise ValueError("Current M05 policy method roster differs")
        replacements[M05_OLD]=current[0]
        selected=[current[0] if x.id()==M05_OLD else x for x in selected]
    old_snapshot={x for x in ids if x.startswith(SNAPSHOT_OLD)}
    admission={x for x in ids if x.startswith(SNAPSHOT_ADMISSION)}
    if old_snapshot!={SNAPSHOT_OLD+x for x in SNAPSHOT_METHODS} or admission!={SNAPSHOT_ADMISSION+x for x in SNAPSHOT_ADMISSION_METHODS}:
        raise ValueError("Historical/current Node snapshot exact method roster differs")
    if any(x.startswith(SNAPSHOT_CURRENT) for x in ids):
        raise ValueError("Versioned historical projection unexpectedly auto-discovered")
    if digest==CURRENT_LOCK:
        for name in SNAPSHOT_METHODS:
            current_cases=list(flatten(unittest.defaultTestLoader.loadTestsFromName(SNAPSHOT_CURRENT+name)))
            if [x.id() for x in current_cases]!=[SNAPSHOT_CURRENT+name]:
                raise ValueError("Current historical Node snapshot projection method roster differs")
            replacements[SNAPSHOT_OLD+name]=current_cases[0]
        selected=[replacements.get(x.id(),x) for x in selected]
    else:
        # Current-only live admission controls cannot qualify the old lock
        # profile. The original historical projection and all old lock
        # controls remain independently selected on that profile.
        old_count=len(selected)
        selected=[x for x in selected if not x.id().startswith(SNAPSHOT_ADMISSION)]
        if old_count-len(selected)!=len(SNAPSHOT_ADMISSION_METHODS):
            raise ValueError("Current lock route removed unrelated Node snapshot tests")
    # The pure parser successor deliberately does not claim selected owner
    # qualification. Keep each actual corpus on its own reviewed lock role.
    for prefix,methods in ((WORKER_VALUE_OLD,WORKER_VALUE_METHODS),
                           (WORKER_VALUE_CURRENT,WORKER_VALUE_CURRENT_METHODS)):
        actual=tuple(sorted(x.removeprefix(prefix) for x in ids if x.startswith(prefix)))
        if actual!=methods:
            raise ValueError("Historical/current Worker Value method roster differs")
    worker_omitted=WORKER_VALUE_CURRENT if digest==OLD_LOCK else WORKER_VALUE_OLD
    expected_removed=len(WORKER_VALUE_CURRENT_METHODS if digest==OLD_LOCK else WORKER_VALUE_METHODS)
    old_count=len(selected)
    selected=[x for x in selected if not x.id().startswith(worker_omitted)]
    if old_count-len(selected)!=expected_removed:
        raise ValueError("Current Worker Value route removed unrelated tests")
    from hia.tools.node_history_binding_current_route_v2 import route as route_current_reference
    prior_ids={replacement.id(): original for original,replacement in replacements.items()}
    original_ids=[prior_ids.get(case.id(),case.id()) for case in selected]
    preserved=select_cases(suite,original_ids)
    return route_current_reference(replace_cases(preserved,replacements), root)
