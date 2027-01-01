"""Source-only controls for the explicit retained Worker current epoch."""
import ast
import copy
import json
from types import SimpleNamespace
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from hia.platform.worker_current_graph_v64 import retained_source_epoch as epoch
from hia.platform.worker_current_graph_v64 import contract as current


class RetainedCurrentSourceEpochControls(unittest.TestCase):
    def test_exact_source_rosters_and_distinct_execution_claims(self):
        data = epoch.load_relation()
        self.assertEqual(len(data["changes"]), 27)
        self.assertEqual(len(data["current_support"]), 54)
        self.assertEqual(len(epoch.CARGO_FILES), 9)
        self.assertEqual(data["original_fixed_input_count"], 435)
        self.assertEqual(data["original_catalogue_union_count"], 838)
        self.assertEqual(data["named_audit_protocol_workspace_count"], 29)
        self.assertEqual(data["actual_current_graph_workspace_count"], 30)
        self.assertIs(data["current_build_observer_execution_claimed"], False)
        self.assertIs(data["source_epoch_qualifies_native"], False)

    def test_all_actual_current_files_have_complete_finite_inverse(self):
        data = epoch.load_relation()
        for name, item in data["changes"].items():
            with self.subTest(path=name):
                row = item["relation"]
                actual, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
                old = epoch.finite.apply_modified(actual, row, reverse=True)
                self.assertEqual(epoch.verify_pair(name, old, actual, data), row)
                self.assertTrue(epoch.finite.matches(old, row["before"]))
                self.assertEqual(epoch.finite.apply_modified(old, row), actual)

    def test_every_changed_source_rejects_foreign_preimage_and_postimage(self):
        data = epoch.load_relation()
        for name, item in data["changes"].items():
            row = item["relation"]
            actual, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
            old = epoch.finite.apply_modified(actual, row, reverse=True)
            with self.subTest(path=name, image="historical"):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old + b"\n", actual, data)
            with self.subTest(path=name, image="current"):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old, actual + b"\n", data)

    def test_unknown_or_removed_source_and_support_paths_are_refused(self):
        data = epoch.load_relation()
        for key in ("changes", "current_support"):
            missing = copy.deepcopy(data)
            missing[key].pop(next(iter(missing[key])))
            with self.subTest(collection=key, kind="missing"):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(missing)
            extra = copy.deepcopy(data)
            extra[key]["unexpected-current-source.py"] = next(iter(extra[key].values()))
            with self.subTest(collection=key, kind="extra"):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(extra)
        with self.assertRaises(ValueError):
            epoch.verify_pair("unexpected-current-source.py", b"", b"", data)

    def test_false_counts_modes_or_native_claims_are_refused(self):
        data = epoch.load_relation()
        for key in ("original_fixed_input_count", "original_catalogue_union_count",
                    "named_audit_protocol_workspace_count", "actual_current_graph_workspace_count"):
            changed = copy.deepcopy(data)
            changed[key] = float(changed[key])
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)
        changed = copy.deepcopy(data)
        next(iter(changed["changes"].values()))["relation"]["after"]["mode"] = True
        with self.assertRaises(ValueError):
            epoch.validate_relation(changed)
        for key in ("original_native_commands_changed", "current_build_observer_execution_claimed",
                    "source_epoch_qualifies_native"):
            changed = copy.deepcopy(data)
            changed[key] = True
            with self.subTest(field=key):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)

    def test_finite_operation_offset_or_payload_tampering_is_refused(self):
        data = epoch.load_relation()
        name = "hia/platform/bench/main_build.py"
        row = data["changes"][name]["relation"]
        current, _ = epoch.finite.read_exact(ROOT, name, row["after"]["mode"])
        old = epoch.finite.apply_modified(current, row, reverse=True)
        for field, value in (("before_offset", -1), ("after_offset", -1),
                             ("old_hex", "00"), ("new_hex", "00")):
            changed = copy.deepcopy(data)
            changed["changes"][name]["relation"]["edits"][0][field] = value
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    epoch.verify_pair(name, old, current, changed)

    def test_all_explicit_support_files_match_the_reviewed_current_identity(self):
        data = epoch.load_relation()
        for name, wanted in data["current_support"].items():
            with self.subTest(path=name):
                raw, _ = epoch.finite.read_exact(ROOT, name, wanted["mode"])
                self.assertTrue(epoch.finite.matches(raw, wanted))

    def test_named_audit_and_bench_acceptance_changes_are_not_hidden(self):
        data = epoch.load_relation()
        self.assertEqual(data["bench_image_capacity"], {
            "original_payload_limit": 950272, "current_payload_limit": 1043920,
            "image_capacity": 1048576, "prefix_bytes": 4656, "original_timeout_seconds": 30})
        self.assertEqual(data["changes"]["hia/platform/bench/main_build.py"]["category"],
                         "bench_image_acceptance_capacity")
        self.assertNotEqual(data["named_audit_protocol_workspace_count"],
                            data["actual_current_graph_workspace_count"])
        for field in ("original_payload_limit", "current_payload_limit", "original_timeout_seconds"):
            changed = copy.deepcopy(data)
            changed["bench_image_capacity"][field] += 1
            with self.subTest(field=field):
                with self.assertRaises(ValueError):
                    epoch.validate_relation(changed)


class CurrentCheckoutPreflightControls(unittest.TestCase):
    W9_STDOUT = (b'{"result": "PASS", "mode": "--audit", "project": "trillionnium-chain", '
                 b'"packages": 30, "branch": "", "remote_policy_mutated": false}\n')

    @staticmethod
    def graph_fixture():
        # Pure rejection data. Only the separate actual-current-graph test
        # obtains a real producer admission; this fixture establishes none.
        return {
            "schema": current.GRAPH_SCHEMA, "producer_head": "a" * 40,
            "workspace_members": 30, "registry_packages": 162,
            "production_activation": False, "native_execution_qualified": False,
            "runtime_equivalence_claimed": False,
            "current_graph_summaries": {"workspace_default": {
                "workspace_members": 30, "packages": 187,
                "active_registry_packages": 157, "local_targets": 481}},
        }

    def test_frozen_v3_clone_has_only_the_exact_current_admission_substitution(self):
        raw = current.read(ROOT, current.CURRENT_CHECKOUT_PATH)
        self.assertEqual(current.identity(raw), current.CURRENT_CHECKOUT_IDENTITY)
        old = next(node for node in ast.parse(raw).body
                   if isinstance(node, ast.FunctionDef) and node.name == "clone")
        old_source = ast.get_source_segment(raw.decode(), old)
        new_source = current.current_checkout_clone_source(raw).decode()
        self.assertEqual(new_source.replace(current.CURRENT_CHECKOUT_NEW_SPARSE_WRITE,
                         current.CURRENT_CHECKOUT_OLD_SPARSE_WRITE, 1).replace(
                         current.CURRENT_CHECKOUT_NEW_PREDICATE,
                         current.CURRENT_CHECKOUT_OLD_PREDICATE, 1), old_source)
        self.assertEqual(current.read(ROOT, current.CURRENT_CHECKOUT_PATH), raw)
        self.assertIn('parsed["packages"] == 28', raw.decode())
        def original_calls(source):
            return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(source))
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "commands" and node.func.attr == "run"]
        self.assertEqual(original_calls(new_source), original_calls(old_source))
        with self.assertRaises(ValueError):
            current.current_checkout_clone_source(raw + b"\n")
        with self.assertRaises(ValueError):
            current.current_checkout_clone_source(raw.replace(b'== 28', b'== 30', 1))

    def test_both_current_clone_sites_keep_all_existing_native_commands(self):
        retained = current.retained_bytes("qualify").decode()
        prior = retained
        clone_edits = []
        for old, new in current.DERIVATIONS["qualify"]:
            if "c.clone_current_checkout(" in new:
                clone_edits.append((old, new))
            else:
                self.assertEqual(prior.count(old), 1)
                prior = prior.replace(old, new, 1)
        self.assertEqual(len(clone_edits), 2)
        actual = current.derived_source("qualify").decode()
        restored = actual
        for old, new in reversed(clone_edits):
            self.assertEqual(restored.count(new), 1)
            restored = restored.replace(new, old, 1)
        self.assertEqual(restored, prior)
        self.assertEqual(actual.count("c.clone_current_checkout("), 2)
        self.assertNotIn("checkout.clone(", actual)
        def commands(source):
            return [ast.dump(node, include_attributes=False) for node in ast.walk(ast.parse(source))
                    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name)
                    and node.func.value.id == "commands" and node.func.attr == "run"]
        self.assertEqual(commands(actual), commands(prior))

    def test_changed_reports_and_foreign_source_authorities_are_refused(self):
        graph = self.graph_fixture()
        report = json.loads(self.W9_STDOUT)
        proof = SimpleNamespace(returncode=0, stdout=self.W9_STDOUT, stderr=b"")
        self.assertTrue(current.validate_current_checkout_preflight(
            report, "--audit", proof, graph, "a" * 40, None))
        for field, value in (("result", "FAIL"), ("mode", "--dev"),
                             ("project", "another-project"), ("branch", "feature/foreign"),
                             ("packages", 28), ("packages", 29), ("packages", 30.0),
                             ("packages", True), ("remote_policy_mutated", True)):
            changed = copy.deepcopy(report)
            changed[field] = value
            with self.subTest(report_field=field, value=value):
                with self.assertRaises(ValueError):
                    current.validate_current_checkout_preflight(
                        changed, "--audit", proof, graph, "a" * 40, None)
        for field, value in (("schema", "trnm.generation-settlement-producer-graph.v42"),
                             ("producer_head", "b" * 40), ("workspace_members", 29),
                             ("workspace_members", 30.0), ("registry_packages", 162.0),
                             ("production_activation", True), ("native_execution_qualified", True),
                             ("runtime_equivalence_claimed", True)):
            changed = copy.deepcopy(graph)
            changed[field] = value
            with self.subTest(authority_field=field, value=value):
                with self.assertRaises(ValueError):
                    current.validate_current_checkout_preflight(
                        report, "--audit", proof, changed, "a" * 40, None)
        for field in ("workspace_members", "packages", "active_registry_packages", "local_targets"):
            changed = copy.deepcopy(graph)
            changed["current_graph_summaries"]["workspace_default"][field] -= 1
            with self.subTest(summary_field=field):
                with self.assertRaises(ValueError):
                    current.validate_current_checkout_preflight(
                        report, "--audit", proof, changed, "a" * 40, None)
        for failed in (SimpleNamespace(returncode=1, stderr=b""),
                       SimpleNamespace(returncode=False, stderr=b""),
                       SimpleNamespace(returncode=0, stderr=b"foreign output")):
            with self.assertRaises(ValueError):
                current.validate_current_checkout_preflight(
                    report, "--audit", failed, graph, "a" * 40, None)
        with self.assertRaises(ValueError):
            current.validate_current_checkout_preflight(
                report, "--dev", proof, graph, "a" * 40, "feature/current-checkout")

    def test_actual_current_graph_checks_the_original_w9_preflight_report(self):
        self.assertEqual(current.identity(self.W9_STDOUT), {
            "bytes": 133,
            "sha256": "07af4f0d2a935b68ce31c6606ce9c3dd28be22fbba15d4aaee2e91353a5e4e67"})
        admitted, command = current.current_graph(ROOT)
        self.assertEqual(admitted["source_counts"],
                         {"documents": 34, "targets": 484, "readmes": 24, "extra": 146})
        self.assertEqual(command["context"]["root"], str(ROOT))
        self.assertEqual(command["context"]["head"], admitted["producer_head"])
        self.assertEqual(command["exit_code"], 0)
        self.assertIs(command["timed_out"], False)
        self.assertTrue(current.validate_current_checkout_preflight(
            json.loads(self.W9_STDOUT), "--audit",
            SimpleNamespace(returncode=0, stdout=self.W9_STDOUT, stderr=b""),
            admitted, admitted["producer_head"], None))
        self.assertIs(admitted["native_execution_qualified"], False)


    def test_current_sparse_file_adds_only_the_existing_35_exact_archives(self):
        from hia.platform.worker_private_consumer_v3_qualification import checkout
        raw = current.read(ROOT, current.CURRENT_CHECKOUT_ARCHIVE_OWNER)
        declarations = current.current_checkout_archive_declarations(raw)
        actual = current.current_checkout_sparse(checkout.c.SPARSE, raw)
        self.assertEqual(current.identity(checkout.c.SPARSE.encode()),
                         current.CURRENT_CHECKOUT_ORIGINAL_SPARSE_IDENTITY)
        self.assertEqual(actual, checkout.c.SPARSE + "".join("/" + name + "\n" for name in declarations))
        self.assertEqual(len(declarations), 35)
        self.assertEqual(set(declarations), set(current.CURRENT_CHECKOUT_ARCHIVES))
        self.assertTrue(set(declarations).issubset(current.CI_FILES))
        self.assertIn(current.CURRENT_CHECKOUT_ARCHIVE_OWNER, current.CI_FILES)
        for changed in (raw + b"\n", raw.replace(b'CURRENT_ROUTE_ARCHIVE_INPUTS', b'OTHER_ARCHIVES', 1)):
            with self.subTest(owner_identity=current.identity(changed)):
                with self.assertRaises(ValueError):
                    current.current_checkout_sparse(checkout.c.SPARSE, changed)
        for changed in (checkout.c.SPARSE + "\n", checkout.c.SPARSE.replace("!/hia/qualification/", "/hia/qualification/")):
            with self.subTest(sparse_identity=current.identity(changed.encode())):
                with self.assertRaises(ValueError):
                    current.current_checkout_sparse(changed, raw)

    def test_actual_current_archives_match_their_genuine_head_and_fixed_rows(self):
        head = current.cargo_graph.git(ROOT, "rev-parse", "HEAD").decode().strip()
        capture = current.capture_current_checkout_archives(ROOT, head)
        self.assertEqual(capture["source_count"], 35)
        self.assertEqual(capture["sources"], current.CURRENT_CHECKOUT_ARCHIVES)
        self.assertEqual(set(capture["physical"]), set(capture["sources"]))
        self.assertIs(capture["native_execution_qualified"], False)
        with self.assertRaises(ValueError):
            current.capture_current_checkout_archives(ROOT, "0" * 40)


if __name__ == "__main__":
    unittest.main()
