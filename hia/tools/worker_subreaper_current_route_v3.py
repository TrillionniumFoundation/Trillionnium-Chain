"""Select one complete Subreaper source epoch before formal partitioning."""
import re
from pathlib import Path

from hia.platform.worker_subreaper_consumer_v1 import provenance
from hia.platform.worker_subreaper_current_v3 import source_contract as source
from hia.tests import worker_subreaper_consumer_current_scope_v3 as scope
from hia.tools import worker_subreaper_current_route_v2 as retained
from hia.tools.component_partition import flatten, select_cases

HISTORICAL_PREFIX = "hia.tests.test_worker_subreaper_consumer.OrdinarySubreaperConsumerTests."
CURRENT_PREFIX = ("hia.tests.test_worker_subreaper_consumer_current_v3."
                  "CurrentOrdinarySubreaperConsumerTests.")
CONSUMER_METHODS = (
    "test_actual_candidate_and_full_image",
    "test_corrupt_complete_image_and_once_refused",
    "test_current_libc_and_loader_physical_identity_required",
    "test_incomplete_extra_and_reordered_source_roster_refused",
    "test_malformed_source_identity_refused",
    "test_original_install_and_deadline_bodies_retained",
    "test_public_reader_requires_actual_committed_sources",
    "test_real_git_oracle_ignores_inherited_redirects",
)
INTEGRITY_PREFIX = "hia.tests.test_worker_subreaper_current_v3.CurrentSubreaperTests."
INTEGRITY_METHODS = (
    "test_actual_current_source_relation_and_unmodified_donor",
    "test_actual_retained_archive_and_fixed_callback_admission",
    "test_ambiguous_selection_edits_are_refused",
    "test_changed_default_declaration_is_not_a_valid_comparison",
    "test_complete_transition_mutation_is_refused",
    "test_current_default_oracle_preserves_all_nine_declarations",
    "test_current_producer_roster_covers_own_source_and_tests",
    "test_noncanonical_paths_and_duplicate_fields_are_refused",
    "test_ordinary_selection_is_the_exact_finite_current_delta",
    "test_physical_source_interval_change_is_refused",
    "test_pidfd_archive_and_callback_mutations_are_refused",
    "test_public_reader_refuses_nonliteral_committed_heads",
    "test_real_git_objects_ignore_inherited_redirects",
    "test_runtime_scenario_omissions_duplicates_and_failure_are_refused",
    "test_transition_symlink_is_refused",
)
ROUTE_PREFIX = "hia.tests.test_worker_subreaper_current_route_v3.CurrentSubreaperRouteTests."
ROUTE_METHODS = (
    "test_actual_current_roster_preserves_every_unrelated_case",
    "test_actual_full_discovery_matches_collector_denominator",
    "test_collector_and_runner_use_same_current_pipeline",
    "test_collector_refuses_duplicate_or_fabricated_real_ids",
    "test_current_cases_preserve_worker_partition_for_every_plan",
    "test_current_successor_has_all_eight_original_controls",
    "test_current_successor_mutations_and_omissions_refuse",
    "test_full_current_sources_select_without_libc_probe",
    "test_guarded_suite_lifecycle_survives_routing",
    "test_historical_selector_reconstructs_genuine_original_epoch",
    "test_linked_hardlinked_and_mode_changed_sources_refuse",
    "test_missing_duplicate_extra_and_masquerading_cases_refuse",
    "test_unknown_mixed_and_incomplete_source_epochs_refuse",
)
HISTORICAL = frozenset(HISTORICAL_PREFIX + name for name in CONSUMER_METHODS)
CURRENT = frozenset(CURRENT_PREFIX + name for name in CONSUMER_METHODS)
INTEGRITY = frozenset(INTEGRITY_PREFIX + name for name in INTEGRITY_METHODS)
CONTROLS = frozenset(ROUTE_PREFIX + name for name in ROUTE_METHODS)
EPOCH_PREFIX = "hia.tests.test_worker_subreaper_current_epoch_v3.CurrentSubreaperEpochTests."
EPOCH_METHODS = (
    "test_actual_committed_registry_and_current_carrier_relation",
    "test_complete_retained_and_new_source_roster",
    "test_exact_bidirectional_registry_transition",
    "test_registry_transition_rejects_other_paths_and_extra_fields",
    "test_typed_registry_identity_rejects_boolean_and_noncanonical_values",
    "test_ambiguous_forward_and_inverse_registry_edits_refuse",
    "test_unbound_epoch_refuses_before_reading",
    "test_epoch_loader_rejects_noncanonical_and_duplicate_fields",
    "test_original_current_pidfd_reader_cannot_be_bypassed",
    "test_original_v2_guard_still_rejects_composed_registry",
    "test_original_native_publisher_qualifier_oracle_bytes_preserved",
)
EPOCH = frozenset(EPOCH_PREFIX + name for name in EPOCH_METHODS)
RETAINED = retained.CURRENT | retained.INTEGRITY | retained.CONTROLS
CURRENT_OMITTED = HISTORICAL | RETAINED
ACTIVE_CURRENT = CURRENT | INTEGRITY | CONTROLS | EPOCH
EXPECTED = HISTORICAL | RETAINED | ACTIVE_CURRENT
ALL_PREFIXES = (HISTORICAL_PREFIX, retained.CURRENT_PREFIX,
                retained.INTEGRITY_PREFIX, retained.ROUTE_PREFIX,
                CURRENT_PREFIX, INTEGRITY_PREFIX, ROUTE_PREFIX, EPOCH_PREFIX)
PREFIXES = tuple(prefix.rsplit(".", 2)[0] + "." for prefix in ALL_PREFIXES)
HISTORICAL_SOURCE = {
    "trillionnium/crates/trnm-worker-agent/Cargo.toml":
        "f32d4554ff9603b3ec4d529cdd7835022665b2cc57d405f0cce89a45bc3d017c",
    "trillionnium/crates/trnm-worker-agent/build.rs":
        "bfdf9d44caccd76c9b45ab6f1ec0f3d715e5a268ce75930c574c25bcceadd177",
    "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs":
        "2d50dc62ba0c96a70c2d53922b2e6b0dcf39edc681b180938f060ed59eef956a",
}


def current_sources(root=source.ROOT):
    return {name: rule["current_sha256"]
            for name, rule in source.load_contract(root)["transitions"].items()}


def classify(observed, current):
    for mapping in (observed, current):
        source.require(type(mapping) is dict and set(mapping) == source.CHANGED
                       and all(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value)
                               for value in mapping.values()),
                       "complete three-file Subreaper source epoch required")
    source.require(current != HISTORICAL_SOURCE, "distinct Subreaper source epochs required")
    if observed == current:
        return "current"
    if observed == HISTORICAL_SOURCE:
        return "historical"
    raise ValueError("Unreviewed or mixed Subreaper source epoch")


def selector(root=source.ROOT):
    root = Path(root)
    before = {name: provenance.pin(root / name) for name in sorted(source.CHANGED)}
    source.require(all(pin["mode"] == 0o644 for pin in before.values()),
                   "Subreaper source selection mode differs")
    epoch = classify({name: pin["sha256"] for name, pin in before.items()},
                     current_sources(root))
    source.unchanged(root, before)
    return epoch, before


def route(suite, root):
    cases = list(flatten(suite))
    identifiers = [case.id() for case in cases]
    source.require(all(type(name) is str for name in identifiers),
                   "invalid Subreaper discovered identity")
    source.require(len(identifiers) == len(set(identifiers)),
                   "duplicate Subreaper discovered identity")
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    source.require(actual == EXPECTED, "complete historical/current Subreaper roster differs")
    for case in cases:
        if case.id() in EXPECTED:
            genuine = (type(case).__module__ + "." + type(case).__qualname__
                       + "." + case._testMethodName)
            source.require(case.id() == genuine, "Subreaper test identity differs from actual case")
    scope.verify(root)
    epoch, before = selector(root)
    if epoch == "current":
        source.verify(root)
        omitted = CURRENT_OMITTED
    else:
        source.historical.verify(root)
        omitted = RETAINED | ACTIVE_CURRENT
    selected = [name for name in identifiers if name not in omitted]
    source.require(len(identifiers) - len(selected) == len(omitted),
                   "Subreaper route removed unrelated cases")
    result = select_cases(suite, selected)
    source.require([case.id() for case in flatten(result)] == selected
                   and result.countTestCases() == len(selected),
                   "Subreaper routed execution denominator differs")
    source.unchanged(root, before)
    return result
