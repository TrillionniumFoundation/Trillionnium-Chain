"""Complete active Worker oracle and narrowly substituted native consumer copy."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
WORKER_MAIN = Path("trillionnium/crates/trnm-worker-agent/src/main.rs")
OBSERVER = ROOT / "hia/tests/rust_worker_active_retry_observer.rs"
SUFFIX = b"\n#[cfg(test)]\nmod hia_active_retry_observer;\n"
# Function bytes in the complete active 7f8a1446177e9f39050548528f77f09feba1aec1 Worker.
FROZEN_FUNCTIONS = {
    "backoff_delay_ms": "ed611f7d990784c9e61613fb2d2de7561e6bd757935115b565893b0a8d797ae9",
    "exp_backoff_delay_ms": "854825ac33b32aac4e39a9efd6db189c6c417f8c483b06efcae76348b46ed5e0",
    "run_adapter_with_retry_inner": "a9f9be72f1a05a715a20845b18dcba9ac4d336d4f3a793868b9eec29e741ecbf",
    "run_llm_adapter_with_retry_inner": "278a982430279ac180dca6c0d104a73b347053b4a710c92701711ef4b483162c",
}
RETAINED_TESTS = (
    "backoff_delay_is_exponential_and_saturating",
    "zero_backoff_delay_remains_zero_across_retries",
    "backoff_delay_stays_monotonic_after_saturation",
    "backoff_delay_keeps_63rd_shift_for_small_base_before_saturating",
    "backoff_delay_saturates_at_attempt_64_even_for_small_base",
    "run_adapter_with_retry_retries_with_exponential_backoff_schedule",
    "run_adapter_with_retry_skips_zero_backoff_sleep_between_retriable_attempts",
    "run_adapter_with_retry_does_not_sleep_after_deterministic_terminal_rejection",
    "run_adapter_with_retry_does_not_sleep_after_retry_budget_exhaustion",
    "exp_backoff_delay_saturates_without_overflow",
    "exp_backoff_delay_keeps_63rd_shift_for_small_base_before_saturating",
    "exp_backoff_delay_saturates_at_attempt_64_even_for_small_base",
    "llm_adapter_retry_succeeds_within_budget",
    "llm_adapter_retry_budget_exhausted_returns_last_error",
    "llm_adapter_retry_skips_zero_backoff_sleep_between_retriable_attempts",
    "llm_adapter_non_retriable_fails_fast",
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def snapshot(root):
    workspace = root / "trillionnium"
    return {p.relative_to(root).as_posix(): digest(p.read_bytes())
            for p in workspace.rglob("*")
            if p.is_file() and "target" not in p.relative_to(workspace).parts}


def tree_digest(state):
    return digest(json.dumps(state, sort_keys=True).encode())


def active_functions(source):
    functions = {}
    for name, expected in FROZEN_FUNCTIONS.items():
        retained_name = name + "_original"
        actual_name = (retained_name if ("fn " + retained_name).encode() in source
                       else name)
        marker = ("fn " + actual_name + "(").encode()
        if name.endswith("_inner"):
            marker = ("fn " + actual_name + "<F, S>(").encode()
        if source.count(marker) != 1:
            raise AssertionError("Active Worker function occurrence differs: " + name)
        start = source.index(marker)
        end = source.index(b"\n}", start) + 2
        function = source[start:end]
        if actual_name == retained_name and any(
                re.search(rb"\b" + sibling.encode() + rb"\b", function)
                for sibling in FROZEN_FUNCTIONS):
            raise AssertionError("Retained original reaches a selected Worker name: " + name)
        normalized = function
        # Ordinary selection may retain the original under explicit helper
        # names. Admit only those identifier renames, including original-only
        # sibling calls; every other source byte remains frozen.
        for retained in FROZEN_FUNCTIONS:
            normalized = re.sub(rb"\b" + retained.encode() + rb"_original(?=[(<])",
                                retained.encode(), normalized)
        if digest(normalized) != expected:
            raise AssertionError("Active Worker function bytes differ: " + name)
        functions[name] = function
    return functions


def native_candidate(source, functions):
    """Replace policy points only; retain both complete active loop bodies."""
    signature = functions["backoff_delay_ms"].split(b" {", 1)[0]
    backoff = signature + b""" {
    crate::hia_active_retry_observer::native_policy(base_ms, attempt, 0, false).delay_ms
}"""
    source = source.replace(functions["backoff_delay_ms"], backoff, 1)
    loop = functions["run_llm_adapter_with_retry_inner"]
    old_decision = (
        b"let should_retry = err.kind == AdapterErrorKind::Retriable && attempt < max_retries;"
    )
    new_decision = b"""let native_policy = crate::hia_active_retry_observer::native_policy(
                    backoff_ms,
                    attempt,
                    max_retries,
                    err.kind == AdapterErrorKind::Retriable,
                );
                let should_retry = native_policy.should_retry;"""
    original_delay = (b"exp_backoff_delay_ms_original"
                      if b"exp_backoff_delay_ms_original(" in loop else
                      b"exp_backoff_delay_ms")
    old_delay = b"let delay_ms = " + original_delay + b"(backoff_ms, attempt);"
    new_delay = b"let delay_ms = native_policy.delay_ms;"
    if loop.count(old_decision) != 1 or loop.count(old_delay) != 1:
        raise AssertionError("Active LLM policy substitution points differ")
    replacement = loop.replace(old_decision, new_decision).replace(old_delay, new_delay)
    return source.replace(loop, replacement, 1)


def checked_run(command, *, cwd, env, timeout=300):
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True,
                            text=True, timeout=timeout, check=False)
    if result.returncode:
        raise AssertionError(json.dumps({"command": [str(arg) for arg in command],
            "returncode": result.returncode, "stdout": result.stdout[-40000:],
            "stderr": result.stderr[-40000:]}))
    return result


def paired_active_observations(corpus, native):
    original_main = (ROOT / WORKER_MAIN).read_bytes()
    functions = active_functions(original_main)
    before = snapshot(ROOT)
    observer_bytes = OBSERVER.read_bytes()
    compiler = os.environ.get("RUSTC", "rustc")
    pin = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = subprocess.check_output([compiler, "--version"], text=True).split()
    if version[:2] != ["rustc", pin]:
        raise AssertionError("The complete active Worker requires pinned rustc")
    library_bytes = native.library.read_bytes()
    if digest(library_bytes) != native.artifact_sha256:
        raise AssertionError("The emitted policy image changed")
    outputs = {}
    evidence = {"source_files": len(before), "source_tree_sha256": tree_digest(before),
                "active_main_sha256": digest(original_main),
                "active_function_sha256": FROZEN_FUNCTIONS,
                "native_artifact_sha256": native.artifact_sha256,
                "retained_tests_per_copy": len(RETAINED_TESTS)}
    with tempfile.TemporaryDirectory(prefix="trnm-active-worker-retry-") as temporary:
        temporary = Path(temporary)
        for candidate in (False, True):
            mode = "candidate" if candidate else "original"
            child = temporary / mode
            shutil.copytree(ROOT / "trillionnium", child / "trillionnium",
                            ignore=shutil.ignore_patterns("target", ".git", "__pycache__"))
            shutil.copyfile(ROOT / "rust-toolchain.toml", child / "rust-toolchain.toml")
            worker_source = child / WORKER_MAIN.parent
            adapter = worker_source / "hia_active_retry_observer.rs"
            adapter.write_bytes(observer_bytes)
            expected_main = (native_candidate(original_main, functions)
                             if candidate else original_main) + SUFFIX
            main = child / WORKER_MAIN
            main.write_bytes(expected_main)

            def check_originals():
                for name, expected in before.items():
                    copied = child / name
                    actual = copied.read_bytes()
                    if copied == main:
                        if actual != expected_main:
                            raise AssertionError("Disposable Worker main differs: " + mode)
                        actual = original_main
                    if digest(actual) != expected:
                        raise AssertionError("Retained Worker source changed: " + name)
                if adapter.read_bytes() != observer_bytes:
                    raise AssertionError("The appended observer changed")

            check_originals()
            source = child / "corpus.json"
            output = child / "observation.json"
            source.write_text(json.dumps(corpus, ensure_ascii=False))
            env = os.environ.copy()
            for name in tuple(env):
                if ((name.startswith("TRNM_WORKER_") and name.endswith("_PROFILE"))
                        or name in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS",
                                    "LD_PRELOAD", "LD_LIBRARY_PATH", "LD_AUDIT")):
                    del env[name]
            env["TRNM_HIA_ACTIVE_RETRY_INPUT"] = str(source)
            env["TRNM_HIA_ACTIVE_RETRY_OUTPUT"] = str(output)
            if candidate:
                image = child / "native/module.so"
                image.parent.mkdir()
                image.write_bytes(library_bytes)
                env["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join([
                    "--cfg", "trnm_hia_active_retry_candidate", "-C",
                    "link-arg=" + str(image), "-C",
                    "link-arg=-Wl,-rpath," + str(image.parent),
                ])
            target = child / "target"
            command = ["cargo", "test", "--locked", "--offline", "--no-default-features",
                       "--no-run", "--message-format=json", "--manifest-path",
                       str(child / "trillionnium/Cargo.toml"), "-p", "trnm-worker-agent",
                       "--bin", "trnm-worker-agent",
                       "--target-dir", str(target)]
            build = checked_run(command, cwd=child, env=env)
            executables = []
            for line in build.stdout.splitlines():
                try:
                    record = json.loads(line)
                except ValueError:
                    continue
                if (record.get("reason") == "compiler-artifact"
                        and record.get("profile", {}).get("test")
                        and record.get("target", {}).get("name") == "trnm-worker-agent"
                        and record.get("executable")):
                    executables.append(Path(record["executable"]))
            if len(executables) != 1 or not executables[0].is_relative_to(target):
                raise AssertionError("Expected one private complete Worker test executable")
            executable = executables[0]
            if candidate:
                dynamic = checked_run(["readelf", "-d", str(executable)],
                                      cwd=child, env=env).stdout
                if str(image) not in dynamic and "module.so" not in dynamic:
                    raise AssertionError("The candidate does not link its emitted policy image")
                evidence["candidate_dynamic_link"] = [line.strip() for line in dynamic.splitlines()
                    if any(tag in line for tag in ("NEEDED", "RPATH", "RUNPATH"))]
            for name in RETAINED_TESTS:
                tested = checked_run([str(executable), "tests::" + name, "--exact",
                                      "--test-threads=1"], cwd=child, env=env, timeout=30)
                if "1 passed; 0 failed" not in tested.stdout:
                    raise AssertionError("Retained active regression did not run: " + name)
            observed = checked_run([str(executable),
                "hia_active_retry_observer::observe_active_retry", "--exact", "--ignored",
                "--test-threads=1"], cwd=child, env=env, timeout=120)
            if "1 passed; 0 failed" not in observed.stdout:
                raise AssertionError("The complete active observer did not run")
            outputs[mode] = json.loads(output.read_text())
            evidence[mode + "_main_sha256"] = digest(main.read_bytes())
            check_originals()
            if candidate and digest(image.read_bytes()) != native.artifact_sha256:
                raise AssertionError("The linked policy image changed during observation")
            print(json.dumps({"active_worker_retry_phase": mode,
                "source_tree_sha256": evidence["source_tree_sha256"],
                "retained_regressions": len(RETAINED_TESTS),
                "observations": {key: len(outputs[mode][key])
                                 for key in ("backoff", "llm", "transaction")},
                "native_calls": outputs[mode]["total_native_calls"]}), flush=True)
    after = snapshot(ROOT)
    if before != after:
        raise AssertionError("The retained source workspace changed during qualification")
    evidence["retained_root_unchanged"] = True
    outputs["evidence"] = evidence
    return outputs
