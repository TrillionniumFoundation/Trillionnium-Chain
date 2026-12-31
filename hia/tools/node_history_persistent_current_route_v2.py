"""Select the complete persistent writer test under its exact dependency lock."""
from hashlib import sha256
from pathlib import Path
import unittest

from hia.tools.node_history_binding_current_route_v2 import OLD_LOCK, CURRENT_LOCK

HISTORICAL = ("hia.tests.test_node_history_persistent_state_merge_head."
              "NodeHistoryPersistentStateMergeHead."
              "test_original_delta_writer_reader_commit_rollback_and_cold_reopen")
CURRENT = ("hia.tests.test_node_history_persistent_state_merge_head_current_v2."
           "NodeHistoryPersistentStateMergeHeadCurrentV2."
           "test_current_delta_writer_reader_commit_rollback_and_cold_reopen")
SOURCE_PREFIX = ("hia.tests.test_node_history_persistent_current_scope_v2."
                 "NodeHistoryPersistentCurrentScopeV2.")
SOURCE_METHODS = (
    "test_actual_current_reader_and_unchanged_writer_inputs",
    "test_changed_current_assertions_backends_and_deadlines_are_refused",
    "test_changed_historical_comparison_is_refused",
    "test_changed_native_driver_and_writer_bytes_are_refused",
    "test_complete_original_test_body_and_deadlines_are_preserved",
    "test_current_reader_preserves_all_three_historical_ranges",
    "test_current_reader_refuses_unreviewed_files_and_historical_lock",
    "test_historical_helper_and_original_lock_remain_distinct",
    "test_missing_extra_and_nonbyte_documents_are_refused",
    "test_symlink_hardlink_and_parent_alias_are_refused",
)
SOURCE_CONTROLS = frozenset(SOURCE_PREFIX + name for name in SOURCE_METHODS)
ROUTE_PREFIX = ("hia.tests.test_node_history_persistent_current_route_v2."
                "NodeHistoryPersistentCurrentRouteV2.")
ROUTE_METHODS = (
    "test_actual_current_lock_preserves_unrelated_cases_and_real_ids",
    "test_current_receipts_keep_the_original_shard_for_every_plan",
    "test_formal_runner_routes_after_the_original_complete_suite",
    "test_historical_branch_keeps_only_the_original_writer",
    "test_missing_duplicate_and_extra_method_rosters_refuse",
    "test_missing_linked_and_unknown_lock_refuse",
)
ROUTE_CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
PREFIXES = tuple(name.rsplit(".", 2)[0] + "." for name in (HISTORICAL, CURRENT, SOURCE_PREFIX + SOURCE_METHODS[0]))


def historical_partition_identity(identifier):
    if identifier in {CURRENT} | SOURCE_CONTROLS | ROUTE_CONTROLS:
        return HISTORICAL
    return None


def route(suite, root):
    from hia.tools.component_partition import flatten

    lock = Path(root) / "trillionnium/Cargo.lock"
    if lock.is_symlink() or not lock.is_file():
        raise ValueError("Missing exact persistent writer route lock")
    digest = sha256(lock.read_bytes()).hexdigest()
    if digest not in (OLD_LOCK, CURRENT_LOCK):
        raise ValueError("Unreviewed persistent writer route lock")
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate persistent writer discovered test identity")
    expected = {HISTORICAL, CURRENT} | SOURCE_CONTROLS
    actual = {identifier for identifier in identifiers if identifier.startswith(PREFIXES)}
    if actual != expected:
        raise ValueError("Complete historical/current persistent writer roster differs")
    omitted = {CURRENT} | SOURCE_CONTROLS if digest == OLD_LOCK else {HISTORICAL}
    selected = [case for case in cases if case.id() not in omitted]
    if len(cases) - len(selected) != len(omitted):
        raise ValueError("Persistent writer route removed unrelated methods")
    return unittest.TestSuite(selected)
