"""Observe the genuine formatter in a complete current ordinary Worker copy."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
MAIN = Path("trillionnium/crates/trnm-worker-agent/src/main.rs")
OBSERVER = ROOT / "hia/tests/rust_worker_active_error_truncate_observer.rs"
SUFFIX = b"\n#[cfg(test)]\nmod hia_active_error_truncate_observer;\n"
FORMATTER = "b9a609e877636ebe0738aaaa67a65d02f8acdc402c84b41ea2ab00ede415e258"
CALLER = "302b266226c513141e0cf9df29da99e0a7075a5202416606b950bb34c607df6b"
REGRESSION = "tests::truncate_for_error_marks_truncated_payloads"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def declaration(source, name):
    marker = ("fn " + name + "(").encode()
    if source.count(marker) != 1:
        raise AssertionError("Actual Worker declaration is missing or duplicated: " + name)
    start = source.index(marker)
    return source[start:source.index(b"\n}", start) + 2]


def original_functions(source):
    name = ("truncate_for_error_original" if b"fn truncate_for_error_original(" in source
            else "truncate_for_error")
    formatter = declaration(source, name)
    normalized = formatter.replace(("fn " + name + "(").encode(),
                                   b"fn truncate_for_error(", 1)
    if digest(normalized) != FORMATTER:
        raise AssertionError("Actual original Worker formatter bytes changed")
    caller = declaration(source, "run_llm_adapter_once")
    if digest(caller) != CALLER or any(
            caller.count(b"truncate_for_error(&" + stream + b", 512)") != 1
            for stream in (b"stdout", b"stderr")):
        raise AssertionError("Actual original Worker diagnostic callsites changed")
    return name, {"truncate_for_error": FORMATTER, "run_llm_adapter_once": CALLER}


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
    source = (ROOT / MAIN).read_bytes()
    original_name, pins = original_functions(source)
    if SUFFIX in source:
        raise AssertionError("Actual Worker already contains the temporary observer")
    observer = OBSERVER.read_bytes()
    marker = b"crate::truncate_for_error("
    if observer.count(marker) != 1:
        raise AssertionError("Observer original callpoint differs")
    observer = observer.replace(marker, ("crate::" + original_name + "(").encode(), 1)
    library = native.library.read_bytes()
    if digest(library) != native.artifact_sha256:
        raise AssertionError("Native library identity changed")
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
    result = {"status": "FAIL", "actual_main_sha256": digest(source),
              "original_functions": pins, "original_name": original_name,
              "native_artifact_sha256": native.artifact_sha256,
              "retained_regression": REGRESSION, "source_unchanged": False}
    try:
        with tempfile.TemporaryDirectory(prefix="trnm-active-worker-truncate-") as temporary:
            child = Path(temporary)
            shutil.copytree(ROOT / "trillionnium", child / "trillionnium",
                            ignore=shutil.ignore_patterns("target", "__pycache__", ".git", ".hepta-lock-*"))
            shutil.copyfile(ROOT / "rust-toolchain.toml", child / "rust-toolchain.toml")
            main = child / MAIN
            main.write_bytes(source + SUFFIX)
            adapter = main.with_name("hia_active_error_truncate_observer.rs")
            adapter.write_bytes(observer)
            image = child / "native/module.so"
            image.parent.mkdir()
            image.write_bytes(library)
            corpus = child / "corpus.json"
            corpus.write_text(json.dumps(cases, ensure_ascii=False))
            output = evidence / "observation.json"
            env.update(TRNM_HIA_ACTIVE_TRUNCATE_INPUT=str(corpus),
                       TRNM_HIA_ACTIVE_TRUNCATE_OUTPUT=str(output.absolute()),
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
            for name in (REGRESSION, "hia_active_error_truncate_observer::compare_active_error_truncate"):
                argv = [binary, name, "--exact", "--test-threads=1", "--nocapture"]
                if name != REGRESSION:
                    argv.append("--ignored")
                ran = commands.run("retained-regression" if name == REGRESSION else "native-original-comparison",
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
