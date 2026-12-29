"""Qualify fifty Profile methods through four actual ordinary Bench CLI images."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import stat
import struct
import time
import traceback
from . import build as b, original_oracle as original, publish, qualify, qualify_ordinary
from hia.platform.executor_schedule_native_v1 import build as schedule_native
from hia.platform.executor_schedule_native_v1 import publish as schedule_publish

OWN = b.PREFIX + "qualify_bench.py"
LOADED = Path(__file__).read_bytes()
BENCH = "trillionnium/crates/trnm-bench/"
WORKLOADS = ("classic", "mixed", "hot-streak")
STRATEGIES = ("original", "footprint-desc", "write-first", "write-last",
              "hot-bucket-interleave", "auto-adaptive", "aggressive-greedy")
CONFIGURATIONS = (("default", False, False), ("profile-only", True, False),
                  ("schedule-only", False, True), ("both", True, True))
PAIRINGS = (("default", "profile-only"), ("schedule-only", "both"))
SIZES = ((0, 0, 0, 0), (1, 1, 1, 1), (97, 13, 3, 2))
BENCH_METHODS = ["conflict_checks_per_tx","conflict_hits_per_tx","candidate_groups_per_tx","reused_group_placements","reused_group_share","new_group_share","retry_pressure","retry_fallback_new_group_share","retry_fallback_share_of_new_groups","retry_fallback_share_of_retry_hits","retry_fallback_scan_share","candidate_groups_per_retry_hit","candidate_groups_per_reused_placement","retry_scan_reuse_rate","retry_reuse_salvage_rate","retry_scan_hit_rate","retry_scan_misses","retry_scan_miss_rate","retry_scan_misses_per_tx","retry_scan_misses_per_group","retry_scan_overhang_per_hit","retry_scan_overhang_per_reused_placement","retry_fallback_share_of_retry_misses","ww_retry_hit_rate","wr_retry_hit_rate","rw_retry_hit_rate","ww_retry_hits_per_tx","wr_retry_hits_per_tx","rw_retry_hits_per_tx","ww_retry_share","wr_retry_share","rw_retry_share","dominant_retry_stage","dominant_retry_share","dominant_attributed_retry_share","dominant_retry_lead_hits","dominant_retry_lead_share","dominant_attributed_retry_lead_share","attributed_retry_hits","unattributed_retry_hits","unattributed_retry_share","retry_attribution_coverage","retry_stage_overlap_hits","retry_stage_overlap_share","retry_stage_overlap_share_of_attributed","singly_attributed_retry_hits","singly_attributed_retry_share","singly_attributed_retry_share_of_attributed","retry_stage_concentration","retry_stage_mix_entropy"]
DYNAMIC_FIELDS = {
    "elapsed_ms": "0", "profile.report.elapsed_ms": "0",
    "profile.report.capture_started_at_epoch": "0",
    "profile.report.capture_started_at_iso": "1970-01-01T00:00:00Z",
    "profile.report.capture_stamp": "0", "profile.report.capture_stamp_epoch": "0",
    "profile.report.artifact_basename": "executor-profile-summary-0.txt",
    "profile.report.path": "<RUN_BENCH>/executor-profile-summary-0.txt",
}

def case_roster():
    return [{"workload": workload, "strategy": strategy, "txs": n, "keys": keys,
             "read_fanout": reads, "write_every": writes, "determinism_repeats": 2}
            for workload in WORKLOADS for strategy in STRATEGIES
            for n, keys, reads, writes in SIZES]

def debug_name(value):
    return "".join(part[:1].upper() + part[1:] for part in value.split("-"))

def parse_output(raw):
    b.require(isinstance(raw, bytes) and 0 < len(raw) <= 65536
              and raw.endswith(b"\n") and b"\r" not in raw,
              "complete bounded LF Bench output required")
    lines = raw.decode("utf-8", errors="strict").splitlines()
    b.require(lines and lines[0] == "bench_parallel_grouping", "Bench report header differs")
    fields, order = {}, []
    for line in lines[1:]:
        key, separator, value = line.partition("=")
        b.require(separator == "=" and re.fullmatch(r"[a-z0-9_.]+", key)
                  and key not in fields, "duplicate or invalid Bench report field")
        fields[key] = value
        order.append(key)
    return fields, order

def unsigned(fields, key):
    value = fields.get(key)
    b.require(isinstance(value, str) and len(value) <= 39
              and re.fullmatch(r"0|[1-9][0-9]*", value),
              "canonical unsigned field required: " + key)
    number = int(value)
    b.require(number < 1 << 128, "unsigned field out of range: " + key)
    return number

def persisted_fixed_point(stdout):
    count, size = 0, 0
    for _ in range(16):
        raw = (stdout + f"profile.report.output_line_count={count}\n".encode()
               + f"profile.report.output_bytes={size}\n".encode())
        following = (len(raw.splitlines()), len(raw))
        if following == (count, size):
            return raw
        count, size = following
    raise ValueError("Bench persisted count fixed point did not converge")

def validate_run(stdout, persisted, case, output_dir, started_epoch, finished_epoch,
                 elapsed_upper_ms):
    fields, order = parse_output(stdout)
    disk, disk_order = parse_output(persisted)
    b.require(set(disk) == set(fields) | {"profile.report.output_line_count",
                                        "profile.report.output_bytes"},
              "persisted report field roster differs")
    b.require(disk_order == order + ["profile.report.output_line_count",
                                    "profile.report.output_bytes"],
              "persisted report field order differs")
    b.require(persisted == persisted_fixed_point(stdout),
              "persisted report is not exact stdout plus original self-describing metadata")
    b.require(unsigned(disk, "profile.report.output_line_count") == len(persisted.splitlines())
              and unsigned(disk, "profile.report.output_bytes") == len(persisted),
              "persisted report actual line or byte count differs")
    expected = {"workload": debug_name(case["workload"]),
                "strategy": debug_name(case["strategy"]),
                "txs": str(max(1, case["txs"])), "keys": str(max(1, case["keys"])),
                "read_fanout": str(max(1, case["read_fanout"])),
                "write_every": str(max(1, case["write_every"])),
                "persist_profile": "true",
                "determinism.repeats": str(case["determinism_repeats"]),
                "determinism.replay_match": "true"}
    expected.update({"profile.report." + key: expected[key] for key in
                     ("workload", "strategy", "txs", "keys", "read_fanout",
                      "write_every", "persist_profile")})
    expected.update({"profile.tx_count": expected["txs"],
                     "profile.grouped_count": expected["txs"], "grouped": expected["txs"],
                     "profile.report.ungrouped_count": "0",
                     "profile.report.grouping_complete": "true",
                     "profile.report.coverage_ratio": "1.0000",
                     "profile.report.capture_stamp_family": "epoch"})
    for key, value in expected.items():
        b.require(fields.get(key) == value, "Bench CLI echo or coverage differs: " + key)
    groups = unsigned(fields, "groups")
    b.require(0 < groups <= max(1, case["txs"])
              and unsigned(fields, "profile.group_count") == groups,
              "Bench ordinary grouping counts differ")
    for key in ("determinism.input_sha256", "determinism.groups_sha256"):
        b.require(re.fullmatch(r"[0-9a-f]{64}", fields.get(key, "")),
                  "canonical determinism digest required")
    b.require("profile.report.persist_error" not in fields,
              "actual Bench persistence reported an error")
    epoch = unsigned(fields, "profile.report.capture_started_at_epoch")
    b.require(type(started_epoch) is int and type(finished_epoch) is int
              and started_epoch <= epoch <= finished_epoch,
              "capture timestamp outside actual command interval")
    iso = datetime.fromtimestamp(epoch, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    b.require(fields.get("profile.report.capture_started_at_iso") == iso,
              "capture timestamp and UTC civil text differ")
    for key in ("profile.report.capture_stamp", "profile.report.capture_stamp_epoch"):
        b.require(fields.get(key) == str(epoch), "capture epoch aliases differ")
    elapsed = unsigned(fields, "elapsed_ms")
    b.require(unsigned(fields, "profile.report.elapsed_ms") == elapsed
              and type(elapsed_upper_ms) is int and elapsed <= elapsed_upper_ms,
              "elapsed fields disagree or exceed actual command interval")
    basename = f"executor-profile-summary-{epoch}.txt"
    expected_path = Path(output_dir) / basename
    b.require(Path(output_dir).is_absolute()
              and fields.get("profile.report.artifact_basename") == basename
              and fields.get("profile.report.path") == str(expected_path),
              "actual report basename or owned canonical path differs")
    b.require(set(DYNAMIC_FIELDS) <= set(fields), "required dynamic report field absent")
    normalized = ("bench_parallel_grouping\n" + "".join(
        key + "=" + DYNAMIC_FIELDS.get(key, fields[key]) + "\n" for key in order)).encode()
    normalized_disk = persisted_fixed_point(normalized)
    return normalized, normalized_disk, {
        "actual_epoch": epoch, "actual_iso": iso, "actual_elapsed_ms": elapsed,
        "actual_path": str(expected_path),
        "actual_output_line_count": unsigned(disk, "profile.report.output_line_count"),
        "actual_output_bytes": unsigned(disk, "profile.report.output_bytes"),
        "normalized_fields": sorted(DYNAMIC_FIELDS),
        "normalized_derived_byte_count_recomputed_from_full_validated_text": True,
        "all_remaining_fields_preserved_byte_exact": True,
    }

def source_names():
    names = (set(publish.source_names()) | set(qualify.source_names())
             | set(schedule_publish.source_names()) | set(publish.OUTPUTS)
             | set(schedule_publish.OUTPUTS) | {OWN, b.PREFIX + "qualify_ordinary.py"})
    folder = b.ROOT / BENCH
    names.update((BENCH + "Cargo.toml", BENCH + "README.md"))
    for path in folder.rglob("*"):
        if path.is_file() and (path.suffix == ".rs" or "native" in path.relative_to(folder).parts):
            names.add(path.relative_to(b.ROOT).as_posix())
    return tuple(sorted(names))

def inspect_cargo_image(path, target, retained, profile_text, schedule_text,
                        with_profile, with_schedule, command, label):
    cargo_before = original.cargo_identity(path, target)
    raw = Path(path).read_bytes()
    b.require(b.identity(raw) == {key: cargo_before[key] for key in ("bytes", "sha256")}
              and original.cargo_identity(path, target) == cargo_before,
              "actual Cargo image changed during retention")
    with retained.open("xb") as stream:
        stream.write(raw)
    retained.chmod(cargo_before["mode"])
    b.require(b.read_file(retained) == raw, "retained complete Cargo image differs")
    b.require(raw[:7] == b"\x7fELF\x02\x01\x01" and len(raw) >= 64,
              "actual ordinary x86-64 ELF required")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    b.require(head[1:4] == (3, 62, 1) and head[9] == 56 and head[10] > 0,
              "actual ordinary PIE headers required")
    stacks = []
    for index in range(head[10]):
        at = head[5] + 56 * index
        b.require(at + 56 <= len(raw), "ordinary program header outside complete image")
        kind, flags, _, _, _, _, _, _ = struct.unpack_from("<II6Q", raw, at)
        b.require(not (kind == 1 and flags & 3 == 3), "ordinary writable executable mapping")
        if kind == 0x6474E551:
            stacks.append(flags)
    b.require(len(stacks) == 1 and not stacks[0] & 1, "ordinary NX stack required")
    symbols = command("all-symbols-" + label,
                      ["nm", "-S", "--defined-only", retained]).decode()
    for text, symbol, selected in ((profile_text, b.SYMBOL, with_profile),
                                  (schedule_text, schedule_native.SYMBOL, with_schedule)):
        occurrences = len(re.findall(r"(?m)^[0-9a-f]+ [0-9a-f]+ T " + symbol + r"$", symbols))
        b.require(raw.count(text) == int(selected) and occurrences == int(selected),
                  "actual selected or absent native body differs: " + symbol)
    row = {"actual_cargo_image": cargo_before,
           "retained_complete_image": {"path": str(retained), **b.identity(raw)},
           "retained_copy_claimed_same_inode": False, "actual_program_headers_checked": True}
    if with_profile:
        row["profile"] = qualify.inspect_consumer(retained, profile_text, command, label)
    if with_schedule:
        row["scheduler"] = qualify_ordinary.inspect_schedule_image(
            retained, schedule_text, command, label)
    return row

def directory_identity(path):
    info = path.lstat()
    b.require(stat.S_ISDIR(info.st_mode) and path.resolve() == path,
              "canonical actual directory required")
    return (info.st_dev, info.st_ino, info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode))

def create_owned_bench_directory():
    run = b.ROOT / "trillionnium/run"
    bench = run / "bench"
    b.require(not bench.exists() and not bench.is_symlink(),
              "Bench compile-time output must be initially absent in this actual integrated view")
    created_run = not run.exists()
    if created_run:
        b.require(not run.is_symlink(), "Bench run parent is linked")
        run.mkdir(mode=0o755)
        run.chmod(0o755)
    run_identity = directory_identity(run)
    bench.mkdir(mode=0o755)
    bench.chmod(0o755)
    return bench, directory_identity(bench), run, run_identity, created_run

def remove_owned_bench_directory(ownership):
    bench, bench_identity, run, run_identity, created_run = ownership
    b.require(directory_identity(bench) == bench_identity and not list(bench.iterdir()),
              "owned Bench output directory identity or emptiness changed")
    bench.rmdir()
    b.require(directory_identity(run) == run_identity, "Bench run parent identity changed")
    if created_run:
        b.require(not list(run.iterdir()), "owned Bench run parent gained unknown entries")
        run.rmdir()

def run(output):
    out = b.fresh_output(output)
    out.mkdir(parents=True)
    b.require(b.read_file(b.ROOT / OWN) == LOADED, "Bench qualifier is not the installed current source")
    publication = publish.verify_existing()
    scheduler = schedule_publish.verify_existing()
    names = source_names()
    before, modes = b.capture(b.ROOT, names), b.source_modes(b.ROOT, names)
    main = b.read_file(b.ROOT / BENCH / "src/main.rs").decode()
    main_body = main.split("fn main() {", 1)[1].split("\n/// Hash only canonical workload", 1)[0]
    calls = re.findall(r"profile\.([a-z0-9_]+)\(\)", main_body)
    b.require(calls == list(BENCH_METHODS), "actual Bench fifty public method call sites differ")
    env = dict(os.environ)
    for key in ("RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "TRNM_EXECUTOR_PROFILE", "TRNM_EXECUTOR_SCHEDULE_PROFILE",
                "TRNM_BENCH_PROFILE_EPOCH_TEXT_PROFILE"):
        b.require(not env.get(key), "unqualified inherited Bench option: " + key)
    env.update(PYTHONDONTWRITEBYTECODE="1", CARGO_TERM_COLOR="never", LC_ALL="C",
               CARGO_NET_OFFLINE="true", CARGO_BUILD_JOBS="2")
    b.require(Path(env.get("RUSTC", "")).is_file(), "explicit actual Rust compiler required")
    report = {"schema": "trnm.executor-profile.ordinary-bench-qualification.v1",
              "status": "FAIL", "commands": [], "sources": before, "source_modes": modes,
              "publication": publication, "schedule_publication": scheduler, "cases": [],
              "images": {}, "pairings": [], "actual_method_sites": calls,
              "whole_chain_native": False, "production_activation": False,
              "other_libc_implementations_qualified": False}
    command = qualify.Commands(out, env, report)
    ownership = None
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"])
        command("rustc", [env["RUSTC"], "-vV"])
        math_environment = qualify.original_math_environment()
        report["original_math_environment"] = math_environment
        profile_archive = bytes.fromhex(b.read_file(
            b.ROOT / publish.NATIVE / publish.HEX).decode())
        profile_text = b.native_text(b.archive_member(profile_archive))
        schedule_archive = bytes.fromhex(schedule_native.read_file(
            b.ROOT / schedule_publish.NATIVE / schedule_publish.HEX).decode())
        schedule_text = schedule_native.native_text(schedule_native.archive_member(schedule_archive))
        (out / "images").mkdir()
        built = {}
        for label, with_profile, with_schedule in CONFIGURATIONS:
            target = out / ("cargo-" + label)
            selected = dict(env, CARGO_TARGET_DIR=str(target),
                            RUSTFLAGS="-C link-arg=-Wl,-z,relro,-z,now,-z,noexecstack")
            features = []
            if with_profile:
                selected["TRNM_EXECUTOR_PROFILE"] = "selfhost"
                features.append("trnm-executor/hia-profile-native")
            if with_schedule:
                selected["TRNM_EXECUTOR_SCHEDULE_PROFILE"] = "selfhost"
                features.append("trnm-executor/hia-schedule-native")
            argv = ["cargo", "build", "--locked", "--offline", "--manifest-path",
                    "trillionnium/Cargo.toml", "-p", "trnm-bench", "--bin", "trnm-bench",
                    "--message-format=json"]
            if features:
                argv += ["--features", ",".join(features)]
            raw = command("build-bench-" + label, argv, env=selected, timeout=900)
            messages = [json.loads(line) for line in raw.splitlines() if line.startswith(b"{")]
            artifacts = [value for value in messages
                         if value.get("reason") == "compiler-artifact" and value.get("executable")
                         and value.get("target", {}).get("name") == "trnm-bench"
                         and value.get("target", {}).get("kind") == ["bin"]
                         and value.get("profile", {}).get("test") is False]
            b.require(len(artifacts) == 1, "one actual ordinary Bench Cargo binary required")
            path = Path(artifacts[0]["executable"])
            image = inspect_cargo_image(path, target, out / "images" / ("trnm-bench-" + label),
                                       profile_text, schedule_text, with_profile, with_schedule,
                                       command, label)
            image["cargo_artifact"] = artifacts[0]
            image["selection"] = {"features": features,
                                  "TRNM_EXECUTOR_PROFILE": selected.get("TRNM_EXECUTOR_PROFILE"),
                                  "TRNM_EXECUTOR_SCHEDULE_PROFILE":
                                      selected.get("TRNM_EXECUTOR_SCHEDULE_PROFILE")}
            report["images"][label] = image
            built[label] = (path, target, selected)
        ownership = create_owned_bench_directory()
        output_dir = ownership[0]
        report["owned_output_directory"] = str(output_dir)
        report["output_initially_absent"] = True
        normalized = {}
        for label, _, _ in CONFIGURATIONS:
            path, target, selected = built[label]
            for index, case in enumerate(case_roster()):
                b.require(directory_identity(output_dir) == ownership[1]
                          and not list(output_dir.iterdir()), "owned Bench output is not empty")
                folder = out / "cases" / label / f"{index:03d}"
                folder.mkdir(parents=True)
                row = {"configuration": label, "index": index, "input": case, "status": "FAIL"}
                report["cases"].append(row)
                argv = [path, "--profile", "--workload", case["workload"], "--strategy",
                        case["strategy"], "--txs", str(case["txs"]), "--keys", str(case["keys"]),
                        "--read-fanout", str(case["read_fanout"]), "--write-every",
                        str(case["write_every"]), "--determinism-repeats",
                        str(case["determinism_repeats"])]
                started_epoch, started_ns = time.time_ns() // 1_000_000_000, time.monotonic_ns()
                stdout = command(f"bench-{label}-{index:03d}", argv, env=selected, timeout=60)
                finished_ns, finished_epoch = time.monotonic_ns(), time.time_ns() // 1_000_000_000
                b.require(report["commands"][-1]["stderr"] == b.identity(b""),
                          "ordinary successful Bench stderr must be empty")
                fields, _ = parse_output(stdout)
                epoch = unsigned(fields, "profile.report.capture_started_at_epoch")
                artifact = output_dir / f"executor-profile-summary-{epoch}.txt"
                b.require(sorted(output_dir.iterdir()) == [artifact],
                          "owned Bench output contains unexpected files")
                file_before = b.file_state(artifact.lstat())
                persisted = b.read_file(artifact)
                with (folder / "persisted.txt").open("xb") as stream:
                    stream.write(persisted)
                row["stdout"] = b.identity(stdout)
                row["persisted"] = {"path": str(folder / "persisted.txt"), **b.identity(persisted)}
                norm_stdout, norm_disk, validation = validate_run(
                    stdout, persisted, case, output_dir, started_epoch, finished_epoch,
                    (finished_ns - started_ns + 999_999) // 1_000_000)
                for name, value in (("stdout.normalized", norm_stdout),
                                    ("persisted.normalized", norm_disk)):
                    with (folder / name).open("xb") as stream:
                        stream.write(value)
                normalized[(label, index)] = (norm_stdout, norm_disk)
                row.update(status="PASS", validation=validation,
                           normalized_stdout=b.identity(norm_stdout),
                           normalized_persisted=b.identity(norm_disk))
                b.require(b.file_state(artifact.lstat()) == file_before
                          and b.read_file(artifact) == persisted,
                          "owned report changed before finite cleanup")
                artifact.unlink()
                b.require(directory_identity(output_dir) == ownership[1]
                          and not list(output_dir.iterdir()), "owned report cleanup differs")
            b.require(original.cargo_identity(path, target)
                      == report["images"][label]["actual_cargo_image"],
                      "actual Bench Cargo image changed across its CLI calls")
        differences = []
        for left, right in PAIRINGS:
            for index in range(len(case_roster())):
                equal = normalized[(left, index)] == normalized[(right, index)]
                report["pairings"].append({"left": left, "right": right,
                                          "case": index, "exact": equal})
                if not equal:
                    differences.append({"left": left, "right": right, "case": index})
        report["differences"] = differences
        b.require(not differences, "actual Bench Profile feature pair differs; retain all raw outputs")
        b.require(publish.verify_existing() == publication
                  and schedule_publish.verify_existing() == scheduler,
                  "Bench source-bound native publication changed")
        b.require(qualify.original_math_environment() == math_environment,
                  "Bench original math environment changed")
        remove_owned_bench_directory(ownership)
        ownership = None
        report.update(status="ORDINARY_BENCH_PROFILE_FOUR_IMAGES_252_CLI_CALLS_EXACT_PASS",
                      actual_configurations=4, actual_cli_calls=252,
                      actual_direct_profile_method_calls=12600,
                      actual_native_direct_profile_method_calls=6300,
                      actual_exact_pair_comparisons=126, owned_reports_retained_then_cleaned=True,
                      scheduler_only_compared_with_co_selected_only=True)
        return report
    except BaseException:
        report["error"] = traceback.format_exc()
        if ownership is not None:
            report["failed_owned_output_retained"] = str(ownership[0])
        raise
    finally:
        try:
            report["source_after_equal_before"] = b.capture(b.ROOT, names) == before
            report["source_modes_after_equal_before"] = b.source_modes(b.ROOT, names) == modes
        except BaseException:
            report["source_after_equal_before"] = False
            report["source_modes_after_equal_before"] = False
            report["source_interval_error"] = traceback.format_exc()
        intact = report["source_after_equal_before"] and report["source_modes_after_equal_before"]
        if not intact:
            report["status"] = "FAIL"
        (out / "result.json").write_bytes(b.encoded(report))
        b.require(intact, "complete finite Bench qualification source interval changed")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    result = run(parser.parse_args().output)
    print(json.dumps({key: result[key] for key in (
        "status", "actual_configurations", "actual_cli_calls",
        "actual_direct_profile_method_calls", "actual_exact_pair_comparisons")}))
