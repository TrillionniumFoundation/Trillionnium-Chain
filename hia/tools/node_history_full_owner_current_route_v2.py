"""Route complete Node owner/lifecycle methods to the admitted current source."""
from hashlib import sha256
from pathlib import Path
import unittest

from hia.tools.node_history_binding_current_route_v2 import OLD_LOCK, CURRENT_LOCK

PAIRS = {
    ("hia.tests.test_node_history_persistent_full_owner."
     "NodeHistoryPersistentFullOwner."
     "test_actual_owner_commit_rollback_and_independent_membership"):
        ("hia.tests.test_node_history_persistent_full_owner_current_v2."
         "NodeHistoryPersistentFullOwnerCurrentV2."
         "test_current_owner_commit_rollback_and_independent_membership"),
    ("hia.tests.test_node_history_reorg_lifecycle_selection."
     "NodeHistoryReorgLifecycleSelection."
     "test_actual_original_reorg_lifecycle_rows"):
        ("hia.tests.test_node_history_reorg_lifecycle_selection_current_v2."
         "NodeHistoryReorgLifecycleSelectionCurrentV2."
         "test_actual_current_reorg_lifecycle_rows"),
    ("hia.tests.test_node_history_reorg_lifecycle_live."
     "NodeHistoryReorgLifecycleLive."
     "test_real_same_transaction_commit_and_refusals"):
        ("hia.tests.test_node_history_reorg_lifecycle_live_current_v2."
         "NodeHistoryReorgLifecycleLiveCurrentV2."
         "test_current_same_transaction_commit_and_refusals"),
}
HISTORICAL = frozenset(PAIRS)
CURRENT = frozenset(PAIRS.values())
OWNER = next(iter(PAIRS))
SOURCE_PREFIX = ("hia.tests.test_node_history_full_owner_current_scope_v2."
                 "NodeHistoryFullOwnerCurrentScopeV2.")
SOURCE_METHODS = (
    "test_all_three_complete_original_method_and_helper_bodies_are_preserved",
    "test_complete_declared_current_build_inputs_extend_the_original_roster",
    "test_finite_rust_epoch_preserves_complete_candidate_and_committed_source",
    "test_policy_archive_requires_complete_head_bytes_modes_and_membership",
    "test_changed_historical_callers_and_all_unchanged_owner_inputs_refuse",
    "test_changed_lifecycle_backends_deadlines_and_assertions_refuse",
    "test_complete_tree_capture_checks_every_file_byte_mode_and_membership",
    "test_complete_tree_refuses_symlink_hardlink_and_root_alias",
    "test_current_snapshot_records_the_complete_actual_tree_without_changing_it",
    "test_git_replacements_do_not_change_original_tree_or_blob_reads",
    "test_missing_extra_or_nonbyte_source_documents_refuse",
)
SOURCE_CONTROLS = frozenset(SOURCE_PREFIX + name for name in SOURCE_METHODS)
ROUTE_PREFIX = ("hia.tests.test_node_history_full_owner_current_route_v2."
                "NodeHistoryFullOwnerCurrentRouteV2.")
ROUTE_METHODS = (
    "test_actual_current_lock_preserves_all_complete_current_methods_and_unrelated_ids",
    "test_current_receipts_keep_each_original_partition",
    "test_formal_runner_routes_after_current_legacy_kv",
    "test_guarded_discovery_preserves_real_before_and_after_events",
    "test_historical_lock_branch_preserves_all_complete_original_methods",
    "test_missing_duplicate_and_extra_methods_refuse",
    "test_unknown_missing_and_linked_lock_refuse",
)
ROUTE_CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
PREFIXES = tuple(sorted({name.rsplit(".", 2)[0] + "."
                         for name in HISTORICAL | CURRENT | SOURCE_CONTROLS}))


def historical_partition_identity(identifier):
    reverse = {current: old for old, current in PAIRS.items()}
    if identifier in SOURCE_CONTROLS | ROUTE_CONTROLS:
        return OWNER
    return reverse.get(identifier)


def route(suite, root):
    from hia.tools.component_partition import flatten, select_cases

    lock = Path(root).resolve(strict=True) / "trillionnium/Cargo.lock"
    if (any(path.is_symlink() for path in (lock, *lock.parents))
            or not lock.is_file() or lock.lstat().st_nlink != 1):
        raise ValueError("Missing or linked exact full Node owner route lock")
    digest = sha256(lock.read_bytes()).hexdigest()
    if digest not in (OLD_LOCK, CURRENT_LOCK):
        raise ValueError("Unreviewed full Node owner route lock")
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate full Node owner discovered test identity")
    expected = HISTORICAL | CURRENT | SOURCE_CONTROLS
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    if actual != expected:
        raise ValueError("Complete historical/current full Node owner roster differs")
    omitted = CURRENT | SOURCE_CONTROLS if digest == OLD_LOCK else HISTORICAL
    selected = [case for case in cases if case.id() not in omitted]
    if len(cases) - len(selected) != len(omitted):
        raise ValueError("Full Node owner route removed unrelated methods")
    return select_cases(suite, [case.id() for case in selected])
