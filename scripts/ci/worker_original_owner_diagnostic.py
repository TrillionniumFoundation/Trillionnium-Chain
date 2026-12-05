"""Hosted original-only diagnostic; deliberately outside mandatory HIA receipts."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]
LOCK = ROOT / "trillionnium/Cargo.lock"
MANIFEST = ROOT / "trillionnium/Cargo.toml"
ORIGINAL = ROOT / "trillionnium/crates/trnm-worker-agent/src/main.rs"
COLLECTOR = ORIGINAL.with_name("command_runtime_exec.rs")
FIXTURES = ORIGINAL.with_name("tests.rs")
TESTS = (
    "tests::run_adapter_with_retry_prefers_stdout_tx_hash_over_stderr_on_slo_violation_terminal_receipt",
    "tests::run_adapter_with_retry_preserves_last_seen_tx_hash_after_successful_retry",
    "tests::run_adapter_with_retry_falls_back_to_stderr_tx_hash_when_stdout_success_hash_is_malformed",
)
PIN = "1.95.0"
LOG_LIMIT = 12 * 1024
BUILD_LIMIT = 4 * 1024 * 1024


class NotQualified(Exception):
    pass


def self_children():
    """Check the current live thread's actual procfs interface, not foreign PIDs."""
    task = Path("/proc/self/task") / str(threading.get_native_id())
    before = (task / "stat").stat().st_ino
    try:
        with (task / "children").open("rb") as stream:
            stream.read(1)
    except OSError as error:
        after = (task / "stat").stat().st_ino
        if before == after:
            raise NotQualified(f"live own procfs thread children unavailable: errno={error.errno}") from error
        raise
    if before != (task / "stat").stat().st_ino:
        raise NotQualified("own procfs thread identity changed")


def git(*args):
    return subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True, text=True, timeout=15,
    ).stdout.strip()


def source(expected):
    if not re.fullmatch(r"[0-9a-f]{40}", expected) or git("rev-parse", "HEAD") != expected:
        raise ValueError("wrong exact Worker head")
    if git("status", "--porcelain=v1", "--untracked-files=normal"):
        raise ValueError("Worker source not clean")
    return git("rev-parse", "HEAD^{tree}"), tuple(
        hashlib.sha256(path.read_bytes()).hexdigest() for path in (LOCK, ORIGINAL, COLLECTOR, FIXTURES)
    )


def command(report, label, argv, env, timeout, *, machine=False):
    """Keep exported output bounded and retain the original exit for every step."""
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        result = subprocess.run(argv, cwd=ROOT, env=env, stdout=stdout, stderr=stderr,
                                timeout=timeout)
        extent = stdout.tell()
        stdout.seek(0)
        stderr.seek(max(0, stderr.tell()-LOG_LIMIT))
        report.write(f"STEP {label} exit={result.returncode}\n")
        report.write(stderr.read(LOG_LIMIT).decode(errors="replace"))
        if not machine or result.returncode:
            stdout.seek(max(0, extent-LOG_LIMIT))
            report.write(stdout.read(LOG_LIMIT).decode(errors="replace"))
        report.flush()
        if machine and not result.returncode:
            if extent > BUILD_LIMIT:
                raise ValueError("locked build diagnostic exceeded machine-output extent")
            return result.returncode, stdout.read(BUILD_LIMIT)
        return result.returncode, b""


def main():
    report_path = Path(os.environ["WORKER_DIAGNOSTIC_REPORT"])
    expected = os.environ["EXPECTED_WORKER_HEAD"]
    env = os.environ.copy()
    with report_path.open("w", encoding="utf-8") as report:
        report.write(f"head={expected} run={os.environ.get('GITHUB_RUN_ID','local')} "
                     f"attempt={os.environ.get('GITHUB_RUN_ATTEMPT','local')}\n")
        verdict = "NOT_QUALIFIED"
        try:
            exact = source(expected)
            report.write(f"tree={exact[0]} lock/main/collector/fixtures_sha256={exact[1]}\n")
            if (platform.system(),platform.machine())!=("Linux","x86_64"):
                raise NotQualified("requires real hosted Linux x86-64")
            self_children()
            report.write("own_procfs_children=present\n")
            with tempfile.TemporaryDirectory(prefix="original-worker-owner-") as directory:
                target = Path(directory)/"target"
                if command(report,"install",[
                    "rustup","toolchain","install",PIN,"--profile","minimal",
                ],env,120)[0]:
                    raise NotQualified("pinned Rust installation failed")
                rc, rust = command(report,"rust",["rustc",f"+{PIN}","-Vv"],env,10,machine=True)
                if rc or not rust.startswith(b"rustc 1.95.0 (59807616e "):
                    raise NotQualified("wrong pinned original Rust")
                report.write(rust[:LOG_LIMIT].decode(errors="replace"))
                rc, cargo = command(report,"cargo",["cargo",f"+{PIN}","-V"],env,10,machine=True)
                if rc or cargo.split()[:2] != [b"cargo",b"1.95.0"]:
                    raise NotQualified("wrong pinned original Cargo")
                report.write(cargo[:LOG_LIMIT].decode(errors="replace"))
                if command(report,"locked-fetch",[
                    "cargo",f"+{PIN}","fetch","--locked","--manifest-path",MANIFEST,
                ],env,120)[0]:
                    raise NotQualified("locked dependency fetch failed")
                rc, machine = command(report,"locked-original-build",[
                    "cargo",f"+{PIN}","test","--locked","--offline","--manifest-path",MANIFEST,
                    "-p","trnm-worker-agent","--bin","trnm-worker-agent","--no-run",
                    "--target-dir",target,"--message-format=json",
                ],env,200,machine=True)
                if rc:
                    raise NotQualified("locked original Worker build failed")
                events = [json.loads(line) for line in machine.splitlines()]
                [artifact] = [r for r in events if r.get("reason")=="compiler-artifact"
                              and r["profile"]["test"] and r["target"]["name"]=="trnm-worker-agent"]
                binary = Path(artifact["executable"]).resolve(strict=True)
                if (events[-1]!={"reason":"build-finished","success":True} or artifact["fresh"]
                    or Path(artifact["target"]["src_path"]).resolve()!=ORIGINAL
                    or not binary.is_relative_to(target)):
                    raise ValueError("wrong original Worker executable")
                report.write(f"binary_sha256={hashlib.sha256(binary.read_bytes()).hexdigest()}\n")
                if source(expected)!=exact:
                    raise ValueError("original Worker source changed during build")
                passed = True
                for case in TESTS:
                    rc,test_stdout = command(report,case,[binary,"--exact",case,"--nocapture","--test-threads=1"],
                                   env,20,machine=True)
                    if rc:
                        passed = False
                        continue
                    # An unmatched Cargo/libtest selector exits zero while running no tests.
                    # Machine output from the exact libtest selection needs one actual pass.
                    observed = test_stdout.decode(errors="replace")
                    report.write(observed[-LOG_LIMIT:])
                    if "running 1 test" not in observed or "1 passed; 0 failed" not in observed:
                        passed = False
                if source(expected)!=exact:
                    raise ValueError("original Worker source changed during execution")
                verdict = "ORIGINAL_ONLY_PASS" if passed else "NOT_QUALIFIED"
        except (NotQualified, OSError, ValueError, subprocess.SubprocessError) as error:
            report.write(f"DIAGNOSTIC {type(error).__name__}: {str(error)[:500]}\n")
        finally:
            report.write(f"RESULT {verdict}\n")
    print(verdict)
    return int(verdict!="ORIGINAL_ONLY_PASS")


if __name__=="__main__":
    raise SystemExit(main())
