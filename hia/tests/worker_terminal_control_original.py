"""Observe the genuine terminal cleaner in a complete current ordinary Worker copy."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
PROOF = Path("trillionnium/crates/trnm-worker-agent/src/proof_adapter.rs")
TESTS = PROOF.with_name("proof_adapter_tests_terminal_control.rs")
OBSERVER = ROOT / "hia/tests/rust_worker_active_terminal_control_observer.rs"
ORIGINAL_PROOF_SHA256 = "1155ab4ae4a79f349aaebe2ce1d3afcbabd3b5c3dee2044a698aae1e294e2c17"
FUNCTIONS = {
    "strip_terminal_control_sequences": "a4552e8d48444a94335ce52b46739be6e9ab782aa4fa0670953e4d9a07ff1f3d",
    "parse_response_with_standard_rules": "69126a488e651cb8cdff7f195d64f9cbb5230acc2dd5b9ac6a7fed2eec3e578d",
    "has_non_empty_auditable_value": "f9e8a5cb4f85093bb8c5d6fc5a02e054185dce6157ee17ebc846c0bae5c09226",
}
REGION_BYTES = 2037
REGION_SHA256 = "04d3f6794b5bf2d60b6e824a1065d2b2d20354f9dfd30094b7f312bd2fb3a43d"
TEST_MODULE = b'\n#[cfg(test)]\n#[path = "proof_adapter_tests_terminal_control.rs"]\nmod terminal_control_tests;\n'
SUFFIX = b'\n#[cfg(test)]\n#[path = "hia_active_terminal_control_observer.rs"]\nmod hia_active_terminal_control_observer;\n'
REGRESSIONS = tuple("proof_adapter::tests::standard_proof_adapter_parse_response_accepts_json_" + name for name in (
    "after_ansi_csi_logs", "after_ansi_osc_logs", "after_ansi_dcs_logs",
    "after_ansi_apc_logs", "after_ansi_pm_logs", "after_raw_control_byte_noise",
    "with_raw_control_byte_prefix",
))


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def declaration(source, name):
    marker = ("fn " + name + "(").encode()
    require(source.count(marker) == 1, "Actual Worker declaration is absent or duplicated: " + name)
    start = source.index(marker)
    return source[start:source.index(b"\n}", start) + 2]


def original_functions(source):
    base = "strip_terminal_control_sequences"
    name = base + "_original" if ("fn " + base + "_original(").encode() in source else base
    original = declaration(source, name)
    canonical = original.replace(("fn " + name + "(").encode(), ("fn " + base + "(").encode(), 1)
    require(digest(canonical) == FUNCTIONS[base], "Actual original terminal cleaner differs")
    for caller in ("parse_response_with_standard_rules", "has_non_empty_auditable_value"):
        require(digest(declaration(source, caller)) == FUNCTIONS[caller],
                "Actual terminal-cleanup caller differs: " + caller)
    return name, dict(FUNCTIONS)


def retained_caller_functions(source):
    """Allow only exact original declarations and the explicit original sibling."""
    base = "strip_terminal_control_sequences"
    for name in ("parse_response_with_standard_rules", "has_non_empty_auditable_value"):
        raw = declaration(source, name + "_original")
        require(not re.search(rb"\b" + base.encode() + rb"\b", raw),
                "Retained terminal caller reaches the selected cleaner")
        require(len(re.findall(rb"\b" + base.encode() + rb"_original\b", raw)) == 1,
                "Retained original terminal-cleanup callpoint differs")
        canonical = raw.replace(("fn " + name + "_original(").encode(),
                                ("fn " + name + "(").encode(), 1)
        canonical = re.sub(rb"\b" + base.encode() + rb"_original\b", base.encode(), canonical)
        require(digest(canonical) == FUNCTIONS[name],
                "Retained original terminal caller body differs: " + name)
    return {name: FUNCTIONS[name] for name in FUNCTIONS if name != base}


def recover_original_proof_adapter(raw):
    name, _ = original_functions(raw)
    if digest(raw) == ORIGINAL_PROOF_SHA256:
        require(name == "strip_terminal_control_sequences", "Prior proof-adapter name differs")
        return raw
    require(name == "strip_terminal_control_sequences_original",
            "Retained original terminal cleaner is missing")
    prefix = b"fn strip_terminal_control_sequences("
    original = declaration(raw, name)
    require(raw.count(prefix) == 1 and raw.count(original) == 1,
            "Terminal-cleanup selection boundary is ambiguous")
    start, end = raw.index(prefix), raw.index(original) + len(original)
    region = raw[start:end]
    require(len(region) == REGION_BYTES and digest(region) == REGION_SHA256,
            "Terminal-cleanup selection region differs")
    canonical = original.replace(b"fn strip_terminal_control_sequences_original(", prefix, 1)
    raw = raw[:start] + canonical + raw[end:]
    require(raw.count(TEST_MODULE) == 1, "Terminal-cleanup test-module boundary differs")
    raw = raw.replace(TEST_MODULE, b"", 1)
    require(digest(raw) == ORIGINAL_PROOF_SHA256,
            "Recovered complete original proof adapter differs")
    original_functions(raw)
    return raw


def ordinary_file(path):
    path = Path(path)
    require(path.is_file() and path.stat().st_nlink == 1
            and not any(part.is_symlink() for part in (path, *path.parents)),
            "Original proof-adapter input is missing or aliased")
    return path.read_bytes()


def original_terminal_binding(root=ROOT):
    root = Path(root)
    source = ordinary_file(root / PROOF)
    recovered = recover_original_proof_adapter(source)
    references = ordinary_file(root / TESTS) if TEST_MODULE in source else None
    if references is not None:
        retained_caller_functions(references)
    return {"retained_file_sha256": digest(recovered),
            "active_file_sha256": digest(source),
            "reader_sha256": digest(Path(__file__).read_bytes()),
            "declarations": dict(FUNCTIONS),
            "reference_test_file_sha256": digest(references) if references is not None else None,
            "selection_region_sha256": REGION_SHA256}


def snapshot(root):
    workspace = root / "trillionnium"
    result = {}
    for path in workspace.rglob("*"):
        relative = path.relative_to(workspace)
        if ("target" in relative.parts or "__pycache__" in relative.parts
                or path.name.startswith(".hepta-lock-")):
            continue
        if path.is_symlink():
            raise AssertionError("Unexpected linked Worker source")
        if path.is_file():
            result[path.relative_to(root).as_posix()] = digest(path.read_bytes())
    return dict(sorted(result.items()))


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")


class Commands:
    def __init__(self, directory):
        self.directory = directory
        directory.mkdir()
        self.records = []

    def run(self, name, argv, *, cwd, env, timeout):
        directory = self.directory / (f"{len(self.records):03}-" + name)
        directory.mkdir()
        record = {"name": name, "argv": list(map(str, argv)), "cwd": str(cwd),
                  "timeout_seconds": timeout, "exit_code": None, "timed_out": False,
                  "launch_error": None}
        with (directory / "stdout.raw").open("xb") as out, (directory / "stderr.raw").open("xb") as err:
            try:
                process = subprocess.Popen(record["argv"], cwd=cwd, env=env, stdout=out,
                                           stderr=err, stdin=subprocess.DEVNULL, start_new_session=True)
                try:
                    record["exit_code"] = process.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    record["timed_out"] = True
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    record["exit_code"] = process.wait()
            except OSError as error:
                record["launch_error"] = repr(error)
        stdout = (directory / "stdout.raw").read_bytes()
        stderr = (directory / "stderr.raw").read_bytes()
        record.update(stdout_sha256=digest(stdout), stderr_sha256=digest(stderr))
        save(directory / "command.json", record)
        self.records.append(record)
        save(self.directory / "commands.json", self.records)
        if record["timed_out"] or record["exit_code"] != 0:
            raise AssertionError("Actual Worker command failed: " + str(directory))
        return stdout


def observe_current_worker(cases, native, evidence):
    evidence = Path(evidence)
    evidence.mkdir(parents=True, exist_ok=False)
    commands = Commands(evidence / "commands")
    before = snapshot(ROOT)
    save(evidence / "source-before.json", before)
    source = (ROOT / PROOF).read_bytes()
    original_name, pins = original_functions(source)
    original_binding = original_terminal_binding(ROOT)
    if SUFFIX in source:
        raise AssertionError("Actual Worker already contains the temporary observer")
    observer = OBSERVER.read_bytes()
    marker = b"super::strip_terminal_control_sequences("
    if observer.count(marker) != 1:
        raise AssertionError("Observer original callpoint differs")
    observer = observer.replace(marker, ("super::" + original_name + "(").encode(), 1)
    library = native.library.read_bytes()
    if digest(library) != native.artifact_sha256:
        raise AssertionError("Native library identity changed")
    require(native.receipt["claims"]["fallback_used"] is False,
            "The terminal comparison requires an actual native emission without fallback")
    save(evidence / "native-receipt.json", native.receipt)
    save(evidence / "native-core.json", native.document)
    (evidence / "native-library.so").write_bytes(library)
    env = os.environ.copy()
    for name in tuple(env):
        if ((name.startswith("TRNM_WORKER_") and name.endswith("_PROFILE"))
                or name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "LD_PRELOAD",
                            "LD_LIBRARY_PATH", "LD_AUDIT")):
            del env[name]
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = commands.run("pinned-rustc", [env.get("RUSTC", "rustc"), "--version"],
                           cwd=ROOT, env=env, timeout=15).decode().split()
    if version[:2] != ["rustc", pin]:
        raise AssertionError("The actual Worker requires project-pinned Rust")
    result = {"status": "FAIL", "actual_proof_adapter_sha256": digest(source),
              "complete_original_proof_adapter": original_binding,
              "original_functions": pins, "original_name": original_name,
              "native_artifact_sha256": native.artifact_sha256,
              "retained_regressions": REGRESSIONS, "source_unchanged": False}
    try:
        with tempfile.TemporaryDirectory(prefix="trnm-active-worker-terminal-") as temporary:
            child = Path(temporary)
            shutil.copytree(ROOT / "trillionnium", child / "trillionnium",
                            ignore=shutil.ignore_patterns("target", "__pycache__", ".git", ".hepta-lock-*"))
            shutil.copyfile(ROOT / "rust-toolchain.toml", child / "rust-toolchain.toml")
            main = child / PROOF
            main.write_bytes(source + SUFFIX)
            adapter = main.with_name("hia_active_terminal_control_observer.rs")
            adapter.write_bytes(observer)
            image = child / "native/module.so"
            image.parent.mkdir()
            image.write_bytes(library)
            corpus = child / "corpus.json"
            corpus.write_text(json.dumps(cases, ensure_ascii=False))
            output = evidence / "observation.json"
            env.update(TRNM_HIA_ACTIVE_TERMINAL_INPUT=str(corpus),
                       TRNM_HIA_ACTIVE_TERMINAL_OUTPUT=str(output.absolute()),
                       CARGO_ENCODED_RUSTFLAGS="\x1f".join([
                           "-C", "link-arg=" + str(image),
                           "-C", "link-arg=-Wl,-rpath," + str(image.parent)]))

            def unchanged_copy():
                for name, expected in before.items():
                    path = child / name
                    raw = path.read_bytes()
                    if path == main:
                        if raw != source + SUFFIX:
                            raise AssertionError("Actual Worker source changed in observer copy")
                        raw = source
                    if digest(raw) != expected:
                        raise AssertionError("Original Worker dependency changed: " + name)
                if adapter.read_bytes() != observer or image.read_bytes() != library:
                    raise AssertionError("Observer or native library changed")

            unchanged_copy()
            target = child / "target"
            built = commands.run("complete-original-worker-build", [
                "cargo", "test", "--locked", "--offline", "--no-default-features", "--no-run",
                "--message-format=json", "--manifest-path", child / "trillionnium/Cargo.toml",
                "-p", "trnm-worker-agent", "--bin", "trnm-worker-agent", "--target-dir", target,
            ], cwd=child, env=env, timeout=300)
            executables = []
            for line in built.splitlines():
                record = json.loads(line)
                if (record.get("reason") == "compiler-artifact"
                        and record.get("profile", {}).get("test")
                        and record.get("target", {}).get("name") == "trnm-worker-agent"
                        and record.get("executable")):
                    executables.append(Path(record["executable"]))
            if len(executables) != 1 or not executables[0].is_relative_to(target):
                raise AssertionError("Expected one private complete Worker test executable")
            binary = executables[0]
            linked = commands.run("native-link", ["readelf", "-d", binary],
                                  cwd=child, env=env, timeout=20)
            if str(image).encode() not in linked and b"module.so" not in linked:
                raise AssertionError("Actual Worker observer does not link the emitted image")
            observer_test = "proof_adapter::hia_active_terminal_control_observer::compare_active_terminal_control"
            for index, name in enumerate((*REGRESSIONS, observer_test)):
                argv = [binary, name, "--exact", "--test-threads=1", "--nocapture"]
                if name == observer_test:
                    argv.append("--ignored")
                ran = commands.run(("retained-regression-" + str(index)) if name != observer_test else "native-original-comparison",
                                   argv, cwd=child, env=env, timeout=120)
                if b"1 passed; 0 failed" not in ran:
                    raise AssertionError("Actual Worker observation did not execute")
            result["observation"] = json.loads(output.read_bytes())
            unchanged_copy()
            result.update(status="PASS", complete_original_workspace=True,
                          native_fallback_used=False, source_files=len(before))
    finally:
        after = snapshot(ROOT)
        save(evidence / "source-after.json", after)
        result["source_unchanged"] = before == after
        save(evidence / "result.json", result)
        if before != after:
            raise AssertionError("Actual source changed during original observation")
    return result
