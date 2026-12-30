#!/usr/bin/env python3
"""Run native Rust unit controls for the main TaskLock source predicates.

These controls do not execute TaskLock archives or qualify ordinary Worker
execution. The fixture uses the exact predicates and literal roster from the
selected loader; source and tool files are checked again after the run.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import subprocess
import time
import traceback

PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid",
            "st_gid", "st_size", "st_mtime_ns", "st_ctime_ns")

def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}

def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()

def read(path, maximum=32 << 20):
    path = Path(path)
    assert path.is_absolute() and path.resolve(strict=True) == path
    before = path.lstat()
    observed = [getattr(before, key) for key in PHYSICAL]
    assert stat.S_ISREG(before.st_mode) and before.st_nlink == 1 and before.st_size <= maximum
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
    try:
        assert [getattr(os.fstat(fd), key) for key in PHYSICAL] == observed
        with os.fdopen(fd, "rb", closefd=False) as stream:
            raw = stream.read(maximum + 1)
        assert [getattr(os.fstat(fd), key) for key in PHYSICAL] == observed
    finally:
        os.close(fd)
    assert len(raw) == before.st_size and [getattr(path.lstat(), key) for key in PHYSICAL] == observed
    return raw, {"path": str(path), **identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": observed}

def save(path, raw):
    with Path(path).open("xb") as stream:
        stream.write(raw)
    assert read(path)[0] == raw
    return {"path": str(path), **identity(raw)}

RUST_TESTS = json.loads("\"\\n#[cfg(test)]\\nmod controls {\\n    use super::*;\\n    const SHA: &str = \\\"0000000000000000000000000000000000000000000000000000000000000000\\\";\\n    fn rows() -> Vec<(&'static str, usize, &'static str)> {\\n        MAIN_SOURCE_NAMES.iter().map(|name| (*name, 0, SHA)).collect()\\n    }\\n    fn reject(value: &[(&str, usize, &str)]) {\\n        assert!(std::panic::catch_unwind(|| validate_main_source_roster(value)).is_err());\\n    }\\n    #[test]\\n    fn complete_ordered_roster_is_admitted() {\\n        assert!(MAIN_SOURCE_NAMES.len() > 512);\\n        validate_main_source_roster(&rows());\\n    }\\n    #[test]\\n    fn missing_first_middle_or_final_source_is_refused() {\\n        for at in [0, MAIN_SOURCE_NAMES.len() / 2, MAIN_SOURCE_NAMES.len() - 1] {\\n            let mut value = rows();\\n            value.remove(at);\\n            reject(&value);\\n        }\\n    }\\n    #[test]\\n    fn same_size_sorted_unregistered_source_is_refused() {\\n        let mut value = rows();\\n        assert!(!MAIN_SOURCE_NAMES.contains(&\\\"unregistered/task_lock_source.rs\\\"));\\n        value[0].0 = \\\"unregistered/task_lock_source.rs\\\";\\n        value.sort_by_key(|row| row.0);\\n        assert!(value.windows(2).all(|pair| pair[0].0 < pair[1].0));\\n        reject(&value);\\n    }\\n    #[test]\\n    fn additional_source_is_refused() {\\n        let mut value = rows();\\n        value.push((\\\"unregistered/task_lock_source.rs\\\", 0, SHA));\\n        value.sort_by_key(|row| row.0);\\n        reject(&value);\\n    }\\n    #[test]\\n    fn duplicate_source_is_refused() {\\n        let mut value = rows();\\n        value[1] = value[0];\\n        reject(&value);\\n    }\\n    #[test]\\n    fn reversed_roster_is_refused() {\\n        let mut value = rows();\\n        value.reverse();\\n        reject(&value);\\n    }\\n    #[test]\\n    fn empty_roster_is_refused() {\\n        reject(&[]);\\n    }\\n    #[test]\\n    fn old_512_entry_prefix_cannot_claim_current_roster() {\\n        let value = rows();\\n        assert!(value.len() > 512);\\n        reject(&value[..512]);\\n    }\\n    #[test]\\n    fn absent_source_selection_preserves_original_dispatch() {\\n        for profile in [None, Some(OsStr::new(\\\"aarch64-direct\\\")), Some(OsStr::new(\\\"selfhost\\\"))] {\\n            assert!(!main_source_profile_selected(None, profile));\\n        }\\n    }\\n    #[test]\\n    fn exact_paired_profile_is_selected() {\\n        assert!(main_source_profile_selected(\\n            Some(OsStr::new(\\\"main-v1\\\")), Some(OsStr::new(\\\"aarch64-direct\\\"))));\\n    }\\n    #[test]\\n    fn source_selection_requires_native_pair() {\\n        assert!(std::panic::catch_unwind(|| main_source_profile_selected(\\n            Some(OsStr::new(\\\"main-v1\\\")), None)).is_err());\\n    }\\n    #[test]\\n    fn unknown_source_selections_are_refused() {\\n        for value in [\\\"\\\", \\\"main-v0\\\", \\\"MAIN-V1\\\", \\\" main-v1\\\", \\\"main-v1 \\\"] {\\n            assert!(std::panic::catch_unwind(|| main_source_profile_selected(\\n                Some(OsStr::new(value)), Some(OsStr::new(\\\"aarch64-direct\\\")))).is_err());\\n        }\\n    }\\n    #[test]\\n    fn foreign_native_profiles_are_refused() {\\n        for value in [\\\"\\\", \\\"selfhost\\\", \\\"direct\\\", \\\"aarch64-main\\\"] {\\n            assert!(std::panic::catch_unwind(|| main_source_profile_selected(\\n                Some(OsStr::new(\\\"main-v1\\\")), Some(OsStr::new(value)))).is_err());\\n        }\\n    }\\n    #[test]\\n    fn non_utf8_selection_is_refused() {\\n        use std::os::unix::ffi::OsStringExt;\\n        let invalid = std::ffi::OsString::from_vec(vec![0xff]);\\n        assert!(std::panic::catch_unwind(|| main_source_profile_selected(\\n            Some(invalid.as_os_str()), Some(OsStr::new(\\\"aarch64-direct\\\")))).is_err());\\n    }\\n}\\n\"")

def run(root, loader, rustc, output):
    root, loader, rustc, output = map(Path, (root, loader, rustc, output))
    assert platform.system() == "Linux", "native Linux source controls required"
    assert root.is_absolute() and root.resolve(strict=True) == root and root.is_dir()
    assert output.is_absolute() and output.resolve(strict=False) == output
    assert not output.is_relative_to(root) and not root.is_relative_to(output)
    assert not os.path.lexists(output) and output.parent.is_dir()
    source, source_before = read(loader)
    compiler, compiler_before = read(rustc)
    assert compiler_before["mode"] & 0o111
    text = source.decode("utf-8")
    matches = list(re.finditer(
        r"(?ms)^const MAIN_SOURCE_NAMES: &\[&str\] = &\[\n(.*?)^\];\n", text))
    assert len(matches) == 1, "one exact literal main source roster required"
    roster = matches[0].group(0)
    entries = matches[0].group(1)
    assert re.fullmatch(r'(?:\s*"[A-Za-z0-9_./-]+"\s*,)*\s*', entries)
    names = re.findall(r'"([^"]+)"', entries)
    assert len(names) > 512 and names == sorted(set(names)), "final complete main roster required"
    for name in names:
        assert all(part not in ("", ".", "..") for part in name.split("/"))
    start = text.index("fn main_source_profile_selected(")
    end = text.index("pub fn configure_if_selected()", start)
    predicates = text[start:end]
    assert predicates.count("fn main_source_profile_selected(") == 1
    assert predicates.count("fn validate_main_source_roster(") == 1
    assert predicates.count("\nfn ") == 1
    fixture = ("use std::ffi::OsStr;\n\n" + roster + "\n" + predicates + RUST_TESTS).encode()
    output.mkdir(mode=0o700)
    report = {
        "schema": "trnm.task-lock-main-source-controls.v1", "status": "FAIL",
        "root": str(root), "loader": source_before, "rustc": compiler_before,
        "source_count": len(names), "commands": [], "tests_run": 0,
        "predicate_bytes": identity(predicates.encode()), "roster_bytes": identity(roster.encode()),
        "current_publications_qualified": False, "native_archives_executed": False,
        "ordinary_execution_qualified": False, "production_activation": False,
        "fixture_scope": "Exact Rust source-selection and complete-roster predicates only",
    }
    def command(label, argv, timeout):
        started = time.monotonic()
        proc = subprocess.run(argv, cwd=root, capture_output=True, timeout=timeout)
        row = {"name": label, "argv": list(map(str, argv)), "cwd": str(root),
               "timeout_seconds": timeout, "returncode": proc.returncode,
               "seconds": time.monotonic() - started}
        for stream in ("stdout", "stderr"):
            row[stream] = save(output / (label + "." + stream + ".raw"), getattr(proc, stream))
        report["commands"].append(row)
        assert proc.returncode == 0, (label, proc.returncode, proc.stderr[-4096:])
        return proc.stdout
    try:
        version = command("rustc-version", [str(rustc), "--version"], 120)
        assert version.startswith(b"rustc 1.95.0 "), "original project Rust version required"
        source_path = output / "source-predicates.rs"
        report["fixture"] = save(source_path, fixture)
        binary = output / "source-predicates"
        command("compile-source-predicates", [str(rustc), "--edition=2021", "--test",
                str(source_path), "-D", "warnings", "-o", str(binary)], 120)
        result = command("execute-source-predicates", [str(binary), "--test-threads=1"], 60)
        assert b"test result: ok. 14 passed; 0 failed; 0 ignored;" in result
        report.update(status="PASS_MAIN_TASK_LOCK_SOURCE_PREDICATES", tests_run=14,
                      failures=0, errors=0, skipped=0)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            assert read(loader) == (source, source_before)
            assert read(rustc) == (compiler, compiler_before)
            report["source_and_compiler_interval_unchanged"] = True
        except BaseException:
            report["status"] = "FAIL"
            report["interval_error"] = traceback.format_exc()
            raise
        finally:
            save(output / "report.json", encoded(report))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "loader", "rustc", "output"):
        parser.add_argument("--" + key, required=True)
    args = parser.parse_args()
    result = run(args.root, args.loader, args.rustc, args.output)
    print(json.dumps({"status": result["status"], "tests_run": result["tests_run"],
                      "source_count": result["source_count"], "output": args.output}, sort_keys=True))

if __name__ == "__main__":
    main()
