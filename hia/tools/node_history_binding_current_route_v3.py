"""Select the complete V3 reader after the retained two-role discovery route."""
from hashlib import sha256
from pathlib import Path
import stat
import unittest

from hia.tools import node_history_binding_current_route_v2 as previous

HISTORICAL = previous.HISTORY_OLD
RETAINED = frozenset((previous.HISTORY_CURRENT, *previous.ADMISSION))
CURRENT_ROW = ("hia.tests.test_node_history_native_delta_row_current_v3."
               "NodeHistoryNativeDeltaRowCurrentV3."
               "test_actual_current_v3_locked_wal_row_gate_composition")
ADMISSION_PREFIX = ("hia.tests.test_node_history_binding_current_scope_v3."
                    "CurrentOrdinaryReferenceScopeTestsV3.")
ADMISSION_METHODS = ("test_exact_current_two_source_roles",
                     "test_exact_current_dependency_and_historical_refusal")
SOURCE_PREFIX = ("hia.tests.test_node_history_delta_row_current_scope_v3."
                 "NodeHistoryDeltaRowCurrentScopeV3.")
SOURCE_METHODS = (
    "test_actual_current_reader_preserves_exact_historical_extract",
    "test_changed_backends_bounds_deadlines_and_assertions_are_refused",
    "test_complete_retained_method_and_compiler_helpers_are_preserved",
    "test_missing_extra_and_nonbyte_sources_are_refused",
    "test_prior_authorities_and_shared_reader_relation_remain_exact",
    "test_symlink_hardlink_and_parent_alias_are_refused",
    "test_unchanged_binding_role_keeps_its_original_authority",
)
CURRENT = frozenset((CURRENT_ROW,
                     *(ADMISSION_PREFIX + name for name in ADMISSION_METHODS),
                     *(SOURCE_PREFIX + name for name in SOURCE_METHODS)))
ROUTE_PREFIX = ("hia.tests.test_node_history_binding_current_route_v3."
                "NodeHistoryBindingCurrentRouteV3.")
ROUTE_METHODS = (
    "test_actual_current_route_preserves_binding_and_unrelated_methods",
    "test_all_current_receipts_keep_the_original_reader_partition",
    "test_missing_duplicate_extra_and_out_of_order_rosters_refuse",
    "test_missing_linked_and_unknown_lock_refuse",
    "test_original_lock_branch_keeps_both_original_roles",
    "test_formal_runner_orders_both_finite_successors_after_original_route",
)
ROUTE_CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
PREFIXES = tuple(sorted({name.rsplit(".", 2)[0] + "."
                         for name in RETAINED | CURRENT | {HISTORICAL}}))


def historical_partition_identity(identifier):
    return HISTORICAL if identifier in CURRENT | ROUTE_CONTROLS else None


def route(suite, root):
    from hia.tools.component_partition import flatten, select_cases

    lock = Path(root).resolve(strict=True) / "trillionnium/Cargo.lock"
    if (any(path.is_symlink() for path in (lock, *lock.parents))
            or not lock.is_file() or not stat.S_ISREG(lock.lstat().st_mode)
            or lock.lstat().st_nlink != 1):
        raise ValueError("Missing or linked exact V3 reader route lock")
    digest = sha256(lock.read_bytes()).hexdigest()
    if digest not in (previous.OLD_LOCK, previous.CURRENT_LOCK):
        raise ValueError("Unreviewed V3 reader route lock")
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    if len(identifiers) != len(set(identifiers)):
        raise ValueError("Duplicate V3 reader discovered test identity")
    current_lock = digest == previous.CURRENT_LOCK
    expected = CURRENT | (RETAINED if current_lock else {HISTORICAL})
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    if actual != expected:
        raise ValueError("Complete post-original V3 reader roster differs")
    omitted = RETAINED if current_lock else CURRENT
    selected = [case for case in cases if case.id() not in omitted]
    if len(cases) - len(selected) != len(omitted):
        raise ValueError("V3 reader route removed unrelated methods")
    return select_cases(suite, [case.id() for case in selected])
