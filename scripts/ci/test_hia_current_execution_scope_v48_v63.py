#!/usr/bin/env python3
"""Complete original V48 controls in a test-only two-leaf historical read view.

The five exact registry insertions recover the genuine ef8 Git blob. The exact
M14 Node manifest insertion recovers the genuine 76b1501 Git blob. All original
36 methods and their source remain unchanged. Only the 21 historical admission
methods receive those reads; the 15 production replay methods and the separate
current-input command keep the actual current source.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager, redirect_stderr
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import test_hia_current_execution_scope_v48 as original
import hia_current_execution_scope_current_v48_v63 as current
import hia_current_inputs_workflow_v48_v63 as routing

ROOT = Path(__file__).resolve().parents[2]
SELF = "scripts/ci/test_hia_current_execution_scope_v48_v63.py"
COMPONENTS = "hia/components.json"
BASE = "ef8b3d4c758e222b0cc156601f94078e5a90ef65"
BASE_TREE = "bf32eda9cc5a185c8bc6ba7a595b228594a102cf"
PREVIOUS_COMPONENTS = {"bytes": 1100655, "sha256": "94ea0e1014f4cdec35990087d0226b33bd14c74b6df5f756d6256b9070b48b8b"}
CURRENT_COMPONENTS = {"bytes": 1101573, "sha256": "817317cbc295f58f31d38ddd43e2f35bdc4c292b982a7958d30e094d47c11d68"}
NODE_MANIFEST = "trillionnium/crates/trnm-pon-node/Cargo.toml"
NODE_BASE = "76b1501f93ad219d105696b381bd338289f99e38"
NODE_BASE_TREE = "72d79157c5a88350d69bc604e54365dbc05919a7"
PREVIOUS_NODE = {"bytes": 5359, "sha256": "218c690ce4c93ae1e28fd1d97e1f069315540394a164cceadc26b53081f11ea3"}
CURRENT_NODE = {"bytes": 5530, "sha256": "cef1cf1a6b1b67b0f0ae5242518a7685f94dbd804859a880297acb035a20d361"}
ORIGINAL_PATH = "scripts/ci/test_hia_current_execution_scope_v48.py"
ORIGINAL_PIN = {"bytes": 45386, "sha256": "d5413f3e8bcec69c22a87d3f22fe226c0e3c80cfd3d5420e61b793a371595510"}
SCOPE_PATH = "scripts/ci/hia_current_execution_scope_v48.py"
SCOPE_PIN = {"bytes": 27624, "sha256": "bb073df83a4fa95f7627d9668a602612910fe31dcee0561e5ef069734f08e65c"}
LEGACY = original.scope
ORIGINAL_ORDINARY = LEGACY.ordinary
ORIGINAL_METHODS = [
    "CurrentLockSuccessorTests.test_actual_current_lock_recovers_both_exact_committed_predecessors",
    "CurrentLockSuccessorTests.test_changed_lock_cannot_be_admitted_by_a_coherently_rehashed_current_pin",
    "CurrentLockSuccessorTests.test_complete_prior_transition_is_immutable_and_cannot_select_current_execution",
    "CurrentLockSuccessorTests.test_capture_rechecks_lock_lineage_even_when_the_source_snapshot_matches_a_mutant",
    "CurrentLockSuccessorTests.test_workspace_and_node_manifests_recover_complete_original_bytes",
    "CurrentLockSuccessorTests.test_manifest_inverse_rejects_coherent_pin_changes_and_missing_insertions",
    "ActualSourceScope.test_actual_source_declares_all_four_common_components_without_qualification",
    "ActualSourceScope.test_cargo_authority_feature_axes_and_all_contexts_are_unchanged",
    "ActualSourceScope.test_every_previous_execution_authority_has_its_unchanged_bytes",
    "ActualSourceScope.test_v47_production_authority_and_every_historical_route_remain_exact",
    "ActualSourceScope.test_current_node_and_registry_authority_extends_but_does_not_relabel_v48",
    "ActualSourceScope.test_current_source_transition_refuses_unknown_or_unbound_authority",
    "ActualSourceScope.test_all_current_entrypoints_and_plain_profile_helpers_are_source_bound",
    "ActualSourceScope.test_retained_adapters_resolve_current_scope_api_and_keep_separate_success",
    "ActualSourceScope.test_incomplete_aliased_or_relabelled_routing_history_is_refused",
    "ActualSourceScope.test_retained_v45_authority_still_refuses_the_new_recovery_source",
    "ActualSourceScope.test_omitted_or_changed_source_cannot_be_relabelled_as_current",
    "ActualSourceScope.test_old_scope_missing_fields_and_boolean_coercions_are_refused",
    "ActualSourceScope.test_unfrozen_authority_and_changed_document_are_refused",
    "ActualSourceScope.test_all_common_recovery_checkpoint_readback_and_boundary_tests_remain_required",
    "ActualSourceScope.test_ignored_renamed_and_missing_real_test_declarations_are_refused",
    "RequiredCommonExecution.test_default_has_no_common_entries_and_each_selected_context_has_all_four",
    "RequiredCommonExecution.test_missing_or_partial_common_elf_readback_cannot_complete_any_native_context",
    "RequiredCommonExecution.test_component_success_needs_exact_current_schema_cases_and_true_interval_flags",
    "RequiredCommonExecution.test_join_rejects_old_v45_report_scope_status_and_overclaimed_flags",
    "RequiredCommonExecution.test_partial_and_context_observations_never_claim_full_scope",
    "RequiredCommonExecution.test_original_profiles_unfiltered_commands_and_dep_info_reader_remain_exact",
    "RecoveryDigestAdmission.test_partial_historical_and_overclaimed_component_metadata_is_refused",
    "RecoveryDigestAdmission.test_exact_role_case_counts_and_complete_source_maps_are_mandatory",
    "RecoveryDigestAdmission.test_build_and_machine_readback_cannot_be_relabelled_or_omitted",
    "RecoveryDigestAdmission.test_actual_boundary_execution_and_both_recovery_entries_are_mandatory",
    "RecoveryDigestAdmission.test_archive_cannot_omit_import_sources_or_repeat_refusal_controls",
    "RecoveryDigestAdmission.test_all_four_archive_artifacts_include_the_unmodified_receipt_bytes",
    "RecoveryCaseStreamReplay.test_all_3922_oracle_rows_are_replayed_without_claiming_execution",
    "RecoveryCaseStreamReplay.test_coherently_rehashed_wrong_digest_case_count_order_and_extent_are_refused",
    "RecoveryCaseStreamReplay.test_duplicate_fields_nonfinite_values_and_stale_raw_identities_are_refused"
]
PRIOR_HUNK = "    \"platform/node_init_schema_validation_v1/validate.hepta\": []\n".encode()
CURRENT_HUNK = "    \"platform/node_init_schema_validation_v1/validate.hepta\": [],\n    \"platform/oracle_id_callable_v1/entry.hepta\": [\n      {\n        \"source\": \"src/oracle/values.hepta\",\n        \"functions\": [\n          \"or_char_size\",\n          \"or_character\",\n          \"or_error_str\",\n          \"or_id\",\n          \"or_normalize\",\n          \"or_space\",\n          \"or_trim_end\",\n          \"or_trim_start\"\n        ]\n      },\n      {\n        \"source\": \"src/control_plane/core.hepta\",\n        \"functions\": [\n          \"cp_copy\",\n          \"cp_equal\",\n          \"cp_get\",\n          \"cp_put\",\n          \"cp_wout\"\n        ]\n      },\n      {\n        \"source\": \"src/codec/json_primitives.hepta\",\n        \"functions\": [\n          \"value_utf8\"\n        ]\n      }\n    ],\n    \"platform/oracle_policy_callable_v1/entry.hepta\": [],\n    \"platform/oracle_snapshot_guards_callable_v1/entry.hepta\": [],\n    \"platform/oracle_deviation_callable_v1/entry.hepta\": [],\n    \"platform/confirmation_query_v1/query.hepta\": []\n".encode()


def require(condition, message):
    if not condition:
        raise ValueError("V63 historical scope controls: " + message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_state(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink,
            info.st_size, info.st_mtime_ns, info.st_ctime_ns)


def read_regular(path):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path,
            "an exact canonical source file is required")
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and stat.S_IMODE(before.st_mode) == 0o644,
            "a single-link regular 0644 source file is required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed while opening")
        raw = stream.read()
        require(file_state(os.fstat(stream.fileno())) == file_state(before), "source changed while reading")
    require(file_state(path.lstat()) == file_state(before), "source changed after reading")
    return raw, file_state(before)


def project_current(raw):
    require(type(raw) is bytes and identity(raw) == CURRENT_COMPONENTS,
            "actual current registry bytes differ")
    require(raw.count(CURRENT_HUNK) == 1 and PRIOR_HUNK not in raw,
            "the exact five reviewed registry insertions differ")
    previous = raw.replace(CURRENT_HUNK, PRIOR_HUNK, 1)
    require(identity(previous) == PREVIOUS_COMPONENTS
            and previous.count(PRIOR_HUNK) == 1 and CURRENT_HUNK not in previous,
            "the complete previous registry bytes differ")
    require(previous.replace(PRIOR_HUNK, CURRENT_HUNK, 1) == raw,
            "the complete registry round trip differs")
    return previous


def git(*arguments):
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1",
               GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    return subprocess.run(["git", "--no-replace-objects", *arguments],
                          cwd=ROOT, env=env, capture_output=True, check=True,
                          timeout=60).stdout


def verify_previous_blob(raw, tree_record):
    require(type(raw) is bytes and identity(raw) == PREVIOUS_COMPONENTS,
            "genuine previous Git bytes differ")
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                      usedforsecurity=False).hexdigest()
    require(tree_record == ("100644 blob " + oid + "\t" + COMPONENTS).encode() + b"\0",
            "genuine previous Git path, object or mode differs")
    return oid


def verify_previous_node_blob(raw, tree_record):
    require(type(raw) is bytes and identity(raw) == PREVIOUS_NODE,
            "genuine previous Node manifest bytes differ")
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                      usedforsecurity=False).hexdigest()
    require(tree_record == ("100644 blob " + oid + "\t" + NODE_MANIFEST).encode() + b"\0",
            "genuine previous Node path, object or mode differs")
    return oid


def admission():
    require(ROOT.resolve(strict=True) == ROOT and
            git("rev-parse", "--show-toplevel").decode().strip() == str(ROOT),
            "the actual test source Git root differs")
    require(Path(original.__file__).resolve(strict=True) == ROOT / ORIGINAL_PATH
            and Path(LEGACY.__file__).resolve(strict=True) == ROOT / SCOPE_PATH
            and Path(current.__file__).resolve(strict=True) == ROOT / current.SELF
            and Path(routing.__file__).resolve(strict=True) == ROOT / routing.SELF,
            "an original or current test reader belongs to another checkout")
    frozen = {}
    for name, expected in ((ORIGINAL_PATH, ORIGINAL_PIN), (SCOPE_PATH, SCOPE_PIN)):
        raw, state = read_regular(ROOT / name)
        require(identity(raw) == expected, "a complete frozen test/reader source changed: " + name)
        frozen[name] = (raw, state)
    raw, state = read_regular(ROOT / COMPONENTS)
    previous = project_current(raw)
    require(git("rev-parse", BASE + "^{tree}").decode().strip() == BASE_TREE,
            "the genuine registry predecessor tree differs")
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    old = git("show", BASE + ":" + COMPONENTS)
    oid = verify_previous_blob(old, git("ls-tree", "-z", BASE, "--", COMPONENTS))
    require(old == previous, "the finite inverse differs from the genuine Git blob")
    require(routing.LEGACY_SCOPE_COMPONENTS == {
        "revision": BASE, "tree": BASE_TREE, "path": COMPONENTS, **PREVIOUS_COMPONENTS},
        "the exact historical test input is not in source preparation")
    node_raw, node_state = read_regular(ROOT / NODE_MANIFEST)
    require(identity(node_raw) == CURRENT_NODE, "actual current Node manifest bytes differ")
    node_previous = current.previous_node_manifest(node_raw)
    require(git("rev-parse", NODE_BASE + "^{tree}").decode().strip() == NODE_BASE_TREE,
            "the genuine Node predecessor tree differs")
    git("merge-base", "--is-ancestor", NODE_BASE, "HEAD")
    node_old = git("show", NODE_BASE + ":" + NODE_MANIFEST)
    node_oid = verify_previous_node_blob(node_old, git("ls-tree", "-z", NODE_BASE, "--", NODE_MANIFEST))
    require(node_old == node_previous, "the finite Node inverse differs from the genuine Git blob")
    require(routing.LEGACY_SCOPE_NODE == {
        "revision": NODE_BASE, "tree": NODE_BASE_TREE, "path": NODE_MANIFEST, **PREVIOUS_NODE},
        "the exact historical Node input is not in source preparation")
    current.verify_retained_reader(ROOT)
    return {"current": raw, "previous": old, "physical": state, "frozen": frozen,
            "node_current": node_raw, "node_previous": node_old, "node_physical": node_state,
            "node_git_blob": node_oid, "git_blob": oid, "git_head": git("rev-parse", "HEAD")}


def verify_interval(value):
    require(read_regular(ROOT / COMPONENTS) == (value["current"], value["physical"]),
            "actual current registry changed during the historical test view")
    require(read_regular(ROOT / NODE_MANIFEST) == (value["node_current"], value["node_physical"]),
            "actual current Node manifest changed during the historical test view")
    for name, before in value["frozen"].items():
        require(read_regular(ROOT / name) == before,
                "an unchanged original test source changed during execution")
    require(git("rev-parse", "HEAD") == value["git_head"], "actual test source Git head changed")


def select_view(value, base, relative):
    if relative == COMPONENTS:
        require(Path(base) == ROOT, "a foreign root cannot receive historical registry bytes")
        actual, state = read_regular(ROOT / COMPONENTS)
        require(actual == value["current"] and state == value["physical"],
                "current registry changed before its exact historical projection")
        return value["previous"]
    if relative == NODE_MANIFEST:
        require(Path(base) == ROOT, "a foreign root cannot receive historical Node manifest bytes")
        actual, state = read_regular(ROOT / NODE_MANIFEST)
        require(actual == value["node_current"] and state == value["node_physical"],
                "current Node manifest changed before its exact historical projection")
        return value["node_previous"]
    require((Path(base) / relative).resolve() not in {ROOT / COMPONENTS, ROOT / NODE_MANIFEST},
            "a source path alias cannot enter the historical test view")
    return ORIGINAL_ORDINARY(base, relative)


@contextmanager
def historical_test_view():
    require(LEGACY.ordinary is ORIGINAL_ORDINARY, "a foreign legacy source reader is already installed")
    value = admission()
    def selected(base, relative):
        return select_view(value, base, relative)
    try:
        with patch.object(LEGACY, "ordinary", selected):
            yield value
    finally:
        require(LEGACY.ordinary is ORIGINAL_ORDINARY, "the test-only source reader was not restored")
        verify_interval(value)


def flatten(suite):
    return [case for entry in suite
            for case in (flatten(entry) if isinstance(entry, unittest.TestSuite) else [entry])]


def test_ids(suite):
    return [case.id() for case in flatten(suite)]


def original_suite():
    require(identity(read_regular(ROOT / ORIGINAL_PATH)[0]) == ORIGINAL_PIN,
            "the complete original 36-method source changed")
    suite = unittest.TestLoader().loadTestsFromModule(original)
    ids = test_ids(suite)
    expected = ["test_hia_current_execution_scope_v48." + name for name in ORIGINAL_METHODS]
    require(len(ids) == 36 and sorted(ids) == sorted(expected) and len(set(ids)) == 36,
            "the complete original test roster is missing, duplicated or extended")
    return suite


class OriginalHistoricalSuite(unittest.TestSuite):
    def run(self, result, debug=False):
        with historical_test_view():
            return super().run(result, debug=debug)


class ActualProductionSuite(unittest.TestSuite):
    def run(self, result, debug=False):
        require(LEGACY.ordinary is ORIGINAL_ORDINARY,
                "production replay fixtures cannot use the historical test view")
        before = read_regular(ROOT / COMPONENTS)
        require(identity(before[0]) == CURRENT_COMPONENTS, "production registry bytes differ")
        try:
            return super().run(result, debug=debug)
        finally:
            require(LEGACY.ordinary is ORIGINAL_ORDINARY
                    and read_regular(ROOT / COMPONENTS) == before,
                    "production replay reader or actual registry changed")


def routed_original_suite():
    cases = flatten(original_suite())
    historical_classes = {"ActualSourceScope", "CurrentLockSuccessorTests"}
    historical = [case for case in cases if type(case).__name__ in historical_classes]
    production = [case for case in cases if type(case).__name__ not in historical_classes]
    require(len(historical) == 21 and len(production) == 15
            and cases == historical + production,
            "the exact historical-admission and production-replay method partition differs")
    return unittest.TestSuite([OriginalHistoricalSuite(historical),
                               ActualProductionSuite(production)])


class HistoricalViewControls(unittest.TestCase):
    def test_complete_two_leaf_inverse_equals_both_genuine_git_blobs(self):
        value = admission()
        self.assertEqual(project_current(value["current"]), value["previous"])
        self.assertEqual(identity(value["previous"]), PREVIOUS_COMPONENTS)
        self.assertEqual(current.previous_node_manifest(value["node_current"]), value["node_previous"])
        self.assertEqual(identity(value["node_previous"]), PREVIOUS_NODE)
        verify_interval(value)

    def test_missing_duplicate_unrelated_and_coherently_rehashed_current_changes_are_refused(self):
        raw = read_regular(ROOT / COMPONENTS)[0]
        mutants = (raw + b"\n", raw.replace(CURRENT_HUNK, PRIOR_HUNK, 1),
                   raw.replace(CURRENT_HUNK, CURRENT_HUNK * 2, 1),
                   raw.replace(b'"value_utf8"', b'"foreign_utf8"', 1),
                   raw[:-1])
        for index, mutant in enumerate(mutants):
            self.assertNotEqual(mutant, raw)
            with self.subTest(index=index), self.assertRaises(ValueError):
                project_current(mutant)
            with self.subTest(coherent_current_pin=index), \
                    patch.object(sys.modules[__name__], "CURRENT_COMPONENTS", identity(mutant)), \
                    self.assertRaises(ValueError):
                project_current(mutant)

    def test_changed_previous_bytes_git_mode_path_and_object_are_refused(self):
        value = admission()
        row = ("100644 blob " + value["git_blob"] + "\t" + COMPONENTS).encode() + b"\0"
        self.assertEqual(verify_previous_blob(value["previous"], row), value["git_blob"])
        for raw, tree in ((value["previous"] + b"\n", row),
                          (value["previous"], row.replace(b"100644", b"100755", 1)),
                          (value["previous"], row.replace(COMPONENTS.encode(), b"hia/foreign.json", 1)),
                          (value["previous"], row.replace(value["git_blob"].encode(), b"0" * 40, 1)),
                          (value["previous"], row + row)):
            with self.subTest(tree=tree[:100]), self.assertRaises(ValueError):
                verify_previous_blob(raw, tree)


    def test_symlink_hardlink_and_wrong_mode_test_inputs_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="v63-historical-source-refusals-") as directory:
            root = Path(directory).resolve()
            ordinary = root / "ordinary"
            ordinary.write_bytes(b"explicit inert source control\n")
            ordinary.chmod(0o644)
            self.assertEqual(read_regular(ordinary)[0], ordinary.read_bytes())
            symbolic = root / "symbolic"
            symbolic.symlink_to(ordinary)
            with self.assertRaises(ValueError):
                read_regular(symbolic)
            alias = root / "hardlink"
            os.link(ordinary, alias)
            for path in (ordinary, alias):
                with self.assertRaises(ValueError):
                    read_regular(path)
            alias.unlink()
            ordinary.chmod(0o600)
            with self.assertRaises(ValueError):
                read_regular(ordinary)

    def test_projection_refuses_foreign_root_alias_and_changed_current_physical_state(self):
        value = admission()
        with self.assertRaises(ValueError):
            select_view(value, ROOT.parent, COMPONENTS)
        for alias in ("./hia/components.json", "hia/../hia/components.json"):
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                select_view(value, ROOT, alias)
        with self.assertRaises(ValueError):
            select_view({**value, "physical": ()}, ROOT, COMPONENTS)
        name = "trillionnium/Cargo.lock"
        self.assertEqual(select_view(value, ROOT, name), ORIGINAL_ORDINARY(ROOT, name))

    def test_old_reader_is_restored_after_an_exception(self):
        with self.assertRaisesRegex(RuntimeError, "explicit test interruption"):
            with historical_test_view() as value:
                self.assertEqual(LEGACY.ordinary(ROOT, COMPONENTS), value["previous"])
                raise RuntimeError("explicit test interruption")
        self.assertIs(LEGACY.ordinary, ORIGINAL_ORDINARY)
        self.assertEqual(identity(LEGACY.ordinary(ROOT, COMPONENTS)), CURRENT_COMPONENTS)

    def test_current_production_capture_remains_v63_during_and_after_the_test_view(self):
        import test_hia_current_execution_scope_current_v48_v63 as current_controls
        before = current.capture(current_controls.source_fixture())
        with historical_test_view():
            self.assertEqual(current.capture(current_controls.source_fixture()), before)
            self.assertEqual(identity(current.ordinary(ROOT, COMPONENTS)), CURRENT_COMPONENTS)
        self.assertEqual(current.capture(current_controls.source_fixture()), before)
        self.assertEqual(before["schema"], current.SCHEMA)
        self.assertEqual(before["source_sha256"][COMPONENTS], CURRENT_COMPONENTS)
        self.assertIs(before["source_controls_are_native_qualification"], False)

    def test_all_original_methods_are_collected_without_a_filter(self):
        suite = original_suite()
        self.assertEqual(suite.countTestCases(), 36)
        self.assertEqual(len(test_ids(suite)), len(ORIGINAL_METHODS))
        self.assertEqual(test_ids(routed_original_suite()), test_ids(suite))
        with patch.object(sys.modules[__name__], "ORIGINAL_METHODS", ORIGINAL_METHODS[:-1]), \
                self.assertRaises(ValueError):
            original_suite()
        with patch.object(sys.modules[__name__], "ORIGINAL_METHODS", ORIGINAL_METHODS + [ORIGINAL_METHODS[0]]), \
                self.assertRaises(ValueError):
            original_suite()

    def test_all_original_historical_records_and_both_reviewed_git_blobs_are_required(self):
        rows = routing.historical_git_records()
        self.assertEqual(len(rows), 10)
        self.assertEqual([row["path"] for row in rows[:-2]],
                         [*routing.ORIGINAL_WORKFLOWS, *routing.PROGRAM_IDENTITIES])
        self.assertEqual(rows[-2], routing.LEGACY_SCOPE_COMPONENTS)
        self.assertEqual(rows[-2], {"revision": BASE, "tree": BASE_TREE,
                                   "path": COMPONENTS, **PREVIOUS_COMPONENTS})
        self.assertEqual(rows[-1], routing.LEGACY_SCOPE_NODE)
        self.assertEqual(rows[-1], {"revision": NODE_BASE, "tree": NODE_BASE_TREE,
                                   "path": NODE_MANIFEST, **PREVIOUS_NODE})

    def test_both_runtime_control_routes_keep_their_original_arguments_and_budgets(self):
        name = "scripts/ci/run_generation_current_consumers_v48.py"
        raw = read_regular(ROOT / name)[0]
        previous = routing.original_program(ROOT, name)
        self.assertEqual(routing.previous_program(raw, name), previous)
        self.assertEqual(routing.current_program(previous, name), raw)
        self.assertIn(b'("current-execution-scope-controls", "test_hia_current_execution_scope_v48_v63.py")', raw)
        self.assertIn(b'("current-input-scope-controls", "test_hia_current_execution_scope_current_v48_v63.py")', raw)
        self.assertIn(b'CI_ROOT / "test_hia_current_cargo_graph_v48_v63.py", "--metadata", "--result"', raw)
        for old, new in ((b"timeout=180", b"timeout=179"), (b"timeout=300", b"timeout=299"),
                         (b'"--metadata", "--result"', b'"--result"')):
            self.assertIn(old, raw)
            with self.subTest(token=old), self.assertRaises(ValueError):
                routing.previous_program(raw.replace(old, new, 1), name)

    def test_node_leaf_requires_genuine_git_bytes_and_refuses_aliases_or_changed_state(self):
        value = admission()
        row = ("100644 blob " + value["node_git_blob"] + "\t" + NODE_MANIFEST).encode() + b"\0"
        self.assertEqual(verify_previous_node_blob(value["node_previous"], row), value["node_git_blob"])
        for raw, record in ((value["node_previous"] + b"\n", row),
                            (value["node_previous"], row.replace(b"100644", b"100755", 1)),
                            (value["node_previous"], row.replace(NODE_MANIFEST.encode(), b"foreign", 1)),
                            (value["node_previous"], row + row)):
            with self.subTest(record=record[:100]), self.assertRaises(ValueError):
                verify_previous_node_blob(raw, record)
        with self.assertRaises(ValueError):
            select_view(value, ROOT.parent, NODE_MANIFEST)
        for alias in ("./" + NODE_MANIFEST, "trillionnium/../" + NODE_MANIFEST):
            with self.subTest(alias=alias), self.assertRaises(ValueError):
                select_view(value, ROOT, alias)
        with self.assertRaises(ValueError):
            select_view({**value, "node_physical": ()}, ROOT, NODE_MANIFEST)
        with historical_test_view():
            self.assertEqual(LEGACY.ordinary(ROOT, NODE_MANIFEST), value["node_previous"])
            self.assertEqual(current.ordinary(ROOT, NODE_MANIFEST), value["node_current"])
        verify_interval(value)

    def test_cli_cannot_select_only_a_subset_of_the_retained_tests(self):
        for args in (["ActualSourceScope"], ["-k", "current"], ["--failfast"]):
            with self.subTest(args=args), redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                arguments(args)


def build_suite():
    controls = unittest.TestLoader().loadTestsFromTestCase(HistoricalViewControls)
    return unittest.TestSuite([controls, routed_original_suite()])


def load_tests(loader, tests, pattern):
    return build_suite()


def arguments(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("-v", "--verbose", action="store_true")
    return parser.parse_args(argv)


def main():
    args = arguments()
    require(LEGACY.ordinary is ORIGINAL_ORDINARY, "the original reader was already replaced")
    result = unittest.TextTestRunner(verbosity=2 if args.verbose else 1).run(build_suite())
    expected = 36 + len(unittest.defaultTestLoader.getTestCaseNames(HistoricalViewControls))
    require(result.testsRun == expected and not result.skipped,
            "the complete retained and new refusal control roster did not execute")
    require(LEGACY.ordinary is ORIGINAL_ORDINARY, "the historical view escaped its test interval")
    print(json.dumps({"schema": "trnm.current-v48-v63.historical-scope-controls.v1",
                      "status": "PASS" if result.wasSuccessful() else "FAIL",
                      "tests_run": result.testsRun, "original_methods": 36,
                      "historical_admission_methods": 21,
                      "actual_current_production_replay_methods": 15,
                      "current_26_methods_remain_in_separate_original_command": True,
                      "test_only_inverse_paths": [COMPONENTS, NODE_MANIFEST],
                      "genuine_node_prior_commit": NODE_BASE,
                      "genuine_node_prior_tree": NODE_BASE_TREE,
                      "genuine_prior_commit": BASE, "genuine_prior_tree": BASE_TREE,
                      "original_test_source_unchanged": True,
                      "production_current_capture_schema": current.SCHEMA,
                      "historical_execution_qualifies_current": False,
                      "native_execution_qualified": False,
                      "whole_chain_native": False, "production_activation": False},
                     sort_keys=True))
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    raise SystemExit(main())
