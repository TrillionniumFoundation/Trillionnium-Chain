"""Run the retained Oracle policy corpus against the actual selfhost callable."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import stat
import struct
import subprocess
import tempfile
import time
import traceback
import unittest

from hia.platform.oracle_policy_callable_v1 import static_build as native

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = "hia/tests/rust_oracle_policy_callable.rs"
SELF = "hia/tests/test_oracle_policy_callable.py"
ORIGINAL = "trillionnium/crates/trnm-oracle/src/lib.rs"
FIXTURE_PIN = {"bytes": 11639, "sha256": "b897014e120c3233946be14ea54706259d0fc9528e9e35456d7817d163bd78bc"}
ARCHIVE_PIN = {"bytes": 2640, "sha256": "66a84d5ca0a5d0ab0d41d6c4b389543eb60e8645716b57ce952dc1883a02dfbe"}
VALIDATE_PIN = {"bytes": 921, "sha256": "a48fad4cca11d3ad560907914a408b4bf98ec93060ec657bca641c3906c40f90"}
COMPILER_PIN = {"bytes": 673903, "sha256": "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"}
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"
ORIGINAL_METHODS = {
    "rejects_policy_when_min_sources_exceeds_update_rate_cap": (527, "18716c2dd318ac9a54d843d7d06d0f3cbb9d1ca012c3e2fa098a93dad97eb1d2"),
    "accepts_policy_when_min_sources_matches_update_rate_cap": (380, "00931cc4217e3770aa9e24f6e3ff74c92776a451412f5374fe19ad79b4893fc6"),
    "rejects_policy_when_min_sources_is_zero": (434, "4f6f730c3c1b88580bfb60350f906209fd69670fe9ff9eac309a2a1df4ebbf66"),
    "rejects_policy_when_max_staleness_is_zero": (475, "ffb0126f6a2d30cba4d85251ef6a20f9ba5ad1ac51ab3b5e4447ba0f812fbb21"),
    "rejects_policy_when_max_update_rate_is_zero": (489, "e97f7f8d16023f805e4246b817ddbec629240db6315d7f9a18a2e386bc1e6905"),
    "accepts_policy_when_max_deviation_bps_hits_guardrail_cap": (381, "e312a3ae3194dc1bade9a691756e48bd4982a932139201e1b47bce253e5a0df0"),
}
DIFFERENTIAL_METHODS = {
    "full_width_boundary_cartesian_product",
    "ordered_simultaneous_failures_preserve_original_error_payloads",
    "every_staleness_bit_remains_a_valid_nonzero_u64",
    "deterministic_full_width_differential_corpus",
    "out_of_domain_foreign_scalar_words_are_refused",
}
RUST_METHODS = {
    *(view + "::tests::" + name for view in ("reference", "selected") for name in ORIGINAL_METHODS),
    *("differential::" + name for name in DIFFERENTIAL_METHODS),
}
CASE_COUNTS = {"boundary": 7200, "precedence": 6, "staleness_bits": 65,
               "deterministic": 100000, "foreign_scalar_refusal": 9}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def signature(info):
    return tuple(getattr(info, key) for key in (
        "st_dev", "st_ino", "st_mode", "st_nlink", "st_size", "st_mtime_ns", "st_ctime_ns"))


def observed_file(path, *, unique=True):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "noncanonical file: " + str(path))
    before = path.lstat()
    require(stat.S_ISREG(before.st_mode) and (not unique or before.st_nlink == 1),
            "nonordinary file: " + str(path))
    raw = path.read_bytes()
    require(signature(before) == signature(path.lstat()), "file changed during read: " + str(path))
    return {**identity(raw), "mode": format(stat.S_IMODE(before.st_mode), "04o"),
            "nlink": before.st_nlink}, raw, signature(before)


def fixture_contract():
    fixture = native.read(ROOT / FIXTURE)
    require(identity(fixture) == FIXTURE_PIN, "complete retained policy fixture changed")
    original = native.read(ROOT / ORIGINAL)
    retained = {}
    for name, (size, digest) in ORIGINAL_METHODS.items():
        pattern = rb"(?ms)^    #\[test\]\n    fn " + name.encode() + rb"\(\) \{.*?^    \}\n"
        current = re.findall(pattern, original)
        copies = re.findall(pattern, fixture)
        pin = {"bytes": size, "sha256": digest}
        require(len(current) == 1 and identity(current[0]) == pin,
                "original policy test changed: " + name)
        require(len(copies) == 2 and all(value == current[0] for value in copies),
                "both original test copies must remain byte-identical: " + name)
        retained[name] = pin
    validations = re.findall(
        rb"(?ms)^    pub fn validate\(&self\) -> Result<\(\), OracleError> \{.*?^    \}\n", fixture)
    require(len(validations) == 2 and sum(identity(value) == VALIDATE_PIN for value in validations) == 1,
            "retained original validation body changed")
    return {"fixture": FIXTURE_PIN, "original_methods": retained,
            "original_validate": VALIDATE_PIN, "original_methods_byte_identical": True,
            "original_validate_byte_identical": True}


class OraclePolicyCallableTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        configured = os.environ.get("TRNM_ORACLE_POLICY_CALLABLE_OUTPUT")
        if configured:
            cls.output = Path(configured).absolute()
            require(cls.output.resolve() == cls.output and not cls.output.exists()
                    and not cls.output.is_symlink() and not cls.output.is_relative_to(ROOT),
                    "qualification output must be a fresh canonical directory outside the source")
            cls.output.mkdir(parents=True, mode=0o700)
        else:
            temporary = tempfile.TemporaryDirectory(prefix="trnm-oracle-policy-callable-")
            cls.addClassCleanup(temporary.cleanup)
            cls.output = Path(temporary.name).resolve(strict=True)
            require(not cls.output.is_relative_to(ROOT), "temporary output is inside the source")
        cls.commands, cls.completed, cls.artifacts, cls.observations = [], [], {}, {}
        cls.source_before, cls.source_stamps = {}, {}
        cls.setup_error = cls.final_error = None
        cls.expected_methods = unittest.defaultTestLoader.getTestCaseNames(cls)
        cls.addClassCleanup(cls.finish)
        try:
            require(platform.system() == "Linux" and platform.machine() == "x86_64",
                    "policy callable requires the original x86_64 Linux ABI")
            require(Path(native.__file__).resolve(strict=True)
                    == ROOT / "hia/platform/oracle_policy_callable_v1/static_build.py"
                    and native.ROOT == ROOT, "static builder belongs to another checkout")
            require(native.SYMBOL == "trnm_oracle_policy_validate_v1"
                    and native.ARCHIVE == "libtrnm_oracle_policy_hia.a"
                    and native.COMPILER_SHA256 == COMPILER_PIN["sha256"],
                    "policy callable interface changed")
            cls.fixture_observation = fixture_contract()
            compiler = Path(os.environ["HIA_NATIVE_COMPILER"]).resolve(strict=True)
            require(identity(native.read(compiler)) == COMPILER_PIN, "actual native compiler changed")
            cls.compiler = compiler
            cls.static = cls.output / "static"
            cls.static_result = native.build(cls.static, compiler=compiler, root=ROOT)
            require(cls.static_result["status"] == "PASS_STATIC_BUILD"
                    and cls.static_result["compiler"] == COMPILER_PIN,
                    "actual selfhost build did not complete with the pinned compiler")
            emission = cls.static_result["emission"]
            claims = emission["claims"]
            require(claims["self_hosted"] is True and claims["fallback_used"] is False
                    and claims["python_emitter_used"] is False
                    and claims["external_linker_used"] is False,
                    "policy archive requires actual selfhost emission")
            archive = native.read(cls.static / native.ARCHIVE)
            require(identity(archive) == ARCHIVE_PIN, "complete policy archive changed")
            obj = native.archive_object(archive)
            code = native.elf_object(obj, native.SYMBOL)
            require(len(obj) == 2472 and len(code) == 1788, "policy object/code extent changed")
            require(cls.static_result["archive"] == {"name": native.ARCHIVE, **identity(archive)}
                    and cls.static_result["code"] == identity(code),
                    "static result differs from actual archive/code bytes")
            member_name = cls.static_result["object"]["name"]
            require(member_name == Path(member_name).name
                    and native.read(cls.static / member_name) == obj,
                    "actual static archive member differs")
            cls.native_artifacts = {"archive": identity(archive), "object": identity(obj),
                                    "code": identity(code)}
            names = set(cls.static_result["source_map"]) | {SELF, FIXTURE, ORIGINAL, "rust-toolchain.toml"}
            for name in sorted(names):
                require(not Path(name).is_absolute() and ".." not in Path(name).parts,
                        "unsafe static source path")
                row, raw, stamp = observed_file(ROOT / name)
                if name in cls.static_result["source_map"]:
                    expected = cls.static_result["source_map"][name]
                    require(identity(raw) == {key: expected[key] for key in ("bytes", "sha256")},
                            "static source differs from actual caller source: " + name)
                cls.source_before[name], cls.source_stamps[name] = row, stamp
            for path in sorted(cls.static.rglob("*")):
                if path.is_file():
                    cls.retain(path)
            selected_rustc = (os.environ.get("TRNM_HIA_RUSTC") or os.environ.get("HIA_ORACLE_RUSTC")
                              or shutil.which("rustc"))
            cls.tools = {}
            for name, selected in (("rustc", selected_rustc), ("cc", shutil.which("cc")),
                                   ("ar", shutil.which("ar"))):
                require(bool(selected), "required tool is unavailable: " + name)
                path = Path(selected).resolve(strict=True)
                row, _, stamp = observed_file(path, unique=False)
                require(int(row["mode"], 8) & 0o111, "tool is not executable: " + name)
                cls.tools[name] = {"path": str(path), **row, "physical_signature": stamp}
            cls.rustc, cls.cc, cls.ar = (cls.tools[name]["path"] for name in ("rustc", "cc", "ar"))
            version = cls.command("rust-version", [cls.rustc, "-Vv"]).stdout.decode()
            require("release: 1.95.0\n" in version and "commit-hash: " + RUST_COMMIT + "\n" in version
                    and "host: x86_64-unknown-linux-gnu\n" in version,
                    "actual Rust compiler differs from the retained fixture toolchain")
            cls.rust_version = version
        except BaseException as exc:
            cls.setup_error = {"type": type(exc).__name__, "message": str(exc),
                               "traceback": traceback.format_exc()}
            cls.write_result()
            raise

    @classmethod
    def retain(cls, path, *, elf=False):
        path = Path(path)
        require(path.is_relative_to(cls.output), "retained artifact is outside the fresh output")
        row, raw, stamp = observed_file(path)
        if elf:
            require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01"
                    and struct.unpack_from("<H", raw, 18)[0] == 62,
                    "actual caller is not an x86_64 ELF")
        name = path.relative_to(cls.output).as_posix()
        if name in cls.artifacts:
            require(cls.artifacts[name] == {"identity": row, "physical_signature": stamp},
                    "retained artifact changed: " + name)
        cls.artifacts[name] = {"identity": row, "physical_signature": stamp}
        return row

    @classmethod
    def command(cls, name, argv, *, succeeds=True):
        argv = [str(value) for value in argv]
        executable = Path(argv[0]).resolve(strict=True)
        before, _, stamp = observed_file(executable, unique=False)
        require(int(before["mode"], 8) & 0o111, "command is not executable")
        row = {"name": name, "argv": argv, "cwd": str(ROOT), "timeout_seconds": 60,
               "expected_success": succeeds, "returncode": None, "timed_out": False,
               "executable_before": before}
        cls.commands.append(row)
        started = time.monotonic()
        try:
            cp = subprocess.run(argv, cwd=ROOT, env=dict(os.environ, LC_ALL="C", PYTHONDONTWRITEBYTECODE="1"),
                                capture_output=True, timeout=60)
            stdout, stderr = cp.stdout, cp.stderr
            row["returncode"] = cp.returncode
        except subprocess.TimeoutExpired as exc:
            stdout, stderr, cp = exc.stdout or b"", exc.stderr or b"", None
            row["timed_out"] = True
        except BaseException as exc:
            stdout, stderr, cp = b"", (type(exc).__name__ + ": " + str(exc)).encode(), None
            row["launch_error"] = type(exc).__name__
        row["elapsed_seconds"] = time.monotonic() - started
        for stream, raw in (("stdout", stdout), ("stderr", stderr)):
            path = cls.output / f"{len(cls.commands)-1:03d}-{name}.{stream}.raw"
            with path.open("xb") as output:
                output.write(raw)
            row[stream] = {"path": path.name, **identity(raw)}
            cls.retain(path)
        after, _, after_stamp = observed_file(executable, unique=False)
        row["executable_after"] = after
        row["executable_unchanged"] = before == after and stamp == after_stamp
        cls.write_result()
        require(row["executable_unchanged"], "actual command executable changed: " + name)
        require(cp is not None and (cp.returncode == 0) == succeeds,
                "actual command failed its expected outcome: " + name)
        return cp

    def compile_and_run(self, directory, label, *, succeeds):
        binary = directory / "policy-tests"
        self.command(label + "-link", [
            self.rustc, "--edition=2024", "--test", ROOT / FIXTURE,
            "-C", "opt-level=1", "-L", "native=" + str(directory),
            "-l", "static=trnm_oracle_policy_hia", "-o", binary])
        self.retain(binary, elf=True)
        listing = self.command(label + "-roster", [binary, "--list"]).stdout.decode()
        actual = [line.removesuffix(": test") for line in listing.splitlines() if line.endswith(": test")]
        self.assertEqual(len(actual), 17)
        self.assertEqual(set(actual), RUST_METHODS)
        result = self.command(label + "-run", [binary, "--test-threads=1", "--nocapture"], succeeds=succeeds)
        self.retain(binary, elf=True)
        text = result.stdout.decode()
        summaries = re.findall(
            r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;",
            text)
        self.assertEqual(len(summaries), 1)
        status, passed, failed, ignored, measured, filtered = summaries[0]
        counts = [int(value) for value in (passed, failed, ignored, measured, filtered)]
        self.assertEqual(counts[0] + counts[1], 17)
        self.assertEqual(counts[2:], [0, 0, 0])
        self.assertEqual(status, "ok" if succeeds else "FAILED")
        for name in ORIGINAL_METHODS:
            self.assertIn("test reference::tests::" + name + " ... ok", text)
            if succeeds:
                self.assertIn("test selected::tests::" + name + " ... ok", text)
        if succeeds:
            self.assertEqual(counts[:2], [17, 0])
        else:
            self.assertGreater(counts[1], 0)
        self.observations[label] = {"actual_test_roster": sorted(actual), "test_counts": counts,
                                    "returncode": result.returncode, "expected_success": succeeds,
                                    "elf": self.artifacts[binary.relative_to(self.output).as_posix()]["identity"]}
        return result

    def test_reference_and_actual_native_policy(self):
        result = self.compile_and_run(self.static, "actual-hia", succeeds=True)
        counts = re.findall(r"policy_cases category=(\w+) count=(\d+)", result.stdout.decode())
        self.assertEqual(len(counts), len(CASE_COUNTS))
        observed = {name: int(count) for name, count in counts}
        self.assertEqual(observed, CASE_COUNTS)
        self.assertEqual(sum(observed.values()) + len(ORIGINAL_METHODS), 107286)
        self.observations["actual-hia"].update(differential_case_counts=observed, actual_hia_calls=107286,
                                             original_method_executions=12, selected_rust_business_fallback=False)

    def fault_provider(self, label, returned):
        directory = self.output / ("fault-" + label)
        directory.mkdir()
        source = directory / "provider.c"
        code = ("#include <stdint.h>\nuint64_t " + native.SYMBOL
                + "(uint64_t a,uint64_t b,uint64_t c,uint64_t d)"
                + "{(void)a;(void)b;(void)c;(void)d;return " + returned + ";}\n")
        with source.open("x") as output:
            output.write(code)
        self.retain(source)
        obj, archive = directory / "provider.o", directory / native.ARCHIVE
        self.command("fault-" + label + "-compile", [
            self.cc, "-std=c11", "-Werror", "-Wall", "-Wextra", "-c", source, "-o", obj])
        self.retain(obj)
        self.command("fault-" + label + "-archive", [self.ar, "crsD", archive, obj])
        self.retain(archive)
        result = self.compile_and_run(directory, "fault-" + label, succeeds=False)
        self.observations["fault-" + label].update(
            intentionally_incorrect_provider=True, native_success_claimed=False, rejected=True)
        return result

    def test_accept_all_provider_is_rejected(self):
        self.fault_provider("accept-all", "0")

    def test_unknown_status_provider_is_rejected(self):
        result = self.fault_provider("unknown-status", "UINT64_MAX")
        self.assertIn(b"Oracle policy HIA returned invalid ABI status 18446744073709551615", result.stderr)

    def run(self, result=None):
        result = self.defaultTestResult() if result is None else result
        returned = super().run(result)
        issues = [(kind, str(detail)) for kind, rows in (
            ("failure", result.failures), ("error", result.errors),
            ("skipped", result.skipped), ("expected_failure", result.expectedFailures))
            for case, detail in rows if case is self or getattr(case, "test_case", None) is self]
        if self in result.unexpectedSuccesses:
            issues.append(("unexpected_success", ""))
        self.completed.append({"method": self._testMethodName, "passed": not issues, "issues": issues})
        self.write_result()
        return returned

    @classmethod
    def write_result(cls):
        complete = (sorted(row["method"] for row in cls.completed) == cls.expected_methods
                    and all(row["passed"] for row in cls.completed)
                    and cls.setup_error is None and cls.final_error is None
                    and getattr(cls, "source_interval_unchanged", False)
                    and all(not row["timed_out"] and "launch_error" not in row
                            and row.get("executable_unchanged") is True
                            and (row["returncode"] == 0) == row["expected_success"] for row in cls.commands)
                    and cls.observations.get("actual-hia", {}).get("actual_hia_calls") == 107286
                    and all(cls.observations.get("fault-" + name, {}).get("rejected") is True
                            for name in ("accept-all", "unknown-status")))
        failed = (cls.setup_error is not None or cls.final_error is not None
                  or any(not row["passed"] for row in cls.completed)
                  or any(row["timed_out"] or "launch_error" in row
                         or (row["returncode"] == 0) != row["expected_success"] for row in cls.commands))
        result = {
            "schema": "trnm.oracle-policy-callable-qualification.v1",
            "status": "PASS_CALLABLE" if complete else ("FAIL" if failed else "INCOMPLETE"),
            "output": str(cls.output), "permanent_output_requested": bool(os.environ.get("TRNM_ORACLE_POLICY_CALLABLE_OUTPUT")),
            "expected_methods": cls.expected_methods, "completed": cls.completed, "commands": cls.commands,
            "setup_error": cls.setup_error, "final_error": cls.final_error,
            "source_map_before": cls.source_before, "source_map_after": getattr(cls, "source_after", None),
            "source_interval_unchanged": getattr(cls, "source_interval_unchanged", False),
            "source_interval_phase": "static-build-source-map-through-all-callers",
            "fixture_contract": getattr(cls, "fixture_observation", None),
            "native_artifacts": getattr(cls, "native_artifacts", None),
            "tools": getattr(cls, "tools", {}), "rust_version": getattr(cls, "rust_version", None),
            "retained_artifacts": cls.artifacts, "observations": cls.observations,
            "ordinary_oracle_selected": False, "whole_oracle_qualified": False,
            "whole_chain_native": False, "production_activation": False,
        }
        path = cls.output / "result.json"
        fd, temporary = tempfile.mkstemp(prefix=".result-", dir=cls.output)
        with os.fdopen(fd, "w") as output:
            json.dump(result, output, indent=2, sort_keys=True)
            output.write("\n")
            output.flush()
            os.fsync(output.fileno())
        os.replace(temporary, path)

    @classmethod
    def finish(cls):
        try:
            if cls.source_before:
                cls.source_after = {}
                for name, expected in cls.source_before.items():
                    row, _, stamp = observed_file(ROOT / name)
                    require(row == expected and stamp == cls.source_stamps[name],
                            "caller source interval changed: " + name)
                    cls.source_after[name] = row
                require(fixture_contract() == cls.fixture_observation, "retained policy fixture contract changed")
                require(identity(native.read(cls.compiler)) == COMPILER_PIN, "native compiler changed")
                for name, row in getattr(cls, "tools", {}).items():
                    current, _, stamp = observed_file(Path(row["path"]), unique=False)
                    require(current == {key: row[key] for key in current}
                            and stamp == row["physical_signature"], "actual tool changed: " + name)
                for name, row in cls.artifacts.items():
                    current, _, stamp = observed_file(cls.output / name)
                    require(current == row["identity"] and stamp == row["physical_signature"],
                            "retained output changed: " + name)
                cls.source_interval_unchanged = cls.source_after == cls.source_before
        except BaseException as exc:
            cls.final_error = {"type": type(exc).__name__, "message": str(exc),
                               "traceback": traceback.format_exc()}
            raise
        finally:
            cls.write_result()


if __name__ == "__main__":
    unittest.main()
