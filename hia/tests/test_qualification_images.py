"""Actual HIA image ordering and detached read-only qualification regressions."""
from pathlib import Path
import copy
import hashlib
import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

from hia.platform.qualification_preflight import COMMAND, require_audit
from hia.tools.toolchain import build_native

ROOT = Path(__file__).resolve().parents[2]
PROBE = r'''
from pathlib import Path
import concurrent.futures
import ctypes as C
import fcntl
import hashlib
import json
import os
import sys
sys.path.insert(0, sys.argv[1])
from hia.platform.qualification_images import load_image
from hia.platform.pq_release_owner.qualification import api as initial_api, emitter_controls as initial_emitter
from hia.platform.pq_tuf_owner.qualification import api as tuf_api, emitter_controls as tuf_emitter
from hia.platform.pq_release_transition.qualification import api as transition_api
from hia.platform.pq_release_rotation.qualification import api as rotation_api
assert all(module.load_image is load_image for module in (
    initial_api, initial_emitter, tuf_api, tuf_emitter, transition_api))
assert rotation_api.TransitionApi is transition_api.Api
manifest = json.loads(Path(sys.argv[2]).read_text())
mode = sys.argv[3]
out = Path(sys.argv[4]); out.mkdir()
order = {
    "legacy-initial-then-transition": ["transition", "initial", "tuf", "rotation"],
    "mixed-four": ["initial", "transition", "tuf", "rotation"],
    "reverse-four": ["rotation", "tuf", "transition", "initial"],
    "concurrent-repeat": ["initial", "transition", "tuf", "rotation"],
}[mode]
legacy_name = "initial" if mode in ("legacy-initial-then-transition", "reverse-four") else "tuf"
raw = Path(manifest[legacy_name]["image"]).read_bytes()
fd = os.memfd_create("retained-legacy-loader-reproduction", os.MFD_ALLOW_SEALING)
assert os.write(fd, raw) == len(raw)
fcntl.fcntl(fd, getattr(fcntl, "F_ADD_SEALS", 1033), 15)
legacy_path = "/proc/self/fd/" + str(fd)
legacy = C.CDLL(legacy_path)
os.close(fd)
def observe(index, name):
    row = manifest[name]
    raw = Path(row["image"]).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == row["image_sha256"]
    library = load_image(raw, "observed-" + name + "-" + str(index))
    assert library._name.startswith("/proc/" + str(os.getpid()) + "/fd/")
    held = int(library._name.rsplit("/", 1)[1])
    assert hashlib.sha256(os.pread(held, len(raw), 0)).hexdigest() == row["image_sha256"]
    assert fcntl.fcntl(held, getattr(fcntl, "F_GET_SEALS", 1034)) == 15
    f = library.f0; f.argtypes = [C.c_void_p, C.c_uint64] * 3; f.restype = C.c_uint64
    observations = []
    magic = row["magic"].encode()
    needed = row["object"]["bytes"] + 8
    for label, incoming, capacity, expected in (
        ("valid-no-output", magic, 0, 101), ("wrong-magic", b"WRONG000", needed, 100),
        ("exact-object", magic, needed, 0)):
        request = C.create_string_buffer(incoming, len(incoming))
        output = C.create_string_buffer(b"\xa5" * (needed + 16))
        work = C.create_string_buffer(b"\x5a" * 64)
        before = (bytes(request), bytes(output), bytes(work))
        actual = int(f(request, len(incoming), output, capacity, work, 64))
        after = bytes(output)
        assert actual == expected, (mode, name, label, actual, expected)
        assert bytes(request) == before[0] and bytes(work) == before[2]
        if expected:
            assert after == before[1]
        else:
            assert int.from_bytes(after[:8], "little") == row["object"]["bytes"]
            assert hashlib.sha256(after[8:needed]).hexdigest() == row["object"]["sha256"]
            assert after[needed:] == before[1][needed:]
        stem = str(index) + "-" + name + "-" + label
        for suffix, value in (("input", before[0]), ("output-before", before[1]),
                              ("output-after", after), ("work-before", before[2]), ("work-after", bytes(work))):
            (out / (stem + "." + suffix + ".raw")).write_bytes(value)
        observations.append({"case": label, "status": actual, "raw_prefix": stem})
    return {"index": index, "name": name, "path": library._name,
            "handle": library._handle, "image_sha256": row["image_sha256"], "calls": observations}
rows = [observe(index, name) for index, name in enumerate(order)]
if mode == "concurrent-repeat":
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        rows += list(pool.map(lambda index: observe(index + 4, order[index % 4]), range(32)))
else:
    rows += [observe(index + 4, name) for index, name in enumerate(order)]
handles = {}
for row in rows:
    handles.setdefault(row["name"], set()).add(row["handle"])
assert set(handles) == set(manifest) and all(len(values) == 1 for values in handles.values())
assert len({next(iter(values)) for values in handles.values()}) == 4
report = {"status": "PASS", "mode": mode, "legacy_image": legacy_name,
          "legacy_closed_path": legacy_path, "order": order, "rows": rows,
          "concurrent_threads": 8 if mode == "concurrent-repeat" else 0}
(out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
print(json.dumps({"status": "PASS", "mode": mode, "loads": len(rows), "images": 4}))
'''


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


class QualificationImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        selected = os.environ.get("HIA_QUALIFICATION_IMAGES_EVIDENCE")
        if selected:
            cls.output = Path(selected)
            cls.output.mkdir()
        else:
            parent = Path(os.environ.get("RUNNER_TEMP", tempfile.gettempdir())) / "hia-observations"
            parent.mkdir(exist_ok=True)
            cls.output = Path(tempfile.mkdtemp(prefix="qualification-images-", dir=parent))
        print("Retained image and audit qualification controls: " + str(cls.output), file=sys.stderr, flush=True)
        from hia.platform.pq_release_owner import contract as initial
        from hia.platform.pq_release_transition import contract as transition
        from hia.platform.pq_tuf_owner import contract as tuf
        from hia.platform.pq_release_rotation import contract as rotation
        cls.contracts = {"initial": initial, "transition": transition, "tuf": tuf, "rotation": rotation}
        cls.manifest = {}
        cls.source_names = ("hia/platform/qualification_images.py", "hia/platform/qualification_preflight.py",
                            "hia/tests/test_qualification_images.py")
        cls.before = {name: identity((ROOT / name).read_bytes()) for name in cls.source_names}
        for name, module, magic, expected in (
            ("initial", "pq_release_owner", "RLSOWN01", initial.OWNER_OBJECT),
            ("transition", "pq_release_transition", "RLSTRN01", transition.OBJECT),
            ("tuf", "pq_tuf_owner", "TUFOWN01", tuf.OWNER_OBJECT),
            ("rotation", "pq_release_rotation", "RLROT001", rotation.OBJECT),
        ):
            source = ROOT / "hia/platform" / module / "owned_emitter.hepta"
            target = cls.output / (name + ".so")
            receipt, core = build_native(source, target, byte_exports=("f0",), backend="selfhost",
                compiler=os.environ["HIA_NATIVE_COMPILER"], compiler_sha256=os.environ["HIA_NATIVE_COMPILER_SHA256"])
            if receipt["claims"]["fallback_used"] or receipt["claims"]["python_emitter_used"]:
                raise AssertionError("Actual native emitter required")
            (cls.output / (name + ".receipt.json")).write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
            (cls.output / (name + ".core.json")).write_text(json.dumps(core, sort_keys=True) + "\n")
            cls.manifest[name] = {"image": str(target), "image_sha256": identity(target.read_bytes())["sha256"],
                                  "magic": magic, "object": expected}
        cls.manifest_path = cls.output / "images.json"
        cls.manifest_path.write_text(json.dumps(cls.manifest, indent=2, sort_keys=True) + "\n")
        (cls.output / "probe.py").write_text(PROBE)

    @classmethod
    def tearDownClass(cls):
        after = {name: identity((ROOT / name).read_bytes()) for name in cls.source_names}
        if after != cls.before:
            raise AssertionError("Qualification helper source changed during regression")
        (cls.output / "source-before.json").write_text(json.dumps(cls.before, indent=2, sort_keys=True) + "\n")
        (cls.output / "source-after.json").write_text(json.dumps(after, indent=2, sort_keys=True) + "\n")

    def test_mixed_legacy_four_emitters_reverse_repeat_and_concurrent(self):
        for mode in ("legacy-initial-then-transition", "mixed-four", "reverse-four", "concurrent-repeat"):
            argv = [sys.executable, "-I", "-S", "-B", str(self.output / "probe.py"), str(ROOT),
                    str(self.manifest_path), mode, str(self.output / mode)]
            result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=30)
            (self.output / (mode + ".stdout.raw")).write_bytes(result.stdout)
            (self.output / (mode + ".stderr.raw")).write_bytes(result.stderr)
            (self.output / (mode + ".receipt.json")).write_text(json.dumps({
                "argv": argv, "timeout_seconds": 30, "exit_code": result.returncode,
                "stdout": identity(result.stdout), "stderr": identity(result.stderr)}, indent=2) + "\n")
            self.assertEqual(result.returncode, 0, result.stderr.decode())
            value = json.loads((self.output / mode / "report.json").read_text())
            self.assertEqual(value["status"], "PASS")
            self.assertEqual(len(value["rows"]), 36 if mode == "concurrent-repeat" else 8)
        # Retaining descriptors alone was the previous incomplete repair. Run
        # the same real images against that exact pathname regression in an
        # isolated source copy; it must fail at the first valid transition call.
        mutant = self.output / "legacy-namespace-source"
        copied = (
            "qualification_images.py", "pq_auth/qualification/api.py",
            "pq_release_owner/qualification/api.py", "pq_release_owner/qualification/emitter_controls.py",
            "pq_tuf_owner/qualification/api.py", "pq_tuf_owner/qualification/emitter_controls.py",
            "pq_release_transition/qualification/api.py", "pq_release_rotation/qualification/api.py",
        )
        for name in copied:
            target = mutant / "hia/platform" / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / "hia/platform" / name).read_bytes())
        helper = mutant / "hia/platform/qualification_images.py"
        raw = helper.read_text()
        needle = '"/proc/" + str(os.getpid()) + "/fd/" + str(descriptor)'
        self.assertEqual(raw.count(needle), 1)
        helper.write_text(raw.replace(needle, '"/proc/self/fd/" + str(descriptor)'))
        # The source copy deliberately has the legacy pathname. Remove only
        # the pathname-policy assertion from the probe so failure must come
        # from actual native image behavior, never a textual path expectation.
        probe = PROBE.replace('    assert library._name.startswith("/proc/" + str(os.getpid()) + "/fd/")\n', '')
        (self.output / "legacy-namespace-probe.py").write_text(probe)
        argv = [sys.executable, "-I", "-S", "-B", str(self.output / "legacy-namespace-probe.py"),
                str(mutant), str(self.manifest_path), "legacy-initial-then-transition",
                str(self.output / "legacy-namespace-runtime-refusal")]
        result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=30)
        (self.output / "legacy-namespace.stdout.raw").write_bytes(result.stdout)
        (self.output / "legacy-namespace.stderr.raw").write_bytes(result.stderr)
        (self.output / "legacy-namespace.receipt.json").write_text(json.dumps({
            "argv": argv, "timeout_seconds": 30, "exit_code": result.returncode,
            "stdout": identity(result.stdout), "stderr": identity(result.stderr)}, indent=2) + "\n")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(b"'transition', 'valid-no-output', 100, 101", result.stderr)

    def test_missing_helper_is_refused_without_live_source_comparison(self):
        schemas = {"initial": "trnm.pq-release-initial-owner-qualification.v1",
                   "transition": "trnm.pq-release-transition-qualification.v1",
                   "tuf": "trnm.pq-tuf-sameprocess-owner-qualification.v1",
                   "rotation": "trnm.pq-release-rotation-qualification.v1"}
        helpers = self.source_names[:2]
        refused = []
        for owner, contract in self.contracts.items():
            actual = contract.sources()
            for helper in helpers:
                self.assertEqual(actual[helper], identity((ROOT / helper).read_bytes()))
                out = self.output / (owner + "-missing-" + Path(helper).stem); out.mkdir()
                before = {name: actual[name] for name in helpers if name != helper}
                (out / "source-before.json").write_text(json.dumps(before))
                (out / "report.json").write_text(json.dumps({
                    "schema": schemas[owner], "status": "PASS", "limits": contract.LIMITS,
                    "open_scope": contract.OPEN, "source_inputs": before, "source_after": before}))
                with self.assertRaisesRegex(ValueError, "Mandatory qualification helper source") as error:
                    contract.validate(out, current_source=False)
                refused.append({"owner": owner, "omitted": helper, "current_source": False,
                                "status": "REFUSED", "error": str(error.exception)})
        (self.output / "helper-omission-refusals.json").write_text(json.dumps(refused, indent=2) + "\n")

    def test_real_detached_readonly_preflight_and_resealed_refusals(self):
        checkout = self.output / "detached-boundary-fixture"; checkout.mkdir()
        names = ["PROJECT_ID", "PROJECT_BOUNDARY.json", "scripts/project-preflight.sh",
                 "scripts/ci/project_boundary.py", "config/portability-inventory-v1.json",
                 "trillionnium/Cargo.toml"]
        names += [path.relative_to(ROOT).as_posix() for path in (ROOT / "trillionnium/crates").glob("*/Cargo.toml")]
        for name in names:
            target = checkout / name; target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / name).read_bytes())
        env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
        env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull, GIT_TERMINAL_PROMPT="0")
        def git(*args):
            return subprocess.run(["git", *args], cwd=checkout, env=env, capture_output=True, check=True, timeout=10)
        git("init", "-b", "test/chain-detached-qualification")
        git("config", "user.name", "Detached qualification fixture")
        git("config", "user.email", "fixture@example.invalid")
        git("config", "commit.gpgsign", "false")
        git("config", "core.hooksPath", os.devnull)
        git("remote", "add", "origin", "https://github.com/TrillionniumFoundation/Trillionnium-Chain")
        git("add", "."); git("commit", "-m", "Retained preflight fixture")
        git("checkout", "--detach", "HEAD")
        refused = subprocess.run(COMMAND[:2], cwd=checkout, env=env, capture_output=True, timeout=30)
        (self.output / "detached-default-preflight.stdout.raw").write_bytes(refused.stdout)
        (self.output / "detached-default-preflight.stderr.raw").write_bytes(refused.stderr)
        (self.output / "detached-default-preflight.receipt.json").write_text(json.dumps({
            "argv": COMMAND[:2], "cwd": str(checkout), "timeout_seconds": 30,
            "exit_code": refused.returncode, "stdout": identity(refused.stdout), "stderr": identity(refused.stderr),
            "head": git("rev-parse", "HEAD").stdout.decode().strip(),
            "branch": git("branch", "--show-current").stdout.decode().strip()}, indent=2) + "\n")
        self.assertEqual(refused.returncode, 2)
        self.assertIn(b"not an allowed development branch", refused.stderr)
        baseline = self.output / "audit-baseline"; baseline.mkdir()
        accepted = subprocess.run(COMMAND, cwd=checkout, env=env, capture_output=True, timeout=30)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        for stream in ("stdout", "stderr"):
            (baseline / (stream + ".raw")).write_bytes(getattr(accepted, stream))
        receipt = {"argv": COMMAND, "cwd": str(checkout), "exit_code": 0, "timed_out": False,
                   "timeout_seconds": 30, "stdout": identity(accepted.stdout), "stderr": identity(accepted.stderr)}
        (baseline / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")
        self.assertEqual(require_audit(baseline)["status"], "PASS")
        refusals = []
        for name in ("omitted-command", "development-command", "development-output", "extended-deadline",
                     "failed-stage", "timed-out-stage", "omitted-output", "changed-project", "changed-raw-output"):
            out = self.output / ("audit-mutant-" + name); shutil.copytree(baseline, out)
            value = copy.deepcopy(receipt)
            if name == "omitted-command": value.pop("argv")
            elif name == "development-command": value["argv"] = [*COMMAND[:2], "--dev"]
            elif name == "extended-deadline": value["timeout_seconds"] = 31
            elif name == "failed-stage": value["exit_code"] = 1
            elif name == "timed-out-stage": value["timed_out"] = True
            elif name == "omitted-output": (out / "stdout.raw").unlink()
            else:
                observed = json.loads(accepted.stdout)
                if name == "development-output": observed["mode"] = "--dev"
                elif name == "changed-project": observed["project"] = "other-project"
                else: observed["packages"] = 27
                raw = (json.dumps(observed) + "\n").encode(); (out / "stdout.raw").write_bytes(raw)
                value["stdout"] = identity(raw)
            (out / "receipt.json").write_text(json.dumps(value, indent=2) + "\n")
            with self.assertRaises(ValueError) as error:
                require_audit(out)
            refusals.append({"name": name, "status": "REFUSED", "error": str(error.exception)})
        (self.output / "audit-preflight-refusals.json").write_text(json.dumps(refusals, indent=2) + "\n")


class WorkerPreflightTests(unittest.TestCase):
    def test_worker_callers_bind_audit_receipts_before_native_build_and_on_readback(self):
        class BeforeNativeBuild(Exception):
            pass

        legacy_schemas = {
            "ack_decode": "trnm.complete-ack-record-qualification.v1",
            "ack_encode": "trnm.complete-ack-record-encode-qualification.v1",
            "ingress_decode": "trnm.complete-ingress-record-qualification.v1",
            "log_encode": "trnm.complete-worker-log-record-encode-qualification.v1",
            "submission_decode": "trnm.complete-submission-record-qualification.v1",
        }
        for suffix, legacy_schema in legacy_schemas.items():
            with self.subTest(module=suffix), tempfile.TemporaryDirectory(prefix="worker-audit-call-") as tmp:
                qualifier = importlib.import_module("hia.platform.worker_journal_" + suffix + ".qualify")
                self.assertIn(ROOT / "hia/platform/qualification_preflight.py", qualifier.source_paths())
                out = Path(tmp) / "qualification"
                # Execute the actual retained project preflight. Stop before
                # source capture or either native/original build; this checks
                # the harness boundary, never a Worker qualification outcome.
                with mock.patch.object(qualifier, "sources", side_effect=BeforeNativeBuild):
                    with self.assertRaises(BeforeNativeBuild):
                        qualifier.qualify(out)
                command = json.loads((out / "preflight.command.json").read_text())
                receipt = json.loads((out / "preflight.receipt.json").read_text())
                self.assertEqual(command, receipt)
                self.assertEqual(command["argv"], COMMAND)
                self.assertEqual(command["timeout_seconds"], 30)
                self.assertEqual(require_audit(out, prefix="preflight.")["status"], "PASS")
                # A deliberately absent native proof makes the success path
                # stop immediately after the real preflight readback checks.
                (out / "qualification.json").write_text("{}")
                with self.assertRaisesRegex(KeyError, "schema"):
                    qualifier.verify(out)
                for schema in (legacy_schema, legacy_schema[:-1] + "2"):
                    (out / "qualification.json").write_text(json.dumps({"schema": schema}))
                    with self.assertRaisesRegex(ValueError, "qualification source/(?:operation/)?scope differs"):
                        qualifier.verify(out)
                from hia.platform.worker_journal_next_task.dependency_profile import profile
                current = {"schema": legacy_schema[:-1] + "3", "dependency_profile": profile()}
                current["dependency_profile"]["crates"]["serde_json"]["version"] = "1.0.149"
                (out / "qualification.json").write_text(json.dumps(current))
                with self.assertRaisesRegex(ValueError, "qualification source/(?:operation/)?scope differs"):
                    qualifier.verify(out)
                (out / "qualification.json").write_text("{}")
                changed = copy.deepcopy(command)
                changed["argv"] = COMMAND[:2]
                (out / "preflight.command.json").write_text(json.dumps(changed))
                with self.assertRaisesRegex(ValueError, "command and receipt differ"):
                    qualifier.verify(out)
                (out / "preflight.command.json").write_text(json.dumps(command))
                (out / "preflight.stdout.raw").write_text('{"result":"PASS"}\n')
                with self.assertRaisesRegex(ValueError, "raw stream binding differs"):
                    qualifier.verify(out)


class CurrentDependencyProfileTests(unittest.TestCase):
    def test_exact_live_pair_and_each_changed_lock_are_distinguished(self):
        from hia.platform.worker_journal_next_task import dependency_profile as current
        self.assertEqual(current.require_current_locks(ROOT), current.profile())
        with tempfile.TemporaryDirectory(prefix="current-graph-pair-") as tmp:
            root = Path(tmp)
            for name in current.LOCKS:
                target = root / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / name).read_bytes())
            self.assertEqual(current.require_current_locks(root), current.profile())
            for name in current.LOCKS:
                with self.subTest(lock=name):
                    target = root / name
                    original = target.read_bytes()
                    target.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "Exact current dependency lock differs"):
                        current.require_current_locks(root)
                    target.write_bytes(original)

    def test_current_artifact_rejects_legacy_ambiguous_and_other_feature_profiles(self):
        from hia.platform.worker_journal_next_task import dependency_profile as current
        row = {"reason": "compiler-artifact", "target": {"name": "serde_json"},
               "package_id": current.REGISTRY + "#serde_json@1.0.157",
               "features": ["default", "std"]}
        self.assertEqual(current.serde_json_artifact([row]), row)
        legacy = copy.deepcopy(row)
        legacy["package_id"] = current.REGISTRY + "#serde_json@1.0.149"
        extra = copy.deepcopy(row)
        extra["features"].append("arbitrary_precision")
        for events in ([], [legacy], [row, copy.deepcopy(row)], [extra]):
            with self.subTest(events=events), self.assertRaises(ValueError):
                current.serde_json_artifact(events)

    def test_fresh_primary_schema_keeps_historical_observation_separate(self):
        from hia.platform.worker_journal_next_task import dependency_profile as current
        from hia.platform.worker_journal_next_task.original import primary_sources
        primary = primary_sources()
        historical = primary["historical_original_observation"]
        self.assertFalse(historical["qualification_of_current_profile"])
        self.assertEqual(historical["crates"]["serde_json"], "1.0.149")
        self.assertEqual(primary["crates"]["serde_json"], "1.0.157")
        for field, value in (("schema", "trnm.worker-journal-state-parser-primary-inputs.v1"),
                             ("dependency_profile", {}), ("crates", historical["crates"])):
            candidate = copy.deepcopy(primary)
            candidate[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "primary-input profile"):
                current.require_primary(candidate)

    def test_nested_original_and_shared_envelopes_reject_legacy_profiles_before_execution(self):
        from hia.platform.worker_journal_next_task import ordinary_consumers, qualify, state_parser, verification
        for module in (qualify, ordinary_consumers):
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory(prefix="legacy-shared-profile-") as tmp:
                schema = ("trnm.worker-journal-next-task-ordinary-qualification.v1"
                          if module is qualify else "trnm.worker-journal-next-task-public-consumers.v1")
                (Path(tmp) / "qualification.json").write_text(json.dumps({"schema": schema}))
                with self.assertRaises(ValueError):
                    module.validate(tmp)
        with tempfile.TemporaryDirectory(prefix="legacy-original-profile-") as tmp:
            (Path(tmp) / "original-build.json").write_text(json.dumps({"schema": "legacy"}))
            with self.assertRaisesRegex(ValueError, "Original current graph/primary-input identity"):
                verification.original(tmp)
        for suffix in ("ack_decode", "ack_encode", "ingress_decode", "log_encode", "submission_decode"):
            module = importlib.import_module("hia.platform.worker_journal_" + suffix + ".qualify")
            with self.subTest(module=suffix), tempfile.TemporaryDirectory(prefix="legacy-nested-profile-") as tmp:
                (Path(tmp) / "build.json").write_text(json.dumps({"schema": "legacy"}))
                with self.assertRaisesRegex(ValueError, "Original build current dependency profile"):
                    module.verify_original(Path(tmp), ROOT)
        for callback, schema, reason in (
            (state_parser.verify, "trnm.worker-state-genuine-hia-build.v1",
             "Current genuine state parser build envelope"),
            (verification.native, "trnm.worker-journal-next-task-build.v1",
             "Ordinary HIA build scope"),
        ):
            with self.subTest(schema=schema), tempfile.TemporaryDirectory(prefix="legacy-native-parser-") as tmp:
                (Path(tmp) / "build.json").write_text(json.dumps({"schema": schema, "status": "PASS"}))
                with self.assertRaisesRegex(ValueError, reason):
                    callback(Path(tmp))
        for suffix, record in (("ack_decode", "ack"), ("ingress_decode", "ingress"),
                               ("submission_decode", "submission")):
            module = importlib.import_module("hia.platform.worker_journal_" + suffix + ".build")
            with self.subTest(native=suffix), tempfile.TemporaryDirectory(prefix="legacy-derived-parser-") as tmp:
                (Path(tmp) / "build.json").write_text(json.dumps({
                    "schema": "trnm.genuine-" + record + "-record-build.v1", "backend": "selfhost"}))
                (Path(tmp) / "receipt.json").write_text("{}")
                with self.assertRaisesRegex(ValueError, "native build receipt binding differs"):
                    module.verify(Path(tmp))


if __name__ == "__main__":
    unittest.main()
