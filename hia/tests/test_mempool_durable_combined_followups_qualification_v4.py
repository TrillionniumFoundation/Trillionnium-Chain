"""Current ten-root admission controls; fixtures are source/data tests, never native receipts."""
from __future__ import annotations
import ast
import copy
import inspect
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.mempool_durable_node_v1 import qualify_combined_followups_v4 as q
from hia.platform.worker_followup_combined_profile_source_v1 import node as current_node
from hia.tests import test_mempool_durable_merged_children_profile_qualification_v3 as retained

FINITE_EDITS = [{"before":"import argparse\n","after":"import argparse\nimport copy\n"},{"before":"SELF = \"hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py\"","after":"SELF = \"hia/platform/mempool_durable_node_v1/qualify_combined_followups_v4.py\""},{"before":"CONTROL = \"hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py\"","after":"CONTROL = \"hia/tests/test_mempool_durable_combined_followups_qualification_v4.py\""},{"before":"QUALIFICATION_SCHEMA = \"trnm.worker-proc-children-merged-profile-full-node-qualification.v3\"","after":"RETAINED = \"hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py\"\nRETAINED_IDENTITY = {\"bytes\": 40013, \"sha256\": \"1cf714250beea591ef9dc4f1e45707aa0b67e0bad8981d6b54e5a11208e7ef72\"}\nRETAINED_CONTROL = \"hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py\"\nRETAINED_CONTROL_IDENTITY = {\"bytes\": 41695, \"sha256\": \"e2b7c16fcede8b6110426effaf89e15f49b7794de46be673d6c77c95d658ccf5\"}\nQUALIFICATION_SCHEMA = \"trnm.combined-followups-full-node-qualification.v4\""},{"before":"ADMISSION_SCHEMA = \"trnm.worker-proc-children-merged-profile-full-node-inputs.v3\"","after":"ADMISSION_SCHEMA = \"trnm.combined-followups-full-node-inputs.v4\""},{"before":"def validate_current_publication(value):\n    \"\"\"Validate the exact current public reader interface, including all typed maps.\"\"\"\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node","after":"def validate_current_publication(value):\n    \"\"\"Validate the exact current public reader interface, including all typed maps.\"\"\"\n    from hia.platform.worker_followup_combined_profile_source_v1 import node as current_node"},{"before":"def run(root, head, baseline_root, source_parent_root, incoming_root, *, output,\n        standalone=True, target=None, extended=False, full_suite_timeout=7200):","after":"def run(root, head, baseline_root, source_parent_root, incoming_root,\n        publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,\n        subreaper_parent_root, node_parent_root, output,\n        standalone=True, target=None, extended=False, full_suite_timeout=7200):"},{"before":"    roots, out, target = current_paths(\n        root, baseline_root, source_parent_root, incoming_root, out, target)\n    root, baseline_root, source_parent_root, incoming_root = roots","after":"    roots, out, target = current_paths(\n        root, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n        subreaper_root, out, target, bounded_root=bounded_root, arm_child_root=arm_child_root,\n        subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root)\n    (root, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n     subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root) = roots"},{"before":"    integrated_before = current_node_admission(root, head, baseline_root, source_parent_root, incoming_root)","after":"    integrated_before = current_node_admission(root, head, baseline_root, source_parent_root,\n        incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root,\n        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,\n        node_parent_root=node_parent_root)"},{"before":"        \"source_parent_root\": str(source_parent_root), \"incoming_root\": str(incoming_root),","after":"        \"source_parent_root\": str(source_parent_root), \"incoming_root\": str(incoming_root),\n        \"publication_parent_root\": str(publication_parent_root), \"subreaper_root\": str(subreaper_root),\n        \"bounded_root\": str(bounded_root), \"arm_child_root\": str(arm_child_root),\n        \"subreaper_parent_root\": str(subreaper_parent_root), \"node_parent_root\": str(node_parent_root),"},{"before":"        integrated_after = same_admission(integrated_before, current_node_admission(\n            root, head, baseline_root, source_parent_root, incoming_root))","after":"        integrated_after = same_admission(integrated_before, current_node_admission(\n            root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n            subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root,\n            subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root))"}]
REPLACED_FUNCTIONS = ("current_node_admission", "current_paths", "same_admission", "main")

def function_text(raw, name):
    node = next(x for x in ast.parse(raw).body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))
                and x.name == name)
    lines = raw.splitlines(keepends=True)
    start, end = node.lineno - 1, node.end_lineno
    while end < len(lines) and not lines[end].strip():
        end += 1
    return "".join(lines[start:end])

def reverse_source(raw, original):
    for row in reversed(FINITE_EDITS):
        if raw.count(row["after"]) != 1:
            raise ValueError("finite successor edit no longer has its exact extent")
        raw = raw.replace(row["after"], row["before"], 1)
    extra = function_text(raw, "admission_binding")
    if raw.count(extra) != 1:
        raise ValueError("one explicit stable admission helper required")
    raw = raw.replace(extra, "", 1)
    for name in REPLACED_FUNCTIONS:
        current = function_text(raw, name)
        before = function_text(original, name)
        if raw.count(current) != 1:
            raise ValueError("one explicit admission or argument function required")
        raw = raw.replace(current, before, 1)
    return raw

def publication_fixture():
    identity = {"bytes": 1, "sha256": "a" * 64}
    return {"sources": {"fixture/current-source.py": dict(identity)},
            "source_modes": {"fixture/current-source.py": 0o644},
            "outputs": {name: dict(identity) for name in current_node.OUTPUTS},
            "output_modes": {name: 0o644 for name in current_node.OUTPUTS},
            "native_archive_count": 6, "native_member_count": 49, "file_count": 18,
            "source_epoch": copy.deepcopy(current_node.core.history.CONTRACT_IDENTITY),
            "ordinary_node_execution_claimed": False, "whole_chain_native": False,
            "native_execution_repeated_by_this_verifier": False,
            "committed_sources_verified": True, "committed_outputs_verified": True}

def admission_fixture():
    history = current_node.core.history
    empty = {"bytes": 0, "sha256": "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"}
    receipt = {"argv": ["/fixture/python3", "-I", "-B", "-S", "-X",
                       "pycache_prefix=/tmp/trnm-combined-history-pycache-abcdefgh", "-c",
                       "fixture-source-only", *["/fixture/root" + str(i) for i in range(7)]],
               "cwd": "/fixture/D", "returncode": 0, "stdout": dict(empty), "stderr": dict(empty),
               "native_execution_repeated": False,
               "isolated_bytecode_cache": {"created_fresh": True, "empty_before": True,
                                          "empty_after": True, "removed_after": True}}
    actual = {"historical_executions": [copy.deepcopy(receipt), copy.deepcopy(receipt)],
              "committed_source_verified": True, "all_four_source_ancestors_verified": True,
              "file_projection_performed": False,
              "transition_identity": copy.deepcopy(history.CONTRACT_IDENTITY),
              "current_sources": {"fixture/current-source.py": {"bytes": 1, "mode": 0o644,
                                        "sha256": "a" * 64, "state": {"inode": 101, "ctime_ns": 202}}}}
    roles = tuple(history.HISTORICAL_ROOTS) + tuple(history.ANCHORS)
    view = {"schema": history.VIEW_SCHEMA, "source_contract": history.contract_binding(actual),
            "historical_root": "/fixture/baseline", "file_projection_performed": False}
    return {"schema": q.ADMISSION_SCHEMA, "root": "/fixture/current",
            "head": "a" * 40, "tree": "b" * 40, "status": dict(empty),
            "historical_roots": {role: "/fixture/" + role for role in roles},
            "publication": publication_fixture(),
            "source_record": {"view": view, "actual_source_contract_observation": actual},
            "historical_domains": {role: {"root": "/fixture/" + role, "head": "c" * 40,
                    "tree": "d" * 40, "status": dict(empty), "logical_index": dict(empty),
                    "index_flags": dict(empty)} for role in roles},
            "baseline_native_physical": {"fixture/baseline.py": {"bytes": 1, "mode": 0o600,
                                             "state": {"inode": 303, "ctime_ns": 404}}},
            "consumer_sources": ["fixture/consumer.py"],
            "physical_sources": {"fixture/current-source.py": {"bytes": 1, "mode": 0o644,
                                      "state": {"inode": 101, "ctime_ns": 202}}},
            "committed_consumer_sources_verified": True,
            "ordinary_node_execution_qualified": False}

def fixture_roots(base):
    histories = [base / ("root-" + str(i)) for i in range(9)]
    for path in histories:
        path.mkdir()
    return [q.ROOT, *histories]

def paths_call(roots, output, target=None):
    return q.current_paths(*roots[:6], output, target, bounded_root=roots[6],
                           arm_child_root=roots[7], subreaper_parent_root=roots[8],
                           node_parent_root=roots[9])

class CombinedFollowupNodeQualificationControls(unittest.TestCase):
    def test_entire_retained_qualifier_is_exactly_recovered(self):
        raw = Path(q.__file__).read_text()
        original = (q.ROOT / q.RETAINED).read_text()
        self.assertEqual(q.publish.identity(original.encode()), q.RETAINED_IDENTITY)
        self.assertEqual(reverse_source(raw, original), original)
        self.assertEqual(q.publish.identity((q.ROOT / q.RETAINED_CONTROL).read_bytes()),
                         q.RETAINED_CONTROL_IDENTITY)

    def test_original_command_host_and_budget_asts_are_complete(self):
        original = (q.ROOT / q.RETAINED).read_text()
        restored = reverse_source(Path(q.__file__).read_text(), original)
        before = {x.name: ast.dump(x, include_attributes=False) for x in ast.parse(original).body
                  if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        after = {x.name: ast.dump(x, include_attributes=False) for x in ast.parse(restored).body
                 if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        self.assertEqual(after, before)
        original_run = next(x for x in ast.parse(original).body if isinstance(x, ast.FunctionDef) and x.name == "run")
        current_run = next(x for x in ast.parse(Path(q.__file__).read_text()).body
                           if isinstance(x, ast.FunctionDef) and x.name == "run")
        original_command = next(x for x in ast.walk(original_run) if isinstance(x, ast.FunctionDef) and x.name == "command")
        current_command = next(x for x in ast.walk(current_run) if isinstance(x, ast.FunctionDef) and x.name == "command")
        self.assertEqual(ast.dump(current_command), ast.dump(original_command))
        calls = lambda node: [ast.dump(x) for x in ast.walk(node)
                             if isinstance(x, ast.Call) and isinstance(x.func, ast.Name)
                             and x.func.id in ("command", "Host", "ExitStack")]
        self.assertEqual(calls(current_run), calls(original_run))

    def test_exact_ten_root_api_and_cli_are_required(self):
        args = inspect.signature(q.current_node_admission).parameters
        self.assertEqual(tuple(args), ("root", "head", "baseline_root", "source_parent_root",
            "incoming_root", "publication_parent_root", "subreaper_root", "bounded_root",
            "arm_child_root", "subreaper_parent_root", "node_parent_root"))
        for name in ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root"):
            self.assertEqual(args[name].kind, inspect.Parameter.KEYWORD_ONLY)
            self.assertIs(args[name].default, inspect.Parameter.empty)
        source = inspect.getsource(q.main)
        for flag in ("baseline", "source-parent", "incoming", "publication-parent", "subreaper",
                     "bounded", "arm-child", "subreaper-parent", "node-parent"):
            self.assertIn('parser.add_argument("--' + flag + '-root", type=Path, required=True)', source)

    def test_real_combined_route_and_self_sources_are_explicit(self):
        source = inspect.getsource(q.current_node_admission)
        self.assertIn("from hia.platform.worker_followup_combined_profile_source_v1 import node", source)
        self.assertIn("core.context_call(current_node.verify_existing, context)", source)
        self.assertIn("core.context_call(core.history.prepare_record, context)", source)
        self.assertIn("core.revalidate(context, record)", source)
        self.assertIn("{SELF, CONTROL, ORIGINAL, RETAINED, RETAINED_CONTROL}", source)
        self.assertIn("core.committed_files(root, head, captured)", source)
        self.assertIn('Path(__file__).resolve(strict=True) == root / SELF', source)
        tree = ast.parse(Path(q.__file__).read_text())
        for node in ast.walk(tree):
            if isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for target in targets:
                    self.assertFalse(isinstance(target, ast.Attribute)
                                     and target.attr in ("ROOT", "__file__", "LOADED"))

    def test_invalid_head_is_rejected_before_native_admission(self):
        with tempfile.TemporaryDirectory() as value:
            roots = fixture_roots(Path(value))
            for head in ("", "HEAD", "a" * 39, "A" * 40, True):
                with self.subTest(head=head), self.assertRaises(ValueError):
                    q.current_node_admission(roots[0], head, *roots[1:6],
                        bounded_root=roots[6], arm_child_root=roots[7],
                        subreaper_parent_root=roots[8], node_parent_root=roots[9])

    def test_each_historical_alias_is_rejected_before_any_output(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base); output = base / "out"
            for i in range(1, 10):
                changed = list(roots); changed[i] = roots[0]
                with self.subTest(role=i), self.assertRaises(ValueError):
                    paths_call(changed, output)
            self.assertFalse(output.exists())

    def test_output_and_target_cannot_enter_any_genuine_root(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base)
            for root in roots:
                with self.subTest(root=root), self.assertRaises(ValueError):
                    paths_call(roots, root / "forbidden-output")
                with self.subTest(target=root), self.assertRaises(ValueError):
                    paths_call(roots, base / "out", root / "forbidden-target")

    def test_parent_symlink_and_dotdot_output_are_rejected(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base)
            alias = base / "alias"; alias.symlink_to(roots[1], target_is_directory=True)
            for output in (alias / "out", roots[1] / ".." / "outside"):
                with self.subTest(output=output), self.assertRaises(ValueError):
                    paths_call(roots, output)
            self.assertFalse((roots[1] / "out").exists())

    def test_external_target_must_be_canonical_and_disjoint(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base)
            real = base / "target"; real.mkdir(); alias = base / "alias"; alias.symlink_to(real)
            for target in (alias, base / "out" / "target", base):
                with self.subTest(target=target), self.assertRaises(ValueError):
                    paths_call(roots, base / "out", target)
            held, out, target = paths_call(roots, base / "out", real)
            self.assertEqual(tuple(roots), held)
            self.assertEqual(out, base / "out")
            self.assertEqual(target, real)
            self.assertFalse(out.exists())

    def test_only_validated_ephemeral_cache_locators_may_differ(self):
        before = admission_fixture(); after = copy.deepcopy(before)
        for row in after["source_record"]["actual_source_contract_observation"]["historical_executions"]:
            row["argv"][5] = "pycache_prefix=/tmp/trnm-combined-history-pycache-12345678"
        raw_before, raw_after = copy.deepcopy(before), copy.deepcopy(after)
        self.assertIs(q.same_admission(before, after), after)
        self.assertNotEqual(before, after)
        self.assertEqual(before, raw_before)
        self.assertEqual(after, raw_after)

    def test_malformed_cache_or_command_receipt_is_rejected(self):
        source = admission_fixture()
        cases = (("cache", 1), ("returncode", False), ("argv", "pycache_prefix=relative"),
                 ("stream", True), ("extra", 1))
        for label, value in cases:
            changed = copy.deepcopy(source)
            row = changed["source_record"]["actual_source_contract_observation"]["historical_executions"][0]
            if label == "cache": row["isolated_bytecode_cache"]["empty_after"] = value
            elif label == "returncode": row["returncode"] = value
            elif label == "argv": row["argv"][5] = value
            elif label == "stream": row["stdout"]["bytes"] = value
            else: row["unexpected"] = value
            with self.subTest(label=label), self.assertRaises(ValueError):
                q.admission_binding(changed)

    def test_full_source_physical_and_typed_intervals_are_kept(self):
        source = admission_fixture()
        changes = (
            lambda x: x["physical_sources"]["fixture/current-source.py"]["state"].update(inode=102),
            lambda x: x["baseline_native_physical"]["fixture/baseline.py"]["state"].update(ctime_ns=405),
            lambda x: x["physical_sources"]["fixture/current-source.py"].update(bytes=True),
            lambda x: x.update(tree="e" * 40),
        )
        for index, change in enumerate(changes):
            changed = copy.deepcopy(source); change(changed)
            with self.subTest(index=index), self.assertRaises(ValueError):
                q.same_admission(source, changed)
        changed = copy.deepcopy(source)
        actual = changed["source_record"]["actual_source_contract_observation"]
        actual["current_sources"]["fixture/current-source.py"]["state"]["ctime_ns"] += 1
        changed["source_record"]["view"]["source_contract"] = current_node.core.history.contract_binding(actual)
        with self.assertRaises(ValueError):
            q.same_admission(source, changed)

    def test_all_nine_historical_roles_and_indexes_are_kept(self):
        source = admission_fixture()
        for role in source["historical_roots"]:
            changed = copy.deepcopy(source); del changed["historical_roots"][role]
            with self.subTest(missing=role), self.assertRaises(ValueError):
                q.admission_binding(changed)
            changed = copy.deepcopy(source)
            changed["historical_domains"][role]["index_flags"]["bytes"] = 1
            with self.subTest(index=role), self.assertRaises(ValueError):
                q.same_admission(source, changed)

    def test_publication_counts_modes_and_current_epoch_are_strict(self):
        source = publication_fixture(); self.assertIs(q.validate_current_publication(source), source)
        for field, value in (("native_archive_count", True), ("file_count", 17),
                             ("ordinary_node_execution_claimed", True),
                             ("committed_sources_verified", 1)):
            changed = copy.deepcopy(source); changed[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                q.validate_current_publication(changed)
        changed = copy.deepcopy(source); changed["source_modes"]["fixture/current-source.py"] = True
        with self.assertRaises(ValueError): q.validate_current_publication(changed)
        changed = copy.deepcopy(source); changed["source_epoch"]["sha256"] = "f" * 64
        with self.assertRaises(ValueError): q.validate_current_publication(changed)

    def test_full_scopes_and_original_7200_budget_cannot_be_skipped(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base)
            kwargs = {"bounded_root": roots[6], "arm_child_root": roots[7],
                      "subreaper_parent_root": roots[8], "node_parent_root": roots[9],
                      "output": base / "out", "standalone": True, "extended": True}
            for changed in ({"standalone": False}, {"extended": False},
                            {"full_suite_timeout": 7201}, {"full_suite_timeout": True}):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    q.run(roots[0], "a" * 40, *roots[1:6], **{**kwargs, **changed})
            self.assertFalse((base / "out").exists())

    def test_all_original_fifteen_control_methods_remain_present(self):
        names = [name for cls in vars(retained).values() if isinstance(cls, type)
                 and issubclass(cls, unittest.TestCase) for name in dir(cls) if name.startswith("test_")]
        self.assertEqual(len(names), 15)
        self.assertEqual(q.publish.identity(Path(retained.__file__).read_bytes()),
                         q.RETAINED_CONTROL_IDENTITY)

def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromModule(retained))
    suite.addTests(loader.loadTestsFromTestCase(CombinedFollowupNodeQualificationControls))
    return suite

if __name__ == "__main__":
    unittest.main()
