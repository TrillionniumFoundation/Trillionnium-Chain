"""Execute the static C/Rust ABI against the unchanged 350b Rust executor."""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import signal
import struct
import subprocess
import time
import tomllib

from hia.platform.executor_schedule_native_v1 import build as native, publish
from hia.tests import test_executor_schedule as model
from hia.tools import qualify_executor_original as original

ROOT = Path(__file__).resolve().parents[3]
require = native.require
HISTORICAL_SOURCES = (
    "trillionnium/crates/trnm-executor/src/lib.rs",
    "trillionnium/crates/trnm-executor/Cargo.toml",
    "trillionnium/crates/trnm-types/src/lib.rs",
    "trillionnium/crates/trnm-types/Cargo.toml",
    "trillionnium/Cargo.toml", "trillionnium/Cargo.lock",
)


def historical_view(destination):
    """Read the real Cargo build closure without fetching unrelated native archives."""
    publish.historical_owner()
    destination.mkdir()
    env = os.environ.copy()
    env.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    commands = []

    def git(arguments, data=None):
        argv = ["git", "--no-replace-objects", *arguments]
        start = time.monotonic()
        result = subprocess.run(argv, cwd=ROOT, env=env, input=data,
                                capture_output=True, timeout=120)
        commands.append({"argv": argv, "cwd": str(ROOT), "returncode": result.returncode,
                         "elapsed_seconds": time.monotonic() - start,
                         "lazy_fetch": False, "stdout": native.identity(result.stdout),
                         "stderr": result.stderr.decode(errors="replace")})
        (destination.parent / "historical-git-commands.json").write_bytes(native.encoded(commands))
        require(result.returncode == 0, "historical Git read failed: " + result.stderr.decode(errors="replace"))
        return result.stdout

    tree = {}
    for row in git(["ls-tree", "-rz", "--full-tree", publish.HISTORY, "--",
                    "trillionnium", "rust-toolchain.toml", ".cargo"]).split(b"\0"):
        if not row:
            continue
        header, raw_name = row.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = native.relative(raw_name.decode("utf-8"))
        require(name not in tree, "duplicate historical Git path")
        tree[name] = {"mode": mode, "kind": kind, "git_blob": oid}

    def blobs(names):
        names = sorted(set(names))
        for name in names:
            require(name in tree and tree[name]["kind"] == "blob"
                    and tree[name]["mode"] in ("100644", "100755"),
                    "historical source absent, linked, or special: " + name)
        request = "".join(tree[name]["git_blob"] + "\n" for name in names).encode("ascii")
        checks = git(["cat-file", "--batch-check"], request).splitlines()
        require(len(checks) == len(names), "historical object availability response differs")
        sizes = []
        for name, row in zip(names, checks):
            fields = row.decode("ascii").split()
            require(len(fields) == 3 and fields[0] == tree[name]["git_blob"]
                    and fields[1] == "blob" and fields[2].isdigit(),
                    "required historical Git object unavailable locally: " + name)
            sizes.append(int(fields[2]))
        require(sum(sizes) <= 128 << 20, "historical Cargo source closure exceeds bounded reader")
        raw = git(["cat-file", "--batch"], request)
        position, result = 0, {}
        for name, size in zip(names, sizes):
            header = (tree[name]["git_blob"] + " blob " + str(size) + "\n").encode("ascii")
            require(raw[position:position + len(header)] == header, "historical blob response differs")
            position += len(header)
            value = raw[position:position + size]
            position += size
            require(len(value) == size and raw[position:position + 1] == b"\n", "truncated historical blob")
            position += 1
            actual = hashlib.sha1(b"blob " + str(size).encode("ascii") + b"\0" + value).hexdigest()
            require(actual == tree[name]["git_blob"], "historical Git object identity differs: " + name)
            result[name] = value
        require(position == len(raw), "trailing historical Git object data")
        return result

    workspace_name = "trillionnium/Cargo.toml"
    workspace_raw = blobs([workspace_name])[workspace_name]
    workspace = tomllib.loads(workspace_raw.decode("utf-8"))["workspace"]
    members = ["trillionnium/" + native.relative(member) for member in workspace["members"]]
    require(len(members) == len(set(members)) == 30, "historical workspace member roster differs")
    manifests = blobs([member + "/Cargo.toml" for member in members])
    selected = set(manifests) | set(HISTORICAL_SOURCES) | {"rust-toolchain.toml"}
    complete = ("trillionnium/crates/trnm-executor/", "trillionnium/crates/trnm-types/")
    selected.update(name for name in tree if name.startswith(complete)
                    or name.startswith((".cargo/", "trillionnium/.cargo/")))
    for member in members:
        manifest = tomllib.loads(manifests[member + "/Cargo.toml"].decode("utf-8"))
        for relative in ("src/lib.rs", "src/main.rs", "build.rs"):
            name = member + "/" + relative
            if name in tree:
                selected.add(name)
        build_script = manifest.get("package", {}).get("build")
        if isinstance(build_script, str):
            selected.add(member + "/" + native.relative(build_script))
        for key in ("lib", "bin", "test", "example", "bench"):
            entries = manifest.get(key, [])
            if isinstance(entries, dict):
                entries = [entries]
            for entry in entries:
                if "path" in entry:
                    selected.add(member + "/" + native.relative(entry["path"]))
        for directory in ("src/bin/", "tests/", "examples/", "benches/"):
            prefix = member + "/" + directory
            for name in tree:
                if not name.startswith(prefix):
                    continue
                suffix = name[len(prefix):].split("/")
                if (len(suffix) == 1 and suffix[0].endswith(".rs")) or (len(suffix) == 2 and suffix[1] == "main.rs"):
                    selected.add(name)
    raw_sources = blobs(selected)
    observed, modes, git_blobs = {}, {}, {}
    for name, raw in raw_sources.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        mode = int(tree[name]["mode"], 8) & 0o777
        path.chmod(mode)
        require(native.read_file(path) == raw, "materialized historical Git bytes differ: " + name)
        observed[name] = native.identity(raw)
        modes[name] = format(mode, "04o")
        git_blobs[name] = tree[name]["git_blob"]
    identities = {name: observed[name] for name in HISTORICAL_SOURCES}
    require(identities[publish.ORIGINAL_OWNER] == {"bytes": 260802, "sha256": publish.ORIGINAL_SHA256},
            "historical executor body differs")
    return {"commit": publish.HISTORY, "tree": publish.HISTORY_TREE, "six_original_blobs": identities,
            "materialized_files": len(observed), "materialized_source_map": observed,
            "materialized_modes": modes, "materialized_git_blobs": git_blobs,
            "workspace_members": members, "complete_dependency_crates": list(complete),
            "workspace_manifest_or_dependencies_modified": False, "lazy_fetch": False,
            "git_commands": commands,
            "old_six_pin_epoch_claimed": False, "original_executor_body_modified": False}


def valid_row(row, ordinal):
    items, strategy, config, operation = row
    out, scratch = model.sizes(items, operation)
    try:
        model.domains(items)
        expected, status = model.schedule_reference(items, strategy, config, True, operation), 0
    except ValueError:
        expected, status = None, 5
    return {"raw": model.frame(items, strategy, config, operation), "output": out + 19,
            "scratch": scratch + 23, "used": scratch, "status": status, "expected": expected,
            "count": len(items), "operation": operation, "strategy": strategy,
            "residues": [ordinal % 8, (ordinal * 3 + 1) % 8, (ordinal * 5 + 2) % 8],
            "class": "original-comparison", "original_row": row}


def corpus():
    originals = original.corpus()
    for strategy in range(7):
        originals.append(([], strategy, model.Config(), 0))
    large = [model.tx(i, writes=[i % 17], payload=b"QIDX" + struct.pack("<Q", i) + b"\xff")
             for i in range(8192)]
    originals.append((large, 0, model.Config(), 0))
    rows = [valid_row(row, i) for i, row in enumerate(originals)]
    rows[-1]["class"] = "large-arena-original-comparison"
    rows[-1]["residues"] = [1, 3, 5]
    good_items = [model.tx(1, [0], [1], b"opaque")]
    good = model.frame(good_items); output, scratch = model.sizes(good_items)
    malformed = [(good[:length], 1) for length in (0, 7, 127, 128, 159, len(good) - 1)]
    malformed += [(b"badmagic" + good[8:], 2), (good + b"x", 1)]
    def alter(offset, value):
        raw = bytearray(good); struct.pack_into("<Q", raw, offset, value); return bytes(raw)
    for offset, value in [(8, 3), (16, 7), (32, 8), (40, 3), (40, 65), (48, 63),
                          (48, 4097), (56, 63), (56, 2049), (64, 4097), (112, 1), (120, 1),
                          (80, model.float_bits(-1.)), (88, 0x7ff0000000000000),
                          (96, 0x7ff8000000000000), (104, model.float_bits(1.) + 1)]:
        malformed.append((alter(offset, value), 3))
    for offset in (24, 136, 144, 152):
        malformed.append((alter(offset, model.U64), 1))
    malformed.append((model.frame(good_items, operation=1), 3))
    for raw, status in malformed:
        rows.append({"raw": raw, "output": output, "scratch": scratch, "used": scratch,
                     "status": status, "expected": None, "residues": [1, 3, 5], "class": "malformed-refusal"})
    for out, arena in [(0, scratch), (output - 1, scratch), (output, 0), (output, scratch - 1)]:
        rows.append({"raw": good, "output": out, "scratch": arena, "used": scratch,
                     "status": 100, "expected": None, "residues": [1, 3, 5], "class": "capacity-refusal"})
    large_row = rows[len(originals) - 1]
    rows.append({**large_row, "scratch": large_row["used"] - 1, "status": 100,
                 "expected": None, "class": "large-arena-capacity-refusal"})
    for items, corrupt in [(model.original_counterexample(), False), ([], True), ([], False)]:
        row = valid_row((items, 0, model.Config(), 0), 0)
        row.update({"residues": [1, 3, 5], "class": "reused-arena"})
        if corrupt:
            row.update(raw=b"badmagic" + row["raw"][8:], status=2, expected=None)
        rows.append(row)
    return originals, rows


def protocol(rows):
    maxima = [max(len(row["raw"]) for row in rows), max(row["output"] for row in rows),
              max(row["scratch"] for row in rows)]
    require(max(maxima) <= 8 << 20 and 0 < len(rows) <= 16384, "qualification transport budget differs")
    parts = [b"EXABI001", struct.pack("<4Q", len(rows), *maxima)]
    for row in rows:
        parts += [struct.pack("<7Q", len(row["raw"]), row["output"], row["scratch"], row["used"],
                              *row["residues"]), row["raw"]]
    return b"".join(parts)


def decode_results(raw, rows):
    require(raw[:8] == b"EXRES001" and len(raw) >= 16, "native consumer response header differs")
    require(struct.unpack_from("<Q", raw, 8)[0] == len(rows), "native consumer response count differs")
    position, results = 16, []
    for row in rows:
        require(position + 40 <= len(raw), "truncated native consumer response")
        status, flags, size, *addresses = struct.unpack_from("<II4Q", raw, position)
        position += 40
        require(size == row["output"] and position + size <= len(raw), "native output extent differs")
        output = raw[position:position + size]; position += size
        require(status == row["status"] and flags & 0xef == 0xef,
                "native status or borrowed-span integrity differs")
        require([address % 8 for address in addresses] == row["residues"], "actual native pointer alignment differs")
        if status:
            require(output == b"\xa7" * size, "native rejection changed output")
            if status != 5:
                require(flags & 0x10, "preparation-free refusal changed scratch")
            observed, used = None, 0
        else:
            observed, used = model.decoded_output(output, row["count"], row["operation"])
            require(observed == row["expected"], "native result differs from independent repaired model")
            require(output[used:] == b"\xa7" * (size - used), "native success changed output tail")
            if row["operation"] == 0:
                items = row["original_row"][0]
                require(not model.graph_violations(items, observed["groups"]), "native scheduler emitted a conflicting group")
                require(sorted(index for group in observed["groups"] for index in group) == list(range(len(items))),
                        "native scheduler lost or duplicated a transaction")
        results.append({"status": status, "flags": flags, "addresses": addresses,
                        "output": native.identity(output), "written": used, "observed": observed})
    require(position == len(raw), "trailing native consumer response")
    return results


def compare_original(rows, native_rows, original_raw):
    answers = original.read_original_output(original_raw, len(rows))
    observations, differences = [], []
    for index, (row, actual, old) in enumerate(zip(rows, native_rows, answers)):
        items, strategy, config, operation = row["original_row"]
        status, payload = old
        record = {"case": index, "input": native.identity(row["raw"]), "operation": operation,
                  "strategy": strategy, "native_status": actual["status"], "original_status": status,
                  "original_output": native.identity(payload), "native_output": actual["output"]}
        if row["status"] == 5:
            require(status == 1, "original version-skew panic classification differs")
            record["classification"] = "ORIGINAL_PANIC_NATIVE_TYPED_VERSION_REFUSAL"
        else:
            require(status == 0, "unchanged original failed a valid input")
            observed_old, size = model.decoded_output(payload, len(items), operation)
            require(size == len(payload), "original result has a trailing payload")
            require(observed_old == model.schedule_reference(items, strategy, config, False, operation),
                    "unchanged original disagrees with independent legacy model")
            if observed_old == actual["observed"]:
                record["classification"] = "EXACT_ORIGINAL_RESULT"
            else:
                require(operation == 0, "unexpected difference outside the reader high-water correction")
                record["classification"] = "EXPLICIT_READER_HIGH_WATER_REPAIR"
                differences.append({"case": index, "input_sha256": record["input"]["sha256"],
                                    "strategy": strategy, "config": config.words(), "original": observed_old,
                                    "native": actual["observed"],
                                    "original_conflicts": model.graph_violations(items, observed_old["groups"])})
        observations.append(record)
    require(differences, "reader high-water regression corpus was not exercised")
    return observations, differences


def environment():
    env = os.environ.copy()
    for name in list(env):
        if name.startswith(("CARGO_PROFILE_", "CARGO_FEATURE_", "TRNM_EXECUTOR_")) or name in {
                "RUSTFLAGS", "CARGO_ENCODED_RUSTFLAGS", "RUSTC_WRAPPER", "RUSTC_WORKSPACE_WRAPPER",
                "CARGO_BUILD_TARGET", "CARGO_TARGET_DIR"}:
            env.pop(name, None)
    env.update(PYTHONDONTWRITEBYTECODE="1", RUST_TEST_THREADS="1", CARGO_BUILD_JOBS="2")
    return env


def executable_text(raw):
    require(len(raw) >= 64 and raw[:7] == b"\x7fELF\x02\x01\x01", "consumer ELF target differs")
    head = struct.unpack_from("<16sHHIQQQIHHHHHH", raw)
    require(head[1] in (2, 3) and head[2] == 62 and head[11] == 64, "consumer is not an x86-64 ELF")
    offset, count, names = head[6], head[12], head[13]
    require(0 < count <= 4096 and names < count and offset + 64 * count <= len(raw), "consumer ELF sections differ")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + 64 * i) for i in range(count)]
    strings = sections[names]
    names_raw = raw[strings[4]:strings[4] + strings[5]]
    matches = []
    for row in sections:
        require(row[0] < len(names_raw) and b"\0" in names_raw[row[0]:], "consumer ELF names differ")
        name = names_raw[row[0]:names_raw.index(0, row[0])]
        if name == b".text":
            require(row[1:3] == (1, 6) and row[4] + row[5] <= len(raw), "consumer text extent differs")
            matches.append(raw[row[4]:row[4] + row[5]])
    require(len(matches) == 1, "one consumer executable text section required")
    return matches[0]


def run(output, *, skip_ordinary=False, bench=False):
    out = native.fresh_output(output, ROOT)
    before = publish.verify_existing()
    require(platform.system() == "Linux" and platform.machine() == "x86_64", "Linux x86-64 qualification required")
    out.mkdir(parents=True)
    env = environment(); env["PYTHONPATH"] = str(ROOT)
    report = {"schema": "trnm.executor-schedule.native-qualification.v1", "status": "FAIL",
              "source_before": before, "commands": [], "started_monotonic": time.monotonic(),
              "ordinary_executor_execution_qualified": False, "ordinary_bench_execution_qualified": False,
              "whole_executor_crate_native": False, "whole_chain_native": False, "production_activation": False,
              "skip_ordinary": skip_ordinary, "bench_requested": bench}
    def save():
        (out / "report.json").write_bytes(native.encoded(report))
    def command(name, argv, *, data=None, extra=None, timeout=600, expected_error=None, cwd=ROOT):
        directory = out / name; directory.mkdir()
        current = env.copy(); current.update(extra or {})
        argv = list(map(str, argv)); started = time.monotonic()
        row = {"name": name, "argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "environment": {key: current[key] for key in (
                   "RUSTC", "RUSTUP_TOOLCHAIN", "PATH", "LD_LIBRARY_PATH", "CARGO_BUILD_JOBS",
                   "RUST_TEST_THREADS", "CARGO_TARGET_DIR", "TRNM_EXECUTOR_SCHEDULE_PROFILE",
                   "CARGO_FEATURE_HIA_SCHEDULE_NATIVE", "CARGO_MANIFEST_DIR", "OUT_DIR", "HOST", "TARGET") if key in current}}
        if data is not None:
            (directory / "stdin.raw").write_bytes(data); row["stdin"] = native.identity(data)
        process = subprocess.Popen(argv, cwd=cwd, env=current, stdin=subprocess.PIPE if data is not None else subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True)
        timed_out = False
        try:
            stdout, stderr = process.communicate(data, timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(process.pid, signal.SIGTERM)
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                stdout, stderr = process.communicate(timeout=10)
        if process.returncode:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
        row.update(returncode=process.returncode, timed_out=timed_out, elapsed_seconds=time.monotonic() - started)
        for stream, raw in (("stdout", stdout), ("stderr", stderr)):
            (directory / (stream + ".raw")).write_bytes(raw)
            row[stream] = native.identity(raw)
        report["commands"].append(row)
        row["passed"] = not timed_out and (process.returncode == 0 if expected_error is None else
                                            process.returncode != 0 and expected_error.encode() in stderr + stdout)
        save()

        require(row["passed"], name + " failed; see original stdout/stderr")
        return stdout
    try:
        command("preflight", ["bash", "scripts/project-preflight.sh", "--dev"], timeout=120)
        command("whitespace", ["git", "diff", "--check"], timeout=120)
        rustc = Path(env.get("RUSTC", shutil.which("rustc") or "")).absolute()
        version = command("rustc-version", [rustc, "--version", "--verbose"], timeout=30).decode()
        require("release: 1.95.0\n" in version and "host: x86_64-unknown-linux-gnu\n" in version,
                "pinned Rust 1.95.0 x86-64 required")
        env["RUSTC"] = str(rustc)
        sysroot = Path(command("rustc-sysroot", [rustc, "--print", "sysroot"], timeout=30).decode().strip())
        env["LD_LIBRARY_PATH"] = str((sysroot / "lib").resolve(strict=True))
        report["rust_compiler"] = {"path": str(rustc), "version": version, **native.identity(native.read_file(rustc))}
        command("publication-controls", [shutil.which("python3"), "-B", "-m", "unittest", "-v",
                                         "hia.tests.test_executor_schedule_native_publication"], timeout=240)
        archive = bytes.fromhex(native.read_file(ROOT / publish.NATIVE / publish.HEX).decode())
        native.inspect_archive(archive)
        library = out / native.ARCHIVE_NAME; library.write_bytes(archive)
        expected_text = native.native_text(native.archive_member(archive))
        consumers = {}
        for label, compiler, options in (("c", "cc", ["-std=c11"]), ("cpp", "c++", ["-std=c++17"])):
            executable = out / (label + "-consumer")
            command(label + "-compile", [compiler, *options, "-O2", "-Wall", "-Wextra", "-Werror",
                                          ROOT / native.PREFIX / "c_consumer.c", library, "-o", executable], timeout=120)
            consumers[label] = executable
        executable = out / "rust-consumer"
        command("rust-compile", [rustc, "--edition=2021", "-Dwarnings", "-C", "opt-level=2",
                                  "-C", "debug-assertions=yes", "-C", "overflow-checks=yes",
                                  ROOT / native.PREFIX / "rust_consumer.rs", "-L", "native=" + str(out),
                                  "-l", "static=trnm_executor_schedule_v1", "-o", executable], timeout=120)
        consumers["rust"] = executable
        report["consumer_binaries"] = {}
        for label, executable in consumers.items():
            raw = native.read_file(executable)
            require(executable_text(raw).count(expected_text) == 1, "actual consumer is missing the exact HIA machine code")
            report["consumer_binaries"][label] = {"path": str(executable), **native.identity(raw),
                                                  "linked_hia_text": native.identity(expected_text)}
        historical = out / "historical-source"
        report["historical_original"] = historical_view(historical); save()
        original_work = out / "original-build"; original_work.mkdir()
        script = ("import json,pathlib,sys; from hia.tools import qualify_executor_original as q; "
                  "e,a=q.compile_original(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]),sys.argv[3],sys.argv[4]); "
                  "print(json.dumps({'executable':str(e),'libraries':a},sort_keys=True))")
        compiled = command("original-compile", [shutil.which("python3"), "-B", "-c", script,
                                                historical, original_work, shutil.which("cargo"), rustc], timeout=900, cwd=historical)
        original_build = json.loads(compiled); report["original_build"] = original_build
        original_binary = Path(original_build["executable"])
        report["original_adapter"] = native.identity(native.read_file(original_binary))
        originals, rows = corpus()
        payload = protocol(rows); (out / "native-request.bin").write_bytes(payload)
        report["native_corpus"] = {"cases": len(rows), **native.identity(payload),
                                   "original_comparison_cases": len(originals),
                                   "operations": dict(Counter(row[3] for row in originals)),
                                   "strategies": dict(Counter(row[1] for row in originals)),
                                   "refusal_cases": sum(row["status"] != 0 for row in rows),
                                   "largest_scratch_bytes": max(row["scratch"] for row in rows)}
        original_request = b"".join(struct.pack("<Q", len(row["raw"])) + row["raw"] for row in rows[:len(originals)])
        original_output = command("original-execution", [original_binary], data=original_request, timeout=240)
        native_answers = {}
        for label in ("c", "rust"):
            response = command(label + "-execution", [consumers[label]], data=payload, timeout=240)
            answers = decode_results(response, rows); native_answers[label] = answers
            (out / (label + "-observations.json")).write_bytes(native.encoded(answers))
        require([(x["status"], x["output"], x["observed"]) for x in native_answers["c"]] ==
                [(x["status"], x["output"], x["observed"]) for x in native_answers["rust"]], "C/Rust ABI results differ")
        cpp_rows = rows[:7] + rows[-40:]
        cpp_response = command("cpp-execution", [consumers["cpp"]], data=protocol(cpp_rows), timeout=120)
        decode_results(cpp_response, cpp_rows)
        report["cpp_cases"] = len(cpp_rows)
        observations, differences = compare_original(rows[:len(originals)], native_answers["c"][:len(originals)], original_output)
        (out / "original-differential.json").write_bytes(native.encoded(observations))
        (out / "reader-high-water-differences.json").write_bytes(native.encoded(differences))
        report["classifications"] = dict(Counter(row["classification"] for row in observations))
        report["original_unsafe_group_cases"] = sum(bool(row["original_conflicts"]) for row in differences)
        report["native_abi_execution_qualified"] = True
        for name, pin in report["historical_original"]["materialized_source_map"].items():
            require(native.identity(native.read_file(historical / name)) == pin, "historical source changed during compilation")
        for label, executable in consumers.items():
            require(native.identity(native.read_file(executable)) == {key: report["consumer_binaries"][label][key]
                                                                      for key in ("bytes", "sha256")}, "consumer binary changed")
        loader_controls(out, env, rustc, command, report)
        if not skip_ordinary:
            ordinary_consumers(out, env, command, report, expected_text, bench)
        report["source_after"] = publish.verify_existing()
        require(report["source_after"] == before, "scheduler source/publication changed during qualification")
        report["status"] = "PASS_STATIC_ABI_WITH_EXPLICIT_READER_HIGH_WATER_REPAIR"
        return report
    except BaseException as error:
        report["error"] = repr(error)
        try:
            report["source_after"] = publish.verify_existing()
            report["source_interval_unchanged"] = report["source_after"] == before
        except BaseException as after_error:
            report["source_after_error"] = repr(after_error)
        raise
    finally:
        report["elapsed_seconds"] = time.monotonic() - report.pop("started_monotonic")
        save()


def loader_controls(out, env, rustc, command, report):
    """Run the real std-only ordinary build script against isolated file mutations."""
    executable = out / "ordinary-loader"
    command("loader-compile", [rustc, "--edition=2021", "-Dwarnings", "-C", "debug-assertions=yes",
                                "-C", "overflow-checks=yes", ROOT / publish.CRATE / "build.rs", "-o", executable], timeout=120)
    fixture = out / "loader-source"; fixture.mkdir()
    baseline = {}
    for name in (*publish.source_names(), *publish.OUTPUTS):
        raw = native.read_file(ROOT / name); path = fixture / name
        path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw); path.chmod(0o644)
        baseline[name] = raw
    base_env = {"HOST": "x86_64-unknown-linux-gnu", "TARGET": "x86_64-unknown-linux-gnu",
                "CARGO_MANIFEST_DIR": str(fixture / publish.CRATE),
                "CARGO_FEATURE_HIA_SCHEDULE_NATIVE": "1", "TRNM_EXECUTOR_SCHEDULE_PROFILE": "selfhost"}
    controls = []
    def case(name, error=None, *, changes=None, setup=None, remove=(), extra=None, poisoned=False):
        result_dir = out / (name + "-output"); result_dir.mkdir()
        current = {**base_env, "OUT_DIR": str(result_dir)}
        current.update(extra or {})
        for key in remove:
            current.pop(key, None)
        changes = changes or {}
        try:
            for key, raw in changes.items():
                (fixture / key).write_bytes(raw)
            if setup:
                setup()
            if poisoned:
                (result_dir / native.ARCHIVE_NAME).write_bytes(b"poison")
            command(name, [executable], extra=current, expected_error=error, timeout=60)
            product = result_dir / native.ARCHIVE_NAME
            if error is None:
                native.inspect_archive(native.read_file(product))
            elif poisoned:
                require(product.read_bytes() == b"poison", "loader refusal overwrote existing output")
            else:
                require(not product.exists(), "loader refusal created a native archive")
            controls.append({"name": name, "expected_error": error, "passed": True})
        finally:
            # This fixture is owned by this qualification, never the live source.
            for key, raw in baseline.items():
                path = fixture / key
                if path.is_symlink() or path.exists() and path.stat().st_nlink != 1:
                    path.unlink()
                if not path.exists() or path.read_bytes() != raw:
                    path.write_bytes(raw)
                path.chmod(0o644)
            (fixture / "extra-hardlink").unlink(missing_ok=True)
    case("loader-positive")
    case("loader-profile-without-feature", "M06_NATIVE_PROFILE_REQUIRES_FEATURE", remove=("CARGO_FEATURE_HIA_SCHEDULE_NATIVE",))
    case("loader-feature-without-profile", "M06_NATIVE_FEATURE_REQUIRES_SELFHOST", remove=("TRNM_EXECUTOR_SCHEDULE_PROFILE",))
    case("loader-direct-profile", "M06_NATIVE_FEATURE_REQUIRES_SELFHOST", extra={"TRNM_EXECUTOR_SCHEDULE_PROFILE": "direct"})
    case("loader-feature-value", "M06_NATIVE_FEATURE_VALUE", extra={"CARGO_FEATURE_HIA_SCHEDULE_NATIVE": "2"})
    case("loader-wrong-target", "M06_NATIVE_TARGET_PLATFORM", extra={"TARGET": "aarch64-unknown-linux-gnu"})
    case("loader-wrong-host", "M06_NATIVE_TARGET_PLATFORM", extra={"HOST": "aarch64-unknown-linux-gnu"})
    source = native.PREFIX + "abi.h"
    case("loader-source-change", "M06_NATIVE_SOURCE_MANIFEST", changes={source: baseline[source] + b"\n"})
    case("loader-source-missing", "M06_NATIVE_PATH_METADATA", setup=lambda: (fixture / source).unlink())
    def symlink():
        (fixture / source).unlink(); (fixture / source).symlink_to(ROOT / source)
    case("loader-source-symlink", "M06_NATIVE_LINKED_PATH", setup=symlink)
    case("loader-source-hardlink", "M06_NATIVE_HARDLINKED_SOURCE",
         setup=lambda: os.link(fixture / source, fixture / "extra-hardlink"))
    manifest, hex_name = publish.NATIVE + publish.MANIFEST, publish.NATIVE + publish.HEX
    case("loader-manifest-crlf", "M06_NATIVE_SOURCE_MANIFEST", changes={manifest: baseline[manifest].replace(b"\n", b"\r\n")})
    case("loader-hex-uppercase", "M06_NATIVE_NONCANONICAL_HEX", changes={hex_name: baseline[hex_name].upper()})
    case("loader-hex-trailing", "M06_NATIVE_SOURCE_EXTENT", changes={hex_name: baseline[hex_name] + b"\n"})
    changed = bytearray(bytes.fromhex(baseline[hex_name].decode())); changed[-1] ^= 1
    case("loader-archive-change", "M06_NATIVE_ARCHIVE_IDENTITY", changes={hex_name: changed.hex().encode()})
    changed_manifest = baseline[manifest].replace(native.ARCHIVE["sha256"].encode(), native.identity(changed)["sha256"].encode(), 1)
    case("loader-archive-manifest-self-consistent", "M06_NATIVE_SOURCE_MANIFEST",
         changes={hex_name: changed.hex().encode(), manifest: changed_manifest})
    case("loader-output-poison", "M06_NATIVE_EXISTING_OUTPUT", poisoned=True)
    case("loader-positive-after-controls")
    report["loader_controls"] = {"count": len(controls), "observations": controls,
                                  "compiled_script": native.identity(native.read_file(executable))}


def ordinary_consumers(out, env, command, report, expected_text, bench):
    workspace = ROOT / "trillionnium/Cargo.toml"
    target = out / "cargo-target"
    results = {}
    for label, selected in (("default", False), ("selected", True)):
        features = ["--features", "hia-schedule-native"] if selected else []
        extra = {"CARGO_TARGET_DIR": str(target)}
        if selected:
            extra["TRNM_EXECUTOR_SCHEDULE_PROFILE"] = "selfhost"
        args = ["cargo", "test", "--locked", "--manifest-path", workspace, "-p", "trnm-executor",
                "--all-targets", "--message-format=json", *features]
        stdout = command(label + "-executor-tests", args, extra=extra, timeout=1800)
        counts = [int(value) for value in re.findall(rb"test result: ok\. (\d+) passed;", stdout)]
        require(counts and sum(counts) > 0, "ordinary executor selected zero tests")
        results[label] = {"passed_tests": sum(counts), "test_binaries": []}
        if selected:
            for line in stdout.splitlines():
                if not line.startswith(b"{"):
                    continue
                event = json.loads(line)
                if (event.get("reason") == "compiler-artifact" and event.get("executable")
                        and event.get("target", {}).get("name") == "trnm_executor"):
                    path = Path(event["executable"])
                    require(path.resolve() == path and path.is_relative_to(target), "Cargo executable outside owned target")
                    raw = native.read_file(path)
                    require(executable_text(raw).count(expected_text) == 1, "ordinary executor did not link the exact HIA code")
                    results[label]["test_binaries"].append({"path": str(path), **native.identity(raw)})
            require(results[label]["test_binaries"], "ordinary selected executor binary was not observed")
        command(label + "-executor-clippy", ["cargo", "clippy", "--locked", "--manifest-path", workspace,
                                             "-p", "trnm-executor", "--all-targets", *features, "--", "-D", "warnings"],
                extra=extra, timeout=1800)
    report["ordinary_executor"] = results
    report["ordinary_executor_execution_qualified"] = True
    if bench:
        extra = {"CARGO_TARGET_DIR": str(target), "TRNM_EXECUTOR_SCHEDULE_PROFILE": "selfhost"}
        args = ["--locked", "--manifest-path", workspace, "-p", "trnm-bench", "--all-targets",
                "--features", "trnm-executor/hia-schedule-native"]
        stdout = command("selected-bench-tests", ["cargo", "test", *args], extra=extra, timeout=1800)
        counts = [int(value) for value in re.findall(rb"test result: ok\. (\d+) passed;", stdout)]
        require(counts and sum(counts) > 0, "ordinary Bench selected zero tests")
        command("selected-bench-clippy", ["cargo", "clippy", *args, "--", "-D", "warnings"], extra=extra, timeout=1800)
        report["ordinary_bench"] = {"passed_tests": sum(counts), "dependency_feature": "trnm-executor/hia-schedule-native"}
        report["ordinary_bench_execution_qualified"] = True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--skip-ordinary", action="store_true", help="ABI development only; no ordinary Cargo execution claim")
    parser.add_argument("--bench", action="store_true", help="also execute the ordinary Bench through the selected dependency feature")
    args = parser.parse_args()
    require(not (args.bench and args.skip_ordinary), "Bench requires the ordinary executor qualification")
    result = run(args.output, skip_ordinary=args.skip_ordinary, bench=args.bench)
    print(native.encoded({"status": result["status"], "output": str(args.output)}).decode(), end="")
