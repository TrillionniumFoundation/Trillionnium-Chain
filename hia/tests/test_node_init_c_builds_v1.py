"""Finite C-evidence checks using genuine recovered bytes and mapped temp paths.

No native command runs. Eight-slot positive fixtures replicate one real C
build into declared temporary roles solely to test the conjunction; they do
not assert that eight real builds executed. Original recovery files stay intact.
"""
from __future__ import annotations
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest import mock
import uuid
import zlib

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
FIXTURE_PATH = ROOT / "hia/platform/node_init_build_inputs_v1/c_build_fixture_v1.json"
MAX_FIXTURE_BYTES = 4 * 1024 * 1024
PINS = {
    "selected-cargo-stdout.raw": (139553, "ee968a559d5cc1c2861eece8184c6fb91f7c4a63bd3bf5f9c42c003bf6800fa0"),
    "selected-build-script-output.raw": (154787, "81ddc2efe350c075d7f2f75e9d8adf4b38741a1c1ca7a4a0c7da07b4bb8d22d3"),
    "libtrnm_sqlite_layout_witness.a": (6360, "33bf4a3bb9e31a300f656cd33bd319874245c06bd2217dbe0eda25d7ec69a719"),
    "selected-cargo-metadata.json": (1165432, "ed483c5879be8c2c3212f77a7020403e266ff374b6527007331379e418a5993d"),
    "selected-metadata-command-stdout.raw": (747966, "ef85e77926cf994ab137d58b9cdeffef1bbe376489140fe469a74d532ca5cce0"),
}

def bounded_read(path, limit):
    with Path(path).open("rb") as stream:
        raw = stream.read(limit + 1)
    if len(raw) > limit:
        raise ValueError("Fixture input exceeds bound: " + str(path))
    return raw


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate fixture key: " + key)
        result[key] = value
    return result


def decode_fixture(document):
    if (not isinstance(document, dict)
            or set(document) != {"schema", "encoding", "scope", "files"}
            or document["schema"] != "trnm.node-init.c-build-fixture.v1"
            or document["encoding"] != "zlib+base64"
            or not isinstance(document["scope"], str)
            or not isinstance(document["files"], dict)
            or set(document["files"]) != set(PINS)):
        raise ValueError("Fixture envelope or exact five-file roster differs")
    data = {}
    for name, (size, digest) in PINS.items():
        row = document["files"][name]
        if (not isinstance(row, dict)
                or set(row) != {"bytes", "sha256", "zlib_base64"}
                or type(row["bytes"]) is not int or row["bytes"] != size
                or row["sha256"] != digest
                or not isinstance(row["zlib_base64"], str)
                or len(row["zlib_base64"]) > 4 * ((size + 4096 + 2) // 3)):
            raise ValueError("Fixture pin or encoded bound differs: " + name)
        compressed = base64.b64decode(row["zlib_base64"], validate=True)
        if len(compressed) > size + 4096:
            raise ValueError("Compressed fixture exceeds bound: " + name)
        decoder = zlib.decompressobj()
        raw = decoder.decompress(compressed, size + 1)
        if (len(raw) != size or not decoder.eof or decoder.unused_data
                or decoder.unconsumed_tail or hashlib.sha256(raw).hexdigest() != digest):
            raise ValueError("Complete fixture stream or identity differs: " + name)
        data[name] = raw
    return data


def load_fixture(path=FIXTURE_PATH, external_root=None):
    if external_root is not None:
        data = {}
        for name, (size, digest) in PINS.items():
            raw = bounded_read(Path(external_root) / name, size)
            if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("External fixture identity differs: " + name)
            data[name] = raw
        return data
    raw = bounded_read(path, MAX_FIXTURE_BYTES)
    return decode_fixture(json.loads(raw, object_pairs_hook=unique_keys))


DATA = load_fixture(external_root=os.environ.get("TRNM_NODE_C_OUTPUT_FIXTURE_ROOT"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name + uuid.uuid4().hex, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SOURCE_CASES = load(ROOT / "hia/tests/test_node_init_build_inputs_v1.py", "_bound_source_cases_")


class EmbeddedFixtureTests(unittest.TestCase):
    def setUp(self):
        self.blocker = mock.patch("subprocess.Popen", side_effect=AssertionError("No native process"))
        self.blocker.start()
        self.addCleanup(self.blocker.stop)

    def test_default_committed_fixture_contains_all_five_complete_raw_inputs(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            recovered = load_fixture()
        self.assertEqual(recovered, DATA)
        self.assertEqual(sum(map(len, recovered.values())), 2214098)
        for name, raw in recovered.items():
            self.assertEqual((len(raw), hashlib.sha256(raw).hexdigest()), PINS[name])

    def test_fixture_refuses_roster_pins_invalid_and_unbounded_streams(self):
        original = json.loads(bounded_read(FIXTURE_PATH, MAX_FIXTURE_BYTES))
        name = "libtrnm_sqlite_layout_witness.a"
        payload = base64.b64decode(original["files"][name]["zlib_base64"], validate=True)
        changes = (
            ("missing", lambda d: d["files"].pop(name)),
            ("bytes", lambda d: d["files"][name].update(bytes=1)),
            ("sha256", lambda d: d["files"][name].update(sha256="0" * 64)),
            ("base64", lambda d: d["files"][name].update(zlib_base64="!")),
            ("encoded-bound", lambda d: d["files"][name].update(zlib_base64="A" * 20000)),
            ("truncated", lambda d: d["files"][name].update(zlib_base64=base64.b64encode(payload[:-1]).decode())),
            ("trailing", lambda d: d["files"][name].update(zlib_base64=base64.b64encode(payload + b"extra").decode())),
            ("over-expansion", lambda d: d["files"][name].update(zlib_base64=base64.b64encode(zlib.compress(b"x" * (PINS[name][0] + 1))).decode())),
        )
        for label, change in changes:
            with self.subTest(boundary=label):
                document = copy.deepcopy(original)
                change(document)
                with self.assertRaises((ValueError, zlib.error)):
                    decode_fixture(document)

    def test_fixture_file_bound_and_duplicate_json_keys_are_enforced(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "fixture.json"
            path.write_bytes(b"x" * (MAX_FIXTURE_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "exceeds bound"):
                load_fixture(path)
            path.write_bytes(b'{"schema":1,"schema":2}')
            with self.assertRaisesRegex(ValueError, "Duplicate fixture key"):
                load_fixture(path)

    def test_optional_external_override_requires_the_same_complete_raw_pins(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for name, raw in DATA.items():
                (root / name).write_bytes(raw)
            self.assertEqual(load_fixture(external_root=root), DATA)
            name = "libtrnm_sqlite_layout_witness.a"
            (root / name).write_bytes(b"X" + DATA[name][1:])
            with self.assertRaisesRegex(ValueError, "identity differs"):
                load_fixture(external_root=root)
            (root / name).write_bytes(DATA[name] + b"x")
            with self.assertRaisesRegex(ValueError, "exceeds bound"):
                load_fixture(external_root=root)


def make_slots(policy, checker, native):
    """Map real bytes to private test paths; never modifies original records."""
    native.mkdir(parents=True)
    commands, artifacts, outputs, streams = [], {}, {}, {}
    metadata = json.loads(DATA["selected-cargo-metadata.json"])
    boundary = [p["id"] for p in metadata["packages"]
                if p["name"] == "trnm-sqlite-io-boundary"][0]
    original_lines = DATA["selected-cargo-stdout.raw"].splitlines(keepends=True)
    selected = [i for i, line in enumerate(original_lines)
                if (lambda row: row.get("reason") == "build-script-executed"
                    and row.get("package_id") == boundary)(json.loads(line))]
    assert len(selected) == 1
    original_event = json.loads(original_lines[selected[0]])

    def command(label, raw):
        path = native / "commands" / label / "stdout.raw"
        path.parent.mkdir(parents=True)
        path.write_bytes(raw)
        commands.append({"label": label, "returncode": 0, "timed_out": False,
                         "launch_error": None,
                         "stdout": {"path": str(path), **policy.identity(raw)}})
        streams[label] = path

    for mode in ("default", "selected"):
        (native / mode).mkdir()
        (native / mode / "cargo-metadata.json").write_bytes(DATA["selected-cargo-metadata.json"])
        command(mode + "-metadata", DATA["selected-metadata-command-stdout.raw"])
        for action, role in checker.ROLES:
            label = mode + "-" + action
            out = native / "targets" / mode / role / "build" / "boundary" / "out"
            out.mkdir(parents=True)
            event = copy.deepcopy(original_event)
            old_out = event["out_dir"]
            event["out_dir"] = str(out)
            event["linked_paths"] = ["native=" + str(out)
                                     for _ in original_event["linked_paths"]]
            lines = list(original_lines)
            lines[selected[0]] = (json.dumps(event, separators=(",", ":")) + "\n").encode()
            command(label, b"".join(lines))
            output = out.parent / "output"
            output.write_bytes(DATA["selected-build-script-output.raw"].replace(
                old_out.encode(), str(out).encode()))
            archive = out / "libtrnm_sqlite_layout_witness.a"
            archive.write_bytes(DATA["libtrnm_sqlite_layout_witness.a"])
            artifacts[label], outputs[label] = archive, output
    return {"commands": commands}, {"archives": artifacts, "outputs": outputs, "streams": streams}


class CBuildEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.bound = SOURCE_CASES.BuildInputSourceTests("runTest")
        self.bound.setUp()
        self.addCleanup(self.bound.doCleanups)
        self.policy, self.checker = self.bound.policy, self.bound.c_builds
        self.controller = self.bound.controller
        self.root, self.base = self.bound.root, self.bound.base
        self.native = self.base / "native"
        self.report, self.files = make_slots(self.policy, self.checker, self.native)
        self.captures = self.base / "captures"

    def collect(self):
        return self.checker.collect(self.policy, self.root, self.native, self.report, self.captures)

    def row(self, result, label="selected-ordinary-build"):
        return next(row for row in result["builds"] if row["label"] == label)

    def rewrite_event(self, callback):
        label = "selected-ordinary-build"
        path = self.files["streams"][label]
        rows = [json.loads(line) for line in path.read_bytes().splitlines()]
        for row in rows:
            if row.get("reason") == "build-script-executed" and "trnm-sqlite-io-boundary#" in row.get("package_id", ""):
                callback(row)
        raw = b"".join((json.dumps(row, separators=(",", ":")) + "\n").encode() for row in rows)
        path.write_bytes(raw)
        next(row for row in self.report["commands"] if row["label"] == label)["stdout"].update(self.policy.identity(raw))

    def test_eight_mapped_slots_require_all_real_bytes_and_exact_captures(self):
        result = self.collect()
        self.assertEqual(result["status"], "PASS")
        self.assertEqual(result["observed_qualified_builds"], 8)
        self.assertEqual(tuple(row["label"] for row in result["builds"]), self.checker.LABELS)
        self.assertTrue(result["all_eight_c_qualified"])
        self.assertFalse(result["general_sqlite_bounded_api_qualified"])
        self.assertEqual(result["native_commands_executed_by_this_check"], 0)
        self.assertEqual(len(self.row(result)["cargo_event"]["linked_paths"]), 2)
        for path, pin in {**result["input_files"], **result["capture_files"]}.items():
            self.assertEqual(self.policy.identity(Path(path).read_bytes()), pin)

    def test_one_missing_stage_stays_not_reached_and_refuses_all_eight(self):
        self.report["commands"] = [r for r in self.report["commands"] if r["label"] != "selected-ordinary-build"]
        result = self.collect()
        self.assertEqual(self.row(result)["status"], "NOT_REACHED")
        self.assertEqual(result["observed_qualified_builds"], 7)
        self.assertFalse(result["all_eight_c_qualified"])

    def test_optional_fallback_even_with_other_markers_is_refused(self):
        path = self.files["outputs"]["selected-ordinary-build"]
        path.write_bytes(path.read_bytes() + b"cargo:rustc-env=TRNM_SQLITE3_UNQUALIFIED_REASON=test\n")
        result = self.collect()
        self.assertIn("unqualified", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_missing_qualified_marker_is_refused(self):
        path = self.files["outputs"]["selected-ordinary-build"]
        path.write_bytes(path.read_bytes().replace(b"cargo:rustc-cfg=trnm_sqlite_layout_witness\n", b""))
        result = self.collect()
        self.assertIn("markers missing", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_duplicated_qualified_marker_is_refused(self):
        path = self.files["outputs"]["selected-ordinary-build"]
        path.write_bytes(path.read_bytes() + b"cargo:rustc-cfg=trnm_sqlite_layout_witness\n")
        self.assertFalse(self.collect()["all_eight_c_qualified"])

    def test_cargo_stdout_receipt_drift_is_refused(self):
        path = self.files["streams"]["selected-ordinary-build"]
        path.write_bytes(path.read_bytes() + b"\n")
        result = self.collect()
        self.assertIn("stream changed", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_derived_metadata_cannot_replace_original_command_json(self):
        path = self.native / "selected/cargo-metadata.json"
        value = json.loads(path.read_bytes())
        value["extra_unbound_value"] = True
        path.write_text(json.dumps(value) + "\n")
        result = self.collect()
        self.assertIn("Derived metadata differs", self.row(result)["error"]["message"])
        self.assertEqual(result["observed_qualified_builds"], 4)

    def test_original_metadata_stdout_identity_is_bound(self):
        path = self.files["streams"]["selected-metadata"]
        path.write_bytes(path.read_bytes() + b"\n")
        result = self.collect()
        self.assertIn("stream changed", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_actual_event_cfg_and_linkage_are_required(self):
        self.rewrite_event(lambda row: row["cfgs"].remove("trnm_sqlite_layout_witness"))
        result = self.collect()
        self.assertIn("lacks C witness cfg", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_event_output_cannot_leave_its_dedicated_role_target(self):
        self.rewrite_event(lambda row: row.update(out_dir=str(self.base / "outside")))
        result = self.collect()
        self.assertIn("dedicated target", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_malformed_c_archive_is_refused_and_captured(self):
        path = self.files["archives"]["selected-ordinary-build"]
        path.write_bytes(b"not-an-ar\n")
        result = self.collect()
        self.assertIn("normal ar", self.row(result)["error"]["message"])
        self.assertEqual((self.captures / "selected-ordinary-build/libtrnm_sqlite_layout_witness.a").read_bytes(), b"not-an-ar\n")
        self.assertFalse(result["all_eight_c_qualified"])

    def test_linked_c_archive_is_refused(self):
        path = self.files["archives"]["selected-ordinary-build"]
        path.unlink()
        outside = self.base / "external-genuine-c-archive.a"
        outside.write_bytes(DATA["libtrnm_sqlite_layout_witness.a"])
        path.symlink_to(outside)
        self.assertFalse(self.collect()["all_eight_c_qualified"])

    def test_duplicate_command_receipt_does_not_count_as_one_stage(self):
        self.report["commands"].append(copy.deepcopy(next(r for r in self.report["commands"]
                                                        if r["label"] == "selected-ordinary-build")))
        result = self.collect()
        self.assertIn("duplicated", self.row(result)["error"]["message"])
        self.assertFalse(result["all_eight_c_qualified"])

    def test_actual_stdout_output_and_archive_changes_fail_final_readback(self):
        paths = (self.files["streams"]["selected-ordinary-build"],
                 self.files["outputs"]["selected-ordinary-build"],
                 self.files["archives"]["selected-ordinary-build"])
        for i, path in enumerate(paths):
            with self.subTest(path=path.name):
                original = path.read_bytes()
                audit = self.checker.Readback(self.policy, self.base / ("readback-" + str(i)))
                audit.read(path, "captured.raw")
                path.write_bytes(original + b"\n")
                final = audit.finish()
                self.assertFalse(final["inputs_unchanged"])
                self.assertTrue(final["captures_unchanged"])
                path.write_bytes(original)

    def test_captured_archive_change_fails_final_readback(self):
        audit = self.checker.Readback(self.policy, self.base / "readback")
        audit.read(self.files["archives"]["selected-ordinary-build"], "captured.a")
        (audit.capture_root / "captured.a").write_bytes(b"changed")
        final = audit.finish()
        self.assertTrue(final["inputs_unchanged"])
        self.assertFalse(final["captures_unchanged"])

    def test_capture_directory_cannot_modify_source_or_native_input_tree(self):
        with self.assertRaises(self.policy.PolicyError):
            self.checker.collect(self.policy, self.root, self.native, self.report, self.root / "forbidden")
        self.assertFalse((self.root / "forbidden").exists())


class CBuildOuterRouteTests(unittest.TestCase):
    def setUp(self):
        self.bound = SOURCE_CASES.BuildInputSourceTests("runTest")
        self.bound.setUp()
        self.addCleanup(self.bound.doCleanups)
        self.policy, self.checker = self.bound.policy, self.bound.c_builds
        self.controller, self.root = self.bound.controller, self.bound.root
        self.output, self.prepared, self.prepared_id, _ = self.bound.prepared_fixture()
        self.bad_c = False
        self.exit_code = 0
        self.partial = False

    def fake_qualifier(self, argv, **kwargs):
        # This is a subprocess boundary fixture, not execution or a fabricated
        # durable native receipt. All files live in the disposable test tree.
        self.assertEqual(argv[1], str(self.root / self.policy.CURRENT_QUALIFIER))
        native = self.output / "legacy-run"
        c_records, files = make_slots(self.policy, self.checker, native)
        record = self.bound.historical_transcript()
        by_label = {r["label"]: r for r in c_records["commands"]}
        record["commands"] = [by_label.get(r["label"], r) for r in record["commands"]]
        if self.partial:
            record["commands"] = record["commands"][:20]
            record["status"] = "FAIL"
        contract = json.loads(Path(self.prepared["source_contract"]["path"]).read_bytes())
        before = self.prepared["policy_sources"]
        record.update(schema=self.policy.CURRENT_RESULT_SCHEMA, root=str(self.root), output=str(native),
                      source_before=contract["files"], source_after=copy.deepcopy(contract["files"]),
                      fixture_scope="synthetic native boundary; no native command executed",
                      executor_provenance={"current_entry": self.policy.CURRENT_QUALIFIER,
                                           "current_source": before[self.policy.CURRENT_QUALIFIER],
                                           "retained_entry": self.policy.LEGACY_QUALIFIER,
                                           "retained_source": before[self.policy.LEGACY_QUALIFIER],
                                           "historical_acceptance_reused": False})
        if self.bad_c:
            path = files["outputs"]["selected-ordinary-build"]
            path.write_bytes(path.read_bytes().replace(b"cargo:rustc-cfg=trnm_sqlite_layout_witness\n", b""))
        (native / "result.json").write_text(json.dumps(record, sort_keys=True) + "\n")
        return types.SimpleNamespace(returncode=self.exit_code)

    def run_route(self):
        with mock.patch.object(self.controller.subprocess, "run", side_effect=self.fake_qualifier):
            return self.controller.run_qualification(self.root, self.output,
                Path(self.prepared_id["path"]), self.prepared_id["sha256"])

    def result(self):
        return json.loads((self.output / "policy-result.json").read_bytes())

    def test_synthetic_route_requires_current_pass_all_eight_and_final_interval(self):
        record = self.run_route()
        self.assertEqual(record["status"], "PASS")
        self.assertTrue(record["all_eight_c_qualified"])
        self.assertTrue(record["c_build_inputs_interval_unchanged"])
        self.assertTrue(record["complete_input_requalification_accepted"])
        self.assertFalse(record["general_sqlite_bounded_api_qualified"])
        self.assertFalse(record["original_native_qualification_attempted"])
        self.assertIn(record["current_result"]["path"], record["external_inputs"])

    def test_inner_pass_cannot_hide_optional_unqualified_c_build(self):
        self.bad_c = True
        with self.assertRaisesRegex(self.policy.PolicyError, "All eight actual C builds"):
            self.run_route()
        record = self.result()
        self.assertEqual(record["current_status"], "PASS")
        self.assertEqual(record["c_build_witnesses"]["observed_qualified_builds"], 7)
        self.assertEqual(record["status"], "FAIL")
        self.assertFalse(record["complete_input_requalification_accepted"])

    def test_native_failure_keeps_primary_error_and_five_observations(self):
        self.exit_code, self.partial = 1, True
        with self.assertRaisesRegex(self.policy.PolicyError, "executor returned nonzero"):
            self.run_route()
        record = self.result()
        self.assertIn("executor returned nonzero", record["error"]["message"])
        witness = record["c_build_witnesses"]
        self.assertEqual(witness["observed_qualified_builds"], 5)
        self.assertEqual(sum(r["status"] == "NOT_REACHED" for r in witness["builds"]), 3)
        self.assertFalse(record["complete_input_requalification_accepted"])

    def after_drift(self, capture):
        def action(root, output, before, report):
            native_report, files = make_slots(self.policy, self.checker, output / "legacy-run")
            report["current_status"] = "PASS"  # Explicit isolated acceptance-predicate fixture.
            witnesses = self.controller.observe_c_builds(root, output, native_report, report)
            self.assertTrue(witnesses["all_eight_c_qualified"])
            path = (Path(next(name for name in witnesses["capture_files"] if name.endswith(".a")))
                    if capture else files["archives"]["selected-ordinary-build"])
            path.write_bytes(path.read_bytes() + b"changed-after-check")
            return "PASS"
        with self.assertRaisesRegex(self.policy.PolicyError, "external input changed"):
            self.controller.operation(self.root, self.output, "run-qualification", action)
        record = self.result()
        self.assertEqual(record["status"], "FAIL")
        self.assertFalse(record["complete_input_requalification_accepted"])
        self.assertFalse(record["all_eight_c_qualified"])
        self.assertFalse(record["c_build_inputs_interval_unchanged"])

    def test_actual_archive_change_after_c_check_prevents_outer_acceptance(self):
        self.after_drift(False)

    def test_capture_change_after_c_check_prevents_outer_acceptance(self):
        self.after_drift(True)

    def test_new_c_checker_and_test_sources_are_mandatory_before_dispatch(self):
        names = (self.policy.C_BUILD_CHECKER, "hia/tests/test_node_init_c_builds_v1.py",
                 self.policy.C_BUILD_FIXTURE)
        for index, name in enumerate(names):
            with self.subTest(source=name):
                path = self.root / name
                original = path.read_bytes()
                path.unlink()
                try:
                    with mock.patch.object(self.controller.subprocess, "run") as dispatch:
                        with self.assertRaises((self.policy.PolicyError, FileNotFoundError)):
                            self.controller.prepare_publication(self.root,
                                self.bound.base / ("missing-c-source-" + str(index)), Path("/unused/compiler"))
                    dispatch.assert_not_called()
                finally:
                    path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
