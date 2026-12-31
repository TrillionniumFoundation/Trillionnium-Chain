"""Route the complete legacy KV original or its exact current successor."""
from hashlib import sha256
from pathlib import Path
import unittest

from hia.tools.node_history_binding_current_route_v2 import OLD_LOCK, CURRENT_LOCK

HISTORICAL = ("hia.tests.test_node_history_legacy_kv_delta_projection."
              "NodeHistoryLegacyKvDeltaProjection."
              "test_locked_original_attach_detach_commit_and_staged_refusal")
CURRENT = ("hia.tests.test_node_history_legacy_kv_delta_projection_current_v2."
           "NodeHistoryLegacyKvDeltaProjectionCurrentV2."
           "test_current_attach_detach_commit_and_staged_refusal")
SOURCE_PREFIX = ("hia.tests.test_node_history_legacy_kv_current_scope_v2."
                 "NodeHistoryLegacyKvCurrentScopeV2.")
SOURCE_METHODS = (
    "test_actual_current_extract_matches_original_complete_application",
    "test_changed_backends_deadlines_native_counts_and_assertions_refuse",
    "test_changed_original_read_or_apply_ranges_are_refused",
    "test_complete_original_methods_seed_and_controls_are_preserved",
    "test_historical_test_native_inputs_and_reference_relation_remain_exact",
    "test_missing_extra_and_nonbyte_sources_refuse",
    "test_symlink_hardlink_and_parent_alias_refuse",
)
SOURCE_CONTROLS = frozenset(SOURCE_PREFIX + name for name in SOURCE_METHODS)
ROUTE_PREFIX = ("hia.tests.test_node_history_legacy_kv_current_route_v2."
                "NodeHistoryLegacyKvCurrentRouteV2.")
ROUTE_METHODS = (
    "test_actual_current_lock_preserves_complete_current_and_unrelated_ids",
    "test_current_receipts_keep_original_partitions",
    "test_formal_runner_routes_after_prior_current_reader",
    "test_historical_lock_branch_preserves_complete_original",
    "test_missing_duplicate_and_extra_methods_refuse",
    "test_unknown_missing_and_linked_lock_refuse",
)
ROUTE_CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
PREFIXES = tuple(sorted({name.rsplit(".", 2)[0] + "."
                         for name in {HISTORICAL, CURRENT} | SOURCE_CONTROLS}))


def historical_partition_identity(identifier):
    return HISTORICAL if identifier in {CURRENT} | SOURCE_CONTROLS | ROUTE_CONTROLS else None


def route(suite, root):
    from hia.tools.component_partition import flatten, select_cases

    lock = Path(root).resolve(strict=True) / "trillionnium/Cargo.lock"
    if (any(path.is_symlink() for path in (lock, *lock.parents))
            or not lock.is_file() or lock.lstat().st_nlink != 1):
        raise ValueError("Missing or linked exact legacy KV route lock")
    digest = sha256(lock.read_bytes()).hexdigest()
    if digest not in (OLD_LOCK, CURRENT_LOCK):
        raise ValueError("Unreviewed legacy KV route lock")
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate legacy KV discovered test identity")
    expected = {HISTORICAL, CURRENT} | SOURCE_CONTROLS
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    if actual != expected:
        raise ValueError("Complete historical/current legacy KV roster differs")
    omitted = {CURRENT} | SOURCE_CONTROLS if digest == OLD_LOCK else {HISTORICAL}
    selected = [case for case in cases if case.id() not in omitted]
    if len(cases) - len(selected) != len(omitted):
        raise ValueError("Legacy KV route removed unrelated methods")
    return select_cases(suite, [case.id() for case in selected])
