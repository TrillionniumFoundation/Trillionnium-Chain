"""Qualify the real Node -> HIA authentication bridge against the frozen owner.

This gate always rebuilds all three embedded native images, compiles the complete
pre-bridge Node, and checks current default and all-features Node executions.
It has no success-only or unavailable-oracle mode.
"""
from __future__ import annotations

import argparse
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time

from hia.platform.node_authenticated_ingress.build import OWNED, ROOT, build, identity
from hia.platform.transport_request.rust_oracle import (
    EMBEDDED_INVENTORY, copy_original_embedded_inputs,
)

BASELINE = "a7d586f371f160b55bd31c90f03f67294acf6a5f"
INGRESS = "trillionnium/crates/trnm-pon-node/src/ingress.rs"
REFERENCE = "hia/platform/node_authenticated_ingress/rust_reference.rs"
HOOK_NAME = "hia_node_ingress_reference.rs"
HOOK = b'\n#[cfg(test)]\n#[path = "hia_node_ingress_reference.rs"]\nmod hia_node_ingress_reference;\n'
TEST = "ingress::hia_node_ingress_reference::evaluate"
MARKER = "HIA_NODE_INGRESS:"
FORMAL_INPUTS = (
    "formal/pon-nakamoto-v1/vectors/consensus-arithmetic-v1.json",
    "formal/pon-nakamoto-v1/vectors/consensus-domain-v2.json",
)
# The retained six transport tests plus exact durable replay/socket/outbox tests.
RETAINED = (
    "ingress::tests::test_authenticated_bytes_bind_session_signature_and_canonical_request",
    "ingress::account_scope_tests::invalid_account_scope_refuses_classical_session_and_signed_request",
    "ingress::account_scope_tests::current_local_scope_refuses_previously_valid_classical_request",
    "ingress::account_scope_tests::valid_development_scope_retains_classical_signature_and_socket_path",
    "ingress::account_scope_tests::explicit_pq_selector_retains_classical_route_refusal_precedence",
    "ingress::tests::test_slow_partial_frame_cannot_extend_the_absolute_deadline",
    "ingress::tests::test_durable_pending_request_recovers_and_completed_response_replays",
    "ingress::tests::test_committed_submit_with_missing_auth_ack_recovers_without_work_replay",
    "ingress::tests::test_authenticated_socket_replays_response_after_client_loses_first_ack",
    "ingress::tests::test_cached_terminal_error_is_reverified_and_counted_as_rejected",
    "ingress::tests::test_durable_client_outbox_survives_network_loss_and_rejects_changed_request",
    "ingress::tests::test_durable_client_retries_exact_wire_after_lost_server_response",
)
FAULT_PREFIX = "ingress::hia_classical_auth::tests::"
FAULTS = (
    "pinned_image_seals_and_public_owner_input",
    "every_metadata_byte_and_canary_is_bound_before_publication",
    "actual_short_long_exit_and_corrupt_worker_outputs_refuse",
    "real_native_refusal_never_falls_back_to_rust_success",
    "owner_stop_and_absolute_deadline_reap_the_actual_native_child",
    "unchanged_worker_ceiling_reaps_a_real_hia_infinite_loop",
    "native_value_refusals_preserve_original_zero_digest_display",
)


# Cargo's artifact profile does not describe flags injected by an inherited
# environment. Refuse them before creating outputs or invoking a build.
BLOCKED_ENVIRONMENT = frozenset({
    "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTDOCFLAGS",
    "CARGO_ENCODED_RUSTDOCFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
    "RUSTC_BOOTSTRAP", "RUSTDOC", "RUST_TARGET_PATH", "LD_PRELOAD", "LD_AUDIT",
})
ENVIRONMENT_CONTRACT = {
    "schema": "trnm.node-ingress-compilation-environment.v1",
    "disallowed_inherited_names": [],
    "empty_overrides_are_refused": True,
}


def validate_environment(environment) -> dict:
    forbidden = sorted(name for name in environment if (
        name in BLOCKED_ENVIRONMENT
        or name.startswith("CARGO_PROFILE_")
        or (name.startswith("CARGO_TARGET_") and name != "CARGO_TARGET_DIR")
        or (name.startswith("CARGO_BUILD_") and name != "CARGO_BUILD_JOBS")
    ))
    if forbidden:
        # Names are sufficient to diagnose a refusal. Do not disclose values
        # from an inherited environment in qualification logs.
        raise ValueError("Disallowed inherited compilation override: " + ", ".join(forbidden))
    return dict(ENVIRONMENT_CONTRACT)


def environment_controls(q) -> list:
    """Invoke this real CLI with inherited overrides; every build must refuse."""
    directory = q.output / "environment-controls"
    directory.mkdir(mode=0o700)
    controls = (
        ("rustflags", "RUSTFLAGS", "-C opt-level=0"),
        ("empty-rustflags", "RUSTFLAGS", ""),
        ("encoded-rustflags", "CARGO_ENCODED_RUSTFLAGS", "-C\x1fopt-level=0"),
        ("wrapper", "RUSTC_WRAPPER", "/nonexistent/trnm-forbidden-wrapper"),
        ("workspace-wrapper", "RUSTC_WORKSPACE_WRAPPER", "/nonexistent/trnm-forbidden-wrapper"),
        ("bootstrap", "RUSTC_BOOTSTRAP", "1"),
        ("test-opt", "CARGO_PROFILE_TEST_OPT_LEVEL", "0"),
        ("test-debug", "CARGO_PROFILE_TEST_DEBUG", "0"),
        ("test-assertions", "CARGO_PROFILE_TEST_DEBUG_ASSERTIONS", "false"),
        ("test-overflow", "CARGO_PROFILE_TEST_OVERFLOW_CHECKS", "false"),
        ("unselected-profile", "CARGO_PROFILE_RELEASE_OPT_LEVEL", "0"),
        ("build-rustflags", "CARGO_BUILD_RUSTFLAGS", "-C opt-level=0"),
        ("build-rustc", "CARGO_BUILD_RUSTC", "/nonexistent/trnm-forbidden-rustc"),
        ("build-wrapper", "CARGO_BUILD_RUSTC_WRAPPER", "/nonexistent/trnm-forbidden-wrapper"),
        ("target-rustflags", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUSTFLAGS", "-C opt-level=0"),
        ("target-linker", "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER", "/nonexistent/trnm-forbidden-linker"),
        ("build-target", "CARGO_BUILD_TARGET", "trnm-unqualified-target"),
        ("custom-target", "RUST_TARGET_PATH", "/nonexistent/trnm-forbidden-target"),
        ("rustdoc", "RUSTDOC", "/nonexistent/trnm-forbidden-rustdoc"),
        ("rustdocflags", "RUSTDOCFLAGS", "--cfg=trnm_forbidden"),
        ("encoded-rustdocflags", "CARGO_ENCODED_RUSTDOCFLAGS", "--cfg\x1ftrnm_forbidden"),
    )
    observed = []
    for label, name, value in controls:
        item = directory / label
        item.mkdir(mode=0o700)
        output = item / "never-created-output"
        target = item / "never-created-target"
        env = q.env.copy()
        env[name] = value
        env["CARGO_TARGET_DIR"] = str(target)
        command = [sys.executable, "-B", "-m", "hia.platform.node_authenticated_ingress.qualify",
                   "--stage", "original", "--output", str(output), "--cargo-target", str(target)]
        started = time.monotonic_ns()
        timed_out = False
        with (item / "stdout.raw").open("wb") as stdout, (item / "stderr.raw").open("wb") as stderr:
            child = subprocess.Popen(command, cwd=q.repository, env=env, stdout=stdout,
                                     stderr=stderr, start_new_session=True, umask=0o077)
            try:
                status = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                status = child.wait(timeout=3)
        out = (item / "stdout.raw").read_bytes()
        err = (item / "stderr.raw").read_bytes()
        expected = ("ValueError: Disallowed inherited compilation override: " + name).encode()
        receipt = {"name": label, "environment_key": name, "argv": command,
                   "cwd": str(q.repository), "exit_code": status, "timed_out": timed_out,
                   "elapsed_ns": time.monotonic_ns() - started,
                   "stdout": identity(out), "stderr": identity(err),
                   "output_created": output.exists(), "cargo_target_created": target.exists(),
                   "expected_refusal_observed": expected in err}
        write_json(item / "receipt.json", receipt)
        if status == 0 or timed_out or out or expected not in err or output.exists() or target.exists():
            raise ValueError("Compilation override was not refused before build: " + name)
        observed.append(receipt)
    write_json(directory / "proof.json", {"status": "PASS", "controls": observed})
    return observed


def selected_cargo_home(environment) -> Path:
    supplied = environment.get("CARGO_HOME")
    if supplied == "":
        raise ValueError("Empty CARGO_HOME is outside the qualification profile")
    selected = Path(supplied) if supplied is not None else Path.home() / ".cargo"
    if not selected.is_absolute():
        raise ValueError("CARGO_HOME must be an absolute directory")
    return selected.resolve(strict=False)


def configuration_descriptor(cargo_home: Path, working_directories) -> dict:
    """Describe Cargo's two supported config names without opening their contents."""
    roots = sorted({str(path) for path in working_directories})
    for name in (str(cargo_home), *roots):
        path = Path(name)
        if not path.is_absolute() or ".." in path.parts or str(path) != name:
            raise ValueError("Noncanonical Cargo configuration lookup root")
    paths = {str(cargo_home / name) for name in ("config", "config.toml")}
    for name in roots:
        root = Path(name)
        for directory in (root, *root.parents):
            paths.update(str(directory / ".cargo" / filename)
                         for filename in ("config", "config.toml"))
    return {"schema": "trnm.node-ingress-cargo-configuration.v1",
            "cargo_home": str(cargo_home), "working_directories": roots,
            "configuration_paths": [{"path": name, "observation": "absent"}
                                    for name in sorted(paths)]}


def validate_cargo_configuration(environment, working_directories) -> dict:
    roots = [Path(path).resolve(strict=False) for path in working_directories]
    descriptor = configuration_descriptor(selected_cargo_home(environment), roots)
    found = []
    for row in descriptor["configuration_paths"]:
        path = Path(row["path"])
        if path.exists() or path.is_symlink():
            found.append(row["path"])
    if found:
        # A Cargo config may contain registry credentials. The refusal records
        # only its path; no contents are read or printed.
        raise ValueError("Disallowed Cargo configuration file: " + ", ".join(found))
    return descriptor


def configuration_controls(q) -> list:
    directory = q.output / "configuration-controls"
    directory.mkdir(mode=0o700)
    results = []
    for name, location, filename, dangling in (
        ("home-legacy", "home", "config", False),
        ("home-toml", "home", "config.toml", False),
        ("ancestor-legacy", "ancestor", "config", False),
        ("ancestor-toml", "ancestor", "config.toml", False),
        ("dangling-config", "ancestor", "config.toml", True),
    ):
        item = directory / name
        item.mkdir(mode=0o700)
        home = item / "cargo-home"
        home.mkdir()
        config = (home if location == "home" else item / ".cargo") / filename
        config.parent.mkdir(exist_ok=True)
        if dangling:
            config.symlink_to(item / "deliberately-missing")
        else:
            config.write_bytes(b'[build]\nrustflags = ["-C", "opt-level=0"]\n')
        output, target = item / "never-created-output", item / "never-created-target"
        env = q.env.copy()
        env["CARGO_HOME"] = str(home)
        env["CARGO_TARGET_DIR"] = str(target)
        command = [sys.executable, "-B", "-m", "hia.platform.node_authenticated_ingress.qualify",
                   "--stage", "original", "--output", str(output), "--cargo-target", str(target)]
        started = time.monotonic_ns()
        timed_out = False
        with (item / "stdout.raw").open("wb") as stdout, (item / "stderr.raw").open("wb") as stderr:
            child = subprocess.Popen(command, cwd=q.repository, env=env, stdout=stdout,
                                     stderr=stderr, start_new_session=True, umask=0o077)
            try:
                status = child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                timed_out = True
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                status = child.wait(timeout=3)
        out, err = (item / "stdout.raw").read_bytes(), (item / "stderr.raw").read_bytes()
        expected = ("ValueError: Disallowed Cargo configuration file: " + str(config)).encode()
        receipt = {"name": name, "configuration_path": str(config),
                   "configuration_kind": "dangling_symlink" if dangling else "profile_override",
                   "argv": command, "cwd": str(q.repository), "exit_code": status,
                   "timed_out": timed_out, "elapsed_ns": time.monotonic_ns() - started,
                   "stdout": identity(out), "stderr": identity(err),
                   "output_created": output.exists(), "cargo_target_created": target.exists(),
                   "expected_refusal_observed": expected in err}
        write_json(item / "receipt.json", receipt)
        if status == 0 or timed_out or out or expected not in err or output.exists() or target.exists():
            raise ValueError("Cargo configuration was not refused before build: " + name)
        results.append(receipt)
    write_json(directory / "proof.json", {"status": "PASS", "controls": results})
    return results


def retained_observation(name: str, raw: bytes) -> dict:
    text = raw.decode()
    summary = re.search(
        r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; "
        r"[0-9]+ filtered out; finished in [^\r\n]+$", text)
    if ("test " + name + " ...") not in text or summary is None:
        raise ValueError("Retained method did not execute once without ignore: " + name)
    return {"name": name, "passed": 1, "failed": 0, "ignored": 0,
            "actual_harness_summary": summary.group(0)}


def retained_execution_controls(q) -> list:
    directory = q.output / "retained-execution-controls"
    directory.mkdir(mode=0o700)
    source = directory / "probe.rs"
    source.write_bytes(
        b'#[test]\n#[ignore]\nfn retained_probe() { panic!("ignored body must not run"); }\n')
    binary = directory / "probe"
    _, build_receipt = q.command("compile-retained-execution-probe",
        [q.env["RUSTC"], "--test", "--edition=2021", source, "-o", binary],
        directory, timeout=30)
    results = []
    for label, name in (("ignored-method", "retained_probe"), ("zero-match", "absent_probe")):
        raw, receipt = q.command("retained-execution-" + label,
            [binary, "--exact", name, "--nocapture", "--test-threads=1"],
            directory, timeout=10)
        try:
            retained_observation(name, raw)
        except ValueError as error:
            if "did not execute once without ignore" not in str(error):
                raise
            results.append({"name": label, "refused": True, "error": str(error), "process": receipt})
        else:
            raise ValueError("Actual skipped/missing libtest observation was accepted: " + label)
    write_json(directory / "proof.json", {"status": "PASS", "source": file_identity(source),
        "binary": file_identity(binary), "compile_process": build_receipt, "controls": results,
        "scope": "Actual libtest reporting controls; no Node business algorithm is substituted"})
    return results


def write_json(path: Path, value: dict) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")


def regular(root: Path, name: str) -> Path:
    relative = Path(name)
    if not name or relative.is_absolute() or ".." in relative.parts or relative.as_posix() != name:
        raise ValueError("Noncanonical source path: " + name)
    path = root
    for part in relative.parts:
        path /= part
        if path.is_symlink():
            raise ValueError("Symlinked source input: " + name)
    if not path.is_file():
        raise ValueError("Missing actual source input: " + name)
    return path


def snapshot(root: Path) -> dict:
    rows = {}
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Symbolic qualification input: " + str(path))
        if path.is_file():
            rows[path.relative_to(root).as_posix()] = identity(path.read_bytes())
    return rows


def git(repository: Path, *args: str) -> bytes:
    return subprocess.check_output(
        ["git", *args], cwd=repository, timeout=60,
        env=dict(os.environ, GIT_TERMINAL_PROMPT="0"),
    )


def original_copy(repository: Path, destination: Path) -> dict:
    """Extract only exact Git objects, even when the working tree is sparse."""
    revision = git(repository, "rev-parse", BASELINE + "^{commit}").decode().strip()
    if revision != BASELINE:
        raise ValueError("Wrong pre-bridge original revision")
    inventory = git(repository, "show", BASELINE + ":" + EMBEDDED_INVENTORY)
    pattern = re.compile(
        rb'\(\s*"([^"\\\r\n]+)"\s*,\s*include_bytes!\s*\(\s*concat!\s*\('
        rb'\s*env!\s*\(\s*"CARGO_MANIFEST_DIR"\s*\)\s*,\s*'
        rb'"/../../../([^"\\\r\n]+)"\s*\)\s*\)\s*,\s*\)'
    )
    entries = pattern.findall(inventory)
    if len(entries) != len(re.findall(rb"\binclude_bytes!\s*\(", inventory)):
        raise ValueError("Unsupported frozen embedded input expression")
    names = ["trillionnium", "config", *FORMAL_INPUTS]
    seen = set()
    for label_raw, target_raw in entries:
        label, target = label_raw.decode(), target_raw.decode()
        relative = Path(label)
        if (label != target or label in seen or relative.is_absolute()
                or ".." in relative.parts or relative.as_posix() != label):
            raise ValueError("Ambiguous frozen embedded input")
        seen.add(label)
        if relative.parts[0] not in {"trillionnium", "config"} and label not in names:
            names.append(label)
    expected = {}
    tree = git(repository, "ls-tree", "-rz", BASELINE, "--", *names)
    for line in tree.split(b"\0"):
        if not line:
            continue
        header, name_raw = line.split(b"\t", 1)
        mode, kind, oid = header.split()
        name = name_raw.decode()
        if kind != b"blob" or mode not in {b"100644", b"100755"}:
            raise ValueError("Nonregular original Git object")
        expected[name] = oid.decode()
    destination.mkdir(mode=0o700)
    observed = {}
    for name, oid in sorted(expected.items()):
        # A sparse/promisor checkout may retain the exact worktree bytes while
        # the corresponding object is not materialized. Admit them only after
        # independently checking the frozen Git blob identity. Changed current
        # files are never substituted for the original; obtain that exact blob.
        candidate = repository / name
        content = regular(repository, name).read_bytes() if candidate.is_file() else None
        def blob_id(raw):
            return hashlib.sha1(
                b"blob " + str(len(raw)).encode() + b"\0" + raw,
                usedforsecurity=False,
            ).hexdigest()
        if content is None or blob_id(content) != oid:
            content = git(repository, "show", BASELINE + ":" + name)
        if blob_id(content) != oid:
            raise ValueError("Frozen original Git blob differs: " + name)
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as output:
            output.write(content)
        observed[name] = {**identity(content), "git_blob": oid}
    if set(observed) != set(expected):
        raise ValueError("Original source capture incomplete")
    encoded = json.dumps(observed, sort_keys=True, separators=(",", ":")).encode()
    return {"revision": BASELINE, "source_inputs": observed,
            "source_set_sha256": hashlib.sha256(encoded).hexdigest(),
            "capture": "Exact frozen Git tree/blob identities", "selected_roots": names}


def current_copy(repository: Path, destination: Path) -> dict:
    destination.mkdir(mode=0o700)
    rows = {}
    for directory in ("trillionnium", "config"):
        for path in sorted((repository / directory).rglob("*")):
            relative = path.relative_to(repository)
            if any(part in {"target", "__pycache__", ".pytest_cache"} for part in relative.parts):
                continue
            if path.is_symlink():
                raise ValueError("Symbolic current Cargo input")
            if not path.is_file():
                continue
            content = path.read_bytes()
            target = destination / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
            rows[relative.as_posix()] = identity(content)
    for name in FORMAL_INPUTS:
        content = regular(repository, name).read_bytes()
        target = destination / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)
        rows[name] = identity(content)
    copy_original_embedded_inputs(repository, destination, rows)
    return rows


class Qualification:
    def __init__(self, repository: Path, output: Path, target: Path | None):
        environment_contract = validate_environment(os.environ)
        self.repository = repository
        self.output = output
        self.stages = output / "stages"
        self.stages.mkdir()
        self.env = os.environ.copy()
        self.env["CARGO_HOME"] = str(selected_cargo_home(self.env))
        rustc = Path(self.env.get("RUSTC") or shutil.which("rustc") or "").absolute()
        if rustc.resolve(strict=True) != rustc or rustc.name != "rustc":
            raise ValueError("RUSTC must be the canonical actual compiler")
        self.cargo = rustc.with_name("cargo")
        self.env["RUSTC"] = str(rustc)
        self.target = target or output / "cargo-target"
        if self.target.resolve() == repository or repository in self.target.resolve().parents:
            raise ValueError("Cargo outputs must remain outside the repository")
        self.env["CARGO_TARGET_DIR"] = str(self.target)
        self.env["CARGO_BUILD_JOBS"] = "1"
        self.env["CARGO_INCREMENTAL"] = "0"
        # The retained SQLite build gate requires the ordinary compiler lib
        # directory in addition to Cargo's own target/deps/rustlib additions.
        loader = rustc.parent.parent / "lib"
        if loader.resolve(strict=True) != loader:
            raise ValueError("Noncanonical compiler loader directory")
        if self.env.get("LD_LIBRARY_PATH") not in (None, "", str(loader)):
            raise ValueError("Unexpected inherited native loader override")
        self.env["LD_LIBRARY_PATH"] = str(loader)
        version, _ = self.command("rustc-version", [str(rustc), "-Vv"], repository, timeout=10)
        if not version.startswith(b"rustc 1.95.0 "):
            raise ValueError("Wrong locked qualification compiler")
        self.compiler = {"version": version.decode(), "binary": identity(rustc.read_bytes()),
                         "environment_contract": environment_contract,
                         "cargo": identity(self.cargo.read_bytes()),
                         "env": {key: self.env.get(key) for key in
                                 ("RUSTC", "CARGO_HOME", "CARGO_TARGET_DIR", "CARGO_BUILD_JOBS",
                                  "CARGO_INCREMENTAL", "LD_LIBRARY_PATH")}}
        self.trees = {}
        self.binaries = {}

    def command(self, label, argv, cwd, *, env=None, timeout=180):
        directory = self.stages / label
        directory.mkdir(mode=0o700)
        start = time.monotonic_ns()
        timed_out, cleanup = False, None
        with (directory / "stdout.raw").open("wb") as out, (directory / "stderr.raw").open("wb") as err:
            child = subprocess.Popen(
                [str(value) for value in argv], cwd=cwd, env=env or self.env,
                stdout=out, stderr=err, start_new_session=True, umask=0o077,
            )
            try:
                status = child.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
                before = time.monotonic_ns()
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                    sent = "sent"
                except ProcessLookupError:
                    sent = "already_exited"
                status = child.wait(timeout=3)
                cleanup = {"signal": "SIGKILL", "outcome": sent,
                           "elapsed_ns": time.monotonic_ns() - before}
        stdout, stderr = (directory / "stdout.raw").read_bytes(), (directory / "stderr.raw").read_bytes()
        workers = [{"pid": int(pid), "image_bytes": int(size)} for pid, size in
                   re.findall(rb"HIA_NATIVE_WORKER:([0-9]+):([0-9]+)", stderr)]
        receipt = {"argv": [str(value) for value in argv], "cwd": str(cwd),
                   "exit_code": status, "timed_out": timed_out, "timeout_seconds": timeout,
                   "cleanup": cleanup, "elapsed_ns": time.monotonic_ns() - start,
                   "stdout": identity(stdout), "stderr": identity(stderr),
                   "actual_native_workers": workers}
        write_json(directory / "receipt.json", receipt)
        if status != 0 or timed_out:
            raise RuntimeError("Actual gate failed; retained raw observation: " + str(directory))
        return stdout, receipt

    def bind_tree(self, label, tree):
        self.trees[label] = {"path": tree, "manifest": snapshot(tree)}

    def check_tree(self, label):
        row = self.trees[label]
        if snapshot(row["path"]) != row["manifest"]:
            raise ValueError("Compiled source changed during qualification: " + label)

    def compile(self, label, tree_label, features):
        tree = self.trees[tree_label]["path"]
        self.check_tree(tree_label)
        cargo_configuration = validate_cargo_configuration(self.env, [tree])
        raw, receipt = self.command("compile-" + label, [
            self.cargo, "test", "--locked", "--manifest-path", tree / "trillionnium/Cargo.toml",
            "-p", "trnm-pon-node", "--lib", "--no-run", "--message-format=json",
            "-j", "1", *features,
        ], tree, timeout=900)
        events = [json.loads(line) for line in raw.splitlines() if line.startswith(b"{")]
        artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
        serde = [row for row in artifacts if row["target"]["name"] == "serde_json"]
        binaries = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
                    and row.get("executable") and row["profile"].get("test")]
        if (len(serde) != 1 or set(serde[0]["features"]) != {"default", "std"}
                or not serde[0]["package_id"].endswith("serde_json@1.0.149") or len(binaries) != 1):
            raise ValueError("Unexpected actual original Cargo feature graph")
        artifact = binaries[0]
        profile = artifact["profile"]
        if (str(profile["opt_level"]) != "3" or profile["debuginfo"] != 2 or not profile["debug_assertions"]
                or not profile["overflow_checks"]):
            raise ValueError("Original Node test profile changed")
        if ("hia-classical-auth-native" in artifact["features"]) != (label == "native"):
            raise ValueError("Wrong actual authentication feature")
        content = Path(artifact["executable"]).read_bytes()
        binary = self.output / ("node-tests-" + label)
        binary.write_bytes(content)
        binary.chmod(0o700)
        self.binaries[label] = {"path": binary, "identity": identity(content),
                                "tree": tree_label}
        self.check_tree(tree_label)
        after_configuration = validate_cargo_configuration(self.env, [tree])
        if after_configuration != cargo_configuration:
            raise ValueError("Cargo configuration lookup roots changed during compilation")
        return {"cargo_configuration": {"before": cargo_configuration, "after": after_configuration},
                "artifact": artifact, "binary": identity(content), "serde_json": serde[0],
                "process": receipt, "cargo_artifacts": artifacts}

    def invoke(self, label, stage, arguments, *, mode=None, timeout=180):
        info = self.binaries[label]
        self.check_tree(info["tree"])
        if file_identity(info["path"]) != info["identity"]:
            raise ValueError("Qualified Node executable changed")
        env = self.env.copy()
        env.pop("TRNM_HIA_NODE_INGRESS_MODE", None)
        if mode is not None:
            env["TRNM_HIA_NODE_INGRESS_MODE"] = mode
        raw, receipt = self.command(label + "-" + stage,
            [info["path"], *arguments], self.trees[info["tree"]]["path"],
            env=env, timeout=timeout)
        self.check_tree(info["tree"])
        if file_identity(info["path"]) != info["identity"]:
            raise ValueError("Qualified executable changed during execution")
        return raw, receipt


def records(raw: bytes) -> list:
    return [json.loads(line.split(MARKER, 1)[1])
            for line in raw.decode().splitlines() if MARKER in line]


def context(repository: Path, output: Path):
    native = build(output / "native-rebuild", repository)
    owned = {name: identity(regular(repository, name).read_bytes()) for name in OWNED}
    original = output / "original-source"
    frozen = original_copy(repository, original)
    current = output / "current-source"
    current_inputs = current_copy(repository, current)
    if (original / "trillionnium/Cargo.lock").read_bytes() != (current / "trillionnium/Cargo.lock").read_bytes():
        raise ValueError("Bridge qualification changed the original dependency lock")
    hook = regular(repository, REFERENCE).read_bytes()
    for tree in (original, current):
        ingress = tree / INGRESS
        raw = ingress.read_bytes()
        if b"mod hia_node_ingress_reference" in raw:
            raise ValueError("Reference hook already present in actual source")
        with (ingress.parent / HOOK_NAME).open("xb") as stream:
            stream.write(hook)
        ingress.write_bytes(raw + HOOK)
    return native, owned, original, frozen, current, current_inputs


def check_current(repository, owned, current_inputs):
    for rows in (owned, current_inputs):
        for name, expected in rows.items():
            if file_identity(regular(repository, name)) != expected:
                raise ValueError("Current source changed during qualification: " + name)


def check_names(label, raw):
    names = {line.removesuffix(": test") for line in raw.decode().splitlines() if line.endswith(": test")}
    required = {TEST, *RETAINED}
    if label == "native":
        required.update(FAULT_PREFIX + name for name in FAULTS)
    if not required <= names:
        raise ValueError("Actual retained test missing: " + str(required - names))
    if label != "native" and any(name.startswith(FAULT_PREFIX) for name in names):
        raise ValueError("Disabled feature unexpectedly compiled the native bridge tests")
    return sorted(names)


def file_identity(path: Path) -> dict:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as stream:
        while block := stream.read(1048576):
            digest.update(block)
            size += len(block)
    return {"bytes": size, "sha256": digest.hexdigest()}


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate evidence key: " + key)
        result[key] = value
    return result


def read_json(path: Path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def pack_bundle(output: Path, profile: str, producer: dict) -> Path:
    """Publish only the binary, raw observations and identities; never Cargo caches."""
    bundle = output / "bundle"
    bundle.mkdir(mode=0o700)
    shutil.copyfile(output / ("node-tests-" + profile), bundle / "node-tests")
    (bundle / "node-tests").chmod(0o700)
    shutil.copytree(output / "stages", bundle / "stages")
    shutil.copytree(output / "native-rebuild", bundle / "native-rebuild")
    write_json(bundle / "producer.json", producer)
    rows = {path.relative_to(bundle).as_posix(): file_identity(path)
            for path in sorted(bundle.rglob("*")) if path.is_file()}
    manifest = {"schema": "trnm.node-ingress-producer-bundle.v1", "profile": profile,
                "baseline": BASELINE, "files": rows,
                "current_source_set_sha256": identity(json.dumps(
                    producer["current_source_inputs"], sort_keys=True,
                    separators=(",", ":")).encode())["sha256"]}
    write_json(bundle / "bundle.json", manifest)
    return bundle


def producer(output: Path, profile: str, repository: Path = ROOT, *, target: Path | None = None,
             compiled_source_cache: Path | None = None) -> dict:
    validate_environment(os.environ)
    if profile not in {"original", "default", "native"}:
        raise ValueError("Unknown actual build profile")
    configuration_roots = [repository, output / "original-source", output / "current-source"]
    if compiled_source_cache is not None:
        configuration_roots.append(compiled_source_cache)
    validate_cargo_configuration(os.environ, configuration_roots)
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=repository, check=True)
    output.mkdir(mode=0o700)
    native, owned, original, frozen, current, current_inputs = context(repository, output)
    q = Qualification(repository, output, target)
    reconstructed = original if profile == "original" else current
    expected_manifest = snapshot(reconstructed)
    tree = reconstructed
    materialization = "fresh_independent_snapshot"
    if compiled_source_cache is not None:
        cache = compiled_source_cache.absolute()
        if cache.resolve(strict=True) != cache or not cache.is_dir():
            raise ValueError("Compile source cache must be an existing canonical directory")
        if snapshot(cache) != expected_manifest:
            raise ValueError("Read-only compile source cache differs from independent reconstruction")
        tree = cache
        materialization = "verified_readonly_source_cache"
    q.bind_tree(profile, tree)
    selected = ["--all-features"] if profile == "native" else []
    built = q.compile(profile, profile, selected)
    names_raw, listing = q.invoke(profile, "list", ["--list"], timeout=20)
    names = check_names(profile, names_raw)
    q.check_tree(profile)
    check_current(repository, owned, current_inputs)
    report = {
        "schema": "trnm.node-ingress-producer.v1", "status": "BUILT_RUNTIME_NOT_RUN",
        "profile": profile, "baseline": BASELINE, "original": frozen,
        "source_inputs": owned, "current_source_inputs": current_inputs,
        "compiled_source_inputs": q.trees[profile]["manifest"],
        "compiled_source_root": str(tree), "native_rebuild": native,
        "source_materialization": {
            "kind": materialization, "independent_reconstruction": str(reconstructed),
            "compiled_manifest_sha256": identity(json.dumps(expected_manifest, sort_keys=True,
                separators=(",", ":")).encode())["sha256"]},
        "compiler": q.compiler, "build": built,
        "available_test_names": names, "list_process": listing,
        "production_activation": False,
    }
    write_json(output / "producer.json", report)
    bundle = pack_bundle(output, profile, report)
    # Copy and manifest publication are not a license to mutate their inputs.
    if file_identity(bundle / "node-tests") != built["binary"]:
        raise ValueError("Produced Node binary changed during publication")
    q.check_tree(profile)
    check_current(repository, owned, current_inputs)
    return report


def bundle_contents(bundle: Path, expected_profile: str):
    if bundle.resolve(strict=True) != bundle or not bundle.is_dir():
        raise ValueError("Bundle must be a real, independent directory")
    manifest = read_json(regular(bundle, "bundle.json"))
    if (set(manifest) != {"schema", "profile", "baseline", "files", "current_source_set_sha256"}
            or manifest["schema"] != "trnm.node-ingress-producer-bundle.v1"
            or manifest["profile"] != expected_profile or manifest["baseline"] != BASELINE):
        raise ValueError("Wrong producer bundle identity")
    files = manifest["files"]
    if not isinstance(files, dict) or not 5 <= len(files) <= 10000:
        raise ValueError("Unbounded or incomplete producer bundle")
    actual = set()
    total = 0
    for path in bundle.rglob("*"):
        if path.is_symlink():
            raise ValueError("Symbolic producer artifact")
        if path.is_file():
            name = path.relative_to(bundle).as_posix()
            if name != "bundle.json":
                actual.add(name)
    if actual != set(files):
        raise ValueError("Missing or extra producer artifact")
    for name, expected in files.items():
        path = regular(bundle, name)
        if (set(expected) != {"bytes", "sha256"} or not isinstance(expected["bytes"], int)
                or not 0 <= expected["bytes"] <= 1073741824):
            raise ValueError("Invalid producer artifact bound")
        total += expected["bytes"]
        if total > 2147483648 or file_identity(path) != expected:
            raise ValueError("Producer artifact bytes differ")
    return manifest, read_json(regular(bundle, "producer.json"))


def validate_build_report(profile, producer, bundle, expected_manifest, compiler):
    built = producer["build"]
    materialization = producer["source_materialization"]
    expected_manifest_digest = identity(json.dumps(expected_manifest, sort_keys=True,
        separators=(",", ":")).encode())["sha256"]
    if (set(materialization) != {"kind", "independent_reconstruction", "compiled_manifest_sha256"}
            or materialization["kind"] not in {"fresh_independent_snapshot", "verified_readonly_source_cache"}
            or materialization["compiled_manifest_sha256"] != expected_manifest_digest):
        raise ValueError("Producer source materialization differs from independent reconstruction")
    report = read_json(regular(bundle, "stages/compile-" + profile + "/receipt.json"))
    if built["process"] != report or report["exit_code"] != 0 or report["timed_out"]:
        raise ValueError("Producer did not complete an actual successful compilation")
    source_root = Path(producer["compiled_source_root"])
    cargo_home = Path(producer["compiler"]["env"]["CARGO_HOME"])
    expected_configuration = configuration_descriptor(cargo_home, [source_root])
    if built["cargo_configuration"] != {"before": expected_configuration, "after": expected_configuration}:
        raise ValueError("Producer did not bind both actual Cargo configuration observations")
    cargo = Path(producer["compiler"]["env"]["RUSTC"]).with_name("cargo")
    expected_argv = [str(cargo), "test", "--locked", "--manifest-path",
        str(source_root / "trillionnium/Cargo.toml"), "-p", "trnm-pon-node",
        "--lib", "--no-run", "--message-format=json", "-j", "1"]
    if profile == "native":
        expected_argv += ["--all-features"]
    if report["argv"] != expected_argv or report["cwd"] != str(source_root):
        raise ValueError("Actual producer used a different Cargo entry")
    raw_path = regular(bundle, "stages/compile-" + profile + "/stdout.raw")
    err_path = regular(bundle, "stages/compile-" + profile + "/stderr.raw")
    if file_identity(raw_path) != report["stdout"] or file_identity(err_path) != report["stderr"]:
        raise ValueError("Producer raw compilation observation differs")
    events = [json.loads(line, object_pairs_hook=unique)
              for line in raw_path.read_bytes().splitlines() if line.startswith(b"{")]
    artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
    if not events or events[-1] != {"reason": "build-finished", "success": True}:
        raise ValueError("Actual Cargo completion record missing")
    if artifacts != built["cargo_artifacts"]:
        raise ValueError("Actual compiled dependency graph changed")
    nodes = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
             and row.get("executable") and row["profile"].get("test")]
    serde = [row for row in artifacts if row["target"]["name"] == "serde_json"]
    if len(nodes) != 1 or nodes[0] != built["artifact"] or len(serde) != 1 or serde[0] != built["serde_json"]:
        raise ValueError("Wrong complete Node/serde artifact")
    artifact = nodes[0]
    mode = artifact["profile"]
    if (str(mode["opt_level"]) != "3" or mode["debuginfo"] != 2
            or not mode["debug_assertions"] or not mode["overflow_checks"] or not mode["test"]):
        raise ValueError("Producer relaxed the original Node test profile")
    if (set(serde[0]["features"]) != {"default", "std"}
            or not serde[0]["package_id"].endswith("serde_json@1.0.149")):
        raise ValueError("Producer changed the targeted original JSON feature graph")
    if ("hia-classical-auth-native" in artifact["features"]) != (profile == "native"):
        raise ValueError("Producer selected the wrong actual authentication feature")
    if artifact["target"]["src_path"] != str(source_root / "trillionnium/crates/trnm-pon-node/src/lib.rs"):
        raise ValueError("Producer compiled a different Node source")
    if producer["compiled_source_inputs"] != expected_manifest:
        raise ValueError("Producer compiled source differs from independently reconstructed input")
    for key in ("version", "binary", "cargo", "environment_contract"):
        if producer["compiler"][key] != compiler[key]:
            raise ValueError("Producer actual compiler identity differs")
    version = regular(bundle, "stages/rustc-version/stdout.raw").read_bytes()
    if version.decode() != producer["compiler"]["version"]:
        raise ValueError("Producer compiler observation differs")
    binary = regular(bundle, "node-tests")
    if file_identity(binary) != built["binary"]:
        raise ValueError("Actual produced Node executable changed")
    raw_list = regular(bundle, "stages/" + profile + "-list/stdout.raw")
    listing = read_json(regular(bundle, "stages/" + profile + "-list/receipt.json"))
    if (listing != producer["list_process"] or listing["exit_code"] != 0 or listing["timed_out"]
            or listing["stdout"] != file_identity(raw_list)):
        raise ValueError("Producer test-list observation changed")
    if check_names(profile, raw_list.read_bytes()) != producer["available_test_names"]:
        raise ValueError("Producer actual tests changed")
    return built


def admit_bundle(bundle, profile, q, native, owned, frozen, current_inputs):
    manifest, producer = bundle_contents(bundle, profile)
    if (producer.get("schema") != "trnm.node-ingress-producer.v1"
            or producer.get("status") != "BUILT_RUNTIME_NOT_RUN"
            or producer.get("profile") != profile or producer.get("baseline") != BASELINE
            or producer.get("production_activation") is not False):
        raise ValueError("Wrong source-bound producer result")
    if producer["source_inputs"] != owned or producer["current_source_inputs"] != current_inputs:
        raise ValueError("Producer and consumer did not capture the same current candidate")
    expected_set = identity(json.dumps(current_inputs, sort_keys=True,
                           separators=(",", ":")).encode())["sha256"]
    if manifest["current_source_set_sha256"] != expected_set or producer["original"] != frozen:
        raise ValueError("Producer and consumer frozen/current source identities differ")
    observed_native = producer["native_rebuild"]
    for key in ("schema", "status", "source_inputs", "kernel", "embedded_image", "test_only_hang", "test_only_io",
                "fixed_artifacts_byte_equal_to_actual_compilation"):
        if observed_native[key] != native[key]:
            raise ValueError("Producer native reconstruction differs: " + key)
    for key in ("source_set_sha256", "source_inputs", "toolchain", "compiler_sha256",
                "compiler_qualification_binding", "exact_function_includes"):
        if observed_native["native"][key] != native["native"][key]:
            raise ValueError("Producer HIA source/compiler closure differs: " + key)
    if (file_identity(regular(bundle, "native-rebuild/native/request.elf")) != native["embedded_image"]
            or file_identity(regular(bundle, "native-rebuild/test-only-hang.elf")) != native["test_only_hang"]
            or file_identity(regular(bundle, "native-rebuild/test-only-io.elf")) != native["test_only_io"]):
        raise ValueError("Producer supplied different native executable bytes")
    tree_label = "original" if profile == "original" else "current"
    built = validate_build_report(profile, producer, bundle, q.trees[tree_label]["manifest"], q.compiler)
    executable = q.output / ("node-tests-" + profile)
    shutil.copyfile(regular(bundle, "node-tests"), executable)
    executable.chmod(0o700)
    if file_identity(executable) != built["binary"]:
        raise ValueError("Imported Node executable changed")
    q.binaries[profile] = {"path": executable, "identity": built["binary"], "tree": tree_label}
    return {"bundle_manifest": manifest, "producer": producer}


def integrity_controls(bundle, q, native, owned, frozen, current_inputs):
    """Exercise the real consumer admission before any Node test is executed."""
    controls = q.output / "integrity-controls"
    controls.mkdir(mode=0o700)
    observed = []
    before = {key: file_identity(row["path"]) for key, row in q.binaries.items()}

    def clone(source, destination):
        # The large executable is read-only in these controls. Every file that
        # is mutated is an independent copy, including the native ELF.
        if Path(source).name == "node-tests":
            try:
                return os.link(source, destination)
            except OSError as error:
                if error.errno != errno.EXDEV:
                    raise
                return shutil.copyfile(source, destination)
        return shutil.copyfile(source, destination)

    for name, expected_error in (
        ("native-image-byte", "Producer artifact bytes differ"),
        ("current-source", "same current candidate"),
        ("frozen-original", "frozen/current source identities differ"),
        ("relaxed-profile", "relaxed the original Node test profile"),
    ):
        directory = controls / name
        directory.mkdir()
        fixture = directory / "bundle"
        shutil.copytree(bundle, fixture, copy_function=clone)
        changed = []
        descriptor = read_json(fixture / "bundle.json")
        producer = read_json(fixture / "producer.json")
        if name == "native-image-byte":
            relative = "native-rebuild/native/request.elf"
            path = fixture / relative
            raw = bytearray(path.read_bytes())
            raw[-1] ^= 1
            path.write_bytes(raw)
            changed.append(relative)
            # Deliberately leave the retained file SHA unchanged.
        else:
            if name == "current-source":
                producer["source_inputs"][INGRESS]["sha256"] = "0" * 64
            elif name == "frozen-original":
                producer["original"]["source_inputs"][INGRESS]["git_blob"] = "0" * 40
            else:
                raw_name = "stages/compile-native/stdout.raw"
                process_name = "stages/compile-native/receipt.json"
                raw_path = fixture / raw_name
                events = [json.loads(line) for line in raw_path.read_bytes().splitlines()]
                artifacts = [row for row in events if row.get("reason") == "compiler-artifact"]
                selected = [row for row in artifacts if row["target"]["name"] == "trnm_pon_node"
                            and row.get("executable") and row["profile"].get("test")]
                if len(selected) != 1:
                    raise ValueError("Wrong actual producer control input")
                selected[0]["profile"]["debuginfo"] = 0
                raw_path.write_bytes(b"".join(
                    json.dumps(row, separators=(",", ":")).encode() + b"\n" for row in events))
                process = read_json(fixture / process_name)
                process["stdout"] = file_identity(raw_path)
                write_json(fixture / process_name, process)
                producer["build"]["artifact"] = selected[0]
                producer["build"]["cargo_artifacts"] = artifacts
                producer["build"]["process"] = process
                changed.extend((raw_name, process_name))
            write_json(fixture / "producer.json", producer)
            changed.append("producer.json")
            for relative in changed:
                descriptor["files"][relative] = file_identity(fixture / relative)
            write_json(fixture / "bundle.json", descriptor)
        try:
            admit_bundle(fixture, "native", q, native, owned, frozen, current_inputs)
        except ValueError as error:
            if expected_error not in str(error):
                raise ValueError("Integrity control failed for a different reason: " + name) from error
            record = {"name": name, "refused": True, "error": str(error),
                      "actual_node_processes": 0,
                      "mutated_files": {relative: file_identity(fixture / relative) for relative in changed}}
            write_json(directory / "observation.json", record)
            observed.append(record)
        else:
            raise ValueError("Actual consumer accepted damaged producer evidence: " + name)
        # Retain the exact modified small evidence and observation; the unchanged
        # half-gigabyte test executable and duplicate native-stage logs add no
        # information to the controlled refusal and are not uploaded again.
        for relative in changed:
            target = directory / "changed" / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(fixture / relative, target)
        shutil.rmtree(fixture)
        if {key: file_identity(row["path"]) for key, row in q.binaries.items()} != before:
            raise ValueError("Control mutated an admitted executable")
    write_json(controls / "proof.json", {"status": "PASS", "controls": observed})
    return observed



def compare(output: Path, bundles: dict[str, Path], repository: Path = ROOT) -> dict:
    validate_environment(os.environ)
    if set(bundles) != {"original", "default", "native"}:
        raise ValueError("All three actual producer profiles are mandatory")
    validate_cargo_configuration(os.environ,
        [repository, output / "original-source", output / "current-source"])
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=repository, check=True)
    output.mkdir(mode=0o700)
    native, owned, original, frozen, current, current_inputs = context(repository, output)
    q = Qualification(repository, output, None)
    q.bind_tree("original", original)
    q.bind_tree("current", current)
    report = {
        "schema": "trnm.node-authenticated-ingress-qualification.v1",
        "status": "IN_PROGRESS", "original": frozen, "current_source_inputs": current_inputs,
        "source_inputs": owned, "native_rebuild": native, "compiler": q.compiler,
        "compiled_source_inputs": {key: row["manifest"] for key, row in q.trees.items()},
        "producers": {}, "retained_tests": {}, "comparisons": {}, "fault_tests": None,
        "production_activation": False, "real_socket_replay_dispatch_owner": "retained Rust Node",
    }
    # Admit all three complete artifacts before executing any supplied binary.
    for profile in ("original", "default", "native"):
        report["producers"][profile] = admit_bundle(
            bundles[profile], profile, q, native, owned, frozen, current_inputs)
    report["integrity_controls"] = integrity_controls(
        bundles["native"], q, native, owned, frozen, current_inputs)
    report["environment_controls"] = environment_controls(q)
    report["configuration_controls"] = configuration_controls(q)
    report["retained_execution_controls"] = retained_execution_controls(q)
    write_json(output / "progress.json", report)
    for profile in ("original", "default", "native"):
        names_raw, _ = q.invoke(profile, "list-again", ["--list"], timeout=20)
        check_names(profile, names_raw)
        report["retained_tests"][profile] = []
        for index, name in enumerate(RETAINED):
            retained_raw, receipt = q.invoke(profile, "retained-" + str(index),
                                 ["--exact", name, "--nocapture", "--test-threads=1"])
            if profile != "native" and receipt["actual_native_workers"]:
                raise ValueError("Disabled feature unexpectedly invoked native verifier")
            observed = retained_observation(name, retained_raw)
            report["retained_tests"][profile].append({**observed, "process": receipt})
        report["comparisons"][profile] = {}
        for mode in ("authentication", "sockets", "recovery"):
            raw, receipt = q.invoke(profile, "compare-" + mode,
                                   ["--exact", TEST, "--nocapture", "--test-threads=1"], mode=mode)
            rows = records(raw)
            if not rows or len({row["name"] for row in rows}) != len(rows):
                raise ValueError("Missing or duplicate independent observations")
            if profile == "native":
                if not receipt["actual_native_workers"] or any(
                    row["image_bytes"] != native["embedded_image"]["bytes"]
                    for row in receipt["actual_native_workers"]
                ):
                    raise ValueError("Native owner path did not execute the fixed image")
            elif receipt["actual_native_workers"]:
                raise ValueError("Original/default unexpectedly used the native image")
            if profile != "original" and rows != report["comparisons"]["original"][mode]["rows"]:
                raise ValueError("Actual original and candidate owner observations differ: " + profile + "/" + mode)
            report["comparisons"][profile][mode] = {"rows": rows, "process": receipt}
        if profile == "native":
            raw, receipt = q.invoke(profile, "fault-tests",
                [FAULT_PREFIX, "--nocapture", "--test-threads=1"], timeout=120)
            for name in FAULTS:
                if ("test " + FAULT_PREFIX + name + " ... ok").encode() not in raw:
                    raise ValueError("Fault method not actually executed: " + name)
            if b"7 passed; 0 failed" not in raw:
                raise ValueError("Unexpected actual fault test count")
            report["fault_tests"] = {"names": list(FAULTS), "process": receipt}
        write_json(output / "progress.json", report)
    check_current(repository, owned, current_inputs)
    q.check_tree("original")
    q.check_tree("current")
    report["status"] = "PASS"
    report["scope"] = "Actual classical Node authentication bridge; retained socket, SQLite replay, dispatch and signing"
    report["all_features_environment_image_override"] = False
    report["native_worker_count"] = (
        sum(len(row["process"]["actual_native_workers"]) for row in report["comparisons"]["native"].values())
        + sum(len(row["process"]["actual_native_workers"]) for row in report["retained_tests"]["native"])
        + len(report["fault_tests"]["process"]["actual_native_workers"]))
    write_json(output / "qualification.json", report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", required=True, choices=("original", "default", "native", "compare"))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cargo-target", type=Path)
    parser.add_argument("--original-bundle", type=Path)
    parser.add_argument("--default-bundle", type=Path)
    parser.add_argument("--native-bundle", type=Path)
    args = parser.parse_args()
    output = args.output.absolute()
    if output.exists() or output.resolve() == ROOT or ROOT in output.resolve().parents:
        raise ValueError("Use a fresh output directory outside the repository")
    supplied = {"original": args.original_bundle, "default": args.default_bundle, "native": args.native_bundle}
    if args.stage == "compare":
        if args.cargo_target or any(path is None for path in supplied.values()):
            raise ValueError("Compare requires all producer bundles and performs no Cargo compilation")
        report = compare(output, {key: path.absolute() for key, path in supplied.items()})
        result = {"status": report["status"], "baseline": BASELINE,
                  "native_image": report["native_rebuild"]["embedded_image"],
                  "profile_count": len(report["producers"]),
                  "retained_test_invocations": sum(map(len, report["retained_tests"].values())),
                  "fault_method_count": len(report["fault_tests"]["names"]),
                  "environment_refusal_count": len(report["environment_controls"]),
                  "configuration_refusal_count": len(report["configuration_controls"]),
                  "retained_execution_control_count": len(report["retained_execution_controls"]),
                  "actual_native_workers": report["native_worker_count"]}
    else:
        if any(path is not None for path in supplied.values()):
            raise ValueError("A producer never consumes a prebuilt Node artifact")
        target = args.cargo_target.absolute() if args.cargo_target else None
        report = producer(output, args.stage, target=target)
        result = {"status": report["status"], "profile": args.stage,
                  "binary": report["build"]["binary"], "bundle": str(output / "bundle")}
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
