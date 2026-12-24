"""Original complete Worker observer; never copies the eligibility algorithm."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
ADAPTER = ROOT / "hia/tests/rust_worker_assigned_reference.rs"
REASONS = (None, "status_not_assigned", "assigned_worker_missing",
           "assigned_worker_mismatch")
# Exact function body retained from 7f8a1446177e9f39050548528f77f09feba1aec1.
ORIGINAL_BODY_SHA256 = "7b974f3d6043cd4c6d535f5c4acd1c271ca7a7e159402e60d83a4307032c4ec9"


def check_original_body(path):
    source = path.read_bytes()
    name = (b"fn assigned_skip_reason_original("
            if b"fn assigned_skip_reason_original(" in source else
            b"fn assigned_skip_reason(")
    signature_end = b") -> Option<&'static str> "
    start = source.index(signature_end, source.index(name)) + len(signature_end)
    end = source.index(b"\n}", start) + 2
    if hashlib.sha256(source[start:end]).hexdigest() != ORIGINAL_BODY_SHA256:
        raise AssertionError("The retained original assigned decision body differs")


def original_observations(rows):
    """Keep every original source byte and append one test observer to main."""
    check_original_body(ROOT / "trillionnium/crates/trnm-worker-agent/src/assigned.rs")
    original_paths = [
        p for p in (ROOT / "trillionnium").rglob("*")
        if p.is_file() and "target" not in p.relative_to(ROOT / "trillionnium").parts
    ]
    before = {p.relative_to(ROOT).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
              for p in original_paths}
    with tempfile.TemporaryDirectory(prefix="trnm-worker-assigned-original-") as temporary:
        temporary = Path(temporary)
        child = temporary / "child"
        shutil.copytree(ROOT / "trillionnium", child / "trillionnium",
                        ignore=shutil.ignore_patterns("target", ".git", "__pycache__"))
        toolchain = ROOT / "rust-toolchain.toml"
        if toolchain.is_file():
            shutil.copyfile(toolchain, child / "rust-toolchain.toml")
        worker_source = child / "trillionnium/crates/trnm-worker-agent/src"
        adapter = worker_source / "hia_assigned_original_observer.rs"
        adapter.write_bytes(ADAPTER.read_bytes())
        main = worker_source / "main.rs"
        original_main = main.read_bytes()
        suffix = b'\n#[cfg(test)]\nmod hia_assigned_original_observer;\n'
        main.write_bytes(original_main + suffix)

        def check_originals():
            for name, digest in before.items():
                copied = child / name
                actual = copied.read_bytes()
                if copied == main:
                    if actual != original_main + suffix:
                        raise AssertionError("Original main body differs")
                    actual = actual[:-len(suffix)]
                if hashlib.sha256(actual).hexdigest() != digest:
                    raise AssertionError("Original source changed: " + name)

        check_originals()
        source = temporary / "input.json"
        output = temporary / "output.json"
        source.write_text(json.dumps(rows, ensure_ascii=False))
        env = os.environ.copy()
        # The observer must execute the retained Rust implementation even when
        # its caller is qualifying an explicitly selected native profile.
        for name in tuple(env):
            if name.startswith("TRNM_WORKER_") and name.endswith("_PROFILE"):
                del env[name]
        env["TRNM_HIA_ASSIGNED_ORIGINAL_INPUT"] = str(source)
        env["TRNM_HIA_ASSIGNED_ORIGINAL_OUTPUT"] = str(output)
        target = temporary / "target"
        common = ["cargo", "test", "--locked", "--offline", "--no-default-features",
                  "--manifest-path",
                  str(child / "trillionnium/Cargo.toml"), "-p", "trnm-worker-agent",
                  "--target-dir", str(target)]
        commands = [
            [*common, "assigned_skip_reason_reports_devnet_smoke_gating_causes",
             "--", "--test-threads=1"],
            [*common, "hia_assigned_original_observer::observe_original_assigned",
             "--", "--exact", "--ignored", "--test-threads=1"],
        ]
        for command in commands:
            result = subprocess.run(command, cwd=child, env=env, capture_output=True,
                                    text=True, timeout=300, check=False)
            if result.returncode or "1 passed; 0 failed" not in result.stdout:
                raise AssertionError(json.dumps({"command": command,
                    "returncode": result.returncode, "stdout": result.stdout,
                    "stderr": result.stderr}))
        observations = json.loads(output.read_text())
        if len(observations) != len(rows):
            raise AssertionError("Original observer result count differs")
        check_originals()
    after = {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in before}
    if before != after:
        raise AssertionError("Retained original source changed during observation")
    return [REASONS.index(value) for value in observations]
