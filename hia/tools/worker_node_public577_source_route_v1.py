"""Route only the original 50 Worker/Node cases across the exact public577 epoch."""
from __future__ import annotations

from contextlib import contextmanager
import importlib
from pathlib import Path
import stat
import unittest

from hia.platform.worker_proc_public577_source_v1 import source_history as history

SELF = "hia/tools/worker_node_public577_source_route_v1.py"
FAMILIES = (
    ("hia.tests.test_worker_proc_source_publication",
     "hia.tests.worker_proc_public577_source_scope_v1",
     "WorkerProcSourcePublication", (
         "test_exact_current_and_actual_parent_roundtrip",
         "test_unrelated_current_bytes_are_not_projected",
         "test_literal_offsets_and_hunk_roster_fail_closed",
         "test_unknown_inverse_and_duplicate_json_key_refused",
         "test_changed_contract_or_original_entrypoint_is_refused",
         "test_complete_current_eighteen_carrier_publication",
         "test_parent_physical_binding_roundtrip",
         "test_changed_native_archive_does_not_gain_admission",
         "test_native_outputs_cannot_become_source_inputs",
         "test_invalid_output_is_refused_before_any_producer",
     )),
    ("hia.tests.test_worker_proc_arm_source_publication",
     "hia.tests.worker_proc_arm_public577_source_scope_v1",
     "ArmCurrentPublication", (
         "test_canonical_source_names",
         "test_duplicate_json_keys_refuse_at_any_depth",
         "test_fresh_external_output_and_lexical_parent_refusal",
         "test_output_inside_source_and_symlink_parent_refuse",
         "test_source_hardlinks_and_symlinks_refuse",
         "test_exact_original_archive_and_co_mutation_refusal",
         "test_all_nine_fixed_archives_reject_co_mutated_baselines",
         "test_installation_failure_restores_complete_thirty_file_roster",
         "test_exact_hex_encoding_and_manifest_encoding_identity",
         "test_real_source_unions_reject_deleted_rows_and_regenerated_bindings",
         "test_exact_twenty_three_parent_inputs_leave_physical_thirty_unchanged",
         "test_retained_input_recovery_refuses_wrong_historical_generation",
         "test_retained_input_receipt_refuses_missing_and_nonwhitelisted_outputs",
         "test_partial_retained_recovery_cannot_admit_a_view_or_change_physical_outputs",
         "test_retained_recovery_refuses_changed_current_baseline_and_current_copy",
         "test_retained_recovery_refuses_changed_mode_and_co_mutated_git_blob_receipt",
         "test_current_source_union_still_requires_identity_successor_only_input",
         "test_final_validation_failure_rolls_back_all_thirty_outputs",
         "test_rollback_restores_other_outputs_after_deleted_replaced_or_chmod_conflict",
         "test_timeout_reaps_descendant_that_ignores_sigterm",
         "test_exact_nine_legacy_reports_and_nine_carriers_thirty_outputs",
         "test_fixed_snapshot_layout_roundtrip_and_all_payloads",
         "test_snapshot_layout_refuses_mutated_headers_padding_payload_and_extent",
         "test_real_command_retains_failure_streams",
         "test_real_owned_timeout_is_reaped_and_retained",
     )),
    ("hia.tests.test_node_integrated_publication_v3",
     "hia.tests.node_integrated_public577_source_scope_v1",
     "IntegratedPublicationV3", (
         "test_safe_binding_domain_matches_unchanged_historical_renderers",
         "test_exact_upstream_pipe_is_bound_and_old_guard_still_refuses",
         "test_partial_pipe_and_every_node_or_tcp_output_are_refused",
         "test_pipe_requires_all_original_dependencies_and_their_actual_identity",
         "test_forged_pipe_manifest_dependency_is_refused_with_updated_identity",
         "test_pipe_archive_and_binding_cannot_expand_the_admitted_edge",
         "test_pipe_source_interval_mutation_is_refused",
         "test_source_identity_and_path_shapes_remain_strict",
         "test_complete_parent_and_three_current_publication_unions",
         "test_actual_six_archives_bind_the_complete_current_source",
         "test_all_nine_arm_carriers_are_required",
         "test_generated_node_output_cannot_become_a_source",
         "test_children_publication_cannot_be_omitted_or_partial",
         "test_old_producers_and_transition_are_not_weakened",
         "test_output_refusal_precedes_native_execution",
     )),
)
ORIGINAL_FILES = {
    "hia/platform/worker_proc_source_v1/publish.py": {
        "bytes": 28075,
        "sha256": "11175778efda28393b5606933cad6c6d7babbbb9755735bfe2501ebbcddc9380"
    },
    "hia/platform/worker_proc_arm_source_v1/publish.py": {
        "bytes": 76533,
        "sha256": "ea6abdd8aeef2e48401ed66d1f174dd3799b0c628f30caa3f0340f5403285025"
    },
    "hia/platform/node_integrated_source_v3/publish.py": {
        "bytes": 15754,
        "sha256": "a293849dfa83de7a1bb6aaca82a4b1b7a2ee213b0671ebd7677ecc6ac0f87762"
    },
    "hia/tests/test_worker_proc_source_publication.py": {
        "bytes": 7037,
        "sha256": "25a9382a6c7656dbb9aa5272b78279fbbe185c704961fd01a2958dc413f33456"
    },
    "hia/tests/test_worker_proc_arm_source_publication.py": {
        "bytes": 28558,
        "sha256": "66cf23028fced56335d735dfa12aab3ec921cff1b7692ec9b605a97e1adf88cc"
    },
    "hia/tests/test_node_integrated_publication_v3.py": {
        "bytes": 12254,
        "sha256": "3335e67196a984fd4cffd816b542af2aff5e3f6b3486f594d21470d0170563ec"
    }
}
CURRENT_FILES = {
    "hia/platform/node_integrated_public577_source_v1/__init__.py": {
        "bytes": 81,
        "sha256": "fe6ac71bb11042387c63d5e0f983ce86ee02d41edf686ce51ac2183d83d1f21a"
    },
    "hia/platform/node_integrated_public577_source_v1/publish.py": {
        "bytes": 18632,
        "sha256": "5254220d1d2be3c640655344a3b7edfea5e0680ed5052be413717d30debc4fc2"
    },
    "hia/platform/registry_observed_outcome_epoch_v1/CONTRACT.md": {
        "bytes": 6679,
        "sha256": "77fd148f6bce05dceeed1ec02761660436e40e5b2942aee934764e4d297e2d45"
    },
    "hia/platform/registry_observed_outcome_epoch_v1/source-epoch.json": {
        "bytes": 3770,
        "sha256": "0a9f3bbc89f26a4b2bcd27a897bb1ab275b5b942e64c9ee2bc38a61a4636f721"
    },
    "hia/platform/registry_observed_outcome_epoch_v1/source_epoch.py": {
        "bytes": 21775,
        "sha256": "0d8d4c3f2930bfbb926ed7f9621b7147ec7860f3963232d738d389511cd0e2fb"
    },
    "hia/platform/registry_observed_outcome_epoch_v1/source_epoch_controls.py": {
        "bytes": 12433,
        "sha256": "82bb9aba1efe22891ae3a576e950d13999ba55498b08f6c56db5c9c3444c06e4"
    },
    "hia/platform/worker_proc_arm_public577_source_v1/__init__.py": {
        "bytes": 79,
        "sha256": "7fa81cca5c68253a073bf4c17f9bf64b761af74f7680e80099f0b56dd6d3fc27"
    },
    "hia/platform/worker_proc_arm_public577_source_v1/publish.py": {
        "bytes": 87939,
        "sha256": "30d8954763b71d4de81001488468761921558db21709575f5783b9b6487b7351"
    },
    "hia/platform/worker_proc_public577_source_v1/__init__.py": {
        "bytes": 86,
        "sha256": "2912fa4c8c2f8aaf4ef29419e92f74564ab53b49da74198c6eb39bb65896ba60"
    },
    "hia/platform/worker_proc_public577_source_v1/publish.py": {
        "bytes": 32168,
        "sha256": "a19ebd3e07f8bda0ef0bfdf1096d7653fc4ca6e2a2eb5d4cd5b63996e44c9ba4"
    },
    "hia/platform/worker_proc_public577_source_v1/registry_view.py": {
        "bytes": 33248,
        "sha256": "8bbe68b203df15a79e69df0b4b0f15deb87254b9a6b84ae82329288e15da6684"
    },
    "hia/platform/worker_proc_public577_source_v1/source-transition.json": {
        "bytes": 5547,
        "sha256": "ed1366a8c761eaac1300d12601774a3a2c609278146123c429c44a9f4ed75a89"
    },
    "hia/platform/worker_proc_public577_source_v1/source_history.py": {
        "bytes": 15592,
        "sha256": "4b31736a6f7b3c72a97e38f62fb23df8e39d124f470ec85e93f9dac8cc8b0e48"
    },
    "hia/tests/node_integrated_public577_source_scope_v1.py": {
        "bytes": 12980,
        "sha256": "b50e8e68a4aea2d005061ba95d7a850c3e2ae39646dc8bb6e575fbfb72b84860"
    },
    "hia/tests/worker_proc_arm_public577_source_scope_v1.py": {
        "bytes": 29090,
        "sha256": "655fd71b18d705b9362ead768ee8013d7a3f0cdd64802d796b3b57abb3e9ca3e"
    },
    "hia/tests/worker_proc_public577_source_scope_v1.py": {
        "bytes": 8193,
        "sha256": "75dc535cee2f2d503c1fcfa0c92cb87826c63587d886fc39824a416cdc60c5e8"
    }
}
ALIASES = {
    current + "." + class_name + "." + method:
        prior + "." + class_name + "." + method
    for prior, current, class_name, methods in FAMILIES for method in methods
}
HISTORICAL = frozenset(ALIASES.values())
CURRENT = frozenset(ALIASES)
PREFIXES = tuple(
    module + "." for prior, current, _, _ in FAMILIES
    for module in (prior, current)
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def historical_partition_identity(identifier):
    """Map only the exact fifty new identities to their original partitions."""
    return ALIASES.get(identifier)


def real_identifier(case):
    need(isinstance(case, unittest.TestCase), "An actual unittest case is required")
    method = getattr(case, "_testMethodName", None)
    need(type(method) is str and method.isidentifier()
         and callable(getattr(case, method, None)), "Invalid actual component test method")
    identifier = case.id()
    # Preserve the collector's legitimate class-level historical capsule identity.
    need(type(identifier) is str and identifier == type(case).id(case)
         and identifier.startswith(type(case).__module__ + "."),
         "Component identifier differs from actual TestCase")
    return identifier


@contextmanager
def source_epoch(root):
    root = history.canonical_root(root)
    need(Path(__file__).resolve(strict=True) == root / SELF,
         "Current Worker/Node route imported from another checkout")
    transition = history.document(root)
    context = history.git_context(root)
    names = tuple(sorted({SELF, *ORIGINAL_FILES, *CURRENT_FILES, *history.SOURCES, *history.PATHS}))
    before = {name: history.read_bound(root / name) for name in names}
    error = None
    try:
        for path, expected in {**ORIGINAL_FILES, **CURRENT_FILES}.items():
            raw, stamp = before[path]
            need(history.identity(raw) == expected and stat.S_IMODE(stamp[2]) == 0o644,
                 "Exact original/current route source differs: " + path)
        caller = {}
        for path in history.PATHS:
            raw, stamp = before[path]
            need(stat.S_IMODE(stamp[2]) == 0o644, "Caller source permission class differs")
            caller[path] = history.identity(raw)
        prior = {path: row["prior"] for path, row in transition["files"].items()}
        current = {path: row["current"] for path, row in transition["files"].items()}
        if caller == prior:
            history.git(root, "merge-base", "--is-ancestor", history.PREDECESSOR, "HEAD")
            need(history.git(root, "rev-parse", history.PREDECESSOR + "^{tree}").decode().strip()
                 == history.PREDECESSOR_TREE, "Genuine predecessor tree differs")
            need(all(history.git_file(root, history.PREDECESSOR, path)
                     == (before[path][0], 0o644) for path in history.PATHS),
                 "Historical route caller bytes differ from genuine e2ebe")
            old = history.children.contract(root)
            need(all(old["children"]["files"][path]["current"] == pin
                     for path, pin in prior.items()), "Historical route contract differs")
            yield "historical"
            return
        need(caller == current, "Unreviewed or mixed Worker/Node caller source epoch")
        value = history.contract(root)
        history.validate(value)
        need(value["public577"] == transition, "Current complete public577 contract differs")
        yield "public577"
    except BaseException as exc:
        error = exc
        raise
    finally:
        try:
            history.require_unchanged(root, before, context)
        except BaseException as interval_error:
            if error is None:
                raise
            error.add_note("Worker/Node route source interval also failed: " + repr(interval_error))


def route(suite, root):
    from hia.tools.component_partition import flatten, replace_cases

    need(len(HISTORICAL) == len(CURRENT) == 50
         and tuple(len(row[3]) for row in FAMILIES) == (10, 25, 15),
         "Exact original Worker/ARM/Node method denominator differs")
    cases = list(flatten(suite))
    identifiers = [real_identifier(case) for case in cases]
    need(len(identifiers) == len(set(identifiers)), "Duplicate discovered test identity")
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    need(actual == HISTORICAL,
         "Complete original 10/25/15 roster required before the current route")
    with source_epoch(root) as epoch:
        by_identifier = dict(zip(identifiers, cases))
        for prior, _, class_name, methods in FAMILIES:
            module = importlib.import_module(prior)
            path = Path(root) / (prior.replace(".", "/") + ".py")
            need(Path(module.__file__).resolve(strict=True) == path,
                 "Original source controls imported from another checkout")
            owner = getattr(module, class_name, None)
            need(all(type(by_identifier[prior + "." + class_name + "." + method]) is owner
                     for method in methods), "Original target test class differs")
        if epoch == "historical":
            return suite
        loaded = {}
        for prior, current, class_name, methods in FAMILIES:
            module = importlib.import_module(current)
            path = Path(root) / (current.replace(".", "/") + ".py")
            need(Path(module.__file__).resolve(strict=True) == path,
                 "Current source scope imported from another checkout")
            selected = list(flatten(unittest.defaultTestLoader.loadTestsFromModule(module)))
            known = [real_identifier(case) for case in selected]
            expected = {current + "." + class_name + "." + method for method in methods}
            need(len(known) == len(set(known)) and set(known) == expected
                 and all(type(case) is getattr(module, class_name, None) for case in selected),
                 "Complete exact current scope method roster differs")
            for case in selected:
                identifier = real_identifier(case)
                need(identifier not in loaded, "Duplicate current source scope method")
                loaded[identifier] = case
        need(set(loaded) == CURRENT, "Current source scopes do not cover all original methods")
        replacements = {old: loaded[new] for new, old in ALIASES.items()}
        return replace_cases(suite, replacements)
