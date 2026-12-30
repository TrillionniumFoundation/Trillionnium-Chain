"""Execute the Oracle ID archive against the retained Rust ID functions."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import time
import tomllib
import unittest

from hia.platform.oracle_id_callable_v1 import static_build as build

ROOT = Path(__file__).resolve().parents[2]
VERSIONS = {"serde": "1.0.229", "serde_json": "1.0.157", "sha2": "0.10.9",
            "hex": "0.4.3", "thiserror": "1.0.69"}
RUST_METHODS = {
    "typed_source_and_feed_outcomes", "every_unicode_scalar_at_boundary_and_inside_id",
    "deterministic_mixed_strings", "strings_larger_than_one_mebibyte_have_no_new_input_cap",
    "simultaneous_callers_share_no_workspace",
}


def require(value, message):
    if not value:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def verify_static(directory, expected_manifest, sources):
    directory = Path(directory).absolute()
    require(directory.resolve(strict=True) == directory, "noncanonical static input")
    raw = build.read(directory / "result.json")
    require(hashlib.sha256(raw).hexdigest() == expected_manifest,
            "supplied static publication digest differs")
    result = json.loads(raw)
    require(result["schema"] == "trnm.oracle-id-callable.v1" and
            result["status"] == "PASS_STATIC_BUILD" and
            result["target"] == "x86_64-unknown-linux-gnu", "static publication type differs")
    require(result["compiler"] == {"bytes": 673903, "sha256": build.COMPILER_SHA256},
            "static compiler pin differs")
    require(result["source_map"] == sources and
            result["original_declarations_sha256"] == build.ORIGINAL_DECLARATIONS,
            "static source closure differs")
    require(result["public_symbols"] == [build.SYMBOL] and result["members"] == [build.MEMBER]
            and result["ordinary_oracle_selected"] is False
            and result["whole_oracle_qualified"] is False
            and result["production_activation"] is False, "static scope differs")
    require(result["archive"]["name"] == build.ARCHIVE and
            result["object"]["name"] == build.MEMBER, "static artifact names differ")
    archive = build.read(directory / build.ARCHIVE)
    member = build.read(directory / build.MEMBER)
    original = build.read(directory / "original.o")
    require(result["archive"] == {"name": build.ARCHIVE, **identity(archive)} and
            result["object"] == {"name": build.MEMBER, **identity(member)},
            "static artifact identity differs")
    require(build.archive_object(archive) == member, "static archive member differs")
    code = build.elf_object(member, build.SYMBOL)
    require(code == build.elf_object(original, "f0") and result["code"] == identity(code),
            "static rename changed instructions")
    emission = result["emission"]
    require(emission["status"] == "native_emitted_not_executed" and
            emission["kind"] == "object" and emission["exports"] == ["f0"] and
            emission["compiler_sha256"] == build.COMPILER_SHA256 and
            emission["artifact_sha256"] == hashlib.sha256(original).hexdigest() and
            emission["artifact_bytes"] == len(original), "static emission differs")
    claims = emission["claims"]
    require(claims["self_hosted"] is True and claims["fallback_used"] is False and
            claims["python_emitter_used"] is False and claims["external_linker_used"] is False
            and claims["whole_native_delivery_qualified"] is False, "static backend differs")
    closure = emission["chain_migration"]
    names = {"components.json", *(name.removeprefix("hia/") for name in build.PINS
                                  if name.endswith(".hepta"))}
    rows = closure["inputs"]
    require(len(rows) == len(names) and {row["path"] for row in rows} == names,
            "static emission input names differ")
    for row in rows:
        require(sources["hia/" + row["path"]]["sha256"] == row["sha256"],
                "static emission input digest differs")
    require(closure["backend"] == "selfhost" and closure["whole_chain_native"] is False,
            "static migration scope differs")
    require(len(result["commands"]) == 4 and
            all(row["returncode"] == 0 for row in result["commands"]),
            "static archive commands did not all pass")
    return result


def dependencies(profile):
    records = json.loads(Path(os.environ["HIA_ORACLE_ID_DEPENDENCIES_JSON"]).read_text())
    require(set(records) == {"default", "workspace"}, "both original JSON profiles required")
    selected = records[profile]
    require(set(selected) == set(VERSIONS), "exact five original dependencies required")
    lock = tomllib.loads(build.read(ROOT / "trillionnium/Cargo.lock").decode())
    for name, version in VERSIONS.items():
        require(any(row["name"] == name and row["version"] == version
                    for row in lock["package"]), "lock lacks pinned dependency: " + name)
    chosen, observations = {}, []
    for name, value in sorted(selected.items()):
        path = Path(value).absolute()
        raw = build.read(path)
        require(path.name.startswith("lib" + name + "-") and path.name.endswith(".rlib"),
                "dependency artifact name differs")
        dep = path.with_name(path.name[3:-5] + ".d")
        dep_raw = build.read(dep)
        require(("/" + name + "-" + VERSIONS[name] + "/").encode() in dep_raw,
                "dependency source version differs: " + name)
        fp = path.parent.parent / ".fingerprint" / path.name[3:-5] / ("lib-" + name + ".json")
        fp_raw = build.read(fp)
        metadata = json.loads(fp_raw)
        if name == "serde_json":
            expected = (["arbitrary_precision", "default", "std"] if profile == "workspace"
                        else ["default", "std"])
            require(json.loads(metadata["features"]) == expected, "JSON feature profile differs")
        chosen[name] = path
        observations.append({"profile": profile, "name": name, "version": VERSIONS[name],
                             "artifact": {"path": str(path), **identity(raw)},
                             "dep_info": {"path": str(dep), **identity(dep_raw)},
                             "fingerprint": {"path": str(fp), **identity(fp_raw)},
                             "metadata": metadata})
    return chosen, observations


class OracleIdCallableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured = os.environ.get("HIA_ORACLE_ID_OUTPUT")
        if configured:
            cls.output = Path(configured).absolute()
            require(not cls.output.exists(), "qualification output must be fresh")
            cls.output.mkdir(mode=0o700, parents=True)
        else:
            cls.output = Path(tempfile.mkdtemp(prefix="trnm-oracle-id-callable-"))
        cls.records, cls.completed, cls.dependency_records = [], [], []
        cls.setup_error = None
        cls.expected_methods = unittest.defaultTestLoader.getTestCaseNames(cls)
        cls.before = build.source_map(ROOT)
        cls.addClassCleanup(cls.finish)
        try:
            supplied = os.environ.get("HIA_ORACLE_ID_STATIC_BUILD")
            if supplied:
                cls.static = Path(supplied).absolute()
                cls.manifest = verify_static(cls.static,
                    os.environ["HIA_ORACLE_ID_STATIC_MANIFEST_SHA256"], cls.before)
            else:
                cls.static = cls.output / "static"
                build.build(cls.static)
                cls.manifest = verify_static(cls.static,
                    hashlib.sha256(build.read(cls.static / "result.json")).hexdigest(), cls.before)
            cls.archive = cls.static / build.ARCHIVE
            cls.c_binary = cls.output / "c-oracle-id"
            cls.command(["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                         "-pthread", ROOT / "hia/tests/c_oracle_id_callable.c", cls.archive,
                         "-Wl,-z,noexecstack", "-o", cls.c_binary], "c-compile", 60)
            cls.rustc = os.environ.get("HIA_ORACLE_RUSTC", "rustc")
            version = cls.command([cls.rustc, "--version", "--verbose"], "rustc-identity", 15)
            pin = tomllib.loads(build.read(ROOT / "rust-toolchain.toml").decode())["toolchain"]["channel"]
            require(version.stdout.decode().splitlines()[0].startswith("rustc " + pin + " "),
                    "Rust compiler differs from project toolchain")
            cls.declarations = cls.output / "retained-id-declarations.rs"
            cls.declarations.write_bytes(b"".join(build.original_declarations(ROOT)))
            require(identity(cls.declarations.read_bytes())["sha256"] == build.ORIGINAL_DECLARATIONS,
                    "extracted original declarations differ")
        except BaseException as exc:
            cls.setup_error = {"type": type(exc).__name__, "message": str(exc)}
            raise

    @classmethod
    def command(cls, argv, stage, timeout, *, env=None):
        argv = [str(item) for item in argv]
        index = len(cls.records)
        row = {"stage": stage, "argv": argv, "timeout_seconds": timeout,
               "started": time.time(), "returncode": None, "timed_out": False}
        cls.records.append(row)
        try:
            result = subprocess.run(argv, cwd=ROOT, capture_output=True, timeout=timeout,
                                    env=dict(os.environ, LC_ALL="C", **(env or {})))
            stdout, stderr = result.stdout, result.stderr
            row["returncode"] = result.returncode
        except subprocess.TimeoutExpired as exc:
            stdout, stderr = exc.stdout or b"", exc.stderr or b""
            row["timed_out"], result = True, None
        except BaseException as exc:
            stdout, stderr = b"", (type(exc).__name__ + ": " + str(exc)).encode()
            row["launch_error"], result = type(exc).__name__, None
        for label, raw in (("stdout", stdout), ("stderr", stderr)):
            path = cls.output / f"{index:03d}-{stage}.{label}.raw"
            path.write_bytes(raw)
            row[label] = {"path": path.name, **identity(raw)}
        row["ended"] = time.time()
        cls.write_result()
        require(result is not None and result.returncode == 0, "actual command failed: " + stage)
        return result

    @classmethod
    def write_result(cls):
        complete = (sorted(row["method"] for row in cls.completed) == cls.expected_methods and
                    all(row["passed"] for row in cls.completed) and cls.setup_error is None and
                    all(row["returncode"] == 0 for row in cls.records) and
                    hasattr(cls, "after") and cls.after == cls.before)
        failed = (cls.setup_error is not None or any(not row["passed"] for row in cls.completed)
                  or any(row["returncode"] != 0 for row in cls.records))
        result = {"schema": "trnm.oracle-id-callable-qualification.v1",
                  "status": "PASS_CALLABLE" if complete else ("FAIL" if failed else "INCOMPLETE"),
                  "source_map_before": cls.before, "commands": cls.records,
                  "expected_methods": cls.expected_methods, "completed": cls.completed,
                  "dependencies": cls.dependency_records, "setup_error": cls.setup_error,
                  "ordinary_oracle_selected": False, "whole_oracle_qualified": False,
                  "production_activation": False}
        if hasattr(cls, "after"):
            result["source_map_after"] = cls.after
            result["source_unchanged"] = cls.after == cls.before
        (cls.output / "result.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")

    @classmethod
    def finish(cls):
        try:
            cls.after = build.source_map(ROOT)
            require(cls.after == cls.before, "qualification source changed")
        except BaseException as exc:
            cls.setup_error = {"type": type(exc).__name__, "message": str(exc)}
            raise
        finally:
            cls.write_result()

    def run(self, result=None):
        result = self.defaultTestResult() if result is None else result
        returned = super().run(result)
        if hasattr(type(self), "completed"):
            issues = [(label, str(detail)) for label, items in (
                ("failure", result.failures), ("error", result.errors),
                ("skipped", result.skipped), ("expected_failure", result.expectedFailures))
                for case, detail in items if case is self or getattr(case, "test_case", None) is self]
            if self in result.unexpectedSuccesses:
                issues.append(("unexpected_success", ""))
            self.completed.append({"method": self._testMethodName, "passed": not issues, "issues": issues})
            self.write_result()
        return returned

    def c_group(self, name):
        result = self.command([self.c_binary, name], "c-" + name, 60)
        observation = json.loads(result.stdout)
        self.assertEqual(observation["group"], name)
        self.assertEqual(observation["status"], "PASS")
        self.assertGreater(observation["native_calls"], 0)

    def test_c_examples(self):
        self.c_group("examples")

    def test_c_malformed_utf8(self):
        self.c_group("malformed")

    def test_c_capacity_and_refusal_order(self):
        self.c_group("capacities")

    def test_c_guard_pages_and_readonly_input(self):
        self.c_group("guard-pages")

    def test_c_large_strings(self):
        self.c_group("large-strings")

    def test_c_simultaneous_callers(self):
        self.c_group("reentrant")

    def rust_profile(self, profile, checked):
        selected, observations = dependencies(profile)
        self.dependency_records.extend(observations)
        stage = ("checked" if checked else "release") + "-" + profile
        directory = self.output / stage
        directory.mkdir()
        search = [arg for path in sorted({str(path.parent) for path in selected.values()})
                  for arg in ("-L", "dependency=" + path)]
        externs = [arg for name, path in sorted(selected.items())
                   for arg in ("--extern", name + "=" + str(path))]
        options = ["--edition=2021", "-C", "opt-level=" + ("0" if checked else "3"),
                   "-C", "overflow-checks=" + ("on" if checked else "off"),
                   "-C", "debug-assertions=" + ("on" if checked else "off"), *search, *externs]
        original = ROOT / build.ORIGINAL
        library = directory / "libtrnm_oracle.rlib"
        self.command([self.rustc, "--crate-name", "trnm_oracle", "--crate-type", "rlib",
                      original, "-o", library, *options], stage + "-original-library", 60)
        retained = directory / "retained-tests"
        self.command([self.rustc, "--crate-name", "trnm_oracle", "--test",
                      original, "-o", retained, *options], stage + "-retained-build", 60)
        listing = self.command([retained, "--list"], stage + "-retained-roster", 30)
        self.assertEqual(len([line for line in listing.stdout.splitlines()
                              if line.endswith(b": test")]), 118)
        original_run = self.command([retained, "--test-threads=1"], stage + "-retained-run", 60)
        self.assertIn(b"118 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out", original_run.stdout)
        binary = directory / "native-id-tests"
        self.command([self.rustc, "--test", ROOT / "hia/tests/rust_oracle_id_callable.rs",
                      "-o", binary, *options, "--extern", "trnm_oracle=" + str(library),
                      "-L", "native=" + str(self.static), "-l", "static=trnm_oracle_id_hia",
                      "-C", "link-arg=-Wl,-z,noexecstack"], stage + "-native-build", 60,
                     env={"TRNM_ORACLE_ID_ORIGINAL_DECLARATIONS": str(self.declarations)})
        listing = self.command([binary, "--list"], stage + "-native-roster", 30)
        actual = {line.removesuffix(": test") for line in listing.stdout.decode().splitlines()
                  if line.endswith(": test")}
        self.assertEqual(actual, RUST_METHODS)
        result = self.command([binary, "--test-threads=1", "--nocapture"], stage + "-native-run", 300)
        self.assertIn(b"5 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out", result.stdout)
        self.assertIn(b"Unicode scalars: 1112064; real native calls: 2224128", result.stdout)
        again, observed_again = dependencies(profile)
        self.assertEqual(again, selected)
        self.assertEqual(observed_again, observations)

    def test_rust_checked_default(self):
        self.rust_profile("default", True)

    def test_rust_release_default(self):
        self.rust_profile("default", False)

    def test_rust_checked_workspace(self):
        self.rust_profile("workspace", True)

    def test_rust_release_workspace(self):
        self.rust_profile("workspace", False)

    def test_archive_and_object_refusals(self):
        raw = build.read(self.archive)
        for damaged in (raw[:7], raw[:-1], b"?" + raw[1:], raw + b"extra"):
            with self.subTest(kind=identity(damaged)["sha256"]):
                with self.assertRaises(ValueError):
                    build.archive_object(damaged)
        original = build.read(self.static / "original.o")
        for offset, replacement in ((0, b"?"), (16, struct.pack("<H", 2)),
                                    (18, struct.pack("<H", 183))):
            damaged = original[:offset] + replacement + original[offset + len(replacement):]
            with self.subTest(offset=offset):
                with self.assertRaises(ValueError):
                    build.elf_object(damaged, "f0")
        with self.assertRaises(ValueError):
            build.elf_object(original, "different_symbol")
        with self.assertRaises(AssertionError):
            verify_static(self.static, "0" * 64, self.before)

    def test_source_mutations_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="oracle-id-source-negative-") as temp:
            root = Path(temp)
            for name in build.ROSTER:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(build.read(ROOT / name))
            self.assertEqual(build.source_map(root), self.before)
            for name in (build.SOURCE, "hia/components.json", build.ORIGINAL):
                path = root / name
                retained = path.read_bytes()
                changed = (retained.replace(b"raw.trim().to_ascii_lowercase()",
                                           b"raw.trim_start().to_ascii_lowercase()", 1)
                           if name == build.ORIGINAL else retained + b"\n")
                self.assertNotEqual(changed, retained)
                path.write_bytes(changed)
                try:
                    with self.assertRaises(ValueError):
                        build.source_map(root)
                finally:
                    path.write_bytes(retained)
            path = root / build.SOURCE
            retained = path.read_bytes()
            path.unlink()
            path.symlink_to(ROOT / build.SOURCE)
            try:
                with self.assertRaises(ValueError):
                    build.source_map(root)
            finally:
                path.unlink()
                path.write_bytes(retained)
            alias = root / "entry-hardlink"
            os.link(path, alias)
            try:
                with self.assertRaises(ValueError):
                    build.source_map(root)
            finally:
                alias.unlink()
            self.assertEqual(build.source_map(root), self.before)


if __name__ == "__main__":
    unittest.main()
