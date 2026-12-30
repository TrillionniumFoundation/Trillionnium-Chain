"""Finite refusal controls for the explicit current Node snapshot controller."""
from __future__ import annotations
import copy
import dis
from contextlib import contextmanager
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from hia.platform.node_main_snapshot_v1 import qualification_controller as current



def main_record_fixture(history, roots, head="a" * 40, suffix="aaaaaaaa",
                        current_name="declared.rs"):
    """Typed protocol data only; no checkout, admission or process is represented as executed."""
    empty = history.identity(b"")
    source = {"fixture/predecessor-source.py":
              {"bytes": 3, "sha256": "4" * 64, "mode": 0o644}}
    legacy_transition = json.loads(
        (Path(history.__file__).resolve().parents[3] / history.OLD_TRANSITION).read_bytes())
    legacy_execution = {
        "argv": ["/usr/bin/python3", "-I", "-B", "-S", "-X",
                 "pycache_prefix=/tmp/trnm-combined-history-pycache-" + suffix,
                 "-c", "typed legacy protocol fixture; never executed",
                 roots["D"], history.ANCHORS["D"]["commit"],
                 *(roots[role] for role in history.HISTORICAL_ORDER)],
        "cwd": roots["D"], "returncode": 0,
        "stdout": {"bytes": 7, "sha256": "1" * 64}, "stderr": dict(empty),
        "native_execution_repeated": False,
        "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                                   "empty_after": True, "removed_after": True}}
    legacy_actual = {
        "schema": history.LEGACY_CHECK_SCHEMA, "root": roots["predecessor"],
        "expected_head": history.PREDECESSOR["commit"],
        "source_tree": history.PREDECESSOR["tree"],
        "transition_identity": copy.deepcopy(history.LEGACY_TRANSITION["identity"]),
        "transition": legacy_transition,
        "committed_source_verified": True, "all_four_source_ancestors_verified": True,
        "file_projection_performed": False, "current_sources": copy.deepcopy(source),
        "historical_executions": [copy.deepcopy(legacy_execution), copy.deepcopy(legacy_execution)]}
    legacy_record = {
        "view": {"schema": history.LEGACY_VIEW_SCHEMA,
                 "source_contract": history.legacy_contract_binding(legacy_actual),
                 "historical_root": roots["baseline"], "file_projection_performed": False},
        "actual_source_contract_observation": legacy_actual}
    execution = {
        "argv": ["/usr/bin/python3", "-I", "-B", "-S", "-X",
                 "pycache_prefix=/tmp/trnm-main-predecessor-pycache-" + suffix,
                 "-c", history.PREDECESSOR_PROGRAM, roots["predecessor"],
                 history.PREDECESSOR["commit"],
                 *(roots[role] for role in history.HISTORICAL_ORDER),
                 *(roots[role] for role in history.ORIGINAL_ROLE_ORDER)],
        "cwd": roots["predecessor"], "returncode": 0,
        "stdout": history.identity(history.encoded(legacy_record)), "stderr": dict(empty),
        "native_execution_repeated": False,
        "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                                   "empty_after": True, "removed_after": True}}
    actual = {
        "schema": history.CHECK_SCHEMA, "root": roots["current"],
        "roots": dict(roots), "expected_head": head, "source_tree": "b" * 40,
        "transition_identity": copy.deepcopy(history.CONTRACT_IDENTITY),
        "committed_source_verified": True, "all_four_source_ancestors_verified": True,
        "genuine_predecessor_verified": True, "actual_main_ancestor_verified": True,
        "genuine_task_directory_ancestor_verified": True,
        "exact_main_evidence_pin_count": 208, "file_projection_performed": False,
        "predecessor_sources": copy.deepcopy(source),
        "predecessor_source_states": {
            name: [1, 2, 33188, 1, 1000, 1000, row["bytes"], 123, 124]
            for name, row in source.items()},
        "genuine_predecessor_observations": [copy.deepcopy(legacy_record), copy.deepcopy(legacy_record)],
        "genuine_predecessor_source_contract": copy.deepcopy(legacy_record["view"]["source_contract"]),
        "historical_executions": [copy.deepcopy(execution), copy.deepcopy(execution)],
        "current_sources": {current_name: {"bytes": 3, "sha256": "4" * 64,
            "mode": 0o644, "state": {"inode": 101, "ctime_ns": 202}}},
        "historical_physical_fixture": {"inode": 1, "mtime_ns": 123, "ctime_ns": 124}}
    return {"view": {"schema": history.VIEW_SCHEMA,
                     "source_contract": history.contract_binding(actual),
                     "historical_root": roots["baseline"], "file_projection_performed": False},
            "actual_source_contract_observation": actual}


class CurrentNodeControllerTests(unittest.TestCase):
    def test_immutable_git_readers_ignore_real_tree_and_blob_replacements(self):
        import subprocess
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            environment = {name: value for name, value in os.environ.items()
                           if not name.startswith("GIT_")}
            subprocess.run(["git", "--no-optional-locks", "init", "--bare", "--quiet",
                            "--object-format=sha1", str(root)], env=environment,
                           check=True, capture_output=True, timeout=30)

            def git(*arguments, input=None):
                return subprocess.run(["git", "--no-optional-locks", *arguments],
                                      cwd=root, env=environment, input=input, check=True,
                                      capture_output=True, timeout=30).stdout

            original = b"original committed Node source\n"
            changed = b"substituted Node source\n"
            original_blob = git("hash-object", "-w", "--stdin", input=original).strip()
            replacement_blob = git("hash-object", "-w", "--stdin", input=changed).strip()
            original_tree = git("mktree", input=b"100644 blob " + original_blob + b"\tsource.rs\n").strip()
            replacement_tree = git("mktree", input=b"100644 blob " + replacement_blob + b"\tsource.rs\n").strip()
            parent_tree = git("mktree", input=b"040000 tree " + original_tree + b"\tnested\n").strip().decode()
            expected = git("ls-tree", "-r", "-z", parent_tree)
            parent_bytes = git("cat-file", "tree", parent_tree)
            git("replace", original_tree.decode(), replacement_tree.decode())
            git("replace", original_blob.decode(), replacement_blob.decode())
            self.assertNotEqual(git("ls-tree", "-r", "-z", parent_tree), expected)
            self.assertEqual(git("cat-file", "tree", parent_tree), parent_bytes)
            self.assertEqual(git("cat-file", "blob", original_blob.decode()), changed)
            with patch.dict(os.environ, {"GIT_NO_REPLACE_OBJECTS": "0"}):
                self.assertEqual(current.git_environment()["GIT_NO_REPLACE_OBJECTS"], "1")
                self.assertEqual(current.git_read(root, ["ls-tree", "-r", "-z", parent_tree]), expected)
                with current.git_blobs(root) as blob:
                    self.assertEqual(blob(original_blob.decode()), original)
            self.assertEqual(git("rev-parse", "refs/replace/" + original_tree.decode()).strip(),
                             replacement_tree)
            self.assertEqual(git("rev-parse", "refs/replace/" + original_blob.decode()).strip(),
                             replacement_blob)

    def test_original_core_is_complete_private_and_keeps_44_plus_20_commands(self):
        before_path = list(sys.path)
        missing = object()
        before = {name: sys.modules.get(name, missing) for name in current.CORE_MODULES}
        with current.product_core() as modules:
            self.assertEqual(len(modules), 20)
            self.assertEqual(len(modules["qualify"].BINDING_TEST_NAMES), 52)
            self.assertEqual(modules["qualification_common"].BASE_COMMIT, "4fa93f305488edd3adb7192d3d4683c93f53e6af")
            _, flags, tcp = current.retained_product_helpers(modules)
            report = {}
            flags(report)
            self.assertEqual((report["original_command_count"], report["additional_command_count"],
                              report["total_command_count"], report["full_archive_members_verified"]), (44, 20, 64, 49))
            self.assertFalse(report["whole_node_qualified"])
            self.assertIn("additional TCP command roster differs", tcp.__code__.co_consts)
            self.assertEqual(len(modules["qualify"].TCP_BEHAVIOR_TESTS), 8)
        self.assertEqual(sys.path, before_path)
        self.assertTrue(all(sys.modules.get(name, missing) is value for name, value in before.items()))

    def test_changed_complete_original_module_is_refused_before_import(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name in current.CORE_MODULES:
                target = root / current.CORE_PREFIX / (name + ".py")
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(current.ROOT / current.CORE_PREFIX / (name + ".py"), target)
            path = root / current.CORE_PREFIX / "qualify.py"
            raw = path.read_bytes()
            for changed in (raw + b"\n", raw.replace(b'len(commands.records) == 44', b'len(commands.records) >= 1')):
                with self.subTest(changed_bytes=len(changed)):
                    path.write_bytes(changed)
                    with self.assertRaisesRegex(ValueError, "retained product source differs: qualify"):
                        with current.product_core(root):
                            self.fail("changed product code was imported")

    def test_every_original_command_is_required_once_in_original_order(self):
        labels = current.original_roster()
        self.assertEqual(labels[:6], ["before-git-head", "before-git-index", "before-git-tracked-status",
                         "original-project-preflight", "rustc-version", "versioned-binding-regressions"])
        self.assertEqual(labels[-3:], ["after-git-head", "after-git-index", "after-git-tracked-status"])
        self.assertEqual(sum("-unit-test-" in label for label in labels), 8)
        self.assertEqual(sum(label.startswith("cli-") for label in labels), 8)
        rows = [{"label": label} for label in labels]
        current.require_original_records(rows)
        for index in range(44):
            with self.subTest(omitted=labels[index]):
                with self.assertRaisesRegex(ValueError, "complete ordered original 44-command roster differs"):
                    current.require_original_records(rows[:index] + rows[index + 1:])
        for changed in (rows + [rows[0]], rows[::-1], [rows[1], rows[0], *rows[2:]]):
            with self.assertRaises(ValueError):
                current.require_original_records(changed)

    def test_tcp_successor_changes_only_source_admission_and_report_label(self):
        parent = {"commit": "a" * 40, "tree": "b" * 40}
        admission = {"schema": current.ADMISSION_SCHEMA, "status": "SOURCE_ADMITTED_NOT_QUALIFIED",
                     "worktree": str(current.ROOT), "actual_git_parent": parent}
        with current.product_core() as modules, patch.object(current, "current_parent", return_value=parent):
            audit, path, raw = current.selection_auditor(current.ROOT, admission, modules)
            original = {"__file__": str(path)}
            exec(compile(raw, str(path), "exec"), original)
            replacements = {
                "trnm.fixed4fa.combined-source-admission.v1": current.ADMISSION_SCHEMA,
                "A genuine fixed4fa combined source admission is required; component evidence is insufficient":
                    "An exact current snapshot admission is required; component evidence is insufficient",
                "trnm.fixed4fa.final-node-tcp-selection.v1": "trnm.node-current-snapshot.final-tcp-selection.v1",
            }
            for name in ("_fresh_bundle", "audit_node_mode"):
                # Compare both exact functions compiled in the same context.
                # Python 3.14 optimizes a whole-module import call differently.
                unchanged = current.transformed_function(raw, name, (), original)
                before, after = unchanged.__code__, getattr(audit, name).__code__
                self.assertEqual(before.co_code, after.co_code)
                self.assertEqual(before.co_names, after.co_names)
                self.assertEqual(before.co_varnames, after.co_varnames)
                self.assertEqual([replacements.get(item, item) for item in before.co_consts if isinstance(item, str)],
                                 [item for item in after.co_consts if isinstance(item, str)])
            self.assertEqual(audit._fresh_bundle.__globals__["ACTUAL_PARENT"], parent)
            self.assertEqual(original["ACTUAL_PARENT"]["commit"], "4fa93f305488edd3adb7192d3d4683c93f53e6af")
            self.assertIn(current.ADMISSION_SCHEMA, audit._fresh_bundle.__code__.co_consts)
            self.assertNotIn("trnm.fixed4fa.combined-source-admission.v1", audit._fresh_bundle.__code__.co_consts)
            for malformed in ({}, {"schema": "trnm.final-product-selection.native-inputs.v1", "component": "tcp_frame"}):
                with self.assertRaises(ValueError):
                    audit._fresh_bundle(audit.Reader(), current.ROOT, malformed, "tcp_frame")
            for field, value in (("schema", "trnm.fixed4fa.combined-source-admission.v1"),
                                 ("status", "PASS"), ("actual_git_parent", original["ACTUAL_PARENT"])):
                with self.assertRaisesRegex(ValueError, "actual current source admission"):
                    current.selection_auditor(current.ROOT, dict(admission, **{field: value}), modules)

    def test_function_successor_requires_one_exact_reversible_boundary(self):
        raw = b'def sample():\n    return "old"\n'
        fn = current.transformed_function(raw, "sample", (('"old"', '"new"'),), {"__file__": __file__})
        self.assertEqual(fn(), "new")
        for changed in (b'def sample():\n    return "other"\n', b'def sample():\n    return "old", "old"\n',
                        b'def sample():\n    return "old", "new"\n'):
            with self.assertRaisesRegex(ValueError, "successor boundary differs"):
                current.transformed_function(changed, "sample", (('"old"', '"new"'),), {"__file__": __file__})

    def test_complete_inverse_covers_bytes_modes_absence_and_empty_files(self):
        cases = ((b"prefix-new-suffix", 0o600, b"prefix-old-suffix", 0o644),
                 (None, None, b"historical only", 0o755), (b"new only", 0o644, None, None),
                 (b"", 0o600, b"", 0o644), (None, None, b"", 0o644),
                 (b"\x00\xffunchanged", 0o644, b"\x00\xffunchanged", 0o644))
        for before, before_mode, after, after_mode in cases:
            with self.subTest(before=before, after=after):
                row = current.inverse_row(before, before_mode, after, after_mode)
                self.assertEqual(current.apply_inverse(before, before_mode, row), (after, after_mode))
                self.assertEqual(current.apply_inverse(after, after_mode, row, reverse=True), (before, before_mode))
                for changed, changed_mode, proof in (((before or b"") + b"changed", before_mode or 0o600, row),
                        (before, before_mode, dict(row, extra="unbound")),
                        (before, before_mode, dict(row, prefix=10 ** 9))):
                    with self.assertRaises(ValueError):
                        current.apply_inverse(changed, changed_mode, proof)

    @contextmanager
    def small_retained_view(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory).resolve()
            root = base / "current"
            root.mkdir()
            (root / "old.py").write_bytes(b"complete current caller\n")
            (root / "old.py").chmod(0o600)
            (root / "new.py").write_bytes(b"new current helper\n")
            blobs = {"old.py": b"complete historical caller\n", "removed.py": b"old removed file\n"}
            by_oid, roster = {}, {}
            for name, raw in blobs.items():
                oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
                by_oid[oid] = raw
                roster[name] = {"mode": 0o644, "git_blob": oid}
            @contextmanager
            def reader(_root):
                yield by_oid.__getitem__
            with patch.object(current, "historical_roster", return_value=roster), patch.object(current, "git_blobs", reader):
                ref = current.make_retained_view(root, base / "proof", ("old.py", "new.py"))
                proof = current.verify_retained_view(root, ref)
                yield root, Path(proof["view"]), ref, proof

    def test_historical_view_is_complete_reversible_and_never_fabricates_head(self):
        with self.small_retained_view() as (root, view, ref, proof):
            self.assertEqual((view / "old.py").read_bytes(), b"complete historical caller\n")
            self.assertEqual((root / "old.py").read_bytes(), b"complete current caller\n")
            self.assertEqual((view / "old.py").stat().st_mode & 0o777, 0o644)
            self.assertEqual((root / "old.py").stat().st_mode & 0o777, 0o600)
            self.assertFalse((view / "new.py").exists())
            self.assertFalse((view / ".git").exists())
            self.assertTrue(proof["source_only"])
            self.assertFalse(proof["current_product_execution"])
            self.assertFalse(proof["view_used_as_current_head"])
            self.assertEqual(set(proof["transitions"]), {"old.py", "new.py", "removed.py"})
            current.verify_retained_view(root, ref)

    def test_historical_view_refuses_changed_file_mode_unbound_file_or_directory_alias(self):
        mutations = (lambda root, view: (view / "old.py").write_bytes(b"wrong historical bytes"),
                     lambda root, view: (view / "old.py").chmod(0o600),
                     lambda root, view: (root / "old.py").write_bytes(b"changed current caller"),
                     lambda root, view: (view / "extra.py").write_bytes(b"not bound"),
                     lambda root, view: (view / "alias").symlink_to(root, target_is_directory=True),
                     lambda root, view: (view / ".git").symlink_to(root / "missing"))
        for index, mutate in enumerate(mutations):
            with self.subTest(mutation=index), self.small_retained_view() as (root, view, ref, _):
                mutate(root, view)
                with self.assertRaises(ValueError):
                    current.verify_retained_view(root, ref)

    def test_historical_proof_refuses_role_unknown_field_and_stale_reference(self):
        for change in ({"current_product_execution": True}, {"view_used_as_current_head": True},
                       {"historical_commit": "f" * 40}, {"extra": "unbound"}):
            with self.subTest(change=change), self.small_retained_view() as (root, _, ref, proof):
                path = Path(ref["path"])
                path.write_bytes(gzip.compress(current.encoded(dict(proof, **change)), mtime=0))
                with self.assertRaises(ValueError):
                    current.verify_retained_view(root, ref)
                with self.assertRaises(ValueError):
                    current.verify_retained_view(root, current.reference(path)[0])

    def metadata(self, common, mode="default"):
        node = {"id": "node", "name": "trnm-pon-node", "source": None, "targets": [],
                "manifest_path": str(current.ROOT / common.NODE / "Cargo.toml")}
        packages = [node]
        resolved = [{"id": "node", "features": ["default"], "deps": []}]
        for index, path in enumerate(current.CURRENT_BUILD_HELPERS):
            name = Path(path).parent.name
            key = "build-" + str(index)
            packages.append({"id": key, "name": name, "source": None,
                             "manifest_path": str(current.ROOT / Path(path).parent / "Cargo.toml"),
                             "targets": [{"kind": ["custom-build"], "src_path": str(current.ROOT / path)}]})
            resolved.append({"id": key, "features": ["default"], "deps": []})
            resolved[0]["deps"].append({"pkg": key, "dep_kinds": [{"kind": None}]})
        if mode == "selected":
            resolved[0]["features"] += [common.FEATURE, common.TCP_FEATURE]
            boundary = next(row["id"] for row in packages if row["name"] == "trnm-sqlite-io-boundary")
            next(row for row in resolved if row["id"] == boundary)["features"] += [common.FEATURE, common.TCP_FEATURE]
        return {"packages": packages, "resolve": {"nodes": resolved}}

    def test_current_graph_admits_only_the_four_reviewed_build_owners(self):
        with current.product_core() as modules:
            common = modules["qualification_common"]
            original = set(common.ALLOWED_BUILD_SCRIPTS)
            for mode in ("default", "selected"):
                self.assertEqual(len(current.current_metadata_contract(common, current.ROOT,
                                  self.metadata(common, mode), mode)["reachable_package_ids"]), 5)
            self.assertEqual(common.ALLOWED_BUILD_SCRIPTS, original)
            data = self.metadata(common)
            with self.assertRaisesRegex(ValueError, "unreviewed Cargo build helper"):
                common.metadata_contract(current.ROOT, data, "default")
            changed = copy.deepcopy(data)
            changed["packages"][1]["targets"][0]["src_path"] = str(current.ROOT / "unreviewed/build.rs")
            with self.assertRaisesRegex(ValueError, "unreviewed Cargo build helper"):
                current.current_metadata_contract(common, current.ROOT, changed, "default")
            changed = copy.deepcopy(data)
            changed["packages"][1]["targets"] = []
            with self.assertRaisesRegex(ValueError, "current reachable build-helper roster differs"):
                current.current_metadata_contract(common, current.ROOT, changed, "default")
            changed = copy.deepcopy(data)
            changed["resolve"]["nodes"][1]["features"].append("unrelated-native")
            with self.assertRaisesRegex(ValueError, "unrelated current native build feature became active"):
                current.current_metadata_contract(common, current.ROOT, changed, "default")

    def test_external_references_refuse_links_extent_changes_and_extra_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            path = root / "input"
            path.write_bytes(b"exact original bytes")
            ref = current.reference(path)[0]
            self.assertEqual(current.read_reference(ref), b"exact original bytes")
            with self.assertRaises(ValueError):
                current.read_reference(dict(ref, extra=True))
            path.write_bytes(b"different original bytes")
            with self.assertRaises(ValueError):
                current.read_reference(ref)
            alias = root / "alias"
            alias.symlink_to(path)
            with self.assertRaises(ValueError):
                current.reference(alias)
            alias.unlink()
            os.link(path, alias)
            with self.assertRaises(ValueError):
                current.reference(path)

    def test_current_admission_rejects_historical_namespace_before_product_execution(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory).resolve() / "admission.json"
            for record in ({"schema": "trnm.fixed4fa.combined-source-admission.v1", "status": "PASS"},
                           {"schema": current.ADMISSION_SCHEMA, "status": "SOURCE_ADMITTED_NOT_QUALIFIED"}):
                path.write_bytes(current.encoded(record))
                with self.assertRaisesRegex(ValueError, "exact current source admission and bounded roles required"):
                    current.validate_admission(current.ROOT, current.reference(path)[0], {})


class MergedNodeControllerControls(unittest.TestCase):
    """Data and source-protocol refusals; no native or ordinary execution claim."""

    def current_result(self):
        verified = {"sources": {"declared.py": {"bytes": 7, "sha256": "1" * 64}},
                    "source_modes": {"declared.py": 0o644},
                    "outputs": {"native/file-" + str(i): {"bytes": 20 + i, "sha256": "2" * 64}
                                for i in range(18)},
                    "native_archive_count": 6, "native_member_count": 49, "file_count": 18}
        result = {
            "schema": "trnm.worker-followup-main-profile-node.publication.v1",
            "status": "SIX_GENUINE_C1_ARCHIVES_CURRENT_FOUR_FOLLOWUPS_PROFILE_SOURCES_BOUND",
            "installed": False, "ordinary_node_execution_claimed": False, "whole_node_qualified": False,
            "whole_chain_native": False, "production_activation": False,
            "current_native_emission_claimed": False, "native_archive_count": 6,
            "native_member_count": 49, "complete_file_count": 18, "source_count": 1,
            "source_map": {"declared.py": {**verified["sources"]["declared.py"], "mode": 0o644}},
            "files": copy.deepcopy(verified["outputs"]), "source_interval_unchanged": True,
            "baseline_interval_unchanged": True, "committed_sources_verified": True,
            "committed_outputs_verified": False, "genuine_c1_native_production": {},
            "command": {}, "actual_native_metadata_retained_external": True,
            "published_native_manifest_origin": "actual committed C1",
            "source_epoch": copy.deepcopy(current.merged.core.history.CONTRACT_IDENTITY)}
        return result, verified

    def test_all_original_product_functions_commands_and_budgets_are_preserved(self):
        import ast
        old = (current.ROOT / "hia/platform/node_current_snapshot_v1/qualification_controller.py").read_bytes()
        new = Path(current.__file__).read_bytes()
        old_tree, new_tree = ast.parse(old), ast.parse(new)
        originals = {node.name: node for node in old_tree.body if isinstance(node, ast.FunctionDef)}
        actual = {node.name: node for node in new_tree.body if isinstance(node, ast.FunctionDef)}
        changed = {"validate_publication", "prepare", "validate_admission", "run", "main"}
        for name in originals.keys() - changed:
            with self.subTest(function=name):
                self.assertEqual(ast.dump(originals[name], include_attributes=False),
                                 ast.dump(actual[name], include_attributes=False))
        commands = lambda node: [ast.dump(call, include_attributes=False) for call in ast.walk(node)
                                if isinstance(call, ast.Call) and ast.unparse(call.func) == "commands.run"]
        self.assertEqual(commands(originals["run"]), commands(actual["run"]))
        self.assertEqual(current.original_roster(), [row["label"] for row in
                         [{"label": label} for label in current.original_roster()]])
        self.assertEqual(len(current.original_roster()), 44)

    def test_ten_explicit_roots_preserve_the_original_five_argument_roles(self):
        import inspect
        for fn in (current.prepare, current.run):
            signature = inspect.signature(fn)
            self.assertEqual(tuple(signature.parameters)[:7],
                             ("root", "head", "baseline_root", "source_parent_root", "incoming_root",
                              "publication_parent_root", "subreaper_root"))
            for key in ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root"):
                self.assertEqual(signature.parameters[key].kind, inspect.Parameter.KEYWORD_ONLY)
                self.assertIs(signature.parameters[key].default, inspect.Parameter.empty)
        row = {"root": "/current", "head": "a" * 40, "baseline_root": "/c1",
               "source_parent_root": "/parent", "incoming_root": "/incoming",
               "publication_parent_root": "/publication-parent", "subreaper_root": "/subreaper",
               "bounded_root": "/bounded", "arm_child_root": "/arm-child",
               "subreaper_parent_root": "/subreaper-parent", "node_parent_root": "/node-parent",
               "predecessor_root": "/predecessor"}
        expected = tuple(row[key] if key == "head" else Path(row[key]) for key in current.CONTEXT_KEYS)
        self.assertEqual(current.context_args(row), expected)
        for key in current.CONTEXT_KEYS:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                current.context_args({name: value for name, value in row.items() if name != key})
        for changed in (dict(row, unknown=True), [row], dict(row, head=True),
                        dict(row, node_parent_root="relative")):
            with self.assertRaises(ValueError):
                current.context_args(changed)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            paths = [root / ("domain-" + str(i)) for i in range(11)]
            for path in paths:
                path.mkdir()
            for index in range(1, 11):
                malformed = list(paths)
                malformed[index] = paths[0]
                with self.subTest(alias=index), self.assertRaises(ValueError):
                    current.merged.core.history.independent_roots(
                        *malformed[:6], bounded_root=malformed[6], arm_child_root=malformed[7],
                        subreaper_parent_root=malformed[8], node_parent_root=malformed[9], predecessor_root=malformed[10])
            valid = current.merged.core.history.independent_roots(
                *paths[:6], bounded_root=paths[6], arm_child_root=paths[7],
                subreaper_parent_root=paths[8], node_parent_root=paths[9], predecessor_root=paths[10])
            self.assertEqual(set(valid), set(current.ROOT_ROLES))

    def test_current_result_cannot_claim_a_different_native_or_execution_domain(self):
        result, verified = self.current_result()
        current.validate_current_result(result, verified)
        variants = [
            dict(result, schema="trnm.node-integrated-source.publication.v3"),
            dict(result, status="EMITTED_AND_VALIDATED"),
            dict(result, current_native_emission_claimed=True),
            dict(result, whole_node_qualified=True),
            dict(result, production_activation=True),
            dict(result, committed_outputs_verified=True),
            dict(result, ordinary_node_execution_claimed=True),
            dict(result, published_native_manifest_origin="current"),
            dict(result, source_epoch={"bytes": 1, "sha256": "0" * 64}),
            dict(result, extra=True),
        ]
        for value in variants:
            with self.subTest(value=value.keys()), self.assertRaises(ValueError):
                current.validate_current_result(value, verified)

    def test_complete_source_identity_and_physical_modes_cannot_be_omitted(self):
        result, verified = self.current_result()
        variants = []
        for change in ({"mode": 0o600}, {"bytes": 8}, {"sha256": "0" * 64}, {"mode": "0644"}):
            value = copy.deepcopy(result)
            value["source_map"]["declared.py"].update(change)
            variants.append(value)
        value = copy.deepcopy(result)
        value["source_map"] = {}
        variants.append(value)
        value = copy.deepcopy(result)
        value["source_map"]["unbound.py"] = dict(value["source_map"]["declared.py"])
        variants.append(value)
        for value in variants:
            with self.subTest(value=value["source_map"]), self.assertRaises(ValueError):
                current.validate_current_result(value, verified)

    def test_complete_archive_and_file_counts_do_not_admit_partial_production(self):
        result, verified = self.current_result()
        for field, values in (("native_archive_count", (5, 7, True)),
                              ("native_member_count", (48, 50, True)),
                              ("complete_file_count", (17, 19, True)),
                              ("source_count", (0, 2, True))):
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    current.validate_current_result(dict(result, **{field: value}), verified)
        for change in ("missing", "extra"):
            value = copy.deepcopy(result)
            if change == "missing":
                value["files"].pop(next(iter(value["files"])))
            else:
                value["files"]["native/unbound"] = {"bytes": 1, "sha256": "0" * 64}
            with self.assertRaises(ValueError):
                current.validate_current_result(value, verified)

    def test_genuine_c1_receipt_protocol_preserves_original_installed_false_scope(self):
        from types import SimpleNamespace
        receipt = current.native_receipts
        publisher = SimpleNamespace(prior=SimpleNamespace(COMPILER_ID={"bytes": 1, "sha256": "a" * 64},
                                                         ROSTER_ID={"bytes": 2, "sha256": "b" * 64}),
                                    NODE_OUTPUTS=tuple("file-" + str(i) for i in range(18)))
        result = {"schema": "trnm.node-integrated-source.publication.v4", "status": "EMITTED_AND_VALIDATED",
                  "installed": False, "compiler": publisher.prior.COMPILER_ID,
                  "parent_source_roster": publisher.prior.ROSTER_ID, "source_count": 1,
                  "source_map_identity": {"bytes": 1, "sha256": "1" * 64},
                  "archives": dict.fromkeys(receipt.MEMBERS, {}),
                  "generated": dict.fromkeys(publisher.NODE_OUTPUTS, {}),
                  "whole_node_qualified": False, "whole_chain_native": False, "production_activation": False,
                  "ordinary_arm_execution_claimed": False, "ordinary_executor_execution_claimed": False}
        receipt.validate_result_shape(result, publisher)
        for patch_ in ({"schema": "trnm.node-integrated-source.publication.v3"}, {"installed": True},
                       {"ordinary_executor_execution_claimed": True}, {"whole_chain_native": True},
                       {"archives": {}}, {"generated": {}}, {"unbound": True}):
            with self.subTest(change=patch_), self.assertRaises(ValueError):
                receipt.validate_result_shape(dict(result, **patch_), publisher)

    def test_native_receipt_verifier_rejects_duplicate_keys_and_linked_references(self):
        receipt = current.native_receipts
        with self.assertRaises(ValueError):
            receipt.exact_json(b'{"source": 1, "source": 2}')
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            path = root / "receipt"
            path.write_bytes(b"original producer observation")
            ref = {"path": str(path), **receipt.identity(path.read_bytes())}
            self.assertEqual(receipt.reference(ref)[0], path.read_bytes())
            for value in (dict(ref, extra=True), dict(ref, bytes=0), dict(ref, sha256="0" * 64)):
                with self.assertRaises(ValueError):
                    receipt.reference(value)
            alias = root / "alias"
            alias.symlink_to(path)
            with self.assertRaises(ValueError):
                receipt.reference(dict(ref, path=str(alias)))
            alias.unlink()
            os.link(path, alias)
            with self.assertRaises(ValueError):
                receipt.reference(ref)

    def test_changed_then_restored_source_is_detected_by_complete_physical_state(self):
        receipt = current.native_receipts
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder).resolve() / "source"
            raw = b"exact held source"
            path.write_bytes(raw)
            before = receipt.read(path)
            previous = path.stat()
            path.write_bytes(b"changed source")
            path.write_bytes(raw)
            os.utime(path, ns=(previous.st_atime_ns, previous.st_mtime_ns))
            after = receipt.read(path)
            self.assertEqual(before[0], after[0])
            self.assertEqual(before[1]["sha256"], after[1]["sha256"])
            self.assertNotEqual(before[1]["state"], after[1]["state"])
            self.assertEqual(len(before[1]["state"]), 9)

    def test_an_unversioned_directory_is_not_a_genuine_c1_checkout(self):
        receipt = current.native_receipts
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            with self.assertRaises(ValueError):
                receipt.genuine_root(root)
            alias = root / "alias"
            alias.symlink_to(root, target_is_directory=True)
            with self.assertRaises(ValueError):
                receipt.genuine_root(alias)

    def test_two_reviewed_parent_callers_are_an_exact_finite_successor(self):
        changed = {name for name in current.REVIEWED_CALLERS
                   if current.REVIEWED_CALLERS[name] != current.INCOMING_REVIEWED_CALLERS[name]}
        self.assertEqual(changed, set(current.CALLER_SUCCESSORS))
        self.assertEqual(changed, {"hia/components.json", "trillionnium/crates/trnm-pon-node/src/ingress.rs"})
        self.assertEqual(set(current.REVIEWED_CALLERS), set(current.INCOMING_REVIEWED_CALLERS))
        self.assertEqual(len(current.CURRENT_BUILD_HELPERS), 4)
        self.assertEqual(set(current.RETAINED_INCOMING), {
            "hia/platform/node_current_snapshot_v1/qualification_controller.py",
            "hia/platform/node_current_snapshot_v1/README.md",
            "hia/tests/test_node_current_snapshot_qualification.py",
            "hia/tests/node_init_current_test_fixtures.py",
            "hia/tests/test_node_init_current_test_fixtures.py"})
        self.assertEqual(current.current_claims(), {
            "whole_node_qualified": False, "whole_chain_native": False, "production_activation": False,
            "ordinary_arm_execution_claimed": False,
            "historical_regressions_are_current_product_execution": False})


    def test_locator_field_identity_is_complete_despite_json_dictionary_walk_order(self):
        receipt = current.native_receipts
        rows = [{"field": ["emission", "native", index, "output"],
                 "output": "native-" + str(index) + ".o",
                 "artifact": {"bytes": index + 100, "sha256": str(index + 1) * 64}}
                for index in range(3)]
        receipt.verify_locator_observations(rows, list(reversed(rows)))
        variants = [rows[:-1], rows + [copy.deepcopy(rows[0])]]
        for change in ({"output": "wrong.o"}, {"artifact": {"bytes": 101, "sha256": "f" * 64}},
                       {"field": ["unreviewed", "output"]}, {"extra": True}):
            value = copy.deepcopy(rows)
            value[0].update(change)
            variants.append(value)
        for change in ("../outside.o", "/outside.o", "./native-0.o"):
            value = copy.deepcopy(rows)
            value[0]["output"] = change
            variants.append(value)
        for value in variants:
            with self.subTest(value=value), self.assertRaises(ValueError):
                receipt.verify_locator_observations(rows, value)



class CombinedNodeProtocolControls(unittest.TestCase):
    """Typed protocol data and finite source controls, never an execution admission."""

    @staticmethod
    def context():
        values = {key: "/" + key.replace("_", "-") for key in current.CONTEXT_KEYS if key != "head"}
        return dict(values, head="a" * 40)

    @classmethod
    def record(cls, suffix="aaaaaaaa"):
        context = cls.context()
        roots = {key: str(value) for key, value in current.context_roots(context).items()}
        return main_record_fixture(current.merged.core.history, roots, context["head"], suffix)

    @classmethod
    def rebind(cls, actual):
        return {"view": {"schema": current.merged.core.history.VIEW_SCHEMA,
                         "source_contract": current.merged.core.history.contract_binding(actual),
                         "historical_root": cls.context()["baseline_root"],
                         "file_projection_performed": False},
                "actual_source_contract_observation": copy.deepcopy(actual)}

    @classmethod
    def held(cls, record):
        return {"schema": "trnm.node-main-snapshot.held-physical-interval.v1",
                "context": cls.context(), "committed_current": {"declared.rs": {"git_blob": "a" * 40}},
                "source_record": record,
                "domains": {role: {"declared.rs": {"bytes": 3, "sha256": "4" * 64,
                    "state": [1, 2, 33188, 1, 1000, 1000, 3, 123, 124]}}
                    for role in current.ROOT_ROLES},
                "external": {"/receipt": {"bytes": 7, "sha256": "5" * 64}},
                "historical_git": {role: {"head": format(index + 1, "x") * 40}
                                  for index, role in enumerate(current.ROOT_ROLES[1:])}}

    def test_source_record_normalization_preserves_every_nonlocator_field(self):
        first, second = self.record(), self.record("bbbbbbbb")
        original = copy.deepcopy(first)
        self.assertNotEqual(first, second)
        self.assertEqual(current.encoded(current.source_record_binding(first)),
                         current.encoded(current.source_record_binding(second)))
        self.assertEqual(first, original)
        self.assertNotEqual(first["actual_source_contract_observation"]["historical_executions"][0]["argv"][5],
                            first["view"]["source_contract"]["historical_executions"][0]["argv"][5])
        for mutation in ("stdout", "cwd", "program"):
            actual = copy.deepcopy(second["actual_source_contract_observation"])
            if mutation == "stdout":
                actual["historical_executions"][0]["stdout"]["sha256"] = "f" * 64
            elif mutation == "cwd":
                actual["historical_executions"][0]["cwd"] = "/different-predecessor"
            else:
                actual["historical_executions"][0]["argv"][7] += ";changed"
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                self.rebind(actual)
        actual = copy.deepcopy(second["actual_source_contract_observation"])
        actual["historical_physical_fixture"]["inode"] = 2
        self.assertNotEqual(current.encoded(current.source_record_binding(first)),
                            current.encoded(current.source_record_binding(self.rebind(actual))))

    def test_malformed_or_unpaired_actual_history_receipt_is_refused(self):
        original = self.record()
        variants = []
        for field, value in (("returncode", True), ("native_execution_repeated", True)):
            changed = copy.deepcopy(original)
            changed["actual_source_contract_observation"]["historical_executions"][0][field] = value
            variants.append(changed)
        for value in ("pycache_prefix=relative", "pycache_prefix=/tmp/unowned",
                      "pycache_prefix=<fresh-owned-empty-cache>"):
            changed = copy.deepcopy(original)
            changed["actual_source_contract_observation"]["historical_executions"][0]["argv"][5] = value
            variants.append(changed)
        changed = copy.deepcopy(original)
        changed["actual_source_contract_observation"]["historical_executions"][0]["stdout"]["bytes"] = 8
        variants.append(changed)
        changed = copy.deepcopy(original)
        changed["actual_source_contract_observation"]["historical_executions"][0]["isolated_bytecode_cache"]["empty_after"] = False
        variants.append(changed)
        variants.extend((dict(original, extra=True), {"view": original["view"]}))
        for value in variants:
            with self.subTest(value=value.keys()), self.assertRaises(ValueError):
                current.source_record_binding(value)

    def test_actual_producer_head_is_retained_and_only_two_observed_head_fields_may_differ(self):
        context, fresh = self.context(), self.record()
        actual = copy.deepcopy(fresh["actual_source_contract_observation"])
        actual.update(expected_head="c" * 40, source_tree="d" * 40)
        produced = self.rebind(actual)
        checked = current.validate_produced_source_record(context, produced, fresh, "c" * 40, "d" * 40)
        self.assertEqual(checked["expected_head"], "c" * 40)
        variants = []
        changed = copy.deepcopy(actual); changed["roots"]["N"] = "/different-N"; variants.append(changed)
        changed = copy.deepcopy(actual); changed["current_sources"]["declared.rs"]["sha256"] = "e" * 64; variants.append(changed)
        changed = copy.deepcopy(actual); changed["historical_physical_fixture"]["inode"] = True; variants.append(changed)
        changed = copy.deepcopy(actual); changed["historical_executions"][0]["argv"][7] += ";changed"; variants.append(changed)
        changed = copy.deepcopy(actual); changed["unbound"] = True; variants.append(changed)
        for value in variants:
            with self.subTest(value=value.keys()), self.assertRaises(ValueError):
                current.validate_produced_source_record(context, self.rebind(value), fresh, "c" * 40, "d" * 40)
        for head, tree in ((True, "d" * 40), ("c" * 40, "x" * 40), ("c" * 40, "e" * 40)):
            with self.assertRaises(ValueError):
                current.validate_produced_source_record(context, produced, fresh, head, tree)

    def test_held_interval_projects_only_the_verified_source_receipt_locator(self):
        first, second = self.held(self.record()), self.held(self.record("bbbbbbbb"))
        self.assertEqual(current.encoded(current.held_binding(first)),
                         current.encoded(current.held_binding(second)))
        for role in current.ROOT_ROLES:
            changed = copy.deepcopy(second)
            changed["domains"][role]["declared.rs"]["state"][0] = True
            with self.subTest(role=role):
                self.assertNotEqual(current.encoded(current.held_binding(first)),
                                    current.encoded(current.held_binding(changed)))
        for field in ("domains", "historical_git"):
            changed = copy.deepcopy(second)
            changed[field].pop(next(iter(changed[field])))
            with self.assertRaises(ValueError):
                current.held_binding(changed)
        changed = copy.deepcopy(second); changed["external"]["/receipt"]["sha256"] = "e" * 64
        self.assertNotEqual(current.held_binding(first), current.held_binding(changed))

    def test_publication_observation_keeps_all_native_receipts_and_actual_paths(self):
        first = {"current_source_observation": self.record(), "native": {"archive": "complete", "members": 49}}
        second = {"current_source_observation": self.record("bbbbbbbb"), "native": {"archive": "complete", "members": 49}}
        self.assertEqual(current.encoded(current.publication_binding(first)),
                         current.encoded(current.publication_binding(second)))
        second["native"]["members"] = 48
        self.assertNotEqual(current.publication_binding(first), current.publication_binding(second))
        with self.assertRaises(ValueError):
            current.publication_binding({"native": first["native"]})

    def test_all_nine_original_historical_source_domains_are_explicitly_held(self):
        prior = {role + "_sources": {role + ".py": {}} for role in
                 ("baseline", "source_parent", "incoming", "publication_parent", "subreaper")}
        prior["historical_subreaper_verification"] = {"outputs": {"native/subreaper.hex": {}}}
        prior["current_sources"] = {"D-original.py": {}}
        contract = {"genuine_D_source_contract": prior,
                    "branch_source_states": {role: {role + ".py": {}} for role in ("T", "S", "D", "N")},
                    "predecessor_sources": {"predecessor-source.py": {}},
                    "predecessor_source_states": {"predecessor-source.py": {}}}
        publication = {"genuine_c1_receipts": {"baseline_interval": {"c1-native.py": {}}}}
        relation = {"source_parent": {"parent-review.py": {}}, "incoming": {"incoming-review.py": {}},
                    "node_parent": {"original-node64.py": {}},
                    "predecessor": {name: {} for name in current.RETAINED_PREDECESSOR_OWN}}
        names = current.historical_domain_names(contract, publication, relation)
        self.assertEqual(set(names), set(current.ROOT_ROLES[1:]))
        self.assertIn("c1-native.py", names["baseline"])
        self.assertIn("native/subreaper.hex", names["subreaper"])
        self.assertIn("D-original.py", names["D"])
        self.assertIn("original-node64.py", names["N"])
        self.assertEqual(names["predecessor"],
                         {"predecessor-source.py", *current.RETAINED_PREDECESSOR_OWN})
        changed = copy.deepcopy(contract); changed["branch_source_states"].pop("T")
        with self.assertRaises(ValueError):
            current.historical_domain_names(changed, publication, relation)
        changed = copy.deepcopy(contract); changed["branch_source_states"]["S"] = {}
        with self.assertRaises(ValueError):
            current.historical_domain_names(changed, publication, relation)

    def test_ten_root_dispatch_preserves_role_order_and_rejects_keyword_override(self):
        context = self.context()
        seen = []
        def observe(*args, **kwargs):
            seen.append((args, kwargs))
            return "data only"
        self.assertEqual(current.context_call(observe, context, "additional"), "data only")
        expected = current.context_args(context)
        self.assertEqual(seen, [(expected[:7] + ("additional",), dict(zip(
            ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root"), expected[7:])))])
        with self.assertRaises(ValueError):
            current.context_call(observe, context, bounded_root=Path("/override"))
        self.assertEqual(len(seen), 1)

    def test_original_native_helpers_and_all_64_command_boundaries_are_unchanged(self):
        import ast
        original_native = ast.parse((current.ROOT / "hia/platform/node_merged_snapshot_v1/native_receipts.py").read_bytes())
        new_native = ast.parse(Path(current.native_receipts.__file__).read_bytes())
        functions = lambda tree: {n.name: ast.dump(n, include_attributes=False)
                                  for n in tree.body if isinstance(n, ast.FunctionDef)}
        self.assertEqual(functions(original_native), functions(new_native))
        old = ast.parse((current.ROOT / "hia/platform/node_merged_snapshot_v1/qualification_controller.py").read_bytes())
        new = ast.parse(Path(current.__file__).read_bytes())
        old_functions = {n.name: n for n in old.body if isinstance(n, ast.FunctionDef)}
        new_functions = {n.name: n for n in new.body if isinstance(n, ast.FunctionDef)}
        commands = lambda tree: [ast.dump(n, include_attributes=False) for n in ast.walk(tree)
                                if isinstance(n, ast.Call) and ast.unparse(n.func) == "commands.run"]
        self.assertEqual(commands(old_functions["run"]), commands(new_functions["run"]))
        historical = [n for n in ast.walk(new_functions["run"]) if isinstance(n, ast.Call)
                      and ast.unparse(n.func) == "commands.run"
                      and n.args and isinstance(n.args[0], ast.Constant)
                      and n.args[0].value == "versioned-binding-regressions"]
        self.assertEqual(len(historical), 1)
        self.assertEqual([ast.unparse(k.value) for k in historical[0].keywords if k.arg == "cwd"],
                         ["Path(history['view'])"])
        for name in ("product_core", "make_retained_view", "verify_retained_view",
                     "transformed_function", "retained_product_helpers", "original_roster"):
            self.assertEqual(ast.dump(old_functions[name], include_attributes=False),
                             ast.dump(new_functions[name], include_attributes=False))
        self.assertEqual(len(current.RETAINED_NODE_OWN), 5)



class MainNodeProtocolControls(unittest.TestCase):
    """Additional main-domain data refusals; none are native or current admission claims."""

    def test_old_combined_producer_and_epoch_are_not_main_evidence(self):
        result, verified = MergedNodeControllerControls().current_result()
        current.validate_current_result(result, verified)
        for patch_ in ({"schema": "trnm.worker-followup-combined-profile-node.publication.v1"},
                       {"source_epoch": current.merged.core.history.LEGACY_TRANSITION["identity"]}):
            with self.subTest(patch=patch_), self.assertRaises(ValueError):
                current.validate_current_result(dict(result, **patch_), verified)

    def test_required_predecessor_is_distinct_and_keyword_only(self):
        import inspect
        for fn in (current.root_context, current.prepare, current.run):
            parameter = inspect.signature(fn).parameters["predecessor_root"]
            self.assertEqual(parameter.kind, inspect.Parameter.KEYWORD_ONLY)
            self.assertIs(parameter.default, inspect.Parameter.empty)
        context = CombinedNodeProtocolControls.context()
        with self.assertRaises(ValueError):
            current.context_args({key: value for key, value in context.items()
                                  if key != "predecessor_root"})
        for key in current.CONTEXT_KEYS:
            if key not in ("head", "predecessor_root"):
                with self.subTest(alias=key), self.assertRaises(ValueError):
                    current.context_args(dict(context, predecessor_root=context[key]))
        with self.assertRaises(ValueError):
            current.context_call(lambda *a, **k: self.fail("overridden predecessor dispatched"),
                                 context, predecessor_root=Path("/override"))

    def test_all_three_main_ancestry_flags_are_typed_and_required(self):
        for name in ("genuine_predecessor_verified", "actual_main_ancestor_verified",
                     "genuine_task_directory_ancestor_verified"):
            for value in (False, 1):
                row = CombinedNodeProtocolControls.record()
                actual = row["actual_source_contract_observation"]
                actual[name] = value
                changed = CombinedNodeProtocolControls.rebind(actual)
                with self.subTest(name=name, value=value), self.assertRaises(ValueError):
                    current.source_record_binding(changed)

    def test_true_predecessor_head_tree_and_complete_observations_cannot_be_rebound(self):
        for key, value in (("expected_head", "0" * 40), ("source_tree", "1" * 40),
                           ("current_sources", {}),
                           ("transition_identity", {"bytes": 1, "sha256": "2" * 64})):
            row = CombinedNodeProtocolControls.record()
            actual = row["actual_source_contract_observation"]
            actual["genuine_predecessor_observations"][0]["actual_source_contract_observation"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                current.source_record_binding(row)
        row = CombinedNodeProtocolControls.record()
        row["actual_source_contract_observation"]["genuine_predecessor_observations"].pop()
        with self.assertRaises(ValueError):
            current.source_record_binding(row)

    def test_predecessor_domain_cannot_omit_states_or_old_consumer_sources(self):
        prior = {role + "_sources": {role + ".py": {}} for role in
                 ("baseline", "source_parent", "incoming", "publication_parent", "subreaper")}
        prior.update(historical_subreaper_verification={"outputs": {"sub.hex": {}}},
                     current_sources={"D.py": {}})
        contract = {"genuine_D_source_contract": prior,
                    "branch_source_states": {role: {role + ".py": {}} for role in ("T", "S", "D", "N")},
                    "predecessor_sources": {"old.py": {}},
                    "predecessor_source_states": {"old.py": {}}}
        publication = {"genuine_c1_receipts": {"baseline_interval": {"native.py": {}}}}
        relation = {"source_parent": {"F.py": {}}, "incoming": {"E.py": {}},
                    "node_parent": {"N.py": {}},
                    "predecessor": {name: {} for name in current.RETAINED_PREDECESSOR_OWN}}
        current.historical_domain_names(contract, publication, relation)
        for key in ("predecessor_sources", "predecessor_source_states"):
            changed = copy.deepcopy(contract); changed[key] = {}
            with self.subTest(key=key), self.assertRaises(ValueError):
                current.historical_domain_names(changed, publication, relation)
        for name in current.RETAINED_PREDECESSOR_OWN:
            changed = copy.deepcopy(relation); changed["predecessor"].pop(name)
            with self.subTest(name=name), self.assertRaises(ValueError):
                current.historical_domain_names(contract, publication, changed)

    def test_old_five_consumers_and_complete_c1_helper_are_unchanged(self):
        for name, pin in current.RETAINED_PREDECESSOR_OWN.items():
            self.assertEqual(current.identity((current.ROOT / name).read_bytes()),
                             current.expected_pin(pin))
        self.assertEqual(len(current.RETAINED_PREDECESSOR_OWN), 5)
        old_native = current.ROOT / "hia/platform/node_combined_snapshot_v1/native_receipts.py"
        self.assertEqual(Path(current.native_receipts.__file__).read_bytes(), old_native.read_bytes())

    def test_every_current_admission_route_includes_genuine_predecessor_relation(self):
        import ast
        tree = ast.parse(Path(current.__file__).read_bytes())
        functions = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
        for name in ("prepare", "validate_admission", "held_snapshot"):
            calls = [n for n in ast.walk(functions[name]) if isinstance(n, ast.Call)
                     and isinstance(n.func, ast.Name)]
            self.assertTrue(any(n.func.id == "current_reviewed_relation" for n in calls), name)
            self.assertFalse(any(n.func.id == "reviewed_relation" for n in calls), name)
        relation_calls = {n.func.id for n in ast.walk(functions["current_reviewed_relation"])
                          if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
        self.assertTrue({"reviewed_relation", "predecessor_consumer_relation"} <= relation_calls)
        source = ast.unparse(functions["root_context"])
        self.assertIn("'predecessor': merged.core.history.PREDECESSOR", source)
        self.assertIn("merged.core.history.commit", source)

    def test_main_evidence_pin_count_is_exact_without_changing_producer_receipts(self):
        context = CombinedNodeProtocolControls.context()
        fresh = CombinedNodeProtocolControls.record()
        actual = copy.deepcopy(fresh["actual_source_contract_observation"])
        actual.update(expected_head="c" * 40, source_tree="d" * 40)
        produced = CombinedNodeProtocolControls.rebind(actual)
        current.validate_produced_source_record(context, produced, fresh, "c" * 40, "d" * 40)
        for count in (207, 209, True):
            changed = copy.deepcopy(actual); changed["exact_main_evidence_pin_count"] = count
            with self.subTest(count=count), self.assertRaises(ValueError):
                current.validate_produced_source_record(
                    context, CombinedNodeProtocolControls.rebind(changed), fresh, "c" * 40, "d" * 40)


if __name__ == "__main__":
    unittest.main()
