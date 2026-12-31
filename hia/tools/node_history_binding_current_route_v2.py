"""Exact ordinary current-reference discovery partition, without renaming test receipts."""
import hashlib
from pathlib import Path
import unittest

OLD_LOCK = "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
CURRENT_LOCK = "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
HISTORY_OLD = "hia.tests.test_node_history_native_delta_row.NodeHistoryNativeDeltaRow.test_actual_original_locked_wal_row_gate_composition"
HISTORY_CURRENT = "hia.tests.test_node_history_native_delta_row_current_v2.NodeHistoryNativeDeltaRowCurrentV2.test_actual_current_locked_wal_row_gate_composition"
BINDING_OLD = "hia.tests.test_m15_protected_owner_binding.M15ProtectedOwnerBinding.test_original_public_binding_canonical_body_and_digest"
BINDING_CURRENT = "hia.tests.test_m15_protected_owner_binding_current_v2.M15ProtectedOwnerBindingCurrentV2.test_current_public_binding_canonical_body_and_digest"
ADMISSION = (
    "hia.tests.test_node_history_binding_current_scope_v2.CurrentOrdinaryReferenceScopeTests.test_exact_current_two_source_roles",
    "hia.tests.test_node_history_binding_current_scope_v2.CurrentOrdinaryReferenceScopeTests.test_exact_current_dependency_and_historical_refusal",
)
OLD = frozenset((HISTORY_OLD, BINDING_OLD))
CURRENT = frozenset((HISTORY_CURRENT, BINDING_CURRENT, *ADMISSION))
PREFIXES = tuple(sorted({name.rsplit(".", 2)[0]+"." for name in OLD | CURRENT}))

def historical_partition_identity(identifier):
    return {HISTORY_CURRENT: HISTORY_OLD, BINDING_CURRENT: BINDING_OLD,
            **dict.fromkeys(ADMISSION, HISTORY_OLD)}.get(identifier)

def route(suite, root):
    # Import locally to avoid a dependency cycle with component_partition.
    from hia.tools.component_partition import flatten, select_cases
    lock = Path(root)/"trillionnium/Cargo.lock"
    if lock.is_symlink() or not lock.is_file():
        raise ValueError("Missing current reference route lock")
    digest = hashlib.sha256(lock.read_bytes()).hexdigest()
    if digest not in (OLD_LOCK, CURRENT_LOCK):
        raise ValueError("Unreviewed current reference route lock")
    cases = list(flatten(suite))
    ids = [case.id() for case in cases]
    actual = [name for name in ids if name.startswith(PREFIXES)]
    if len(actual) != len(OLD | CURRENT) or set(actual) != OLD | CURRENT:
        raise ValueError("Exact historical/current reference method roster differs")
    omitted = CURRENT if digest == OLD_LOCK else OLD
    out = [case for case in cases if case.id() not in omitted]
    if len(cases)-len(out) != len(omitted):
        raise ValueError("Current reference route removed unrelated methods")
    return select_cases(suite, [case.id() for case in out])
