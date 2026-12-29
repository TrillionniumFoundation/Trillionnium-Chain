"""Finite refusal controls for the explicit current Node snapshot controller."""
from __future__ import annotations
import copy
import dis
from contextlib import contextmanager
import gzip
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch
from hia.platform.node_merged_snapshot_v1 import qualification_controller as current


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
            "schema": "trnm.worker-proc-children-merged-profile-node.publication.v1",
            "status": "SIX_GENUINE_C1_ARCHIVES_CURRENT_MERGED_CHILDREN_PROFILE_SOURCES_BOUND",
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

    def test_five_explicit_arguments_and_four_independent_roots_are_required(self):
        import inspect
        for fn in (current.prepare, current.run):
            self.assertEqual(tuple(inspect.signature(fn).parameters)[:5],
                             ("root", "head", "baseline_root", "source_parent_root", "incoming_root"))
        row = {"root": "/current", "head": "a" * 40, "baseline_root": "/c1",
               "source_parent_root": "/parent", "incoming_root": "/incoming"}
        self.assertEqual(current.context_args(row),
                         (Path("/current"), "a" * 40, Path("/c1"), Path("/parent"), Path("/incoming")))
        for changed in ({key: value for key, value in row.items() if key != "incoming_root"},
                        dict(row, unknown=True), [row]):
            with self.assertRaises(ValueError):
                current.context_args(changed)
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            roots = [root / name for name in ("current", "c1", "parent", "incoming")]
            for path in roots:
                path.mkdir()
            for malformed in ((roots[0], roots[0], roots[2], roots[3]),
                              (roots[0], roots[1], roots[1], roots[3]),
                              (roots[0], roots[1], roots[2], roots[0])):
                with self.assertRaises(ValueError):
                    current.merged.core.history.independent_roots(*malformed)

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


if __name__ == "__main__":
    unittest.main()
