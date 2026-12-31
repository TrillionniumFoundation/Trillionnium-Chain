"""Controls for actual current registry admission and exact retained source proofs."""
from __future__ import annotations

import ast
from contextlib import contextmanager
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_registry_current_v1 import derive, dual_arch, source_history as history
from hia.platform.worker_profiles_dual_arch_v1 import rebind as original

ROOT = Path(__file__).resolve().parents[2]


@contextmanager
def fixture():
    value = history.contract(ROOT)
    with tempfile.TemporaryDirectory(prefix="worker-registry-controls-") as folder:
        root = Path(folder).resolve()
        names = set(history.SOURCES) | set(history.PATHS) | set(value["original_readers"])
        for name in names:
            raw, pin = history.read(ROOT / name)
            history.put(root / name, raw, pin["mode"])
        history.git(root, "init", "-q", "-b", "feature/chain-hia-native")
        history.attach_history(ROOT, root)
        yield root


def replace(path, data, mode=0o644):
    path.write_bytes(data)
    path.chmod(mode)


class CurrentRegistryHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.value = history.contract(ROOT)
        cls.derivations = derive.verify(ROOT, cls.value)
        cls.contract, cls.captured, cls.previous = dual_arch.inputs()

    def test_exact_two_transitions_and_both_roundtrips(self):
        self.assertEqual(tuple(self.value["files"]), history.PATHS)
        for path, row in self.value["files"].items():
            current = history.read(ROOT / path)[0]
            old = history.git(ROOT, "show", history.BASE + ":" + path)
            self.assertEqual(history.strict.project(current, row, reverse=True), old)
            self.assertEqual(history.strict.project(old, row, reverse=False), current)

    def test_registry_adds_only_the_declared_oracle_entry(self):
        path = history.PATHS[0]
        old = json.loads(history.git(ROOT, "show", history.BASE + ":" + path))
        current = json.loads(history.read(ROOT / path)[0])
        self.assertEqual(set(current), set(old))
        self.assertEqual(set(current["includes"]) - set(old["includes"]),
                         {
                             "platform/oracle_id_callable_v1/entry.hepta",
                             "platform/confirmation_query_v1/query.hepta",
                             "platform/oracle_deviation_callable_v1/entry.hepta",
                             "platform/oracle_policy_callable_v1/entry.hepta",
                             "platform/oracle_snapshot_guards_callable_v1/entry.hepta",
                         })
        self.assertEqual({name: current["includes"][name] for name in old["includes"]},
                         old["includes"])
        self.assertEqual({name: current[name] for name in old if name != "includes"},
                         {name: old[name] for name in old if name != "includes"})

    def test_original_280_guard_really_runs_and_preserves_current_inputs(self):
        proof = self.contract["registry_current_source_proof"]
        self.assertEqual(proof["kind"], "x64")
        self.assertEqual(proof["original_guard_count"], 280)
        self.assertEqual(proof["original_guard_returncode"], 0)
        self.assertFalse(proof["historical_guard_is_current_native_qualification"])
        raw = proof["original_guard_stdout_utf8"].encode()
        self.assertEqual(history.identity(raw), proof["original_guard_stdout"])
        observed = json.loads(raw)
        for path in history.PATHS:
            self.assertEqual(observed["sources"][path], self.value["files"][path]["prior"])
            self.assertEqual(history.identity(history.read(ROOT / path)[0]),
                             self.value["files"][path]["current"])
        self.assertTrue(proof["physical_current_interval_unchanged"])

    def test_unchanged_original_guard_still_refuses_current_bytes(self):
        with self.assertRaisesRegex(ValueError, "unchanged retained HIA reader or program"):
            original.inputs()

    def test_complete_new_import_and_proof_sources_are_bound(self):
        self.assertTrue(set(history.SOURCES).issubset(self.captured))
        self.assertIn("hia/tests/worker_audit_arm_source_view_v1.py", self.captured)
        self.assertEqual(self.captured[history.SELF][0], history.LOADED)

    def test_native_method_signatures_and_bodies_are_preserved(self):
        for row in self.derivations.values():
            self.assertTrue(row["methods"])
        ns = history.HERE
        for target in ("collector.py", "arm_decisions.py", "arm_collector.py"):
            self.assertEqual(self.derivations[ns + target]["changed_method_bodies"], [])
        self.assertEqual(self.derivations[ns + "dual_arch.py"]["changed_method_bodies"],
                         ["build", "inputs"])
        self.assertEqual(self.derivations[ns + "arm_history.py"]["changed_method_bodies"],
                         ["current_sources"])
        old = ast.parse(history.read(ROOT / "hia/platform/worker_profiles_dual_arch_v1/rebind.py")[0])
        new = ast.parse(history.read(ROOT / (ns + "dual_arch.py"))[0])
        select = lambda module: next(node for node in module.body
                                    if isinstance(node, ast.FunctionDef) and node.name == "original_command")
        self.assertEqual(ast.dump(select(old)), ast.dump(select(new)))
        self.assertIn("timeout=2400", ast.unparse(select(new)))

    def test_unreviewed_component_mutation_is_rejected(self):
        with fixture() as root:
            path = root / history.PATHS[0]
            replace(path, path.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "source identity differs"):
                history.contract(root)

    def test_unreviewed_collection_mutation_is_rejected(self):
        with fixture() as root:
            path = root / history.PATHS[1]
            replace(path, path.read_bytes().replace(b"240", b"241", 1))
            with self.assertRaisesRegex(ValueError, "source identity differs"):
                history.contract(root)

    def test_current_source_mode_is_not_normalized(self):
        with fixture() as root:
            (root / history.PATHS[0]).chmod(0o600)
            with self.assertRaisesRegex(ValueError, "round trip differs"):
                history.contract(root)

    def test_original_reader_mutation_is_rejected(self):
        with fixture() as root:
            path = root / "hia/platform/worker_profiles_dual_arch_v1/rebind.py"
            replace(path, path.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "unchanged original registry reader differs"):
                history.contract(root)

    def test_missing_original_reader_is_rejected(self):
        with fixture() as root:
            (root / "hia/platform/worker_profiles_dual_arch_v1/rebind.py").unlink()
            with self.assertRaises((ValueError, FileNotFoundError)):
                history.contract(root)

    def test_derived_reader_mutation_is_rejected(self):
        with fixture() as root:
            path = root / (history.HERE + "arm_decisions.py")
            replace(path, path.read_bytes() + b"\n")
            with mock.patch.object(derive, "ROOT", root):
                with self.assertRaisesRegex(ValueError, "actual finite successor derivation differs"):
                    derive.verify(root)

    def test_duplicate_contract_key_is_rejected_even_with_matching_digest(self):
        with fixture() as root:
            path = root / history.CONTRACT
            raw = path.read_bytes()
            raw = raw.replace(b'{\n', b'{\n  "schema": "duplicate",\n', 1)
            replace(path, raw)
            with mock.patch.object(history, "CONTRACT_SHA256", hashlib.sha256(raw).hexdigest()):
                with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
                    history.document(root)

    def test_missing_inverse_or_original_reader_cannot_shrink_contract(self):
        for field in ("files", "original_readers", "derivations"):
            with self.subTest(field=field), fixture() as root:
                value = copy.deepcopy(self.value)
                value[field].pop(next(iter(value[field])))
                raw = history.encoded(value)
                replace(root / history.CONTRACT, raw)
                with mock.patch.object(history, "CONTRACT_SHA256", hashlib.sha256(raw).hexdigest()):
                    with self.assertRaisesRegex(ValueError, "exact registry and collection transition"):
                        history.document(root)

    def test_overlap_or_literal_change_cannot_pass_inverse(self):
        row = copy.deepcopy(self.value["files"][history.PATHS[0]])
        raw = history.read(ROOT / history.PATHS[0])[0]
        row["hunks"][0]["current_start"] += 1
        with self.assertRaises(ValueError):
            history.strict.project(raw, row, reverse=True)
        row = copy.deepcopy(self.value["files"][history.PATHS[0]])
        row["hunks"][0]["current"] = "!" + row["hunks"][0]["current"][1:]
        with self.assertRaises(ValueError):
            history.strict.project(raw, row, reverse=True)

    def test_derivation_literal_count_and_method_change_are_rejected(self):
        operations = [{"old": "a", "new": "b", "count": 1}]
        with self.assertRaisesRegex(ValueError, "derivation seam differs"):
            derive.transformed(b"aa", operations)
        with self.assertRaisesRegex(ValueError, "bounded exact derivation"):
            derive.transformed(b"a", [{"old": "a", "new": "b", "count": 0}])

    def test_missing_or_changed_current_binding_inputs_are_rejected(self):
        sources = {name: history.identity(raw) for name, (raw, _) in self.captured.items()}
        history.binding(sources)
        missing = dict(sources)
        missing.pop(history.PATHS[0])
        with self.assertRaisesRegex(ValueError, "complete published registry"):
            history.binding(missing)
        wrong = copy.deepcopy(sources)
        wrong[history.PATHS[0]]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "published current registry transition"):
            history.binding(wrong)

    def test_arm_profile_additions_are_finite_and_not_node_outputs(self):
        for profile, names in self.value["arm_additions"].items():
            self.assertEqual(history.arm_additions(profile), set(names))
            self.assertFalse(any(name.startswith(
                "trillionnium/crates/trnm-sqlite-io-boundary/native/") for name in names))
        with self.assertRaisesRegex(ValueError, "unreviewed ARM registry profile"):
            history.arm_additions("not-a-profile")


TASK_FIXTURE_SHA256 = "0dc2b0e55c97e2e824355a5a4dccb1fe4900978b85a9978e343cd87c9c1ad07a"


def task_receipt_fixture(root=ROOT):
    import base64
    import zlib
    from hia.platform.worker_registry_current_v1 import task_binding
    raw, pin = history.read(root / task_binding.FIXTURE)
    history.need(pin["mode"] == 0o644 and history.identity(raw)["sha256"] == TASK_FIXTURE_SHA256,
                 "complete actual native Task control fixture differs")
    value = history.strict.exact_json(raw)
    history.need(history.encoded(value) == raw
                 and value["schema"] == "trnm.actual-task-receipt-fixture.v1"
                 and set(value["files"]) == {"program.o", "bounded-program.o", "core.json",
                                             "receipt.json", "bounded-receipt.json"},
                 "exact actual Task fixture document required")
    files = {}
    for name, row in value["files"].items():
        history.need(set(row) == {"bytes", "sha256", "mode", "zlib_base64"}
                     and type(row["bytes"]) is int and 0 < row["bytes"] <= 300000,
                     "bounded complete native fixture row required")
        compressed = base64.b64decode(row["zlib_base64"], validate=True)
        decoder = zlib.decompressobj()
        decoded = decoder.decompress(compressed, row["bytes"] + 1)
        history.need(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail
                     and history.identity(decoded) == {key: row[key] for key in ("bytes", "sha256")},
                     "actual native fixture bytes or complete compressed stream differ")
        files[name] = decoded
    return files


class CurrentTaskReceiptTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.platform.worker_registry_current_v1 import task_binding
        cls.task = task_binding
        cls.files = task_receipt_fixture()
        cls.value = history.contract(ROOT)

    def verify(self, files=None):
        files = self.files if files is None else files
        return self.task.verify(files["program.o"], files["receipt.json"], files["core.json"],
                                files["bounded-program.o"], files["bounded-receipt.json"])

    def changed(self, name, change, *, relink=False):
        files = dict(self.files)
        value = self.task.original.document(files[name])
        change(value)
        files[name] = history.encoded(value)
        if relink:
            current = self.task.original.document(files["receipt.json"])
            current["bounded_reference"]["receipt"] = history.identity(files["bounded-receipt.json"])
            files["receipt.json"] = history.encoded(current)
        return files

    def test_actual_current_guard_executes_original_and_keeps_complete_artifacts(self):
        before = {name: history.identity(raw) for name, raw in self.files.items()}
        result = self.verify()
        proof = result["current_registry_proof"]
        original_guard = proof["actual_original_guard"]
        self.assertEqual(original_guard["returncode"], 0)
        self.assertEqual(history.identity(original_guard["stdout_utf8"].encode()), original_guard["stdout"])
        self.assertEqual(original_guard["original_guard_result"]["source_inputs"]["hia/components.json"]
                         ["sha256"], self.value["files"]["hia/components.json"]["prior"]["sha256"])
        self.assertEqual(result["source_inputs"]["hia/components.json"]["sha256"],
                         self.value["files"]["hia/components.json"]["current"]["sha256"])
        self.assertEqual(proof["complete_current_receipt"], before["receipt.json"])
        self.assertEqual(proof["complete_current_bounded_receipt"], before["bounded-receipt.json"])
        self.assertTrue(result["complete_receipts_checked"])
        self.assertFalse(result["receipt_output_path_is_only_location_projection"])
        self.assertTrue(original_guard["original_guard_result"]["receipt_output_path_is_only_location_projection"])
        self.assertFalse(original_guard["native_compiler_or_consumer_executed_in_proof_view"])
        self.assertFalse(proof["actual_native_objects_or_receipts_rewritten"])
        self.assertFalse(proof["current_native_registry_restored_to_prior"])
        self.assertEqual(before, {name: history.identity(raw) for name, raw in self.files.items()})

    def test_complete_receipt_round_trip_has_only_one_leaf_and_derived_raw_pin(self):
        projected = self.task.project_receipts(self.files["receipt.json"],
                                              self.files["bounded-receipt.json"],
                                              reverse=True, value=self.value)
        restored = self.task.project_receipts(*projected, reverse=False, value=self.value)
        self.assertEqual(restored, (self.files["receipt.json"], self.files["bounded-receipt.json"]))
        current = self.task.original.document(self.files["receipt.json"])
        bounded = self.task.original.document(self.files["bounded-receipt.json"])
        expected_current, expected_bounded = copy.deepcopy(current), copy.deepcopy(bounded)
        for value in (expected_current, expected_bounded):
            value["chain_migration"]["inputs"][1]["sha256"] = self.value["files"]["hia/components.json"]["prior"]["sha256"]
        expected_current["bounded_reference"]["receipt"] = history.identity(history.encoded(expected_bounded))
        self.assertEqual(projected, (history.encoded(expected_current), history.encoded(expected_bounded)))
        self.assertEqual(current["entry_preservation"], expected_current["entry_preservation"])
        normalized = dict(expected_bounded, output="<external-output>")
        self.assertEqual(history.identity(self.task.original.canonical(normalized))["sha256"],
                         self.task.original.REFERENCE_RECEIPT_BODY_SHA256)

    def test_original_fixed_guard_still_rejects_actual_current_receipt(self):
        with self.assertRaisesRegex(ValueError, "Every original bounded receipt field"):
            self.task.original.verify(self.files["program.o"], self.files["receipt.json"],
                                      self.files["core.json"], self.files["bounded-program.o"],
                                      self.files["bounded-receipt.json"])
        self.assertEqual(self.task.original.REFERENCE_RECEIPT_BODY_SHA256,
                         "f96097bb36e599a41f858932b3c9ded78e618533bcb95465e5a56d634825137f")

    def test_extra_bounded_field_is_rejected(self):
        files = self.changed("bounded-receipt.json", lambda value: value.update(unreviewed=True), relink=True)
        with self.assertRaises(ValueError):
            self.verify(files)

    def test_extra_actual_field_is_rejected(self):
        files = self.changed("receipt.json", lambda value: value.update(unreviewed=True))
        with self.assertRaises(ValueError):
            self.verify(files)

    def test_boolean_integer_type_substitution_is_rejected(self):
        files = self.changed("receipt.json", lambda value: value["claims"].update(shared_bounded_api_modified=0))
        with self.assertRaisesRegex(ValueError, "field type differs"):
            self.verify(files)

    def test_wrong_component_leaf_is_rejected(self):
        files = self.changed("bounded-receipt.json",
                             lambda value: value["chain_migration"]["inputs"][1].update(sha256="0" * 64),
                             relink=True)
        with self.assertRaises(ValueError):
            self.verify(files)

    def test_wrong_bounded_raw_identity_is_rejected(self):
        files = self.changed("receipt.json",
                             lambda value: value["bounded_reference"]["receipt"].update(sha256="0" * 64))
        with self.assertRaisesRegex(ValueError, "complete actual bounded receipt identity"):
            self.verify(files)

    def test_original_component_receipt_cannot_claim_current_source(self):
        files = dict(self.files)
        files["receipt.json"], files["bounded-receipt.json"] = self.task.project_receipts(
            files["receipt.json"], files["bounded-receipt.json"], reverse=True, value=self.value)
        with self.assertRaises(ValueError):
            self.verify(files)

    def test_duplicate_json_keys_are_rejected(self):
        files = dict(self.files)
        files["receipt.json"] = files["receipt.json"].replace(b"{\n", b'{\n  "schema": "duplicate",\n', 1)
        with self.assertRaisesRegex(ValueError, "Duplicate receipt key"):
            self.verify(files)

    def test_noncanonical_receipt_is_rejected(self):
        files = dict(self.files)
        files["receipt.json"] += b" "
        with self.assertRaisesRegex(ValueError, "Complete canonical"):
            self.verify(files)

    def test_wrong_objects_or_core_are_rejected(self):
        for name in ("program.o", "bounded-program.o", "core.json"):
            with self.subTest(name=name):
                files = dict(self.files)
                files[name] = files[name][:-1] + bytes([files[name][-1] ^ 1])
                with self.assertRaisesRegex(ValueError, "complete actual current Task object"):
                    self.verify(files)

    def test_unrelated_compiler_or_core_receipt_change_is_rejected(self):
        files = self.changed("bounded-receipt.json",
                             lambda value: value.update(core_sha256="0" * 64), relink=True)
        with self.assertRaises(ValueError):
            self.verify(files)

    def test_noncanonical_output_path_is_rejected_by_original_guard(self):
        files = self.changed("receipt.json", lambda value: value.update(output="/tmp/../unreviewed.o"))
        with self.assertRaisesRegex(ValueError, "unchanged original Task receipt guard"):
            self.verify(files)

    def test_retained_first_current_receipt_cannot_claim_merged_source(self):
        import base64
        import zlib
        raw, pin = history.read(ROOT / (history.HERE + "task-receipt-fixture-v1.json"))
        self.assertEqual({"bytes": pin["bytes"], "sha256": pin["sha256"]}, {
            "bytes": 49696,
            "sha256": "5707d04951b6386ec92bee8ddf3f36898d7b2962d98c5e19644c8e236c115d39",
        })
        value = history.strict.exact_json(raw)
        files = {}
        for name, row in value["files"].items():
            decoder = zlib.decompressobj()
            data = decoder.decompress(base64.b64decode(row["zlib_base64"], validate=True),
                                      row["bytes"] + 1)
            self.assertTrue(decoder.eof)
            self.assertFalse(decoder.unused_data or decoder.unconsumed_tail)
            self.assertEqual(history.identity(data),
                             {key: row[key] for key in ("bytes", "sha256")})
            files[name] = data
        with self.assertRaisesRegex(ValueError, "complete fixed current-registry bounded receipt"):
            self.verify(files)

    def test_packager_and_task_original_methods_and_budgets_are_unchanged(self):
        result = derive.verify(ROOT)
        for name in ("task.py", "task_static_build.py"):
            self.assertEqual(result[history.HERE + name]["changed_method_bodies"], [])
        from hia.platform.worker_registry_current_v1 import task_static_build
        source = history.read(ROOT / (history.HERE + "task_static_build.py"))[0].decode()
        self.assertIn('timeout=90', source)
        self.assertEqual(task_static_build.HERE,
                         ROOT / "hia/platform/worker_task_lock_aarch64_v1")
        self.assertIn(history.HERE + "task_binding.py", task_static_build.sources())


if __name__ == "__main__":
    unittest.main()
