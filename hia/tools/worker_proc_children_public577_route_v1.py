"""Route the exact sixteen children-history methods in a current source epoch.

The separate fifty-method Worker/ARM/Node route remains byte-for-byte unchanged.
This route uses its existing genuine source admission and adds one explicit,
non-discovered scope. Actual test identities remain those of that new scope.
"""
from __future__ import annotations

from contextlib import contextmanager
import importlib
from pathlib import Path
import stat
import unittest

from hia.platform.worker_proc_public577_source_v1 import source_history as history
from hia.tools import worker_node_public577_source_route_v1 as retained_route

SELF = "hia/tools/worker_proc_children_public577_route_v1.py"
PRIOR = "hia.tests.test_worker_proc_children_source_history"
CURRENT_MODULE = "hia.tests.worker_proc_children_public577_source_scope_v1"
CLASS = "WorkerProcChildrenSourceHistory"
SCOPE = CURRENT_MODULE.replace(".", "/") + ".py"
LOADED = Path(__file__).read_bytes()

METHODS = ('test_actual_two_stage_git_roundtrip_and_exact_hunk_rosters', 'test_unchanged_legacy_validator_still_refuses_physical_children', 'test_temporary_identity_view_keeps_physical_source_and_head_unchanged', 'test_unreviewed_current_owner_bytes_refuse', 'test_changed_contracts_validator_and_original_publishers_refuse', 'test_actual_predecessor_tree_and_ancestry_are_required', 'test_actual_intermediate_git_blobs_cannot_be_substituted', 'test_co_mutated_chain_or_reordered_stages_cannot_gain_admission', 'test_intermediate_source_and_unknown_paths_are_not_current_children', 'test_owner_mode_changes_and_linked_source_are_refused', 'test_physical_source_interval_change_is_refused', 'test_successor_proof_keeps_both_frozen_contracts_and_execution_scope', 'test_x64_new_namespace_preserves_original_identity_proof', 'test_x64_requires_both_ordinary_publications_before_original_production', 'test_each_arm_addition_set_preserves_all_original_roster_pins', 'test_arm_addition_contract_cannot_rebind_old_rosters')
FROZEN = {'hia/tests/test_worker_proc_children_source_history.py': {'bytes': 14086, 'sha256': '4d9a944c6c7e28e93b7432dff2e8f0cfa10e1b0290d29aa0f6e70f0f94f82b0e'}, 'hia/platform/worker_proc_children_source_v1/source_history.py': {'bytes': 9668, 'sha256': '6fc66f98f1977bb2123824936f3ca1e977f44de605d8814a386c4bc3079a6d0e'}, 'hia/platform/worker_proc_children_source_v1/arm-source-additions.json': {'bytes': 18106, 'sha256': 'dbf59d1416a57a60cd271e97042460251da9ed553fddba5feb5a4816aa6ad961'}, 'hia/platform/worker_proc_source_v1/publish.py': {'bytes': 28075, 'sha256': '11175778efda28393b5606933cad6c6d7babbbb9755735bfe2501ebbcddc9380'}, 'hia/platform/worker_proc_arm_source_v1/publish.py': {'bytes': 76533, 'sha256': 'ea6abdd8aeef2e48401ed66d1f174dd3799b0c628f30caa3f0340f5403285025'}, 'hia/platform/worker_registry_current_v1/source_history.py': {'bytes': 15447, 'sha256': 'a58e5ad8809fdc84b805b1be82536d088c89640cabfe7bb39f095025724eef3a'}, 'hia/platform/worker_registry_current_v1/source-transition-v2.json': {'bytes': 82170, 'sha256': 'a5cf3781e36643aeb97e007ebe5c4016fa93a34b3d68fb82ffab3b179587b18e'}, 'hia/tools/worker_node_public577_source_route_v1.py': {'bytes': 14786, 'sha256': '44634639430aaf4e890564b922ce6ef4ade6c5cd2136cfd36e6843385897a39a'}}
SCOPE_IDENTITY = {'bytes': 24961, 'sha256': '35ce16437d4f4548f7206f5ed54e9b0767cc8481b322513210de1316c493d711'}

ALIASES = {CURRENT_MODULE + "." + CLASS + "." + method:
           PRIOR + "." + CLASS + "." + method for method in METHODS}
HISTORICAL = frozenset(ALIASES.values())
CURRENT = frozenset(ALIASES)
PREFIXES = (PRIOR + ".", CURRENT_MODULE + ".")
MODULES = {
    "hia.platform.mempool_durable_node_v1.publish": "hia/platform/mempool_durable_node_v1/publish.py",
    "hia.platform.worker_proc_source_v1.publish": "hia/platform/worker_proc_source_v1/publish.py",
    "hia.platform.worker_proc_arm_source_v1.publish": "hia/platform/worker_proc_arm_source_v1/publish.py",
    "hia.platform.worker_registry_current_v1.source_history": "hia/platform/worker_registry_current_v1/source_history.py",
    "hia.platform.worker_proc_children_source_v1.source_history": "hia/platform/worker_proc_children_source_v1/source_history.py",
    CURRENT_MODULE: SCOPE,
}
OBSERVED = ("hia/tools/qualify.py", "hia/tools/component_partition.py")


def need(condition, message):
    if not condition:
        raise ValueError(message)


def historical_partition_identity(identifier):
    """Map exactly sixteen new identities to the original partition names."""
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
    """Keep the original public577 admission and every added input interval."""
    root = history.canonical_root(root)
    need(Path(__file__).resolve(strict=True) == root / SELF,
         "Children route imported from another checkout")
    with retained_route.source_epoch(root) as epoch:
        names = tuple(sorted({SELF, *FROZEN, SCOPE, *MODULES.values(), *OBSERVED}))
        before = {name: history.read_bound(root / name) for name in names}
        error = None
        try:
            need(before[SELF][0] == LOADED,
                 "Executing children route differs from complete physical bytes")
            for path, expected in {**FROZEN, SCOPE: SCOPE_IDENTITY}.items():
                raw, stamp = before[path]
                need(history.identity(raw) == expected and stat.S_IMODE(stamp[2]) == 0o644,
                     "Exact children scope or retained input differs: " + path)
            for module_name, path in MODULES.items():
                module = importlib.import_module(module_name)
                need(Path(module.__file__).resolve(strict=True) == root / path,
                     "Children control module imported from another checkout: " + module_name)
                need(not hasattr(module, "ROOT") or Path(module.ROOT) == root,
                     "Children control module has a different physical ROOT: " + module_name)
            yield epoch
        except BaseException as exc:
            error = exc
            raise
        finally:
            try:
                need(all(history.read_bound(root / path) == value
                         for path, value in before.items()),
                     "Complete additional children source interval changed")
            except BaseException as interval_error:
                if error is None:
                    raise
                error.add_note("children route final interval also failed: " + repr(interval_error))


def route(suite, root):
    from hia.tools.component_partition import flatten, replace_cases

    need(len(METHODS) == len(set(METHODS)) == len(HISTORICAL) == len(CURRENT) == 16,
         "Exact original children method denominator differs")
    cases = list(flatten(suite))
    identifiers = [real_identifier(case) for case in cases]
    need(len(identifiers) == len(set(identifiers)), "Duplicate discovered test identity")
    actual = {name for name in identifiers if name.startswith(PREFIXES)}
    need(actual == HISTORICAL, "Complete original sixteen children methods required")
    with source_epoch(root) as epoch:
        old_module = importlib.import_module(PRIOR)
        old_path = Path(root) / (PRIOR.replace(".", "/") + ".py")
        need(Path(old_module.__file__).resolve(strict=True) == old_path,
             "Original children controls imported from another checkout")
        owner = getattr(old_module, CLASS, None)
        by_identifier = dict(zip(identifiers, cases))
        need(all(type(by_identifier[PRIOR + "." + CLASS + "." + method]) is owner
                 for method in METHODS), "Original children test class differs")
        if epoch == "historical":
            return suite
        need(epoch == "public577", "Unknown children source epoch")
        import hia.tests.worker_proc_children_public577_source_scope_v1 as module
        need(Path(module.__file__).resolve(strict=True) == Path(root) / SCOPE,
             "Current children scope imported from another checkout")
        selected = list(flatten(unittest.defaultTestLoader.loadTestsFromModule(module)))
        known = [real_identifier(case) for case in selected]
        need(len(known) == len(set(known)) and set(known) == CURRENT
             and all(type(case) is getattr(module, CLASS, None) for case in selected),
             "Complete exact current children method roster differs")
        loaded = dict(zip(known, selected))
        return replace_cases(suite, {old: loaded[new] for new, old in ALIASES.items()})
