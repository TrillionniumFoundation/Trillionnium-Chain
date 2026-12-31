"""Route one complete typed M05 source epoch before shared partitioning."""
import re
from pathlib import Path

from hia.tests import mempool_typed_phases_current_scope_v2 as scope
from hia.tools.component_partition import flatten, select_cases

HISTORICAL_PREFIX = "hia.tests.test_mempool_typed_phases_v2.TypedPhasesNative."
CURRENT_PREFIX = "hia.tests.test_mempool_typed_phases_current_v2.CurrentTypedPhasesNativeV2."
CONSUMER_METHODS = (
    "test_direct_and_selfhost_phases",
    "test_ordinary_cargo_public_api_and_lazy_callbacks",
    "test_source_and_profile_refusals",
)
MATRIX_PREFIX = "hia.tests.test_mempool_current_source_v2.CurrentMempoolSource."
MATRIX_METHODS = (
    "test_complete_original_cargo_feature_matrix",
    "test_historical_guards_and_current_negative_gates",
)
INTEGRITY_PREFIX = ("hia.tests.test_mempool_typed_phases_current_scope_v2."
                    "CurrentTypedPhasesScopeTests.")
INTEGRITY_METHODS = (
    "test_actual_complete_three_method_successor",
    "test_exact_finite_source_epoch_reconstruction",
    "test_exact_publication_and_original_guard_bodies_hold",
    "test_missing_assertions_methods_and_skip_injection_refuse",
    "test_original_or_observer_or_machine_mutation_refuses",
    "test_publication_source_roster_and_archive_mutations_refuse",
)
ROUTE_PREFIX = ("hia.tests.test_mempool_typed_phases_current_route_v2."
                "CurrentTypedPhasesRouteTests.")
ROUTE_METHODS = (
    "test_actual_current_roster_preserves_every_unrelated_case",
    "test_actual_full_discovery_matches_collector_denominator",
    "test_collector_and_runner_use_same_current_pipeline",
    "test_collector_refuses_duplicate_or_fabricated_real_ids",
    "test_current_cases_preserve_mempool_partition_for_every_plan",
    "test_current_successor_preserves_all_original_methods_and_assertions",
    "test_full_current_sources_select_without_native_or_cargo_probe",
    "test_guarded_suite_lifecycle_survives_routing",
    "test_historical_selector_and_publication_restore_genuine_epoch",
    "test_linked_hardlinked_and_mode_changed_sources_refuse",
    "test_missing_duplicate_extra_and_masquerading_cases_refuse",
    "test_source_interval_change_refuses",
    "test_unknown_mixed_and_incomplete_source_epochs_refuse",
)
HISTORICAL = frozenset(HISTORICAL_PREFIX + name for name in CONSUMER_METHODS)
CURRENT = frozenset(CURRENT_PREFIX + name for name in CONSUMER_METHODS)
MATRIX = frozenset(MATRIX_PREFIX + name for name in MATRIX_METHODS)
INTEGRITY = frozenset(INTEGRITY_PREFIX + name for name in INTEGRITY_METHODS)
CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
EXPECTED = HISTORICAL | CURRENT | MATRIX | INTEGRITY | CONTROLS
PREFIXES = tuple(prefix.rsplit(".", 2)[0] + "." for prefix in (
    HISTORICAL_PREFIX, CURRENT_PREFIX, MATRIX_PREFIX, INTEGRITY_PREFIX, ROUTE_PREFIX))


def classify(observed):
    scope.require(type(observed) is dict and set(observed) == scope.CHANGED
                  and all(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
                          for value in observed.values()),
                  "Complete three-file M05 source epoch required")
    if observed == scope.CURRENT_SOURCE:
        return "current"
    if observed == scope.HISTORICAL_SOURCE:
        return "historical"
    raise ValueError("Unreviewed or mixed M05 source epoch")


def selector(root=scope.ROOT):
    root = Path(root)
    before = {name: scope.pin(root / name) for name in sorted(scope.CHANGED)}
    scope.require(all(value["mode"] == 0o644 for value in before.values()), "M05 selector source mode differs")
    epoch = classify({name: value["sha256"] for name, value in before.items()})
    scope.unchanged(root, before)
    return epoch, before


def route(suite, root):
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    scope.require(all(type(name) is str for name in identifiers), "Invalid M05 discovered identity")
    scope.require(len(identifiers) == len(set(identifiers)), "Duplicate M05 discovered identity")
    related = {name for name in identifiers if name.startswith(PREFIXES)}
    scope.require(related == EXPECTED, "Complete historical/current M05 roster differs")
    for case in cases:
        if case.id() in EXPECTED:
            genuine = (type(case).__module__ + "." + type(case).__qualname__
                       + "." + case._testMethodName)
            scope.require(case.id() == genuine, "M05 test identity differs from actual case")
    scope.verify(root)
    epoch, before = selector(root)
    if epoch == "current":
        scope.publication(root)
        omitted = HISTORICAL
    else:
        scope.historical_publication(root)
        omitted = CURRENT | MATRIX | INTEGRITY | CONTROLS
    chosen = [name for name in identifiers if name not in omitted]
    scope.require(len(identifiers) - len(chosen) == len(omitted),
                  "M05 route removed unrelated cases")
    result = select_cases(suite, chosen)
    scope.require([case.id() for case in flatten(result)] == chosen
                  and result.countTestCases() == len(chosen),
                  "M05 routed execution denominator differs")
    scope.unchanged(root, before)
    return result
