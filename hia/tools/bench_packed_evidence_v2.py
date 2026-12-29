#!/usr/bin/env python3
"""Explicit packed-constructor successor of corrected Bench raw evidence v1."""
from __future__ import annotations

import argparse
import copy
import shutil
import hashlib
import io
import json
import os
from pathlib import Path
import re
import stat
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "trnm.hia.bench-corrected-packed-raw.v2"
COMPLETION = "trnm.hia.bench-corrected-packed-completion.v2"
ORIGINAL_INPUTS = (
    ".github/workflows/hia-bench-corrected-evidence.yml",
    "hia/tests/test_bench_reader_high_water.py", "hia/tests/rust_bench_reference.rs",
    "hia/tools/bench_corrected_evidence.py", "hia/tools/component_partition.py",
    "hia/platform/bench/main_build.py", "hia/platform/bench/main_emitter.hepta",
    "hia/src/bench/main_cli.hepta", "hia/src/executor/schedule.hepta", "hia/src/bench/workload.hepta",
    "hia/src/bench/report.hepta", "hia/src/bench/profile.hepta", "hia/src/bench/repeat.hepta",
    "hia/src/bench/digests.hepta", "hia/src/bench/environment.hepta",
    "hia/src/bench/main_diagnostics.hepta", "hia/src/bench/main_diagnostics.json",
    "hia/src/bench/launcher_env.hepta",
    "hia/qualification/compiler-binding.json",
    "trillionnium/Cargo.lock",
    "trillionnium/crates/trnm-bench/src/main.rs", "trillionnium/crates/trnm-executor/src/lib.rs")
from hia.platform.bench_packed_v1 import build as packed
from hia.tests import test_bench_packed_construction as constructor
from hia.tests import test_bench_reader_high_water as bench
from hia.tools.toolchain import checked_source

ORACLE_INPUTS = tuple(name for name in ORIGINAL_INPUTS if name.startswith("trillionnium/"))
CONSTRUCTOR_METHODS = tuple("hia.tests.test_bench_packed_construction.PackedBenchConstructionTests." + name
                            for name in constructor.METHOD_NAMES)


def source_roster():
    names = set(ORIGINAL_INPUTS) | set(packed.PRODUCER_INPUTS) | {
        "hia/tools/bench_packed_evidence_v2.py", "hia/tests/test_bench_packed_construction.py",
        "scripts/ci/test_bench_packed_evidence_v2.py", "rust-toolchain.toml",
        "hia/tests/native_support.py", "hia/tests/test_bench_main.py", "hia/tests/test_bench_native.py",
        "hia/tests/test_bench_report.py", "hia/tests/test_executor_schedule.py", "hia/tools/qualify.py",
        "hia/tests/bench_oracle_artifacts.py", "scripts/ci/test_bench_oracle_artifacts.py",
        "hia/platform/bench/build.py", "hia/platform/task_kernel/build_boundary.py",
        "hia/platform/task_kernel/build_provider.py"}
    for name in (*packed.COMPONENTS, packed.legacy.EMITTER, packed.EMITTER):
        captured = checked_source(ROOT / "hia" / name)[4]
        names.update(path.relative_to(ROOT).as_posix() for path, _ in captured)
    return tuple(sorted(names))


BOUND_INPUTS = source_roster()

METHODS = tuple("hia.tests.test_bench_reader_high_water." + key for key in (
    "BenchReaderHighWater.test_corrected_mode_scope_and_native_replay_clock_bound",
    "BenchReaderHighWater.test_existing_elf_default_multiwriter_admission_remains_closed",
    "BenchReaderHighWater.test_native_defaults_match_corrected_rust_graph_profile_and_replay",
    "IndependentAccessGraphTests.test_membership_and_conflict_controls"))
ROWS = ((0, 32, 7, 3, 1, 0), (1, 20000, 2000, 3, 1, 0),
        (2, 20000, 2000, 3, 1, 0), (2, 20000, 2000, 3, 1, 4),
        (1, 20000, 1, 8, 1, 0), (1, 20000, 2000, 3, 1, 2), (2, 20000, 2000, 3, 1, 2))
OPERATIONS = (
    ("workload", "workload", b"BNCHGEN1"), ("schedule", "schedule", b"EXSCH001"),
    ("replay", "repeat", b"BNCHREP1"), ("digest-0", "digests", b"EXSCH001"),
    ("digest-1", "digests", b"EXSCOUT1"), ("profile", "profile", b"BPRO0001"),
    ("report", "report", b"BRPT0001"))
CALLS = {f"cohort-{i}-{op}": (source, magic) for i in range(len(ROWS)) for op, source, magic in OPERATIONS}
REFUSED = tuple(f"corrected-refused-{i}" for i in range(9)) + ("corrected-nonempty-env",)
COUNTS = {"corrected-count-0": 1, "corrected-count-2": 3,
          "corrected-count-1000": 1001, "corrected-delay": 5}
STAMP = b"schedule_semantics=reader-high-water-v1\n"
OUTSIDE = b"Bench native candidate: invocation outside admitted Bench scope\n"
OVER = b"--determinism-repeats exceeds bounded maximum 1000\n"
MAX_MEMBER, MAX_TOTAL, MAX_PACKED = 8 << 20, 96 << 20, 16 << 20
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
HEX64 = re.compile(r"[0-9a-f]{64}\Z")


def need(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def roster():
    paths = {"raw/packed-constructor.json", "raw/oracle-artifacts.json",
             "raw/packed-native.elf", "raw/packed-native-help.stdout.raw", "raw/packed-native-help.stderr.raw"}
    for label in CALLS:
        paths.update(f"raw/{label}.{stream}.raw" for stream in ("stdin", "stdout", "stderr"))
    for i in range(len(ROWS)):
        for label in ("corrected-observer", "corrected-cli", *(() if i == 0 else ("native-profile",))):
            paths.update(f"raw/cohort-{i}-{label}.{stream}.raw" for stream in ("stdout", "stderr"))
        paths.add(f"raw/cohort-{i}-corrected-profile.raw")
        if i:
            paths.add(f"raw/cohort-{i}-native-profile.file.raw")
    for label in (*REFUSED, *COUNTS, "corrected-count-over", "unbound-corrected-mixed",
                  "unbound-corrected-hot-streak", "unbound-profile-refused-mixed",
                  "unbound-profile-refused-hot-streak"):
        paths.update(f"raw/{label}.{stream}.raw" for stream in ("stdout", "stderr"))
    paths.update(f"raw/existing-{work}.stderr.raw" for work in ("mixed", "hot-streak"))
    return paths


def load_json(raw):
    def unique(pairs):
        result = dict(pairs)
        need(len(result) == len(pairs), "duplicate JSON field")
        return result
    def reject_constant(_):
        raise ValueError("non-finite JSON")
    return json.loads(raw, object_pairs_hook=unique, parse_constant=reject_constant)


def read_file(root, leaf, maximum=MAX_MEMBER):
    need(not root.is_symlink() and leaf == Path(leaf).name, "noncanonical capture path")
    fd = os.open(root / leaf, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        need(stat.S_ISREG(before.st_mode) and 0 <= before.st_size <= maximum, f"invalid capture: {leaf}")
        data = stream.read(maximum + 1)
        after = os.fstat(stream.fileno())
    need(len(data) == before.st_size == after.st_size and
         (before.st_mtime_ns, before.st_ctime_ns) == (after.st_mtime_ns, after.st_ctime_ns),
         f"capture changed: {leaf}")
    return data


def checkout():
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=ROOT, timeout=15)
    need(not git("status", "--porcelain", "--untracked-files=all"), "unclean packed capture checkout")
    need(sha(packed.read_owned(ROOT / "hia/tools/bench_corrected_evidence.py")) ==
         "08a40edb9252441fd1e857b36c9fba35ed6c0e3c4bce50e76e3644a9c9d0e86d",
         "historical evidence reader changed")
    head, tree = git("show", "-s", "--format=%H %T").decode().split()
    bench.oracle_history()
    sources = {}
    for name in BOUND_INPUTS:
        raw = packed.read_owned(ROOT / name)
        need(git("show", "HEAD:" + name) == raw, "physical source differs from exact Git blob: " + name)
        sources[name] = sha(raw)
    return head, tree, sources


def scope(local):
    return "local-packed-v2-focused" if local else "hosted-packed-v2-focused"


def completion(path, head, run, attempt, local, tree=None, source=None):
    raw = read_file(path.parent, path.name, 1 << 20)
    report = load_json(raw)
    need(set(report) == {"schema", "scope", "status", "head", "tree", "run_id", "attempt", "started",
         "finished", "test_count", "source_files", "constructor_started", "constructor_finished",
         "constructor_count", "constructor_report_sha256", "oracle_controls_sha256"} and report["schema"] == COMPLETION
         and report["scope"] == scope(local) and report["status"] == "PASS"
         and (report["head"], report["run_id"], report["attempt"]) == (head, run, attempt)
         and report["test_count"] == len(METHODS) and sorted(report["started"]) == sorted(METHODS)
         and sorted(report["finished"]) == sorted(METHODS) and HEX40.fullmatch(report["tree"])
         and report["constructor_count"] == len(CONSTRUCTOR_METHODS)
         and sorted(report["constructor_started"]) == sorted(CONSTRUCTOR_METHODS)
         and sorted(report["constructor_finished"]) == sorted(CONSTRUCTOR_METHODS)
         and HEX64.fullmatch(report["constructor_report_sha256"])
         and HEX64.fullmatch(report["oracle_controls_sha256"])
         and (tree is None or report["tree"] == tree)
         and (source is None or report["source_files"] == source),
         "wrong or incomplete actual focused qualification")
    return {"kind": scope(local), "sha256": sha(raw), "methods": list(METHODS),
            "constructor_methods": list(CONSTRUCTOR_METHODS),
            "constructor_report_sha256": report["constructor_report_sha256"],
            "oracle_controls_sha256": report["oracle_controls_sha256"]}


def oracle_controls(module, raw, target):
    baseline = module.oracle_artifacts(raw, target)
    rows = [json.loads(line) for line in raw.splitlines()]
    selected = [i for i, row in enumerate(rows)
                if row.get("reason") == "compiler-artifact" and row["target"]["name"] == "sha2"
                and "0.10." in row["package_id"]]
    assert len(selected) == 2
    domains = {}
    for index in selected:
        libs = [Path(name) for name in rows[index]["filenames"] if name.endswith('.rlib')]
        assert len(libs) == 1
        domains['target' if module.ORACLE_TARGET in libs[0].parts else 'host'] = (index, libs[0])
    assert set(domains) == {'target', 'host'}
    events = []

    def refuse(label, changed):
        data = b'\n'.join(json.dumps(row, sort_keys=True).encode() for row in changed) + b'\n'
        try:
            module.oracle_artifacts(data, target)
        except (ValueError, OSError) as error:
            events.append({'label': label, 'outcome': 'REFUSED', 'error_type': type(error).__name__,
                           'message': str(error)})
        else:
            raise AssertionError(label + ' was not refused')

    for domain, (index, path) in domains.items():
        changed = copy.deepcopy(rows); changed[index]['filenames'] = []
        refuse(domain + '-missing-rlib', changed)
        changed = copy.deepcopy(rows); changed[index]['filenames'].append(str(path.with_name('other.rlib')))
        refuse(domain + '-multiple-rlibs', changed)
        changed = copy.deepcopy(rows); changed.pop(index)
        refuse(domain + '-missing-sha2-domain', changed)
        changed = copy.deepcopy(rows); changed[index]['filenames'] = [str(target.parent / path.name)]
        refuse(domain + '-outside-owned-root', changed)
        fixture = path.with_name('libsha2-0000000000000001.rlib')
        assert not fixture.exists() and not fixture.is_symlink()
        for kind in ('copied-distinct', 'symlink', 'hardlink'):
            try:
                if kind == 'copied-distinct':
                    shutil.copyfile(path, fixture)
                elif kind == 'symlink':
                    fixture.symlink_to(path)
                else:
                    os.link(path, fixture)
                changed = copy.deepcopy(rows)
                extra = copy.deepcopy(changed[index]); extra['filenames'] = [str(fixture)]
                if kind == 'copied-distinct':
                    changed.append(extra)
                else:
                    changed[index] = extra
                refuse(domain + '-' + kind, changed)
            finally:
                fixture.unlink(missing_ok=True)
    index, _ = domains['host']
    changed = copy.deepcopy(rows); changed[index]['package_id'] += '-unreviewed'
    refuse('host-target-package-mismatch', changed)
    changed = copy.deepcopy(rows); changed[index]['features'] = ['unreviewed']
    refuse('host-target-feature-mismatch', changed)
    macros = {row['target']['name']: index for index, row in enumerate(rows)
              if row.get('reason') == 'compiler-artifact' and row['target']['kind'] == ['proc-macro']}
    assert set(macros) == set(module.ORACLE_HOST_MACROS)
    for name, index in sorted(macros.items()):
        path = Path(rows[index]['filenames'][0])
        for mutation in ('missing', 'target-domain', 'kind', 'package', 'missing-file', 'multiple-files'):
            changed = copy.deepcopy(rows)
            if mutation == 'missing':
                changed.pop(index)
            elif mutation == 'target-domain':
                changed[index]['filenames'] = [str(target / module.ORACLE_TARGET / 'debug/deps' / path.name)]
            elif mutation == 'kind':
                changed[index]['target']['kind'] = ['lib']
            elif mutation == 'package':
                changed[index]['package_id'] += '-unreviewed'
            elif mutation == 'missing-file':
                changed[index]['filenames'] = []
            else:
                changed[index]['filenames'].append(str(path.with_name('other.so')))
            refuse('host-macro-' + name + '-' + mutation, changed)
        fixture = path.with_name('lib' + name + '-0000000000000001.so')
        assert not fixture.exists() and not fixture.is_symlink()
        for kind in ('copied-distinct', 'symlink', 'hardlink'):
            try:
                if kind == 'copied-distinct':
                    shutil.copyfile(path, fixture)
                elif kind == 'symlink':
                    fixture.symlink_to(path)
                else:
                    os.link(path, fixture)
                changed = copy.deepcopy(rows)
                extra = copy.deepcopy(changed[index]); extra['filenames'] = [str(fixture)]
                if kind == 'copied-distinct':
                    changed.append(extra)
                else:
                    changed[index] = extra
                refuse('host-macro-' + name + '-' + kind, changed)
            finally:
                fixture.unlink(missing_ok=True)
    changed = copy.deepcopy(rows)
    extra = copy.deepcopy(rows[next(iter(macros.values()))]); extra['target']['name'] = 'unreviewed_macro'
    changed.append(extra); refuse('unknown-host-proc-macro', changed)
    assert module.oracle_artifacts(raw, target) == baseline
    return {'positive_domains': baseline[2], 'refusals': events,
            'refusal_count': len(events), 'actual_artifacts_unchanged': True}


def execute_focused(capture, qualification, head, run, attempt, local):
    need(not capture.exists() and not qualification.exists() and not capture.is_symlink()
         and not qualification.is_symlink(), "focused output must be fresh")
    before = checkout()
    need(before[0] == head, "focused exact checkout moved")
    sys.path.insert(0, str(ROOT))
    from hia.tools.component_partition import ObservedResult, flatten, group_for
    suite = unittest.defaultTestLoader.loadTestsFromName("hia.tests.test_bench_reader_high_water")
    methods = [case.id() for case in flatten(suite)]
    need(sorted(methods) == sorted(METHODS) and all(group_for(x) == "general" for x in methods),
         "focused roster differs from official General methods")
    construction = capture.parent / (capture.name + "-construction")
    need(not construction.exists() and not construction.is_symlink(), "constructor output must be fresh")
    old_constructor_env = os.environ.get(constructor.OBSERVATIONS)
    os.environ[constructor.OBSERVATIONS] = str(construction.absolute())
    try:
        native_result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=ObservedResult).run(
            unittest.defaultTestLoader.loadTestsFromNames(CONSTRUCTOR_METHODS))
    finally:
        if old_constructor_env is None:
            os.environ.pop(constructor.OBSERVATIONS, None)
        else:
            os.environ[constructor.OBSERVATIONS] = old_constructor_env
    need(native_result.wasSuccessful() and not native_result.skipped
         and native_result.testsRun == len(CONSTRUCTOR_METHODS)
         and sorted(native_result.started_tests) == sorted(native_result.finished_tests) == sorted(CONSTRUCTOR_METHODS),
         "actual packed constructor qualification failed")
    controls = []

    class ArtifactObservedResult(ObservedResult):
        def startTest(self, test):
            super().startTest(test)
            if not controls and hasattr(type(test), "cli"):
                from hia.tests import test_bench_reader_high_water as actual
                raw = (type(test).root / "corrected-oracle-cargo.stdout.raw").read_bytes()
                controls.append(oracle_controls(actual, raw, type(test).cli.parents[2]))

    key = "HIA_BENCH_READER_HIGH_WATER_OBSERVATIONS"
    old = os.environ.get(key)
    try:
        os.environ[key] = str(capture.absolute())
        result = unittest.TextTestRunner(stream=sys.stderr, verbosity=2, resultclass=ArtifactObservedResult).run(suite)
    finally:
        if old is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = old
    need(result.wasSuccessful() and not result.skipped and result.testsRun == len(METHODS)
         and sorted(result.started_tests) == sorted(result.finished_tests) == sorted(METHODS)
         and len(controls) == 1 and controls[0]["refusal_count"] == 44
         and checkout() == before, "actual focused qualification failed")
    constructor_raw = read_file(construction, "report.json")
    controls_raw = json.dumps(controls[0], sort_keys=True, indent=2).encode() + b"\n"
    (capture / "packed-constructor.json").write_bytes(constructor_raw)
    (capture / "oracle-artifacts.json").write_bytes(controls_raw)
    for original, retained in (("current-native.elf", "packed-native.elf"),
                               ("native-help.stdout.raw", "packed-native-help.stdout.raw"),
                               ("native-help.stderr.raw", "packed-native-help.stderr.raw")):
        (capture / retained).write_bytes(read_file(construction, original))
    receipt = {"schema": COMPLETION, "scope": scope(local), "status": "PASS", "head": head,
               "tree": before[1], "run_id": run, "attempt": attempt, "started": result.started_tests,
               "finished": result.finished_tests, "test_count": result.testsRun, "source_files": before[2],
               "constructor_started": native_result.started_tests, "constructor_finished": native_result.finished_tests,
               "constructor_count": native_result.testsRun, "constructor_report_sha256": sha(constructor_raw),
               "oracle_controls_sha256": sha(controls_raw)}
    qualification.parent.mkdir(parents=True, exist_ok=True)
    with qualification.open("x") as out:
        out.write(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    return receipt


def process_identity(root, head, source):
    doc = load_json(read_file(root, "oracle-identity.json", 65536))
    fields = ("source_git_head", "semantics", "snapshot_sha256", "original_sources",
              "corrected_executor_sha256", "reader_map_updates", "rustc_and_cargo_pin",
              "cli_sha256", "adapter_sha256", "dependency_sha256", "oracle_baseline", "current_sources")
    need(doc["test_only"] is True and doc["tracked_original_untouched"] is True, "oracle was not isolated")
    out = {key: doc[key] for key in fields}
    need(out["source_git_head"] == head and out["semantics"] == "reader-high-water-v1" and
         out["reader_map_updates"] == 4, "wrong actual corrected oracle")
    need(out["oracle_baseline"] == {"head": bench.ORACLE_BASELINE_HEAD, "tree": bench.ORACLE_BASELINE_TREE}
         and out["original_sources"] == bench.ORACLE_BASELINE_SOURCES
         and out["current_sources"] == {
        k.removeprefix("trillionnium/"): source[k] for k in ORACLE_INPUTS},
        "oracle source/lock mismatch")
    for key in ("snapshot_sha256", "corrected_executor_sha256", "cli_sha256", "adapter_sha256"):
        need(HEX64.fullmatch(out[key]), "invalid oracle executable/source hash")
    need(set(out["dependency_sha256"]) == {"clap", "sha2", "trnm_executor", "trnm_types"}
         and all(HEX64.fullmatch(x) for x in out["dependency_sha256"].values()), "invalid locked dependencies")
    return out


def fields(raw):
    lines = raw.splitlines()
    need(lines and lines[0] == b"bench_parallel_grouping", "invalid actual CLI report")
    pairs = [line.split(b"=", 1) for line in lines[1:]]
    result = dict(pairs)
    need(len(result) == len(pairs), "duplicate report key")
    return result


def normalized_profile(stdout):
    dynamic = {b"elapsed_ms"} | {b"profile.report." + k for k in (
        b"capture_started_at_epoch", b"capture_started_at_iso", b"capture_stamp",
        b"capture_stamp_epoch", b"elapsed_ms", b"path", b"artifact_basename")}
    return [line for line in stdout.splitlines()
            if line.partition(b"=")[0] not in dynamic and line != STAMP.rstrip(b"\n")]


def persistence(stdout, file):
    suffix = (f"profile.report.output_line_count={file.count(bytes([10]))}\n"
              f"profile.report.output_bytes={len(file)}\n").encode()
    need(file == stdout + suffix, "actual profile byte/fixed-point mismatch")


def compare_streams(manifest, read):
    events = manifest["calls"]
    need([e["label"] for e in events] == list(CALLS), "missing, extra or reordered native calls")
    for event in events:
        label = event["label"]
        kind, magic = CALLS[label]
        request = read(f"raw/{label}.stdin.raw")
        stdout = read(f"raw/{label}.stdout.raw")
        need(set(event) == {"label", "source", "request_bytes", "request_sha256", "output_bytes",
             "output_sha256", "scratch_bytes", "status", "unaligned_pointer_residues"} and
             event["source"] == kind and event["status"] == 0 and
             event["unaligned_pointer_residues"] == [1, 3, 5] and
             type(event["scratch_bytes"]) is int and 0 <= event["scratch_bytes"] <= 16 << 20 and
             request.startswith(magic) and len(request) == event["request_bytes"] and sha(request) == event["request_sha256"]
             and stdout[:8] == bytes(8) and len(stdout[8:]) == event["output_bytes"]
             and sha(stdout[8:]) == event["output_sha256"] and read(f"raw/{label}.stderr.raw") == b"",
             f"bad actual native ABI response/request: {label}")
    cohorts, effects = manifest["cohorts"], manifest["processes"]
    need([tuple(row["input"]) for row in cohorts] == list(ROWS) and len(effects) == len(ROWS),
         "corrected cohort/standalone roster differs")
    clock = effects[0]
    need(set(clock) == {"count_exact", "over_bound_started_calls", "delayed_replay_wall_ns",
                         "timed_first_schedule_ms"} and clock["count_exact"] == [1, 3, 1001]
         and clock["over_bound_started_calls"] == 0
         and clock["delayed_replay_wall_ns"] - clock["timed_first_schedule_ms"] * 1_000_000 >= 190_000_000,
         "wrong actual replay clock scope")
    for i, (params, rec) in enumerate(zip(ROWS, cohorts, strict=True)):
        prefix = f"raw/cohort-{i}"
        rust = read(prefix + "-corrected-observer.stdout.raw").split()
        need(len(rust) == 4 and read(prefix + "-corrected-observer.stderr.raw") == b"", "bad actual Rust oracle")
        input_hex, group_hex = rust[1:3]
        need(set(rec) == {"label", "input", "group_count", "independent_accesses", "conflicts",
                         "members", "input_sha256", "group_sha256", "profile_sha256",
                         "native_schedule_invocations_in_replay"}
             and input_hex.decode() == rec["input_sha256"] and group_hex.decode() == rec["group_sha256"]
             and rec["label"] == f"cohort-{i}" and rec["members"] == params[1] and rec["conflicts"] == 0
             and rec["native_schedule_invocations_in_replay"] == 3, "wrong corrected cohort identity")
        rust_frame, rust_schedule = (bytes.fromhex(rust[j].decode("ascii")) for j in (0, 3))
        workload = read(prefix + "-workload.stdout.raw")
        scheduled = read(prefix + "-schedule.stdout.raw")
        need(workload[8:] == struct.pack("<Q", len(rust_frame)) + rust_frame + b"\xA5" * 19
             and scheduled[8:8 + len(rust_schedule)] == rust_schedule
             and read(prefix + "-schedule.stdin.raw") == rust_frame,
             "native workload/schedule do not match actual locked Rust bytes")
        for idx, hex_hash in enumerate((input_hex, group_hex)):
            need(read(prefix + f"-digest-{idx}.stdout.raw")[8:40] == bytes.fromhex(hex_hash.decode()),
                 "native digest differs from corrected Rust")
        for suffix, persisted in [("corrected-cli", "corrected-profile.raw")] + (
                [("native-profile", "native-profile.file.raw")] if i else []):
            stdout = read(f"{prefix}-{suffix}.stdout.raw")
            need(read(f"{prefix}-{suffix}.stderr.raw") == b"", "actual CLI error")
            actual = fields(stdout)
            need(actual[b"determinism.input_sha256"] == input_hex and actual[b"determinism.groups_sha256"] == group_hex
                 and actual[b"determinism.replay_match"] == b"true", "actual CLI identity/replay differs")
            file = read(f"{prefix}-{persisted}")
            persistence(stdout, file)
            native = suffix == "native-profile"
            need(native == (STAMP in stdout), "incorrect semantics marker")
            if not native:
                need(sha(file) == rec["profile_sha256"], "wrong original profile receipt")
            else:
                need(normalized_profile(stdout) == normalized_profile(read(prefix + "-corrected-cli.stdout.raw")),
                     "native profile differs outside independently timed display fields")
                effect = effects[i]
                need(set(effect) == {"label", "profile_and_replay", "native_wall_ns", "native_elapsed_ms",
                                     "native_realtime_epoch", "native_profile_sha256", "original_profile_sha256",
                                     "native_profile_basename", "workload_frame_bytes", "scheduler_scratch_required",
                                     "separate_profile_namespace"}, "wrong actual profile receipt fields")
                elapsed = int(actual[b"elapsed_ms"])
                need(effect["label"] == rec["label"] and effect["profile_and_replay"] is True
                     and effect["separate_profile_namespace"] is True
                     and 0 < elapsed == effect["native_elapsed_ms"] <= effect["native_wall_ns"] // 1_000_000 + 1
                     and int(actual[b"profile.report.capture_started_at_epoch"]) == effect["native_realtime_epoch"]
                     and actual[b"profile.report.artifact_basename"] == effect["native_profile_basename"].encode()
                     and effect["native_profile_basename"].startswith("executor-profile-summary-reader-high-water-v1-")
                     and sha(file) == effect["native_profile_sha256"] and sha(read(prefix + "-corrected-profile.raw"))
                     == effect["original_profile_sha256"], "wrong actual profile receipt")
    for label in (*REFUSED, "unbound-profile-refused-mixed", "unbound-profile-refused-hot-streak",
                  "corrected-count-over"):
        need(read(f"raw/{label}.stdout.raw") == b"" and
             read(f"raw/{label}.stderr.raw") == (OVER if label.endswith("-over") else OUTSIDE),
             "unexpected refusal stream")
    for work in ("mixed", "hot-streak"):
        need(read(f"raw/existing-{work}.stderr.raw") == OUTSIDE
             and read(f"raw/unbound-corrected-{work}.stderr.raw") == b""
             and STAMP in read(f"raw/unbound-corrected-{work}.stdout.raw"),
             "existing/unbound source gate changed")
    for label, count in COUNTS.items():
        need(read(f"raw/{label}.stderr.raw") == b"S" * count and STAMP in read(f"raw/{label}.stdout.raw"),
             "actual replay-call marker mismatch")


def verify_constructor(data, read):
    raw = read("raw/packed-constructor.json")
    controls_raw = read("raw/oracle-artifacts.json")
    need(sha(raw) == data["completion"]["constructor_report_sha256"] and
         sha(controls_raw) == data["completion"]["oracle_controls_sha256"],
         "packed constructor or oracle controls differ from actual completion")
    doc, controls = load_json(raw), load_json(controls_raw)
    expected_checks = {"original_small_whole_elf_byte_identical": True,
                       "maximum_decoded_extent_exact": True,
                       "canonical_extent_and_overflow_refusals": 19,
                       "canonical_encoder_bounds": True,
                       "source_alias_mode_and_extent_refusals": 6,
                       "current_nine_members_byte_identical": True,
                       "original_guard_actually_refused": True, "actual_native_help_exit": 0}
    need(doc["schema"] == "trnm.hia.bench-packed-construction-observations.v1"
         and doc["checks"] == expected_checks and len(doc["cases"]) == 30
         and doc["source_unchanged"] is True and doc["source_before"] == doc["source_after"]
         and set(doc["source_before"]) == set(packed.admit_inputs())
         and all(data["source_files"].get(name) == value["sha256"]
                 for name, value in doc["source_before"].items())
         and all(row["input_scratch_and_canaries_intact"] is True
                 and row["unaligned_pointer_residues"] == [1, 3, 5] for row in doc["cases"]),
         "incomplete native packed constructor observations")
    refused = {"empty", "short-header", "unknown-version", "zero-decoded", "decoded-over-limit",
               "decoded-u64-overflow", "missing-body", "truncated-escape", "zero-count", "literal-overrun",
               "zero-run-overrun", "noncanonical-one-plus-one", "noncanonical-254-plus-one",
               "trailing-byte", "truncated-frame", "encoded-over-limit", "output-capacity-0",
               "output-capacity-4656", "output-capacity-13103", "original-current-capacity-refused"}
    succeeded = {"old-small", "new-small", "current-nine-members"} | {
        "zero-length-" + str(n) for n in (1, 254, 255, 256, 510, 511, packed.DECODED_LIMIT)}
    cases = {row["name"]: row for row in doc["cases"]}
    need(len(cases) == len(doc["cases"]) and set(cases) == refused | succeeded,
         "duplicate or incomplete native constructor cases")
    for name, row in cases.items():
        need(row["provider"] == ("original" if name in {"old-small", "original-current-capacity-refused"}
                                  else "packed-v1") and row["refused"] == (name in refused)
             and (row["status"] == 0xfffffffe and row["output"] == {"bytes": 0, "sha256": sha(b"")}
                  if name in refused else
                  row["status"] == row["output"]["bytes"] and packed.PREFIX < row["status"] <= row["capacity"]),
             "native constructor status or output extent differs")
    image = read("raw/packed-native.elf")
    packed.inspect_executable(image)
    build = doc["current_build_receipt"]
    need(build["schema"] == "trnm.hia.bench-packed-main.build.v1" and build["status"] == "BUILD_PASS"
         and build["runtime_rust_or_python_fallback"] is False
         and build["packed_construction"]["decoder_runs_only_during_construction"] is True
         and set(build["source_inputs"]) == {*packed.COMPONENTS, packed.legacy.EMITTER,
                                             packed.EMITTER, packed.DIAGNOSTIC_SOURCE}
         and packed.byte_identity(image) == doc["current_native_elf"] == cases["current-nine-members"]["output"]
         and sha(image[176:packed.PREFIX]) == packed.ADAPTER_SHA256
         and packed.byte_identity(image[packed.PREFIX:]) == build["packed_construction"]["logical_payload"]
         and packed.byte_identity(packed.encode_payload(image[packed.PREFIX:])) == build["packed_construction"]["frame"]
         and cases["old-small"]["output"] == cases["new-small"]["output"]
         and b"Usage:" in read("raw/packed-native-help.stdout.raw")
         and read("raw/packed-native-help.stderr.raw") == b""
         and all(data["source_files"].get("hia/" + name) == value
                 for group in build["source_inputs"].values() for name, value in group.items()),
         "native retained machine bytes, adapter, entry, or source binding differ")
    need(controls["refusal_count"] == len(controls["refusals"]) == 44
         and controls["actual_artifacts_unchanged"] is True
         and len({row["label"] for row in controls["refusals"]}) == 44
         and all(row["outcome"] == "REFUSED" for row in controls["refusals"]),
         "incomplete actual Cargo domain/ownership controls")
    domains = controls["positive_domains"]
    need(set(domains) == {"target", "host", "host_proc_macro"}
         and set(domains["target"]) == {"sha2", "clap", "trnm_executor", "trnm_types"}
         and set(domains["host"]) == {"sha2"}
         and set(domains["host_proc_macro"]) == set(bench.ORACLE_HOST_MACROS),
         "actual Cargo artifact domains or complete package roster differ")
    cargo_root = Path(domains["target"]["sha2"]["path"]).parents[3]
    for domain, libraries in domains.items():
        parent = cargo_root / (bench.ORACLE_TARGET + "/debug/deps" if domain == "target" else "debug/deps")
        extension = ".so" if domain == "host_proc_macro" else ".rlib"
        for name, row in libraries.items():
            path = Path(row["path"])
            need(set(row) == {"path", "package_id", "features", "profile", "target", "bytes", "sha256"}
                 and path.is_absolute() and path.parent == parent and ".." not in path.parts
                 and re.fullmatch("lib" + re.escape(name) + "-[0-9a-f]{16}" + re.escape(extension), path.name)
                 and type(row["bytes"]) is int and 0 < row["bytes"] <= 128 << 20
                 and HEX64.fullmatch(row["sha256"]), "noncanonical Cargo artifact record")
            if domain == "target":
                need(data["oracle"]["dependency_sha256"][name] == row["sha256"],
                     "ordinary target library differs from actual corrected oracle")
            elif domain == "host_proc_macro":
                need(row["package_id"] == bench.ORACLE_HOST_MACROS[name]
                     and row["target"]["kind"] == row["target"]["crate_types"] == ["proc-macro"],
                     "unreviewed host procedural macro")
    need(domains["host"]["sha2"]["package_id"] == domains["target"]["sha2"]["package_id"]
         and domains["host"]["sha2"]["features"] == domains["target"]["sha2"]["features"],
         "host and target SHA-2 package/feature identities differ")


def verify(archive, head, tree, run, attempt, local=False, qualification=None):
    carrier = read_file(archive.parent, archive.name, MAX_PACKED)
    with zipfile.ZipFile(io.BytesIO(carrier)) as z:
        infos = z.infolist()
        expected = roster() | {"manifest.json"}
        need(len(infos) == len(expected) and {i.filename for i in infos} == expected, "unexpected ZIP roster")
        need(sum(i.file_size for i in infos) <= MAX_TOTAL and all(
            0 <= i.file_size <= MAX_MEMBER and i.compress_type == zipfile.ZIP_DEFLATED
            and i.create_system == 3 and (i.external_attr >> 16) & 0o170000 == stat.S_IFREG
            and not i.flag_bits & 1
            for i in infos), "unsafe ZIP member")
        data = load_json(z.read("manifest.json"))
        need(set(data) == {"schema", "head", "tree", "run_id", "attempt", "completion", "source_files",
             "oracle", "calls", "cohorts", "processes", "machine", "raw"} and data["schema"] == SCHEMA and
             [data[k] for k in ("head", "tree", "run_id", "attempt")] == [head, tree, run, attempt],
             "wrong exact-source archive identity")
        need(data["completion"]["kind"] == (scope(local)) and
             data["completion"]["methods"] == list(METHODS)
             and data["completion"]["constructor_methods"] == list(CONSTRUCTOR_METHODS)
             and HEX64.fullmatch(data["completion"]["sha256"]),
             "required test completion receipt missing")
        need(qualification is not None and data["completion"] == completion(
             qualification, head, run, attempt, local, tree, data["source_files"]),
             "missing or altered independent completion receipt")
        need(set(data["raw"]) == roster(), "raw index differs from allowed roster")
        need(set(data["source_files"]) == set(BOUND_INPUTS)
             and all(HEX64.fullmatch(x) for x in data["source_files"].values()), "missing source bindings")
        oracle = data["oracle"]
        need(set(oracle) == {"source_git_head", "semantics", "snapshot_sha256", "original_sources",
             "corrected_executor_sha256", "reader_map_updates", "rustc_and_cargo_pin", "cli_sha256",
             "adapter_sha256", "dependency_sha256", "oracle_baseline", "current_sources"}
             and oracle["source_git_head"] == head
             and oracle["reader_map_updates"] == 4 and oracle["semantics"] == "reader-high-water-v1"
             and oracle["oracle_baseline"] == {"head": bench.ORACLE_BASELINE_HEAD, "tree": bench.ORACLE_BASELINE_TREE}
             and oracle["original_sources"] == bench.ORACLE_BASELINE_SOURCES
             and oracle["current_sources"] == {k.removeprefix("trillionnium/"): data["source_files"][k] for k in ORACLE_INPUTS}
             and set(oracle["dependency_sha256"]) == {"clap", "sha2", "trnm_executor", "trnm_types"}
             and all(HEX64.fullmatch(x) for x in [oracle[k] for k in ("snapshot_sha256",
                 "corrected_executor_sha256", "cli_sha256", "adapter_sha256")] +
                 list(oracle["dependency_sha256"].values())), "wrong exact corrected oracle receipts")
        need(set(data["machine"]) == {name for name, _ in CALLS.values()} and all(
             set(v) == {"compiler_sha256", "artifact_sha256", "object_sha256", "compiler_wire_sha256"}
             and v["compiler_sha256"] == "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
             and all(HEX64.fullmatch(x) for x in v.values()) for v in data["machine"].values()),
             "wrong pinned native artifacts")
        for key, rec in data["raw"].items():
            raw = z.read(key)
            need(rec == {"bytes": len(raw), "sha256": sha(raw)}, "raw ZIP hash/extent differs: " + key)
        compare_streams(data, z.read)
        verify_constructor(data, z.read)
    return {"status": "PASS", "scope": data["completion"]["kind"], "head": head, "tree": tree,
            "run_id": run, "attempt": attempt, "native_calls": len(data["calls"]),
            "methods": len(METHODS), "raw_members": len(data["raw"])}


def collect(root, archive, head, run, attempt, local, qualification):
    actual, tree, source = checkout()
    need(head == actual and not archive.exists() and not archive.is_symlink(), "wrong checkout or existing archive")
    complete = completion(qualification, head, run, attempt, local, tree, source)
    oracle = process_identity(root, head, source)
    obs = load_json(read_file(root, "observations.json", 2 << 20))
    need(obs["test_only"] is True and not obs["legacy_vulnerable_runtime_replayed"] and
         not obs["unmarked_elf_default_admission_expanded"] and not obs["production_activation"],
         "wrong evidence scope")
    manifest = {"schema": SCHEMA, "head": head, "tree": tree, "run_id": run, "attempt": attempt,
                "completion": complete, "source_files": source, "oracle": oracle,
                "calls": obs["actual_native_calls"], "cohorts": obs["cohorts"],
                "processes": obs["explicit_corrected_elf"], "machine": {
                    source: {k: v[k] for k in ("compiler_sha256", "artifact_sha256", "object_sha256",
                                               "compiler_wire_sha256")}
                    for source, v in obs["native_machine"].items()}, "raw": {}}
    archive.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=archive.parent) as path:
        candidate = Path(path) / "carrier.zip"
        total = 0
        with zipfile.ZipFile(candidate, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=3) as z:
            def retain(name, raw):
                info = zipfile.ZipInfo(name)
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o600) << 16
                z.writestr(info, raw, compresslevel=3)
            for name in sorted(roster()):
                raw = read_file(root, name.removeprefix("raw/"))
                total += len(raw)
                need(total <= MAX_TOTAL, "raw allowlist exceeds bounded carrier")
                manifest["raw"][name] = {"bytes": len(raw), "sha256": sha(raw)}
                retain(name, raw)
            retain("manifest.json", json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode() + b"\n")
        receipt = verify(candidate, head, tree, run, attempt, local, qualification)
        candidate.replace(archive)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("run", "collect", "verify"))
    parser.add_argument("--archive", type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--tree")
    parser.add_argument("--run-id")
    parser.add_argument("--attempt", type=int)
    parser.add_argument("--capture", type=Path)
    parser.add_argument("--qualification", type=Path)
    parser.add_argument("--local-focused", action="store_true")
    args = parser.parse_args()
    need(HEX40.fullmatch(args.head) and (args.local_focused and args.run_id is None and args.attempt is None or
         not args.local_focused and re.fullmatch(r"[1-9][0-9]*", args.run_id or "") and
         type(args.attempt) is int and args.attempt > 0), "invalid command lineage")
    if args.action == "run":
        need(args.capture is not None and args.qualification is not None and args.archive is None
             and args.tree is None, "run needs fresh capture and receipt")
        result = execute_focused(args.capture, args.qualification, args.head, args.run_id,
                                 args.attempt, args.local_focused)
    elif args.action == "collect":
        need(args.archive is not None and args.capture is not None and args.qualification is not None and args.tree is None,
             "collection needs raw capture and actual execution report")
        result = collect(args.capture, args.archive, args.head, args.run_id, args.attempt,
                         args.local_focused, args.qualification)
    else:
        need(args.archive is not None and args.capture is None and args.qualification is not None
             and HEX40.fullmatch(args.tree or ""), "readback needs exact source tree and independent completion receipt")
        result = verify(args.archive, args.head, args.tree, args.run_id, args.attempt,
                        args.local_focused, args.qualification)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
