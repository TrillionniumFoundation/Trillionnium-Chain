#!/usr/bin/env python3
"""The original sixteen actual generation Cargo commands on the complete V66 graph."""
from __future__ import annotations
import argparse,copy,json,sys,traceback,unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
CI_ROOT = ROOT / "scripts/ci"

# Bootstrap only actual current Git bytes, then use the complete verified import
# census. Repository pyc files and ambient same-name objects are not admitted.
def _committed_module(name):
    import hashlib
    import stat
    import subprocess
    import types
    path = CI_ROOT / (name + ".py")
    before = path.lstat()
    if path.resolve(strict=True) != path or not stat.S_ISREG(before.st_mode) or before.st_nlink != 1:
        raise ValueError("Nonordinary current bootstrap source: " + name)
    raw = path.read_bytes()
    env = {"PATH": "/usr/bin:/bin", "LC_ALL": "C", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_NO_REPLACE_OBJECTS": "1", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}
    command = ["/usr/bin/git", "--no-replace-objects"]
    head = subprocess.check_output([*command, "rev-parse", "HEAD"], cwd=ROOT, env=env).decode().strip()
    relative = "scripts/ci/" + name + ".py"
    row = subprocess.check_output([*command, "ls-tree", "-z", head, "--", relative], cwd=ROOT, env=env)
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw, usedforsecurity=False).hexdigest()
    mode = "100755" if before.st_mode & 0o111 else "100644"
    if row != (mode + " blob " + oid + "\t" + relative).encode() + b"\0":
        raise ValueError("Bootstrap source differs from actual current Git: " + name)
    fields = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_uid", "st_gid", "st_mtime_ns", "st_ctime_ns")
    after = path.lstat()
    if tuple(getattr(before, key) for key in fields) != tuple(getattr(after, key) for key in fields):
        raise ValueError("Bootstrap source changed while reading")
    module = types.ModuleType("trnm_generation_bootstrap_" + name)
    module.__file__ = str(path)
    module.__package__ = ""
    exec(compile(raw, str(path), "exec", dont_inherit=True), module.__dict__)
    if module.__file__ != str(path):
        raise ValueError("Bootstrap source changed its own path")
    return module

if __name__ == "__main__":
    _committed_module("hia_exact_ci_python").reexec_canonical_python()
compat = _committed_module("hia_current_graph_compat_v66")

class ActualMetadata(unittest.TestCase):
    root: Path
    evidence: Path
    native_profiles = {}
    actual_commands = {}

    @classmethod
    def run_metadata(cls, label, arguments):
        process = command_inputs.run(cls.evidence, label, arguments,
            cwd=cls.root / "trillionnium", env=command_inputs.environment(), timeout=60)
        directory = cls.evidence / "commands" / label
        cls.actual_commands[label] = {leaf: command_inputs.identity(directory / leaf)
                                     for leaf in ("command.json", "stdout.raw", "stderr.raw")}
        return process.stdout

    @classmethod
    def setUpClass(cls):
        import os
        cls.graph = graph.admit(cls.root)
        cls.metadata = json.loads(cls.run_metadata("default", [
            "cargo", "metadata", "--locked", "--offline", "--format-version=1",
            "--manifest-path", str(cls.root / "trillionnium/Cargo.toml")]))
        cls.cargo_home = Path(os.environ.get("CARGO_HOME", str(Path.home() / ".cargo")))

    def refused(self, metadata):
        with self.assertRaises(ValueError):
            graph.validate_metadata(self.root, self.graph, metadata, self.cargo_home)

    def test_all_fifteen_actual_native_resolves_keep_exact_independent_features(self):
        import itertools
        for count in (1, 2, 3, 4):
            for roles in itertools.combinations(("verify", "dispatch", "payment", "settlement"), count):
                features = ["hia-generation-" + role + "-native" for role in roles]
                label = "native-" + "-".join(roles)
                raw = self.run_metadata(label, ["cargo", "metadata", "--locked", "--offline",
                    "--format-version=1", "--no-default-features", "--manifest-path",
                    str(self.root / "trillionnium/Cargo.toml"), "--features",
                    ",".join("trnm-pon-node/" + feature for feature in features)])
                actual = json.loads(raw)
                graph.require_unique_metadata_entries(actual)
                nodes = {node["id"]: node for node in actual["resolve"]["nodes"]}
                observed = {}
                for package in ("trnm-pon-node", "trnm-service-settlement", graph.PACKAGE):
                    owner = next(row for row in actual["packages"] if row["name"] == package)
                    observed[package] = sorted(name for name in nodes[owner["id"]]["features"] if name != "default")
                    expected = (["native", "local-mutation", "checked-bulk-fold", *roles]
                                if package == graph.PACKAGE else ["hia-generation-prepare-native",
                                    "hia-generation-local-mutation-native", graph.BULK, *features])
                    with self.subTest(roles=roles, package=package):
                        self.assertEqual(observed[package], sorted(expected))
                self.assertEqual(sorted(row["id"] for row in actual["packages"]),
                                 sorted(row["id"] for row in self.metadata["packages"]))
                self.native_profiles["-".join(roles)] = {"metadata": graph.identity(raw),
                    "features": observed, "actual_command": label}

    def test_actual_full_default_metadata_preserves_complete_resolve(self):
        before = copy.deepcopy(self.metadata)
        result = graph.validate_metadata(self.root, self.graph, self.metadata, self.cargo_home)
        self.assertEqual(self.metadata, before)
        self.assertEqual(result["schema"], "trnm.current-native-input-default-metadata.v66")
        self.assertEqual((len(self.metadata["packages"]), result["workspace_members"],
                          result["resolved_registry_packages"]), (187, 30, 157))
        self.assertEqual(result["normalized_graph"], self.graph["default_normalized_graph"])
        self.assertTrue(result["metadata_value_verified"])
        self.assertFalse(result["native_execution_qualified"])

    def test_an_extra_resolved_dispatch_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("dispatch")
        self.refused(changed)

    def test_dispatch_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["dispatch"]
            else:
                package["features"]["dispatch"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)

    def test_an_extra_resolved_payment_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("payment")
        self.refused(changed)

    def test_payment_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["payment"]
            else:
                package["features"]["payment"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)

    def test_retained_verify_metadata_cannot_be_changed(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        package["features"]["verify"] = ["dispatch"]
        self.refused(changed)

    def test_registry_and_target_fields_remain_bound(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["source"] is not None)
        package["features"]["foreign"] = []
        self.refused(changed)
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        package["targets"][0]["src_path"] += ".foreign"
        self.refused(changed)

    def test_duplicate_package_and_resolve_identities_are_refused(self):
        changed = copy.deepcopy(self.metadata)
        changed["packages"].append(copy.deepcopy(changed["packages"][0]))
        self.refused(changed)
        changed = copy.deepcopy(self.metadata)
        changed["resolve"]["nodes"].append(copy.deepcopy(changed["resolve"]["nodes"][0]))
        self.refused(changed)

    def test_foreign_metadata_graph_domain_is_refused(self):
        changed = {**self.graph, "schema": "trnm.generation-verify-producer-graph.v39"}
        with self.assertRaisesRegex(ValueError, "Producer descriptor differs"):
            graph.validate_metadata(self.root, changed, self.metadata, self.cargo_home)


    def test_an_extra_resolved_settlement_feature_is_refused(self):
        changed = copy.deepcopy(self.metadata)
        package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
        node = next(row for row in changed["resolve"]["nodes"] if row["id"] == package["id"])
        node["features"].append("settlement")
        self.refused(changed)


    def test_settlement_declaration_cannot_be_missing_weakened_or_redirected(self):
        for wrong in (None, [], ["native"], ["native", "foreign"]):
            changed = copy.deepcopy(self.metadata)
            package = next(row for row in changed["packages"] if row["name"] == graph.PACKAGE)
            if wrong is None:
                del package["features"]["settlement"]
            else:
                package["features"]["settlement"] = wrong
            with self.subTest(wrong=wrong):
                self.refused(changed)




class CurrentGraph:
    PACKAGE = "trnm-generation-prepare-boundary"
    BULK = "hia-generation-checked-bulk-fold-native"
    identity = staticmethod(compat.identity)

    def __init__(self, reader, head):
        self.reader, self.head = reader, head

    def admit(self, root):
        return self.reader.producer_graph(root, self.head)[0]

    def validate_metadata(self, root, descriptor, metadata, cargo_home):
        return self.reader.validate_producer_metadata(root, self.head, descriptor, metadata, cargo_home)

    @staticmethod
    def require_unique_metadata_entries(metadata):
        if type(metadata) is not dict or type(metadata.get("resolve")) is not dict:
            raise ValueError("Complete Cargo metadata required")
        for label, rows in (("package", metadata.get("packages")), ("resolve", metadata["resolve"].get("nodes"))):
            if type(rows) is not list or not rows or any(type(row) is not dict or type(row.get("id")) is not str for row in rows):
                raise ValueError("Missing actual " + label + " identities")
            if len({row["id"] for row in rows}) != len(rows):
                raise ValueError("Duplicate actual " + label + " identity")

def main():
    global graph, command_inputs
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--metadata", action="store_true", required=True)
    parser.add_argument("--expected-head", required=True)
    parser.add_argument("--result", type=Path, required=True)
    args = parser.parse_args()
    result_path = args.result.resolve()
    if result_path.exists() or result_path.is_relative_to(ROOT):
        raise ValueError("Fresh external actual metadata evidence required")
    evidence = result_path.parent / "actual-cargo-metadata"
    if evidence.exists():
        raise ValueError("Actual metadata command directory already exists")
    command_inputs = compat.load_reader(ROOT, args.expected_head)
    report = {"schema": "trnm.v66.generation-cargo-feature-controls.v1", "status": "FAIL",
              "expected_head": args.expected_head, "input_provenance": "actual-combined-git-and-ten-independent-history-roots",
              "actual_cargo_metadata_executed": False, "native_consumer_executed": False, "public_qualified": False,
              "tests_run": 0, "failures": 0, "errors": 0, "skips": 0}
    before = None
    try:
        with command_inputs.verified_imports(ROOT, args.expected_head):
            graph = CurrentGraph(command_inputs, args.expected_head)
            before = command_inputs.source_snapshot(ROOT, args.expected_head)
            descriptor = graph.admit(ROOT)
            command_inputs.save(result_path.parent / "metadata-source-before.json", before)
            ActualMetadata.root, ActualMetadata.evidence = ROOT, evidence
            ActualMetadata.native_profiles, ActualMetadata.actual_commands = {}, {}
            suite = unittest.defaultTestLoader.loadTestsFromTestCase(ActualMetadata)
            results = unittest.TextTestRunner(verbosity=2).run(suite)
            after = command_inputs.source_snapshot(ROOT, args.expected_head)
            command_inputs.save(result_path.parent / "metadata-source-after.json", after)
            command_inputs.require(compat.same(before, after), "Actual metadata source interval changed")
            command_inputs.revalidate_producer_graph(ROOT, args.expected_head, descriptor)
            report.update(producer_graph=descriptor, workspace_members=descriptor["workspace_members"],
                registry_packages=descriptor["locked_registry_packages"],
                input_domain_controls=compat.identity(Path(__file__).read_bytes()),
                actual_native_feature_resolves=ActualMetadata.native_profiles,
                actual_metadata_commands=ActualMetadata.actual_commands,
                tests_run=results.testsRun, failures=len(results.failures), errors=len(results.errors), skips=len(results.skipped),
                actual_cargo_metadata_executed=bool(ActualMetadata.actual_commands), source_unchanged=True)
            command_inputs.require(results.testsRun == 12 and results.wasSuccessful() and not results.skipped,
                                   "The complete original twelve actual metadata methods must pass")
            command_inputs.require(len(ActualMetadata.actual_commands) == 16 and len(ActualMetadata.native_profiles) == 15,
                                   "The complete original sixteen actual Cargo metadata commands must run")
            report["status"] = "PASS"
    except BaseException as error:
        report["failure"] = repr(error)
        report["traceback"] = traceback.format_exc()
    finally:
        command_inputs.save(result_path, report)
    print(json.dumps({key: report[key] for key in ("schema", "status", "tests_run", "failures", "errors", "skips")}))
    return 0 if report["status"] == "PASS" else 1

if __name__ == "__main__":
    raise SystemExit(main())
