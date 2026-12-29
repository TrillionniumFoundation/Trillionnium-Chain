"""Qualify the committed native HIA bounded File reader against literal Rust."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tomllib
import traceback

ROOT = Path(__file__).resolve().parents[3]
PREFIX = "hia/platform/worker_bounded_read_exact_v1/"
CALLER = "trillionnium/crates/trnm-worker-agent/src/command_runtime_exec.rs"
OWN = ("__init__.py", "CONTRACT.md", "adapter.rs", "linux_x64.S", "native_build.py",
       "qualify.py", "step.hepta", "fixtures/Cargo.toml.in", "fixtures/build.rs",
       "fixtures/observations.c", "fixtures/original.rs", "fixtures/allocation.rs",
       "fixtures/tests.rs")
SOURCES = tuple(sorted([PREFIX + name for name in OWN] + [
    "AGENTS.md", "scripts/project-preflight.sh", "config/portability-inventory-v1.json",
    "docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md",
    "hia/tests/test_worker_bounded_read_exact_source.py", "hia/tools/toolchain.py",
    "hia/toolchain.lock.json", "hia/components.json", CALLER,
    "trillionnium/Cargo.lock", "trillionnium/Cargo.toml", "rust-toolchain.toml"]))
SOURCE_MODES = {name: (0o755 if name == "scripts/project-preflight.sh" else 0o644) for name in SOURCES}
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")
RUST_COMMIT = "59807616e1fa2540724bfbac14d7976d7e4a3860"

def require(value, message):
    if not value:
        raise ValueError("bounded File qualification: " + message)

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def read(path, maximum=32 << 20):
    path = Path(path)
    require(path.is_absolute() and path.resolve(strict=True) == path, "canonical unaliased source")
    before = path.lstat()
    state = tuple(getattr(before, key) for key in PHYSICAL)
    require(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
            and before.st_size <= maximum, "bounded single regular file")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as stream:
        require(tuple(getattr(os.fstat(stream.fileno()), k) for k in PHYSICAL) == state,
                "file changed before read")
        raw = stream.read(maximum + 1)
        require(len(raw) == before.st_size
                and tuple(getattr(os.fstat(stream.fileno()), k) for k in PHYSICAL) == state,
                "file changed during read")
    require(tuple(getattr(path.lstat(), k) for k in PHYSICAL) == state, "file path changed during read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": list(state)}

def git(root, *args):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch",
                             "-C", str(root), *args], capture_output=True, env=env, timeout=120)
    require(result.returncode == 0 and not result.stderr, "actual Git observation: " + repr(args))
    return result.stdout

def capture(root, head):
    root = Path(root)
    require(root.is_absolute() and root.resolve(strict=True) == root and root == ROOT,
            "actual current qualifier root")
    require(Path(__file__).resolve(strict=True) == root / PREFIX / "qualify.py"
            and re.fullmatch(r"[0-9a-f]{40}", head) is not None, "real qualifier path and full commit")
    require(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
            and git(root, "rev-parse", "HEAD^{commit}").decode().strip() == head
            and git(root, "status", "--porcelain=v1", "--untracked-files=all") == b"",
            "actual clean committed source required")
    entries = {}
    for item in git(root, "ls-tree", "-z", "--full-tree", head, "--", *SOURCES).split(b"\0"):
        if item:
            meta, name = item.split(b"\t", 1)
            entries[name.decode()] = meta.decode().split()
    require(set(entries) == set(SOURCES), "complete committed source roster")
    rows = {}
    for name in SOURCES:
        raw, row = read(root / name)
        oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
        mode = SOURCE_MODES[name]
        git_mode = "100755" if mode == 0o755 else "100644"
        require(entries[name] == [git_mode, "blob", oid] and row["mode"] == mode,
                "current source bytes or mode differ: " + name)
        rows[name] = row
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "index": identity(git(root, "ls-files", "--stage", "-z")),
            "flags": identity(git(root, "ls-files", "-v", "-z")), "sources": rows}

def unchanged(root, head, before):
    require(capture(root, head) == before, "complete source physical and Git interval changed")

def locked_anyhow(root, home):
    lock = tomllib.loads(read(root / "trillionnium/Cargo.lock")[0].decode())
    packages = [row for row in lock["package"] if row["name"] == "anyhow"]
    require(len(packages) == 1 and packages[0]["version"] == "1.0.103", "original anyhow version")
    expected = packages[0]["checksum"]
    archives = list(home.glob("registry/cache/*/anyhow-1.0.103.crate"))
    require(len(archives) == 1, "one actual cached anyhow archive")
    raw, archive = read(archives[0])
    require(identity(raw)["sha256"] == expected, "locked anyhow archive")
    import io
    import tarfile
    source = home / "registry/src" / archives[0].parent.name / "anyhow-1.0.103"
    rows = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as bundle:
        for member in bundle.getmembers():
            if member.isdir():
                continue
            name = Path(member.name)
            require(member.isfile() and not name.is_absolute() and ".." not in name.parts
                    and name.parts[0] == "anyhow-1.0.103" and len(name.parts) > 1,
                    "ordinary anyhow source member")
            relative = Path(*name.parts[1:]).as_posix()
            require(relative not in rows, "duplicate anyhow source")
            content = bundle.extractfile(member).read()
            actual, row = read(source / relative)
            require(actual == content, "actual anyhow source differs: " + relative)
            rows[relative] = row
    require("src/error.rs" in rows and "Cargo.toml" in rows, "complete anyhow implementation")
    return {"archive": {"path": str(archives[0]), **archive}, "source_root": str(source), "sources": rows}

def run(root, head, compiler, rust_bin, output):
    root, compiler, rust_bin, output = map(Path, (root, compiler, rust_bin, output))
    require(output.is_absolute() and output.resolve(strict=False) == output
            and output.parent.resolve(strict=True) == output.parent
            and not output.exists() and not output.is_relative_to(root),
            "fresh canonical external output")
    before = capture(root, head)
    require(rust_bin.is_absolute() and rust_bin.resolve(strict=True) == rust_bin,
            "actual compiler binary directory")
    tools = {name: rust_bin / name for name in ("rustc", "cargo", "cargo-clippy", "clippy-driver", "rustfmt")}
    tool_before = {name: read(path, 512 << 20)[1] for name, path in tools.items()}
    output.mkdir(mode=0o700)
    report = {"schema": "trnm.worker-bounded-read-exact.qualification.v1", "status": "FAIL",
              "head": head, "source_before": before, "commands": [], "ordinary_worker_selected": False,
              "whole_chain_qualified": False, "production_activation": False,
              "observer_changes_read_returns": False}
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")
           and not (k.startswith("TRNM_") and k.endswith("_PROFILE"))
           and k not in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER",
                         "RUSTC_WORKSPACE_WRAPPER", "RUSTC_BOOTSTRAP", "CARGO_BUILD_TARGET",
                         "CARGO_BUILD_BUILD_DIR")}
    require(not any(v for k, v in env.items() if k.startswith("CARGO_TARGET_") and k.endswith("_RUNNER")),
            "unbound Cargo runner")
    env.update(PATH=str(rust_bin) + ":" + env.get("PATH", ""), RUSTC=str(tools["rustc"]),
               CARGO_TARGET_DIR=str(output / "cargo-target"), CARGO_BUILD_JOBS="2",
               CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0",
               CARGO_NET_OFFLINE="true", CARGO_TERM_COLOR="never", RUST_TEST_THREADS="1",
               RUST_BACKTRACE="0", RUST_LIB_BACKTRACE="0", PYTHONDONTWRITEBYTECODE="1",
               BOUNDED_READ_ARCHIVE_DIR=str(output / "native"),
               BOUNDED_READ_FIXTURE_ROOT=str(output / "fixtures"), TMPDIR=str(output / "tmp"))
    cargo_home = Path(env.get("CARGO_HOME", str(Path.home() / ".cargo"))).resolve(strict=True)
    env["CARGO_HOME"] = str(cargo_home)
    for name in ("fixtures", "tmp", "caller"):
        (output / name).mkdir(mode=0o700)
    def save():
        (output / "report.json").write_bytes(encoded(report))
    def command(label, args, cwd=root, timeout=180, check=True):
        result = subprocess.run(list(map(str, args)), cwd=cwd, env=env,
                                capture_output=True, timeout=timeout)
        row = {"name": label, "argv": list(map(str, args)), "cwd": str(cwd),
               "timeout_seconds": timeout, "returncode": result.returncode}
        for stream in ("stdout", "stderr"):
            raw = getattr(result, stream)
            path = output / (label + "." + stream + ".raw")
            with path.open("xb") as file:
                file.write(raw)
            row[stream] = {"path": str(path), **identity(raw)}
        report["commands"].append(row)
        save()
        require(not check or result.returncode == 0, "command failed; retained streams: " + label)
        return result
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh"], timeout=120)
        rust = command("rust-version", [tools["rustc"], "-Vv"], timeout=30).stdout.decode()
        cargo = command("cargo-version", [tools["cargo"], "--version"], timeout=30).stdout.decode()
        require("release: 1.95.0\n" in rust and "commit-hash: " + RUST_COMMIT + "\n" in rust
                and "host: x86_64-unknown-linux-gnu\n" in rust
                and cargo.split()[:2] == ["cargo", "1.95.0"], "pinned native Rust/Cargo")
        report["versions"] = {"rustc": rust, "cargo": cargo}
        anyhow_before = locked_anyhow(root, cargo_home)
        report["anyhow_before"] = anyhow_before
        raw = read(root / PREFIX / "fixtures/original.rs")[0]
        start = raw.index(b"        fn read_bounded(")
        body = raw[start:raw.index(b"\n\npub fn invoke")]
        caller = read(root / CALLER)[0]
        require(caller.count(body) == 1 and caller.count(b"fn read_bounded(") == 1
                and caller.count(b"const MAX_PROC_BYTES: u64 = 1024 * 1024;") == 1,
                "literal original caller and bound")
        command("source-controls", [sys.executable, "-I", "-B",
                root / "hia/tests/test_worker_bounded_read_exact_source.py"], timeout=180)
        control_output = read(output / "source-controls.stderr.raw")[0]
        require(re.findall(rb"(?m)^Ran (\d+) tests? in ", control_output) == [b"14"]
                and b"\nOK\n" in control_output and b"skipped=" not in control_output,
                "all fourteen source controls")
        command("native-build", [sys.executable, "-I", "-B", root / PREFIX / "native_build.py",
                "--output", output / "native", "--compiler", compiler], timeout=900)
        native = json.loads(read(output / "native/result.json")[0])
        require(native["status"] == "PASS_NATIVE_COMPILED_NOT_QUALIFIED", "native compilation failed")
        for name, row in native["source_map"].items():
            require(name in before["sources"] and
                    {k: row[k] for k in ("bytes", "sha256")} ==
                    {k: before["sources"][name][k] for k in ("bytes", "sha256")},
                    "native build used undeclared source: " + name)
        report["native_result"] = {"path": str(output / "native/result.json"),
                                   **identity(read(output / "native/result.json")[0])}
        fixture = output / "caller"
        (fixture / "src").mkdir()
        mapping = {"Cargo.toml": "Cargo.toml.in", "build.rs": "build.rs",
                   "observations.c": "observations.c",
                   "src/tests.rs": "tests.rs", "src/allocation.rs": "allocation.rs"}
        for name, source in mapping.items():
            with (fixture / name).open("xb") as file:
                file.write(read(root / PREFIX / "fixtures" / source)[0])
        original_path = json.dumps(str(root / PREFIX / "fixtures/original.rs"))
        selected_path = json.dumps(str(root / PREFIX / "adapter.rs"))
        (fixture / "src/lib.rs").write_text(
            "#[path = " + original_path + "]\npub mod original;\n#[path = " +
            selected_path + "]\npub mod selected;\n#[cfg(test)]\nmod allocation;\n"
            "#[cfg(test)]\nmod tests;\n")
        command("fixture-lock", [tools["cargo"], "generate-lockfile", "--offline"], cwd=fixture, timeout=120)
        fixture_before = {str(p): read(p)[1] for p in fixture.rglob("*") if p.is_file()}
        built = command("caller-compile", [tools["cargo"], "test", "--locked", "--offline",
                        "--lib", "--no-run", "--message-format=json"], cwd=fixture, timeout=900)
        executables = []
        for line in built.stdout.splitlines():
            message = json.loads(line)
            if (message.get("reason") == "compiler-artifact" and
                    message.get("profile", {}).get("test") and message.get("executable")):
                executables.append(Path(message["executable"]))
        require(len(executables) == 1, "one actual native caller executable")
        executable = executables[0]
        raw_elf, executable_before = read(executable, 512 << 20)
        executed = command("actual-tests", [executable, "--test-threads=1", "--nocapture"],
                           cwd=fixture, timeout=180)
        rows = re.findall(rb"test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;", executed.stdout)
        require(rows == [(b"13", b"0", b"0", b"0", b"0")], "all thirteen original/native methods")
        command("strict-clippy", [tools["cargo"], "clippy", "--locked", "--offline",
                "--all-targets", "--", "-D", "warnings"], cwd=fixture, timeout=900)
        command("rust-format", [rust_bin / "rustfmt", "--edition", "2021", "--check",
                root / PREFIX / "adapter.rs", root / PREFIX / "fixtures/build.rs",
                root / PREFIX / "fixtures/tests.rs", root / PREFIX / "fixtures/allocation.rs"])
        text, text_pin = read(output / "native/worker-bounded-read-step.o.text")
        require(text and raw_elf.count(text) == 1, "complete native HIA text in actual caller")
        require(read(executable, 512 << 20)[1] == executable_before, "actual caller ELF changed")
        retained = output / "complete-qualified-test-elf"
        with retained.open("xb") as file:
            file.write(raw_elf)
            file.flush()
            os.fchmod(file.fileno(), 0o600)
            os.fsync(file.fileno())
        require(read(retained, 512 << 20)[0] == raw_elf, "complete independent ELF copy")
        children = {str(p): read(p)[1] for p in (output / "fixtures").rglob("*")
                    if p.is_file() and p.name.startswith("failure-") and p.suffix in (".raw", ".txt")}
        require(len(children) == 30, "ten isolated allocation outcomes and complete streams")
        fixture_after = {str(p): read(p)[1] for p in fixture.rglob("*") if p.is_file()}
        require(fixture_after == fixture_before, "caller fixture changed during execution")
        unchanged(root, head, before)
        require({name: read(path, 512 << 20)[1] for name, path in tools.items()} == tool_before,
                "compiler tools changed")
        require(locked_anyhow(root, cargo_home) == anyhow_before, "locked anyhow interval changed")
        for command_row in report["commands"]:
            for stream in ("stdout", "stderr"):
                row = command_row[stream]
                require(identity(read(row["path"], 128 << 20)[0]) ==
                        {k: row[k] for k in ("bytes", "sha256")}, "raw stream changed")
        report.update(status="PASS_COMMITTED_NATIVE_BOUNDED_FILE_ORIGINAL_IO",
                      candidate_source_committed=True, native_original_io_qualified=True,
                      source_after=capture(root, head), source_interval_unchanged=True,
                      fixture_before=fixture_before, fixture_after=fixture_after,
                      original_function=identity(body), tests_run=13, failures=0, skipped=0,
                      source_controls=14, allocation_child_evidence=children,
                      complete_hia_text={**identity(text), "occurrences": 1},
                      actual_test_elf={"path": str(executable), **executable_before},
                      retained_elf={"path": str(retained), **read(retained, 512 << 20)[1]},
                      compiler_tools=tool_before)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        save()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", type=Path, required=True)
    parser.add_argument("--rust-bin", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = run(args.root, args.head, args.compiler, args.rust_bin, args.output)
    print(json.dumps({"status": result["status"], "report": str(args.output / "report.json")}))

if __name__ == "__main__":
    main()
