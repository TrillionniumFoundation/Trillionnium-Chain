"""Route the exact M05 v3 cases, retaining the v2 and historical routes."""
import re
import importlib
import unittest
from pathlib import Path

from hia.tests import mempool_typed_phases_current_scope_v3 as scope
from hia.tools import mempool_typed_phases_current_route_v2 as retained
from hia.tools.component_partition import flatten, select_cases, replace_cases

HISTORICAL_PREFIX = "hia.tests.test_mempool_typed_phases_v2.TypedPhasesNative."
CURRENT_PREFIX = "hia.tests.mempool_typed_phases_current_v3_cases.CurrentTypedPhasesNativeV3."
CONSUMER_METHODS = (
    "test_direct_and_selfhost_phases",
    "test_ordinary_cargo_public_api_and_lazy_callbacks",
    "test_source_and_profile_refusals",
)
MATRIX_PREFIX = "hia.tests.mempool_current_source_v3_cases.CurrentMempoolSourceV3."
MATRIX_METHODS = (
    "test_complete_original_cargo_feature_matrix",
    "test_historical_guards_and_current_negative_gates",
)
INTEGRITY_PREFIX = ("hia.tests.mempool_typed_phases_current_scope_v3_cases."
                    "CurrentTypedPhasesScopeTestsV3.")
INTEGRITY_METHODS = (
    "test_actual_complete_three_method_successor",
    "test_exact_finite_source_epoch_reconstruction",
    "test_exact_publication_and_original_guard_bodies_hold",
    "test_missing_assertions_methods_and_skip_injection_refuse",
    "test_original_or_observer_or_machine_mutation_refuses",
    "test_publication_source_roster_and_archive_mutations_refuse",
)
ROUTE_PREFIX = ("hia.tests.mempool_typed_phases_current_route_v3_cases."
                "CurrentTypedPhasesRouteTestsV3.")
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


def route_selected(suite, root):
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

OLD_TO_NEW = {
    "hia.tests.test_mempool_typed_phases_current_v2.CurrentTypedPhasesNativeV2.test_direct_and_selfhost_phases": "hia.tests.mempool_typed_phases_current_v3_cases.CurrentTypedPhasesNativeV3.test_direct_and_selfhost_phases",
    "hia.tests.test_mempool_typed_phases_current_v2.CurrentTypedPhasesNativeV2.test_ordinary_cargo_public_api_and_lazy_callbacks": "hia.tests.mempool_typed_phases_current_v3_cases.CurrentTypedPhasesNativeV3.test_ordinary_cargo_public_api_and_lazy_callbacks",
    "hia.tests.test_mempool_typed_phases_current_v2.CurrentTypedPhasesNativeV2.test_source_and_profile_refusals": "hia.tests.mempool_typed_phases_current_v3_cases.CurrentTypedPhasesNativeV3.test_source_and_profile_refusals",
    "hia.tests.test_mempool_current_source_v2.CurrentMempoolSource.test_complete_original_cargo_feature_matrix": "hia.tests.mempool_current_source_v3_cases.CurrentMempoolSourceV3.test_complete_original_cargo_feature_matrix",
    "hia.tests.test_mempool_current_source_v2.CurrentMempoolSource.test_historical_guards_and_current_negative_gates": "hia.tests.mempool_current_source_v3_cases.CurrentMempoolSourceV3.test_historical_guards_and_current_negative_gates",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_actual_complete_three_method_successor": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_actual_complete_three_method_successor",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_exact_finite_source_epoch_reconstruction": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_exact_finite_source_epoch_reconstruction",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_exact_publication_and_original_guard_bodies_hold": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_exact_publication_and_original_guard_bodies_hold",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_missing_assertions_methods_and_skip_injection_refuse": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_missing_assertions_methods_and_skip_injection_refuse",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_original_or_observer_or_machine_mutation_refuses": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_original_or_observer_or_machine_mutation_refuses",
    "hia.tests.test_mempool_typed_phases_current_scope_v2.CurrentTypedPhasesScopeTests.test_publication_source_roster_and_archive_mutations_refuse": "hia.tests.mempool_typed_phases_current_scope_v3_cases.CurrentTypedPhasesScopeTestsV3.test_publication_source_roster_and_archive_mutations_refuse",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_actual_current_roster_preserves_every_unrelated_case": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_actual_current_roster_preserves_every_unrelated_case",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_actual_full_discovery_matches_collector_denominator": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_actual_full_discovery_matches_collector_denominator",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_collector_and_runner_use_same_current_pipeline": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_collector_and_runner_use_same_current_pipeline",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_collector_refuses_duplicate_or_fabricated_real_ids": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_collector_refuses_duplicate_or_fabricated_real_ids",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_current_cases_preserve_mempool_partition_for_every_plan": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_current_cases_preserve_mempool_partition_for_every_plan",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_current_successor_preserves_all_original_methods_and_assertions": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_current_successor_preserves_all_original_methods_and_assertions",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_full_current_sources_select_without_native_or_cargo_probe": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_full_current_sources_select_without_native_or_cargo_probe",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_guarded_suite_lifecycle_survives_routing": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_guarded_suite_lifecycle_survives_routing",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_historical_selector_and_publication_restore_genuine_epoch": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_historical_selector_and_publication_restore_genuine_epoch",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_linked_hardlinked_and_mode_changed_sources_refuse": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_linked_hardlinked_and_mode_changed_sources_refuse",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_missing_duplicate_extra_and_masquerading_cases_refuse": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_missing_duplicate_extra_and_masquerading_cases_refuse",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_source_interval_change_refuses": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_source_interval_change_refuses",
    "hia.tests.test_mempool_typed_phases_current_route_v2.CurrentTypedPhasesRouteTests.test_unknown_mixed_and_incomplete_source_epochs_refuse": "hia.tests.mempool_typed_phases_current_route_v3_cases.CurrentTypedPhasesRouteTestsV3.test_unknown_mixed_and_incomplete_source_epochs_refuse"
}
NEW_TO_OLD = {new: old for old, new in OLD_TO_NEW.items()}


def historical_partition_identity(identifier):
    if identifier in NEW_TO_OLD:
        return NEW_TO_OLD[identifier]
    owned = tuple(prefix.rsplit(".", 2)[0] + "." for prefix in (
        CURRENT_PREFIX, MATRIX_PREFIX, INTEGRITY_PREFIX, ROUTE_PREFIX))
    scope.require(not identifier.startswith(owned), "Undeclared M05 v3 partition identity")
    return None


def route(suite, root):
    root = Path(root)
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    scope.require(all(type(name) is str for name in identifiers)
                  and len(identifiers) == len(set(identifiers)), "Duplicate or invalid M05 discovered identity")
    new_prefixes = tuple(prefix.rsplit(".", 2)[0] + "." for prefix in (
        CURRENT_PREFIX, MATRIX_PREFIX, INTEGRITY_PREFIX, ROUTE_PREFIX))
    old_prefixes = tuple(prefix.rsplit(".", 2)[0] + "." for prefix in (
        retained.CURRENT_PREFIX, retained.MATRIX_PREFIX, retained.INTEGRITY_PREFIX, retained.ROUTE_PREFIX))
    new_present = any(name.startswith(new_prefixes) for name in identifiers)
    old_present = any(name.startswith(old_prefixes) for name in identifiers)
    scope.require(not (new_present and old_present), "Mixed M05 v2/v3 execution identities")
    if not old_present:
        return route_selected(suite, root)
    related = {name for name in identifiers if name.startswith(retained.PREFIXES)}
    scope.require(related == retained.EXPECTED, "Complete historical/current M05 roster differs")
    for case in cases:
        if case.id() in retained.EXPECTED:
            actual = type(case).__module__ + "." + type(case).__qualname__ + "." + case._testMethodName
            scope.require(case.id() == actual, "M05 test identity differs from actual case")
    before = {name: scope.pin(root / name) for name in sorted(scope.CHANGED)}
    scope.require(all(value["mode"] == 0o644 for value in before.values()), "M05 selector source mode differs")
    observed = {name: value["sha256"] for name, value in before.items()}
    if observed in (retained.scope.CURRENT_SOURCE, retained.scope.HISTORICAL_SOURCE):
        result = retained.route(suite, root)
    else:
        scope.require(observed == scope.CURRENT_SOURCE, "Unreviewed or mixed M05 source epoch")
        replacements = {}
        for old, new in OLD_TO_NEW.items():
            module_name, class_name, method_name = new.rsplit(".", 2)
            module = importlib.import_module(module_name)
            scope.require(Path(module.__file__).resolve() == root / (module_name.replace(".", "/") + ".py"),
                          "M05 successor case imported from another source root")
            case = getattr(module, class_name)(method_name)
            actual = type(case).__module__ + "." + type(case).__qualname__ + "." + case._testMethodName
            scope.require(isinstance(case, unittest.TestCase) and case.id() == actual == new,
                          "M05 successor must be a genuine complete TestCase")
            replacements[old] = case
        mapped = replace_cases(suite, replacements)
        expected = [OLD_TO_NEW.get(name, name) for name in identifiers]
        scope.require([case.id() for case in flatten(mapped)] == expected,
                      "M05 finite case replacement changed unrelated order")
        result = route_selected(mapped, root)
    scope.unchanged(root, before)
    return result
