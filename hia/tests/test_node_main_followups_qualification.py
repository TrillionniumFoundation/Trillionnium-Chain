"""Current eleven-root main admission controls; fixtures are source/data tests, never native receipts."""
from __future__ import annotations
import ast
import copy
import inspect
import json
from pathlib import Path
import tempfile
import unittest

from hia.platform.mempool_durable_node_v1 import qualify_main_followups_v5 as q
from hia.platform.worker_followup_main_profile_source_v1 import node as current_node
from hia.tests import test_mempool_durable_merged_children_profile_qualification_v3 as retained

FINITE_EDITS = [{"before":"import argparse\n","after":"import argparse\nimport copy\n"},{"before":"SELF = \"hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py\"","after":"SELF = \"hia/platform/mempool_durable_node_v1/qualify_combined_followups_v4.py\""},{"before":"CONTROL = \"hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py\"","after":"CONTROL = \"hia/tests/test_mempool_durable_combined_followups_qualification_v4.py\""},{"before":"QUALIFICATION_SCHEMA = \"trnm.worker-proc-children-merged-profile-full-node-qualification.v3\"","after":"RETAINED = \"hia/platform/mempool_durable_node_v1/qualify_merged_children_profile_v3.py\"\nRETAINED_IDENTITY = {\"bytes\": 40013, \"sha256\": \"1cf714250beea591ef9dc4f1e45707aa0b67e0bad8981d6b54e5a11208e7ef72\"}\nRETAINED_CONTROL = \"hia/tests/test_mempool_durable_merged_children_profile_qualification_v3.py\"\nRETAINED_CONTROL_IDENTITY = {\"bytes\": 41695, \"sha256\": \"e2b7c16fcede8b6110426effaf89e15f49b7794de46be673d6c77c95d658ccf5\"}\nQUALIFICATION_SCHEMA = \"trnm.combined-followups-full-node-qualification.v4\""},{"before":"ADMISSION_SCHEMA = \"trnm.worker-proc-children-merged-profile-full-node-inputs.v3\"","after":"ADMISSION_SCHEMA = \"trnm.combined-followups-full-node-inputs.v4\""},{"before":"def validate_current_publication(value):\n    \"\"\"Validate the exact current public reader interface, including all typed maps.\"\"\"\n    from hia.platform.worker_proc_children_merged_profile_source_v1 import node as current_node","after":"def validate_current_publication(value):\n    \"\"\"Validate the exact current public reader interface, including all typed maps.\"\"\"\n    from hia.platform.worker_followup_combined_profile_source_v1 import node as current_node"},{"before":"def run(root, head, baseline_root, source_parent_root, incoming_root, *, output,\n        standalone=True, target=None, extended=False, full_suite_timeout=7200):","after":"def run(root, head, baseline_root, source_parent_root, incoming_root,\n        publication_parent_root, subreaper_root, *, bounded_root, arm_child_root,\n        subreaper_parent_root, node_parent_root, output,\n        standalone=True, target=None, extended=False, full_suite_timeout=7200):"},{"before":"    roots, out, target = current_paths(\n        root, baseline_root, source_parent_root, incoming_root, out, target)\n    root, baseline_root, source_parent_root, incoming_root = roots","after":"    roots, out, target = current_paths(\n        root, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n        subreaper_root, out, target, bounded_root=bounded_root, arm_child_root=arm_child_root,\n        subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root)\n    (root, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n     subreaper_root, bounded_root, arm_child_root, subreaper_parent_root, node_parent_root) = roots"},{"before":"    integrated_before = current_node_admission(root, head, baseline_root, source_parent_root, incoming_root)","after":"    integrated_before = current_node_admission(root, head, baseline_root, source_parent_root,\n        incoming_root, publication_parent_root, subreaper_root, bounded_root=bounded_root,\n        arm_child_root=arm_child_root, subreaper_parent_root=subreaper_parent_root,\n        node_parent_root=node_parent_root)"},{"before":"        \"source_parent_root\": str(source_parent_root), \"incoming_root\": str(incoming_root),","after":"        \"source_parent_root\": str(source_parent_root), \"incoming_root\": str(incoming_root),\n        \"publication_parent_root\": str(publication_parent_root), \"subreaper_root\": str(subreaper_root),\n        \"bounded_root\": str(bounded_root), \"arm_child_root\": str(arm_child_root),\n        \"subreaper_parent_root\": str(subreaper_parent_root), \"node_parent_root\": str(node_parent_root),"},{"before":"        integrated_after = same_admission(integrated_before, current_node_admission(\n            root, head, baseline_root, source_parent_root, incoming_root))","after":"        integrated_after = same_admission(integrated_before, current_node_admission(\n            root, head, baseline_root, source_parent_root, incoming_root, publication_parent_root,\n            subreaper_root, bounded_root=bounded_root, arm_child_root=arm_child_root,\n            subreaper_parent_root=subreaper_parent_root, node_parent_root=node_parent_root))"}]
REPLACED_FUNCTIONS = ("current_node_admission", "current_paths", "same_admission", "main")

MAIN_FINITE_EDITS = [{'before': 'qualify_combined_followups_v4.py', 'after': 'qualify_main_followups_v5.py', 'count': 1}, {'before': 'test_mempool_durable_combined_followups_qualification_v4.py', 'after': 'test_node_main_followups_qualification.py', 'count': 1}, {'before': 'trnm.combined-followups-full-node-qualification.v4', 'after': 'trnm.main-followups-full-node-qualification.v5', 'count': 1}, {'before': 'trnm.combined-followups-full-node-inputs.v4', 'after': 'trnm.main-followups-full-node-inputs.v5', 'count': 1}, {'before': 'worker_followup_combined_profile_source_v1', 'after': 'worker_followup_main_profile_source_v1', 'count': 5}, {'before': 'subreaper_parent_root, node_parent_root):', 'after': 'subreaper_parent_root, node_parent_root, predecessor_root):', 'count': 2}, {'before': 'subreaper_parent_root, node_parent_root, output,', 'after': 'subreaper_parent_root, node_parent_root, predecessor_root, output,', 'count': 1}, {'before': 'node_parent_root=node_parent_root)', 'after': 'node_parent_root=node_parent_root, predecessor_root=predecessor_root)', 'count': 5}, {'before': 'subreaper_parent_root, node_parent_root) = roots', 'after': 'subreaper_parent_root, node_parent_root, predecessor_root) = roots', 'count': 1}, {'before': '"node_parent_root": str(node_parent_root),', 'after': '"node_parent_root": str(node_parent_root),\n        "predecessor_root": str(predecessor_root),', 'count': 1}, {'before': 'node_parent_root=args.node_parent_root, output=args.output,', 'after': 'node_parent_root=args.node_parent_root, predecessor_root=args.predecessor_root,\n                 output=args.output,', 'count': 1}, {'before': 'parser.add_argument("--node-parent-root", type=Path, required=True)', 'after': 'parser.add_argument("--node-parent-root", type=Path, required=True)\n    parser.add_argument("--predecessor-root", type=Path, required=True)', 'count': 1}, {'before': 'all nine genuine histories', 'after': 'all ten genuine histories', 'count': 1}, {'before': 'full combined Node qualifier', 'after': 'full main Node qualifier', 'count': 1}, {'before': 'current combined Node publication', 'after': 'current main Node publication', 'count': 1}, {'before': 'complete actual ten-root source context', 'after': 'complete actual eleven-root source context', 'count': 1}, {'before': 'outside all ten source worktrees', 'after': 'outside all eleven source worktrees', 'count': 1}, {'before': 'complete current combined Node admission', 'after': 'complete current main Node admission', 'count': 1}, {'before': 'all nine exact historical roles required', 'after': 'all ten exact historical roles required', 'count': 1}, {'before': 'current Node/consumer/ten-root admission', 'after': 'current Node/consumer/eleven-root admission', 'count': 1}, {'before': 'anchors = {**core.history.HISTORICAL_ROOTS, **core.history.ANCHORS}', 'after': 'anchors = {**core.history.HISTORICAL_ROOTS, **core.history.ANCHORS,\n               "predecessor": core.history.PREDECESSOR}', 'count': 1}, {'before': 'roles = set(core.history.HISTORICAL_ROOTS) | set(core.history.ANCHORS)', 'after': 'roles = set(core.history.HISTORICAL_ROOTS) | set(core.history.ANCHORS) | {"predecessor"}', 'count': 1}, {'before': '(RETAINED_CONTROL, RETAINED_CONTROL_IDENTITY)):', 'after': '(RETAINED_CONTROL, RETAINED_CONTROL_IDENTITY), *PREDECESSOR_CONSUMERS.items()):', 'count': 1}, {'before': 'root, {SELF, CONTROL, ORIGINAL, RETAINED, RETAINED_CONTROL}, ())', 'after': 'root, {SELF, CONTROL, ORIGINAL, RETAINED, RETAINED_CONTROL, *PREDECESSOR_CONSUMERS}, ())', 'count': 1}, {'before': 'LOADED = Path(__file__).read_bytes()', 'after': "PREDECESSOR_QUALIFIER = 'hia/platform/mempool_durable_node_v1/qualify_combined_followups_v4.py'\nPREDECESSOR_CONTROL = 'hia/tests/test_mempool_durable_combined_followups_qualification_v4.py'\nPREDECESSOR_CONSUMERS = {'hia/platform/mempool_durable_node_v1/qualify_combined_followups_v4.py': {'bytes': 45145, 'sha256': '3e48a25ee1229a1d775d816d2e9702bdf53df05ce6ee667acdf264729b32b2fe'}, 'hia/tests/test_mempool_durable_combined_followups_qualification_v4.py': {'bytes': 22754, 'sha256': 'cd99bc8b81bbe81df4cdf1516bde28d11077358b78e4167bc40ddbe7d782e0b2'}}\nLOADED = Path(__file__).read_bytes()", 'count': 1}, {'before': '    baseline = core.baseline_snapshot("node", roots["baseline"])', 'after': '\n    predecessor = roots["predecessor"]\n    predecessor_captured = core.capture(predecessor, PREDECESSOR_CONSUMERS)\n    for name, (raw, row) in predecessor_captured.items():\n        publish.require(core.identity(raw) == PREDECESSOR_CONSUMERS[name]\n                        and row["mode"] == 0o644 and raw == core.read(root, name)[0],\n                        "genuine predecessor consumer or current retained bytes differ: " + name)\n    core.committed_files(predecessor, core.history.PREDECESSOR["commit"], predecessor_captured)\n    baseline = core.baseline_snapshot("node", roots["baseline"])', 'count': 1}, {'before': '    core.baseline_unchanged(baseline)', 'after': '    core.unchanged(predecessor, predecessor_captured)\n    core.baseline_unchanged(baseline)', 'count': 1}, {'before': '        "committed_consumer_sources_verified": True,\n        "ordinary_node_execution_qualified": False,\n    }', 'after': '        "committed_consumer_sources_verified": True,\n        "predecessor_consumer_physical": {name: row for name, (_, row)\n            in sorted(predecessor_captured.items())},\n        "committed_predecessor_consumer_sources_verified": True,\n        "ordinary_node_execution_qualified": False,\n    }', 'count': 1}, {'before': '                "ordinary_node_execution_qualified"}', 'after': '                "ordinary_node_execution_qualified", "predecessor_consumer_physical",\n                "committed_predecessor_consumer_sources_verified"}', 'count': 1}, {'before': '    validate_current_publication(value["publication"])', 'after': '\n    predecessor = value["predecessor_consumer_physical"]\n    publish.require(type(predecessor) is dict and set(predecessor) == set(PREDECESSOR_CONSUMERS)\n                    and value["committed_predecessor_consumer_sources_verified"] is True,\n                    "both genuine predecessor consumer sources must remain committed")\n    for name, row in predecessor.items():\n        publish.require(type(row) is dict and set(row) == {"bytes", "sha256", "mode", "state"}\n                        and {key: row[key] for key in ("bytes", "sha256")} == PREDECESSOR_CONSUMERS[name]\n                        and type(row["mode"]) is int and row["mode"] == 0o644\n                        and type(row["state"]) is list and len(row["state"]) == 9\n                        and all(type(value) is int for value in row["state"]),\n                        "complete genuine predecessor consumer physical state required")\n    validate_current_publication(value["publication"])', 'count': 1}]

def reverse_main_source(raw):
    for row in reversed(MAIN_FINITE_EDITS):
        if raw.count(row["after"]) != row["count"]:
            raise ValueError("finite main source edit changed its exact extent")
        raw = raw.replace(row["after"], row["before"])
    if q.publish.identity(raw.encode()) != q.PREDECESSOR_CONSUMERS[q.PREDECESSOR_QUALIFIER]:
        raise ValueError("complete original combined consumer source differs")
    return raw

def function_text(raw, name):
    node = next(x for x in ast.parse(raw).body if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef))
                and x.name == name)
    lines = raw.splitlines(keepends=True)
    start, end = node.lineno - 1, node.end_lineno
    while end < len(lines) and not lines[end].strip():
        end += 1
    return "".join(lines[start:end])

def reverse_source(raw, original):
    raw = reverse_main_source(raw)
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


def admission_fixture():
    history = current_node.core.history
    empty = history.identity(b"")
    roles = tuple(history.HISTORICAL_ROOTS) + tuple(history.ANCHORS) + ("predecessor",)
    roots = {"current": "/fixture/current", **{role: "/fixture/" + role for role in roles}}
    record = main_record_fixture(history, roots, current_name="fixture/current-source.py")
    predecessor = {
        name: {**identity, "mode": 0o644,
               "state": [1, 2, 33188, 1, 1000, 1000, identity["bytes"], 123, 124]}
        for name, identity in q.PREDECESSOR_CONSUMERS.items()}
    return {"schema": q.ADMISSION_SCHEMA, "root": roots["current"],
            "head": "a" * 40, "tree": "b" * 40, "status": dict(empty),
            "historical_roots": {role: roots[role] for role in roles},
            "publication": publication_fixture(), "source_record": record,
            "historical_domains": {role: {"root": roots[role], "head": "c" * 40,
                    "tree": "d" * 40, "status": dict(empty), "logical_index": dict(empty),
                    "index_flags": dict(empty)} for role in roles},
            "baseline_native_physical": {"fixture/baseline.py": {"bytes": 1, "mode": 0o600,
                                             "state": {"inode": 303, "ctime_ns": 404}}},
            "consumer_sources": ["fixture/consumer.py"],
            "physical_sources": {"fixture/current-source.py": {"bytes": 1, "mode": 0o644,
                                      "state": {"inode": 101, "ctime_ns": 202}}},
            "committed_consumer_sources_verified": True,
            "predecessor_consumer_physical": predecessor,
            "committed_predecessor_consumer_sources_verified": True,
            "ordinary_node_execution_qualified": False}


def fixture_roots(base):
    histories = [base / ("root-" + str(i)) for i in range(10)]
    for path in histories:
        path.mkdir()
    return [q.ROOT, *histories]

def paths_call(roots, output, target=None):
    return q.current_paths(*roots[:6], output, target, bounded_root=roots[6],
                           arm_child_root=roots[7], subreaper_parent_root=roots[8],
                           node_parent_root=roots[9], predecessor_root=roots[10])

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
            "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root"))
        for name in ("bounded_root", "arm_child_root", "subreaper_parent_root", "node_parent_root", "predecessor_root"):
            self.assertEqual(args[name].kind, inspect.Parameter.KEYWORD_ONLY)
            self.assertIs(args[name].default, inspect.Parameter.empty)
        source = inspect.getsource(q.main)
        for flag in ("baseline", "source-parent", "incoming", "publication-parent", "subreaper",
                     "bounded", "arm-child", "subreaper-parent", "node-parent", "predecessor"):
            self.assertIn('parser.add_argument("--' + flag + '-root", type=Path, required=True)', source)

    def test_real_combined_route_and_self_sources_are_explicit(self):
        source = inspect.getsource(q.current_node_admission)
        self.assertIn("from hia.platform.worker_followup_main_profile_source_v1 import node", source)
        self.assertIn("core.context_call(current_node.verify_existing, context)", source)
        self.assertIn("core.context_call(core.history.prepare_record, context)", source)
        self.assertIn("core.revalidate(context, record)", source)
        self.assertIn("{SELF, CONTROL, ORIGINAL, RETAINED, RETAINED_CONTROL, *PREDECESSOR_CONSUMERS}", source)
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
                        subreaper_parent_root=roots[8], node_parent_root=roots[9], predecessor_root=roots[10])

    def test_each_historical_alias_is_rejected_before_any_output(self):
        with tempfile.TemporaryDirectory() as value:
            base = Path(value); roots = fixture_roots(base); output = base / "out"
            for i in range(1, 11):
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
            row["argv"][5] = "pycache_prefix=/tmp/trnm-main-predecessor-pycache-12345678"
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
                      "subreaper_parent_root": roots[8], "node_parent_root": roots[9], "predecessor_root": roots[10],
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


class MainNodeQualificationControls(unittest.TestCase):
    def test_complete_main_inverse_recovers_true_predecessor_consumer(self):
        raw = Path(q.__file__).read_text()
        before = (q.ROOT / q.PREDECESSOR_QUALIFIER).read_bytes()
        self.assertEqual(reverse_main_source(raw).encode(), before)
        self.assertEqual(q.publish.identity(before),
                         q.PREDECESSOR_CONSUMERS[q.PREDECESSOR_QUALIFIER])
        self.assertEqual(q.publish.identity((q.ROOT / q.PREDECESSOR_CONTROL).read_bytes()),
                         q.PREDECESSOR_CONSUMERS[q.PREDECESSOR_CONTROL])

    def test_predecessor_is_required_keyword_and_cannot_alias_another_domain(self):
        args = inspect.signature(q.current_node_admission).parameters
        self.assertEqual(args["predecessor_root"].kind, inspect.Parameter.KEYWORD_ONLY)
        self.assertIs(args["predecessor_root"].default, inspect.Parameter.empty)
        with tempfile.TemporaryDirectory() as folder:
            roots = fixture_roots(Path(folder))
            with self.assertRaises(TypeError):
                q.current_paths(*roots[:6], Path(folder) / "out", None,
                    bounded_root=roots[6], arm_child_root=roots[7],
                    subreaper_parent_root=roots[8], node_parent_root=roots[9])
            for role in range(10):
                aliased = list(roots); aliased[10] = roots[role]
                with self.subTest(role=role), self.assertRaises(ValueError):
                    paths_call(aliased, Path(folder) / "out")
            self.assertFalse((Path(folder) / "out").exists())

    def test_old_combined_epoch_cannot_be_relabelled_as_main_publication(self):
        value = publication_fixture()
        value["source_epoch"] = copy.deepcopy(current_node.core.history.LEGACY_TRANSITION["identity"])
        with self.assertRaises(ValueError):
            q.validate_current_publication(value)

    def test_all_three_main_genuine_ancestry_obligations_are_required(self):
        for field in ("genuine_predecessor_verified", "actual_main_ancestor_verified",
                      "genuine_task_directory_ancestor_verified"):
            for value in (False, 1):
                row = admission_fixture()
                actual = row["source_record"]["actual_source_contract_observation"]
                actual[field] = value
                row["source_record"]["view"]["source_contract"] = current_node.core.history.contract_binding(actual)
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    q.admission_binding(row)

    def test_real_predecessor_commit_tree_and_complete_stream_binding_are_strict(self):
        for field, value in (("expected_head", "f" * 40), ("source_tree", "e" * 40),
                             ("transition_identity", {"bytes": 0, "sha256": "0" * 64})):
            row = admission_fixture()
            actual = row["source_record"]["actual_source_contract_observation"]
            actual["genuine_predecessor_observations"][0]["actual_source_contract_observation"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                q.admission_binding(row)
        row = admission_fixture()
        row["source_record"]["actual_source_contract_observation"]["historical_executions"][0]["stdout"]["bytes"] += 1
        with self.assertRaises(ValueError):
            q.admission_binding(row)

    def test_complete_predecessor_consumer_physical_domain_cannot_be_omitted(self):
        before = admission_fixture()
        for name in q.PREDECESSOR_CONSUMERS:
            changed = copy.deepcopy(before); del changed["predecessor_consumer_physical"][name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                q.admission_binding(changed)
            changed = copy.deepcopy(before); changed["predecessor_consumer_physical"][name]["state"][0] = True
            with self.subTest(typed=name), self.assertRaises(ValueError):
                q.admission_binding(changed)
            changed = copy.deepcopy(before); changed["predecessor_consumer_physical"][name]["state"][1] += 1
            with self.subTest(interval=name), self.assertRaises(ValueError):
                q.same_admission(before, changed)
        changed = copy.deepcopy(before)
        changed["committed_predecessor_consumer_sources_verified"] = 1
        with self.assertRaises(ValueError):
            q.admission_binding(changed)


def load_tests(loader, tests, pattern):
    suite = unittest.TestSuite()
    suite.addTests(loader.loadTestsFromModule(retained))
    suite.addTests(loader.loadTestsFromTestCase(CombinedFollowupNodeQualificationControls))
    suite.addTests(loader.loadTestsFromTestCase(MainNodeQualificationControls))
    return suite

if __name__ == "__main__":
    unittest.main()
