"""Private modules and inert Cargo-artifact fixtures for the Node20 pure suite.

No Cargo, Node or native entry is executed. Four artifact fixture definitions
retain the prepared19 private fixture's exact bodies, except the version assertion.
"""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import threading
import types

PREFIX = "hia/platform/node_init_schema_validation_v1/"
PINS = {
    "node_init_elf": {
        "bytes": 41799,
        "sha256": "2daa9f63cfc0b3f075cc5d3f6ed7148837118c6dd187b57659a92f498be4fa80"
    },
    "qualification_common": {
        "bytes": 54041,
        "sha256": "ed028a555a05443c668979e96633452d312e6f9bc522bfbc24e47ea416eebdea"
    },
    "qualify": {
        "bytes": 27064,
        "sha256": "2f8373fec79bd5db16b6dac9b272497eea9f8391507131e7c3bc48022b38db27"
    },
    "qualification_controller": {
        "bytes": 8901,
        "sha256": "36265191d50a9da120c4e3e7fa5f955bb62f67737f0e1c6c157df9ff147302a9"
    },
    "store_original": {
        "bytes": 1622,
        "sha256": "12c912a53f3c05f303a4fb9924a0b73c1c649b6255a86b4e7d93512ed7d26a87"
    },
    "store_chain": {
        "bytes": 8338,
        "sha256": "e07a4a818a8b6d150c598bee767bd7ab1a2b14724c24c8aba4c723ac9bcbf0d4"
    },
    "source_census": {
        "bytes": 6779,
        "sha256": "a718903fbb9fd5f9b6989c1065ac9179004bfd9a4aa7d09b2776f58a647379da"
    }
}
ORDER = ("store_original", "store_chain", "source_census", "node_init_elf",
         "qualification_common", "qualify", "qualification_controller")
HISTORICAL_HELPER = "hia/platform/node_init_guard_validation_v1/qualification_test_fixtures.py"
HISTORICAL_PIN = {'bytes': 17225, 'sha256': 'd1bd8b7c3c4aeddccc2da5430166543bc64898fb4e098f43bfa91e65854fea32'}
LOCK = threading.RLock()

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def read(root, relative, expected):
    path = root / relative
    if root.resolve() != root or path.resolve() != path:
        raise ValueError("private schema source is not canonical")
    before = path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("private schema source is not one regular file")
    raw = path.read_bytes()
    after = path.lstat()
    stamp = lambda st: (st.st_dev, st.st_ino, st.st_mode, st.st_nlink, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    if stamp(before) != stamp(after) or identity(raw) != expected:
        raise ValueError("private schema source identity differs: " + relative)
    return raw, stamp(after)

def private_modules(root, version=20):
    if version != 20:
        raise ValueError("private schema fixture version differs")
    root = Path(root).absolute()
    names = {name: PREFIX + name + ".py" for name in ORDER}
    with LOCK:
        historical = read(root, HISTORICAL_HELPER, HISTORICAL_PIN)
        captured = {name: read(root, path, PINS[name]) for name, path in names.items()}
        previous = {name: (name in sys.modules, sys.modules.get(name)) for name in ORDER}
        modules = {}
        try:
            for name in ORDER:
                module = types.ModuleType("_trnm_node20_" + name)
                module.__file__ = str(root / names[name])
                module.__package__ = ""
                sys.modules[name] = module
                exec(compile(captured[name][0], module.__file__, "exec"), module.__dict__)
                modules[name] = module
            for name, path in names.items():
                if read(root, path, PINS[name]) != captured[name]:
                    raise ValueError("private schema helper source interval changed")
            if read(root, HISTORICAL_HELPER, HISTORICAL_PIN) != historical:
                raise ValueError("retained artifact-fixture source interval changed")
            return modules
        finally:
            for name, (present, module) in previous.items():
                if present:
                    sys.modules[name] = module
                else:
                    sys.modules.pop(name, None)

def assert_artifact_role_environments(case, root, version):
    """Check the actual planner and runner without creating or executing products."""
    from unittest.mock import patch
    case.assertEqual(version, 20)
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    controller = helpers["qualification_controller"]
    runner = helpers["qualify"]
    settings = dict(controller.DESKTOP_SETTINGS)
    with tempfile.TemporaryDirectory(prefix="node-artifact-environments-") as temporary:
        output = Path(temporary).resolve() / "uncreated-output"
        with patch.dict(os.environ, {"RUSTFLAGS": "unreviewed", common.PROFILE: "wrong"}):
            plan = controller.execution_plan(root, output, settings)
        roles = {"ordinary-build": "ordinary", "unit-build": "unit",
                 "integration-build": "integration", "clippy": "clippy"}
        targets = set()
        for mode in ("default", "selected"):
            runtime = common.environment(settings, output, mode)
            row = plan["profiles"][mode]
            case.assertEqual(row["env"], runtime)
            case.assertEqual(set(row["cargo_env"]), {"metadata", *roles})
            for action, observed in row["cargo_env"].items():
                case.assertEqual(observed, runner.cargo_environment(settings, output, mode, action))
                expected = dict(runtime)
                if action in roles:
                    expected["CARGO_TARGET_DIR"] = str(output / "targets" / mode / roles[action])
                    targets.add(expected["CARGO_TARGET_DIR"])
                case.assertEqual(observed, expected)
                case.assertNotIn("RUSTFLAGS", observed)
                case.assertEqual(row["cargo"][action], common.cargo_argv(root, settings["rust_bin"], mode, action))
            case.assertEqual(row["directly_executed_unit_list"], list(common.UNIT_ACTIVE))
            case.assertEqual(row["unit_list"], [*common.UNIT_ACTIVE, common.UNIT_CHILD])
            case.assertEqual(row["integration_list"], [common.INTEGRATION])
            case.assertEqual(len(row["original_tests"]), 5)
            for action in ("", "build", "all-targets", "ordinary", "integration-build/../ordinary"):
                with case.assertRaisesRegex(ValueError, "^unapproved Cargo environment action$"):
                    runner.cargo_environment(settings, output, mode, action)
        case.assertEqual(len(targets), 8)
        case.assertEqual(len(plan["cli"]), 8)
        case.assertEqual({row["operation"] for row in plan["cli"]}, {"status", "recover"})
        case.assertFalse(output.exists())



def _artifact_output_fixture(case, root, version, output, mode, shared):
    """Model Cargo's integration implicit binary overwrite with inert bytes only."""
    from contextlib import nullcontext
    from unittest.mock import patch
    case.assertEqual(version, 20)
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    controller = helpers["qualification_controller"]
    runner = helpers["qualify"]
    settings = dict(controller.DESKTOP_SETTINGS)
    source = output.parent / (output.name + "-source")
    source.mkdir()
    output.mkdir()
    features = ["default", common.FEATURE] if mode == "selected" else ["default"]
    metadata = {"packages": [
        {"id": "node", "name": "trnm-pon-node", "source": None,
         "manifest_path": str(source / common.NODE / "Cargo.toml"),
         "targets": [{"name": "trnm_pon_node", "kind": ["lib"],
                      "src_path": str(source / common.NODE / "src/lib.rs")}]},
        {"id": "boundary", "name": "trnm-sqlite-io-boundary", "source": None,
         "manifest_path": str(source / common.BOUNDARY / "Cargo.toml"),
         "targets": [{"name": "build-script-build", "kind": ["custom-build"],
                      "src_path": str(source / common.BOUNDARY / "build.rs")}]},
    ], "resolve": {"nodes": [
        {"id": "node", "features": features,
         "deps": [{"pkg": "boundary", "dep_kinds": [{"kind": None}]}]},
        {"id": "boundary", "features": features, "deps": []},
    ]}}
    archive = b"inert synthetic archive; never linked or executed\n"

    class SyntheticCommands:
        """This interface returns fixture JSON; it never delegates to Commands."""
        def __init__(self):
            self.records = []
            self.implicit_bin = None

        def artifact(self, role, target, opt_level):
            shapes = {
                "ordinary": ("trnm-pon-node", ["bin"], "src/main.rs", False, "debug/trnm-pon-node"),
                "unit": ("trnm_pon_node", ["lib"], "src/lib.rs", True, "debug/deps/unit-fixture"),
                "integration": ("native_node", ["test"], "tests/native_node.rs", True, "debug/deps/integration-fixture"),
            }
            name, kind, source_file, test, relative = shapes[role]
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(("synthetic " + mode + " " + role + " opt_level=" + opt_level + "; never executed\n").encode())
            return {"reason": "compiler-artifact", "package_id": "node", "executable": str(path),
                    "target": {"name": name, "kind": kind, "src_path": str(source / common.NODE / source_file)},
                    "features": features, "profile": {"test": test, "opt_level": opt_level}, "fresh": False}

        def binding(self, target, action):
            out = target / "debug/build" / ("boundary-" + action) / "out"
            out.mkdir(parents=True)
            lines, cfgs, links, paths = [], [], [], []
            if mode == "selected":
                lines = ["cargo:rustc-cfg=node_init_io_hia", "cargo:metadata=node_init_io=selfhost",
                         "cargo:rustc-link-lib=static=" + runner.LIBRARY]
                cfgs = ["node_init_io_hia"]
                links = ["static=" + runner.LIBRARY]
                paths = ["native=" + str(out)]
                (out / ("lib" + runner.LIBRARY + ".a")).write_bytes(archive)
            (out.parent / "output").write_bytes(("\n".join(lines) + "\n").encode())
            return {"reason": "build-script-executed", "package_id": "boundary", "out_dir": str(out),
                    "cfgs": cfgs, "linked_libs": links, "linked_paths": paths}

        def run(self, label, argv, env, cwd=None, timeout=1800):
            case.assertTrue(label.startswith(mode + "-"))
            action = label[len(mode) + 1:]
            self.records.append({"label": label, "argv": list(argv), "env": dict(env)})
            if action == "metadata":
                return json.dumps(metadata).encode()
            roles = {"ordinary-build": "ordinary", "unit-build": "unit", "integration-build": "integration"}
            if action in roles:
                target = Path(env["CARGO_TARGET_DIR"])
                role = roles[action]
                rows = [self.artifact(role, target, "0" if role == "ordinary" else "3")]
                if role == "integration":
                    implicit = self.artifact("ordinary", target, "3")
                    rows.append(implicit)
                    self.implicit_bin = implicit["executable"]
                rows += [self.binding(target, action), {"reason": "build-finished", "success": True}]
                return b"".join(json.dumps(row).encode() + b"\n" for row in rows)
            rosters = {"unit-roster": (*common.UNIT_ACTIVE, common.UNIT_CHILD),
                       "ignored-child-roster": (common.UNIT_CHILD,),
                       "integration-roster": (common.INTEGRATION,)}
            if action in rosters:
                return "".join(name + ": test\n" for name in rosters[action]).encode()
            if action.startswith("unit-test-"):
                name = common.UNIT_ACTIVE[int(action.rsplit("-", 1)[1])]
                cuts = ""
            elif action == "initialization-process-cuts":
                name = common.INTEGRATION
                cuts = "".join("actual child exit86 at " + cut + "\n" for cut in common.CUTS)
            elif action == "strict-clippy":
                return b'{"reason":"build-finished","success":true}\n'
            else:
                raise AssertionError("unapproved synthetic command: " + action)
            return ("running 1 test\ntest " + name + " ... \n" + cuts +
                    "ok\n\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 99 filtered out; finished in 0.01s\n").encode()

    commands = SyntheticCommands()
    override = patch.object(runner, "cargo_environment",
                            side_effect=lambda settings, output, mode, action:
                            common.environment(settings, output, mode)) if shared else nullcontext()
    with patch.object(subprocess, "Popen", side_effect=AssertionError("pure artifact test cannot launch a process")) as launch:
        with patch.object(runner, "inspect_elf", return_value={"synthetic_bytes_only": True}):
            with override:
                result = runner.execute_mode(source, output, settings, commands, mode, archive, {})
        launch.assert_not_called()
    case.assertEqual(len(commands.records), 13)
    expected_labels = [mode + "-" + action for action in (
        "metadata", "ordinary-build", "unit-build", "integration-build", "unit-roster",
        "ignored-child-roster", "integration-roster", *["unit-test-" + str(n) for n in range(len(common.UNIT_ACTIVE))],
        "initialization-process-cuts", "strict-clippy")]
    case.assertEqual([row["label"] for row in commands.records], expected_labels)
    plan = controller.execution_plan(source, output, settings)
    for row in commands.records:
        action = row["label"][len(mode) + 1:]
        cargo_action = "clippy" if action == "strict-clippy" else action
        if cargo_action in plan["profiles"][mode]["cargo"]:
            case.assertEqual(row["argv"], plan["profiles"][mode]["cargo"][cargo_action])
            wanted = common.environment(settings, output, mode) if shared else plan["profiles"][mode]["cargo_env"][cargo_action]
        else:
            wanted = plan["profiles"][mode]["env"]
        case.assertEqual(row["env"], wanted)
    return result, commands.implicit_bin



def assert_artifact_overwrite_isolation(case, root, version):
    """Require a failing shared-target witness and intact originals plus copies."""
    with tempfile.TemporaryDirectory(prefix="node-artifact-overwrite-") as temporary:
        base = Path(temporary).resolve()
        for mode in ("default", "selected"):
            for shared in (True, False):
                output = base / (mode + ("-shared" if shared else "-isolated"))
                result, implicit = _artifact_output_fixture(case, root, version, output, mode, shared)
                for role, artifact in result["artifacts"].items():
                    expected = {key: artifact[key] for key in ("bytes", "sha256")}
                    original = Path(artifact["cargo_path"])
                    copied = Path(artifact["path"])
                    case.assertEqual(copied, output / mode / (role + ".elf"))
                    case.assertEqual(identity(copied.read_bytes()), expected)
                    if shared and role == "ordinary":
                        case.assertEqual(str(original), implicit)
                        case.assertNotEqual(identity(original.read_bytes()), expected)
                    else:
                        case.assertEqual(identity(original.read_bytes()), expected)
                    if not shared:
                        case.assertTrue(original.is_relative_to(output / "targets" / mode / role))
                        case.assertNotEqual(str(original), implicit)



def assert_artifact_role_escape(case, root, version):
    """The real event validator must reject an artifact owned by another role."""
    helpers = private_modules(root, version)
    common = helpers["qualification_common"]
    with tempfile.TemporaryDirectory(prefix="node-artifact-escape-") as temporary:
        base = Path(temporary).resolve()
        source = base / "source"
        for mode in ("default", "selected"):
            ordinary = base / "targets" / mode / "ordinary"
            wrong = base / "targets" / mode / "integration" / "debug/trnm-pon-node"
            wrong.parent.mkdir(parents=True)
            wrong.write_bytes(b"inert wrong-role artifact; never executed\n")
            features = ["default", common.FEATURE] if mode == "selected" else ["default"]
            metadata = {"node": "node", "features": features}
            row = {"reason": "compiler-artifact", "package_id": "node", "executable": str(wrong),
                   "target": {"name": "trnm-pon-node", "kind": ["bin"], "src_path": str(source / common.NODE / "src/main.rs")},
                   "profile": {"test": False}, "features": features}
            with case.assertRaisesRegex(ValueError, "^Node artifact leaves its dedicated target directory$"):
                common.artifact_event(source, [row], metadata, mode, "ordinary", ordinary)
