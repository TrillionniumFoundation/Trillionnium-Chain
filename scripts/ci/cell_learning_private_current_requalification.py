#!/usr/bin/env python3
"""Verify a distinct, privately retained Cell actor/reader engineering run.

The public descriptor is a hash-only observation, not an authorization or an
execution receipt on its own. The historical redacted fixture remains a
required refusal. An explicitly provided owner-private root is necessary for
the new actual reader gate; no historical fallback or public raw projection.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
PROFILE = "config/pon/cell-learning-private-current-requalification-v1.json"
PROFILE_SHA256 = "7b3dc2ff28532f29a85269caaecc07cf9bc4216b64ee0ebac31af7288c913540"
PRIVATE_ENV = "TRNM_CELL_LEARNING_PRIVATE_REQUALIFICATION_ROOT"
HISTORICAL = "evidence/cell-learning-completion-20261108/native-readbacks"
ACTOR = "private-result-retry"
READER = "private-chain-reader-fa05"
FIXTURE = READER + "/" + HISTORICAL
FALSE_SIGNALS = ("native_origin_authenticated", "actual_model_execution_accepted",
                 "independent_control_accepted", "production_activation")
MAX_JSON = 2 * 1024 * 1024
MAX_LOG = 64 * 1024 * 1024
MAX_SOURCE = 256 * 1024
PHASES = {"adopted_acked", "adopted_pending", "retained_acked", "retained_pending"}
SUFFIXES = {".json", ".freeze.json", ".expected.json", ".review.json",
            ".selection-export.json", ".selection.bin"}
COMPLETED = {".completed.bin", ".completed-export.json", ".completed-review.json"}
CAPTURE_SUFFIXES = {"READBACK_V1": ".json", "CHECKPOINT_V2": ".selection-export.json",
                    "COMPLETION_V1": ".completed-export.json"}


class Refusal(ValueError):
    """Only safe, fixed refusal codes may reach public output."""


def require(condition, code):
    if not condition:
        raise Refusal(code)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git_blob(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw,
                        usedforsecurity=False).hexdigest()


def unique(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def decode(raw):
    try:
        return json.loads(raw, object_pairs_hook=unique,
                          parse_constant=lambda _: (_ for _ in ()).throw(Refusal("NONFINITE_JSON")))
    except (UnicodeError, json.JSONDecodeError, RecursionError) as error:
        raise Refusal("INVALID_JSON") from error


def root_path(value, *, private=False):
    try:
        path = Path(value)
        require(path.is_absolute() and path.resolve(strict=True) == path,
                "ROOT_NOT_CANONICAL")
        st = path.stat()
        require(stat.S_ISDIR(st.st_mode), "ROOT_NOT_DIRECTORY")
        if private:
            require(st.st_uid == os.getuid() and not st.st_mode & 0o077,
                    "PRIVATE_ROOT_NOT_OWNER_ONLY")
        return path
    except (OSError, TypeError, ValueError) as error:
        if isinstance(error, Refusal):
            raise
        raise Refusal("ROOT_UNAVAILABLE") from error


def read_regular(root, relative, limit, *, private=False):
    """Read through held directories and a bounded, unreplaced regular file."""
    require(type(relative) is str and type(limit) is int and limit > 0,
            "FILE_ARGUMENT")
    parts = PurePosixPath(relative)
    require(not parts.is_absolute() and str(parts) == relative and
            parts.parts and all(part not in ("", ".", "..") for part in parts.parts) and
            "\\" not in relative and "\0" not in relative, "FILE_PATH")
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    held = []
    try:
        directory = os.open(root, flags | os.O_DIRECTORY)
        held.append(directory)
        for part in parts.parts[:-1]:
            directory = os.open(part, flags | os.O_DIRECTORY, dir_fd=directory)
            held.append(directory)
            check = os.fstat(directory)
            if private:
                require(check.st_uid == os.getuid() and not check.st_mode & 0o077,
                        "PRIVATE_DIRECTORY_NOT_OWNER_ONLY")
        fd = os.open(parts.parts[-1], flags | os.O_NONBLOCK, dir_fd=directory)
        held.append(fd)
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and 0 < before.st_size <= limit,
                "FILE_TYPE_OR_BOUND")
        if private:
            require(before.st_uid == os.getuid() and not before.st_mode & 0o077,
                    "PRIVATE_FILE_NOT_OWNER_ONLY")
        chunks, remaining = [], before.st_size
        while remaining:
            raw = os.read(fd, min(remaining, 1024 * 1024))
            require(bool(raw), "FILE_TRUNCATED")
            remaining -= len(raw)
            chunks.append(raw)
        require(os.read(fd, 1) == b"", "FILE_GREW")
        after = os.fstat(fd)
        attributes = ("st_dev", "st_ino", "st_mode", "st_uid", "st_size",
                      "st_mtime_ns", "st_ctime_ns")
        require(all(getattr(before, key) == getattr(after, key) for key in attributes),
                "FILE_CHANGED")
        return b"".join(chunks)
    except OSError as error:
        raise Refusal("FILE_UNAVAILABLE") from error
    finally:
        for fd in reversed(held):
            os.close(fd)


def pinned(root, path, expected, limit=MAX_JSON, *, private=False):
    raw = read_regular(root, path, limit, private=private)
    require(sha(raw) == expected, "FILE_DIGEST")
    return raw


def read_profile(repo):
    p = decode(pinned(repo, PROFILE, PROFILE_SHA256))
    require(p.get("schema") == "trnm-cell-learning-private-current-requalification-v1" and
            p.get("qualification") == "HOLD_NO_GO" and
            all(p.get(k) is False for k in FALSE_SIGNALS) and
            p["historical"]["expected_stdout_sha256"] != p["actor"]["raw_stdout_sha256"] and
            p["historical"]["sanitized_stdout_sha256"] != p["actor"]["raw_stdout_sha256"],
            "PROFILE_SCOPE")
    return p


def verify_sources(repo, reader):
    sources = {}
    for name, expected in reader["sources"].items():
        raw = pinned(repo, name, expected["sha256"], MAX_SOURCE)
        require(git_blob(raw) == expected["git_blob"], "SOURCE_BLOB")
        sources[name] = raw
    return sources


def safe_test_env(root):
    # Do not inherit a private registry token, PYTHONPATH, PYTHONHOME or user site.
    return {"PATH": "/usr/bin:/bin", "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1",
            "PYTHONPATH": str(root / "scripts"), "TMPDIR": str(root / "tmp")}


def execute_reader(root):
    try:
        result = subprocess.run(
            [sys.executable, "-B", "scripts/test_cell_learning_completion_join.py", "-v"],
            cwd=root, env=safe_test_env(root), stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as error:
        raise Refusal("READER_EXECUTION_UNAVAILABLE") from error
    require(len(result.stdout) <= MAX_JSON, "READER_OUTPUT_BOUND")
    return result.returncode, result.stdout


def historical_refusal(repo, profile):
    old = profile["historical"]
    manifest = decode(pinned(repo, HISTORICAL + "/fixture-manifest.json",
                             old["fixture_manifest_sha256"]))
    require(manifest["source_log_sha256"] == old["expected_stdout_sha256"],
            "HISTORICAL_PIN_CHANGED")
    sanitized = pinned(repo, HISTORICAL + "/native.stdout",
                       old["sanitized_stdout_sha256"], MAX_LOG)
    require(sha(sanitized) != old["expected_stdout_sha256"], "HISTORICAL_RAW_REBOUND")
    with tempfile.TemporaryDirectory(prefix="cell-historical-refusal-") as d:
        root = Path(d)
        (root / "tmp").mkdir()
        for path, raw in verify_sources(repo, profile["reader"]).items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        fixture = root / HISTORICAL
        fixture.mkdir(parents=True)
        # Stage only the already sanitized public fixture and fixed old manifest.
        (fixture / "native.stdout").write_bytes(sanitized)
        (fixture / "fixture-manifest.json").write_bytes(pinned(
            repo, HISTORICAL + "/fixture-manifest.json", old["fixture_manifest_sha256"]))
        code, log = execute_reader(root)
    lines = log.decode("utf-8", errors="replace").splitlines()
    require(code != 0 and "AssertionError: original native stdout changed" in lines and
            any(re.fullmatch(r"Ran 0 tests in [0-9.]+s", x) for x in lines) and
            "FAILED (errors=1)" in lines, "ORIGINAL_HISTORICAL_REFUSAL_NOT_OBSERVED")
    return sha(log)


def selector_match(names, selectors):
    require(len(names) == len(selectors) and
            all(sum(name == expected or name.endswith("::" + expected) for name in names) == 1
                for expected in selectors), "ACTOR_SELECTOR_ROSTER")


def verify_actor(root, p):
    result = decode(pinned(root, ACTOR + "/result.json", p["result_sha256"], private=True))
    expected_source = {"head": p["source"], "tree": p["tree"],
                       "tracked_entries_verified": p["tracked_entries"]}
    require(result.get("schema") == "hepta-completed-learning-native-controls-v1" and
            result.get("before") == result.get("after") == expected_source and
            result.get("source") == p["source"] and result.get("selectors") == p["selectors"] and
            result.get("result") == "PASS" and type(result.get("exit_code")) is int and
            result["exit_code"] == 0 and type(result.get("native_tests_passed")) is int and result["native_tests_passed"] == 5 and
            type(result.get("native_tests_failed")) is int and type(result.get("native_tests_skipped")) is int and
            result["native_tests_failed"] == result["native_tests_skipped"] == 0 and
            result.get("engineering_controls_only") is True and
            result.get("actual_model_execution_accepted") is False and
            result.get("production_activation") is False and result.get("qualification") == "HOLD_NO_GO",
            "ACTOR_RESULT_NOT_QUALIFIED_ENGINEERING_SCOPE")
    for label in ("before", "after"):
        record = decode(read_regular(root, ACTOR + "/source-" + label + ".json",
                                     MAX_JSON, private=True))
        require(record == expected_source, "ACTOR_SOURCE_PROVENANCE")
    raw = pinned(root, ACTOR + "/native.log", p["raw_stdout_sha256"], MAX_LOG, private=True)
    require(len(raw) == p["raw_stdout_bytes"] and result["log_bytes"] == len(raw) and
            result["log_sha256"] == sha(raw), "ACTOR_RAW_LOG_LINK")
    junit = pinned(root, ACTOR + "/native.junit.xml", p["junit_sha256"], private=True)
    require(result["junit_sha256"] == sha(junit) and
            b"<!DOCTYPE" not in junit.upper() and b"<!ENTITY" not in junit.upper(), "ACTOR_JUNIT_LINK")
    try:
        cases = list(ET.fromstring(junit).iter("testcase"))
    except ET.ParseError as error:
        raise Refusal("ACTOR_JUNIT_INVALID") from error
    names = [case.get("name", "") for case in cases]
    selector_match(names, p["selectors"])
    require(names == result["observed_names"], "ACTOR_JUNIT_RESULT_ROSTER")
    bad = {"failure", "error", "skipped", "flakyFailure", "flakyError", "rerunFailure", "rerunError"}
    require(not any(node.tag in bad for case in cases for node in case.iter()),
            "ACTOR_JUNIT_FAILURE_OR_SKIP")
    return raw


def verify_fixture(root, reader, actor_raw):
    raw = pinned(root, FIXTURE + "/fixture-manifest.json", reader["fixture_manifest_sha256"],
                 private=True)
    m = decode(raw)
    require(m["schema"] == "trnm-cell-learning-completion-native-fixtures-v1" and
            m["scope"] == "original-native-engineering-fixtures-not-production" and
            m["source_log_sha256"] == sha(actor_raw) and
            m["pins_are_fixture_derived"] is True and m["native_origin_authenticated"] is False and
            m["actual_model_execution_accepted"] is False and m["production_activation"] is False and
            m["qualification"] == "HOLD_NO_GO" and m["native_test_pass_not_inferred_from_capture"] is True and
            set(m["exports"]) == PHASES, "CURRENT_FIXTURE_SCOPE")
    stdout = pinned(root, FIXTURE + "/native.stdout", sha(actor_raw), MAX_LOG, private=True)
    require(stdout == actor_raw, "FIXTURE_NATIVE_LOG_NOT_NEW_ACTOR")
    files = {"native.stdout": stdout, "fixture-manifest.json": raw}
    for phase, row in m["exports"].items():
        suffixes = SUFFIXES | COMPLETED if phase.endswith("_acked") else SUFFIXES
        require(set(row) == {"files", "captures"} and
                set(row["files"]) == {phase + suffix for suffix in suffixes},
                "FIXTURE_FILE_ROSTER")
        for path, digest in row["files"].items():
            files[path] = pinned(root, FIXTURE + "/" + path, digest, private=True)
        wanted = {"READBACK_V1", "CHECKPOINT_V2", "COMPLETION_V1"} if phase.endswith("_acked") else {
            "READBACK_V1", "CHECKPOINT_V2"}
        require(set(row["captures"]) == wanted, "FIXTURE_CAPTURE_ROSTER")
        for kind, point in row["captures"].items():
            require(set(point) == {"byte_offset", "byte_length"}, "FIXTURE_CAPTURE_FIELDS")
            offset, length = point["byte_offset"], point["byte_length"]
            observed = files[phase + CAPTURE_SUFFIXES[kind]]
            require(type(offset) is int and type(length) is int and offset >= 0 and
                    length == len(observed) and offset + length <= len(stdout) and
                    stdout[offset:offset + length] == observed, "FIXTURE_CAPTURE_SLICE")
    return m, files


def reader_passed(log, names):
    try:
        text = log.decode("utf-8")
    except UnicodeError as error:
        raise Refusal("READER_LOG_INVALID") from error
    actual = re.findall(r"^(test_[a-z0-9_]+) \(__main__\.CompletedNativeLearningTests\.\1\) \.\.\. ok$", text, re.M)
    require(len(names) == 13 and Counter(actual) == Counter(names) and
            re.findall(r"^Ran ([0-9]+) tests? in [0-9.]+s$", text, re.M) == ["13"] and
            re.findall(r"^(?:OK(?: \(.*\))?|FAILED(?: \(.*\))?)$", text, re.M) == ["OK"],
            "CURRENT_READER_EXACT_ROSTER")


def verify_recorded_reader(root, reader):
    before = pinned(root, READER + "/source-before.sha256", reader["source_before_sha256"], private=True)
    after = pinned(root, READER + "/source-after-check.log", reader["source_after_log_sha256"], private=True)
    expected = {f"{v['sha256']}  {k}" for k, v in reader["sources"].items()}
    require(set(before.decode("ascii").splitlines()) == expected and
            len(before.splitlines()) == len(expected) and
            set(after.decode("ascii").splitlines()) == {k + ": OK" for k in reader["sources"]} and
            len(after.splitlines()) == len(expected), "READER_SOURCE_RECEIPT")
    capture = decode(pinned(root, READER + "/private-capture.log", reader["capture_log_sha256"], private=True))
    require(capture["files"] == 32 and capture["manifest_sha256"] == reader["fixture_manifest_sha256"] and
            capture["native_source"] == "34eacaec1c94032f4980807e4a6f7c3516a7dafc" and
            capture["qualification"] == "HOLD_NO_GO", "READER_CAPTURE_RECEIPT")
    log = pinned(root, READER + "/private-current-reader-13.log",
                 reader["recorded_reader_log_sha256"], private=True)
    reader_passed(log, reader["tests"])


def replay_current(sources, fixtures, names):
    with tempfile.TemporaryDirectory(prefix="cell-private-current-reader-") as d:
        root = Path(d)
        (root / "tmp").mkdir()
        for path, raw in sources.items():
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
        fixture = root / HISTORICAL
        fixture.mkdir(parents=True)
        for name, raw in fixtures.items():
            (fixture / name).write_bytes(raw)
        code, log = execute_reader(root)
        require(code == 0, "CURRENT_READER_EXECUTION_FAILED")
        reader_passed(log, names)
        require(all((root / name).read_bytes() == raw for name, raw in sources.items()) and
                all((fixture / name).read_bytes() == raw for name, raw in fixtures.items()),
                "CURRENT_READER_INPUT_MUTATION")
    return sha(log)


def verify_private(repo, root, profile):
    root = root_path(root, private=True)
    require(not root.is_relative_to(repo), "PRIVATE_ROOT_INSIDE_CHECKOUT")
    sources = verify_sources(repo, profile["reader"])
    actor = verify_actor(root, profile["actor"])
    require(sha(actor) not in {profile["historical"]["expected_stdout_sha256"],
                               profile["historical"]["sanitized_stdout_sha256"]},
            "OLD_PROJECTION_NOT_CURRENT")
    manifest, fixtures = verify_fixture(root, profile["reader"], actor)
    require(manifest["native_source"] == profile["actor"]["source"], "FIXTURE_ACTOR_SOURCE")
    verify_recorded_reader(root, profile["reader"])
    return replay_current(sources, fixtures, profile["reader"]["tests"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-root", type=Path)
    parser.add_argument("--metadata-only", action="store_true")
    args = parser.parse_args()
    result = dict(schema="trnm-cell-learning-private-current-requalification-result-v1",
                  qualification="HOLD_NO_GO", historical_refusal_observed=False,
                  private_current_verified=False, actual_actor_controls=None,
                  actual_current_reader_controls=None,
                  **{k: False for k in FALSE_SIGNALS})
    try:
        repo = root_path(ROOT)
        profile = read_profile(repo)
        if args.metadata_only:
            require(args.private_root is None, "AMBIGUOUS_METADATA_MODE")
            raise Refusal("METADATA_ONLY_NOT_EXECUTION")
        result["historical_refusal_log_sha256"] = historical_refusal(repo, profile)
        result["historical_refusal_observed"] = True
        environment = os.environ.get(PRIVATE_ENV)
        require(args.private_root is None or environment is None or str(args.private_root) == environment,
                "PRIVATE_ROOT_AMBIGUOUS")
        supplied = args.private_root or environment
        require(supplied is not None, "AUTHORIZED_PRIVATE_ROOT_REQUIRED")
        result["current_reader_replay_log_sha256"] = verify_private(repo, supplied, profile)
        result.update(private_current_verified=True, actual_actor_controls=5,
                      actual_current_reader_controls=13, current_actor_source=profile["actor"]["source"],
                      current_actor_result_sha256=profile["actor"]["result_sha256"],
                      current_fixture_manifest_sha256=profile["reader"]["fixture_manifest_sha256"])
        print(json.dumps(result, sort_keys=True))
        return 0
    except Refusal as error:
        result["refusal"] = str(error)
    except (KeyError, TypeError, ValueError, UnicodeError, OSError):
        result["refusal"] = "PRIVATE_OR_PUBLIC_INPUT_INVALID"
    print(json.dumps(result, sort_keys=True))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
