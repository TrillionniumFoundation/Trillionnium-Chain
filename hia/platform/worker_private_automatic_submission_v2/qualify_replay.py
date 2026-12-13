"""Run real v2 HIA replay diagnostics against the unchanged Rust replay prefix."""
from pathlib import Path
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import time
import traceback

from hia.platform.worker_journal_submission_decode.qualification.cases import cases as decoder_cases
from hia.tests.test_worker_automatic_submission_replay import vectors as replay_vectors, frame
from hia.tests.worker_automatic_submission_replay_original import (
    DRIVER, fixture_source, compile_original, LOCK_SHA256,
)
from hia.tests.test_worker_audit_active_scope import active_block
from hia.tests.test_worker_commitment_hash import registry_inputs
from hia.tools.ml_dsa_original import check_environment
from .build_replay import ROOT, HERE, ENTRY, identity, save, sources
from .generate_replay import SOURCE, frozen_v1

MODULE = "hia.platform.worker_private_automatic_submission_v2.qualify_replay"


class Commands:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.rows = []

    def call(self, label, argv, *, timeout=120, data=None, cwd=ROOT):
        before = sources()
        save(self.directory / (label + ".source-before.json"), before)
        started = time.monotonic()
        try:
            process = subprocess.run(list(map(str, argv)), input=data, cwd=cwd,
                                     capture_output=True, timeout=timeout)
            stdout, stderr, code, timed_out = process.stdout, process.stderr, process.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
        for stream, raw in (("stdout", stdout), ("stderr", stderr)):
            (self.directory / (label + "." + stream + ".raw")).write_bytes(raw)
        after = sources()
        save(self.directory / (label + ".source-after.json"), after)
        row = {
            "label": label, "argv": list(map(str, argv)), "cwd": str(cwd),
            "timeout_seconds": timeout, "timed_out": timed_out, "exit_code": code,
            "seconds": time.monotonic() - started,
            "source_before": identity(self.directory / (label + ".source-before.json")),
            "source_after": identity(self.directory / (label + ".source-after.json")),
            "source_unchanged": before == after,
            "stdout": identity(self.directory / (label + ".stdout.raw")),
            "stderr": identity(self.directory / (label + ".stderr.raw")),
        }
        if data is not None:
            (self.directory / (label + ".stdin.raw")).write_bytes(data)
            row["stdin"] = identity(self.directory / (label + ".stdin.raw"))
        self.rows.append(row)
        save(self.directory / (label + ".command.json"), row)
        save(self.directory / "commands.json", self.rows)
        print(json.dumps({"command": label, "exit_code": code, "timed_out": timed_out,
                          "source_unchanged": before == after, "seconds": row["seconds"]}), flush=True)
        if code != 0 or timed_out or before != after:
            raise RuntimeError("Retained v2 diagnostic command failed: " + label)
        return stdout, stderr


def corpus(directory):
    path = Path(directory) / "corpus.jsonl"
    count, groups, seen = 0, {}, set()
    with path.open("x") as output:
        def emit(name, raw, group):
            nonlocal count
            if name in seen:
                raise ValueError("Duplicate diagnostic case identity")
            seen.add(name)
            output.write(json.dumps({"name": name, "request_hex": raw.hex()},
                                    sort_keys=True, separators=(",", ":")) + "\n")
            count += 1
            groups[group] = groups.get(group, 0) + 1
        for row in replay_vectors():
            emit("replay/" + row["label"], row["raw"], "original-ordinary-replay")
        # Do not filter newlines or invalid UTF-8: the real original whole
        # history admission must decide these cases before row decoding.
        for row in decoder_cases(full_domain=False):
            raw = frame((1 << 64) - 8, b"worker", b"a" * 64, b"b" * 64, row["raw"] + b"\n")
            emit("decoder/" + row["name"], raw, "original-decoder-" + row["group"])
        unrelated = b'{"ts_unix_ms":0,"task_id":99,"worker":"","nonce":null,"commit_hash":"","result_hash":"","salt_hex":"","commit_cmd":"","reveal_cmd":""}\n'
        extra = [
            ("first-error-before-later-error", b"{}\nnull\n"),
            ("whole-history-utf8-before-first-json", b"{}\n\xff\n"),
            ("second-row-empty-string", unrelated + b'""\r\n'),
            ("third-row-escaped-string", unrelated * 2 + b'"\\u0000\\n\\t\\uD83D\\uDE42"\r\n'),
            ("second-row-missing", unrelated + b"{}\r\n"),
            ("second-row-double-cr", unrelated + b"\r\r\n"),
        ]
        for width in (4097, 65537, (1 << 20) + 37):
            extra.append(("wide-unexpected-" + str(width), b'"' + b"x" * width + b'"\n'))
            extra.append(("wide-position-" + str(width), b" " * width + b"null\n"))
        for name, history in extra:
            emit("diagnostic/" + name,
                 frame(7, b"worker", b"a" * 64, b"b" * 64, history), "diagnostic-owned-history")
    result = {"files": 1, "cases": count, "groups": groups, "identity": identity(path),
              "all_original_ordinary_decoder_cases_retained": True,
              "all_original_ordinary_replay_cases_retained": True,
              "original_full_capacity_suites_changed": False}
    save(Path(directory) / "corpus.json", result)
    return result


def native_call(function, raw, capacity=None):
    if capacity is None:
        assert len(raw) >= 48
        capacity = 320 + struct.unpack_from("<Q", raw, 40)[0]
    source = ctypes.create_string_buffer(raw + b"\x91" * 16, len(raw) + 16)
    output = ctypes.create_string_buffer(b"\xa7" * (capacity + 16), capacity + 16)
    scratch = ctypes.create_string_buffer(b"\x81" * 31 + b"\xcc" * 16, 47)
    status = function(source, len(raw), output, capacity, scratch, 31)
    assert status >> 32 == 0, "Foreign ABI failure"
    assert source.raw == raw + b"\x91" * 16, "Native diagnostic changed its request"
    assert scratch.raw == b"\x81" * 31 + b"\xcc" * 16, "Native diagnostic changed unused scratch"
    assert output.raw[capacity:] == b"\xa7" * 16, "Native diagnostic crossed output capacity"
    if status == 0:
        assert capacity >= 80 and output.raw[:8] == b"WARPD002"
        length = 80
    elif status == 8:
        assert capacity >= 320 and output.raw[:8] == b"WARDS002"
        length = struct.unpack_from("<Q", output.raw, 8)[0]
        assert 320 <= length <= capacity
    else:
        length = 0
    assert output.raw[length:] == b"\xa7" * (capacity + 16 - length), "Unexpected diagnostic output write"
    return status, output.raw[:length], {
        "input_unchanged": True, "scratch_unchanged": True,
        "output_suffix_unchanged": True, "input_canary": True,
        "output_canary": True, "scratch_canary": True,
        "capacity": capacity, "published_bytes": length,
    }


def load_native(path, expected):
    assert identity(path) == expected
    library = ctypes.CDLL(str(path))
    function = getattr(library, ENTRY)
    function.argtypes = (ctypes.c_void_p, ctypes.c_uint64) * 3
    function.restype = ctypes.c_uint64
    return library, function


def native_worker(directory):
    directory = Path(directory)
    build = json.loads((directory / "native/build.json").read_bytes())
    path = directory / "native/replay-v2.so"
    library, function = load_native(path, build["artifact"])
    corpus_record = json.loads((directory / "corpus.json").read_bytes())
    assert identity(directory / "corpus.jsonl") == corpus_record["identity"]
    count, counts, diagnostic_codes, unexpected = 0, {}, {}, set()
    with (directory / "corpus.jsonl").open() as inputs, \
            (directory / "native-observations.jsonl").open("x") as output, \
            (directory / "native-guards.jsonl").open("x") as guards:
        for line in inputs:
            row = json.loads(line)
            raw = bytes.fromhex(row["request_hex"])
            status, result, guard = native_call(function, raw)
            counts[status] = counts.get(status, 0) + 1
            if status == 8:
                code = struct.unpack_from("<Q", result, 104)[0]
                kind = struct.unpack_from("<Q", result, 112)[0]
                diagnostic_codes[code] = diagnostic_codes.get(code, 0) + 1
                if code >= 43:
                    unexpected.add((code, kind))
            output.write(json.dumps({**row, "status": status, "result_hex": result.hex()},
                                    sort_keys=True, separators=(",", ":")) + "\n")
            guards.write(json.dumps({"name": row["name"], "status": status,
                                     "input_sha256": hashlib.sha256(raw).hexdigest(),
                                     "result_sha256": hashlib.sha256(result).hexdigest(), **guard},
                                    sort_keys=True, separators=(",", ":")) + "\n")
            count += 1
    assert count == corpus_record["cases"] and identity(path) == build["artifact"]
    assert set(diagnostic_codes) == (set(range(1, 20)) - {13}) | set(range(40, 47)), diagnostic_codes
    assert library is not None
    result = {"status": "PASS", "cases": count, "statuses": counts,
              "actual_hia_machine_code": True, "all_live_spans_and_canaries_checked": True,
              "diagnostic_codes": diagnostic_codes, "unexpected_kinds": sorted(unexpected),
              "observations": identity(directory / "native-observations.jsonl"),
              "guards": identity(directory / "native-guards.jsonl")}
    save(directory / "native-observations.json", result)
    print(json.dumps(result, sort_keys=True))


def controls_worker(directory):
    directory = Path(directory)
    build = json.loads((directory / "native/build.json").read_bytes())
    library, function = load_native(directory / "native/replay-v2.so", build["artifact"])
    raw = frame(7, b"worker", b"a" * 64, b"b" * 64, b"null\n")
    required = 325
    observations = []
    for capacity in range(required):
        status, result, guard = native_call(function, raw, capacity)
        assert status == 102 and not result
        observations.append({"case": "short-output-" + str(capacity), "status": status, **guard})
    actual, _, _ = native_call(function, raw, required)
    assert actual == 8
    bad_frames = [b"", raw[:7], raw[:47], b"wrongtag" + raw[8:], raw + b"x"]
    for offset in (16, 24, 32, 40):
        changed = bytearray(raw)
        struct.pack_into("<Q", changed, offset, (1 << 64) - 1)
        bad_frames.append(bytes(changed))
    bad_frames.append(frame(7, b"\xff", b"a" * 64, b"b" * 64, b""))
    for index, value in enumerate(bad_frames):
        status, result, guard = native_call(function, value, 16)
        assert status == 100 and not result
        observations.append({"case": "bad-frame-" + str(index), "status": status, **guard})
    for name, value, expected in (
        ("worker-before-output", frame(7, b"", b"a" * 64, b"b" * 64, b"null\n"), 1),
        ("result-before-output", frame(7, b"worker", b"", b"b" * 64, b"null\n"), 2),
        ("salt-before-output", frame(7, b"worker", b"a" * 64, b"", b"null\n"), 3),
        ("lf-before-output", frame(7, b"worker", b"a" * 64, b"b" * 64, b"null"), 5),
        ("utf8-before-output", frame(7, b"worker", b"a" * 64, b"b" * 64, b"\xff\n"), 6),
    ):
        status, result, guard = native_call(function, value, 0)
        assert status == expected and not result
        observations.append({"case": name, "status": status, **guard})
    fixture = directory / "source-controls"
    fixture.mkdir()
    pristine = fixture / "frozen-v1.hepta"
    pristine.write_bytes(SOURCE.read_bytes())
    assert frozen_v1(pristine) == SOURCE.read_bytes()
    pristine.write_bytes(pristine.read_bytes() + b"\n")
    try:
        frozen_v1(pristine)
    except ValueError as error:
        observations.append({"case": "frozen-v1-byte-change", "rejected": True, "message": str(error)})
    else:
        raise AssertionError("Changed original replay accepted")
    linked = fixture / "linked-v1.hepta"
    linked.symlink_to(SOURCE)
    try:
        frozen_v1(linked)
    except ValueError as error:
        observations.append({"case": "frozen-v1-linked-source", "rejected": True, "message": str(error)})
    else:
        raise AssertionError("Linked original replay accepted")
    assert library is not None
    result = {"status": "PASS", "controls": observations, "count": len(observations)}
    save(directory / "controls.json", result)
    print(json.dumps({"status": "PASS", "controls": len(observations)}))


def original_worker(directory):
    artifact = compile_original(Path(directory) / "original")
    print(json.dumps({"status": "PASS", "artifact": str(artifact), **identity(artifact)}))


def rust_driver(directory, commands):
    directory = Path(directory)
    original = directory / "original"
    driver, declarations = fixture_source()
    assert driver.endswith(DRIVER)
    classifier = active_block(DRIVER, b"fn code(error: &anyhow::Error)")
    candidate = driver[:-len(DRIVER)] + classifier + b"\n" + (HERE / "serde_oracle.rs").read_bytes()
    target = directory / "rust-driver"
    target.mkdir()
    (target / "main.rs").write_bytes(candidate)
    for name in ("serde_error.rs", "serde_error_tests.rs"):
        shutil.copyfile(HERE / name, target / name)
    save(target / "original-declarations.json", {
        name: {"bytes":len(raw), "sha256":hashlib.sha256(raw).hexdigest()} for name,raw in declarations.items()
    })
    libs = original / "project/target/release/deps"
    externs, dependencies = [], {}
    for name in ("anyhow", "hex", "serde", "serde_json", "sha2"):
        files = list(libs.glob("lib" + name + "-*.rlib"))
        assert len(files) == 1, (name, files)
        externs.extend(("--extern", name + "=" + str(files[0])))
        dependencies[str(files[0])] = identity(files[0])
    tools = {name: Path(shutil.which(name)).resolve(strict=True)
             for name in ("rustc", "cargo", "rustfmt", "clippy-driver")}
    assert len({path.parent for path in tools.values()}) == 1
    retained = {name: identity(path) for name,path in tools.items()}
    flags = ["--edition=2021", "--crate-name", "worker_automatic_diagnostic_oracle_v2",
             "-Dwarnings", "-C", "opt-level=2", "-L", "dependency=" + str(libs), *externs]
    commands.call("rust-driver-build", [tools["rustc"], *flags, target / "main.rs", "-o", target / "oracle"], timeout=90)
    commands.call("rust-driver-tests-build", [tools["rustc"], *flags, "--test", target / "main.rs",
                                             "-o", target / "tests"], timeout=90)
    commands.call("rust-driver-tests", [target / "tests", "--nocapture"], timeout=90)
    commands.call("rust-driver-clippy", [tools["clippy-driver"], *flags, "-Wclippy::all",
                                        "--emit=metadata", target / "main.rs", "-o", target / "clippy.rmeta"], timeout=90)
    commands.call("rustfmt", [tools["rustfmt"], "--check", "--edition", "2021",
                              HERE / "serde_error.rs", HERE / "serde_error_tests.rs", HERE / "serde_oracle.rs"], timeout=30)
    stdout, stderr = commands.call("native-original-errors", [target / "oracle"], timeout=180,
                                   data=(directory / "native-observations.jsonl").read_bytes())
    assert not stderr
    observations = [json.loads(line) for line in stdout.splitlines()]
    expected = json.loads((directory / "corpus.json").read_bytes())
    assert len(observations) == expected["cases"]
    assert dependencies == {path:identity(path) for path in dependencies}
    assert retained == {name:identity(path) for name,path in tools.items()}
    assert fixture_source() == (driver,declarations)
    metadata = json.loads((original / "metadata.stdout.raw").read_bytes())
    lock = (original / "project/Cargo.lock").read_bytes()
    receipt = json.loads((original / "receipt.json").read_bytes())
    assert registry_inputs(metadata, lock, original / "registry") == receipt["registry"]
    assert hashlib.sha256((ROOT / "trillionnium/Cargo.lock").read_bytes()).hexdigest() == LOCK_SHA256
    save(target / "inputs.json", {"tools":retained, "dependencies":dependencies, "source":identity(target/"main.rs")})
    return {"cases":len(observations), "original_and_candidate_complete_errors_equal":True,
            "genuine_serde_downcasts":True, "unchanged_original_replay_prefix":True,
            "source":identity(target/"main.rs"), "oracle":identity(target/"oracle")}


def qualify(directory):
    directory = Path(directory).absolute()
    directory.mkdir(parents=True, exist_ok=False)
    before = sources()
    save(directory / "source-before.json", before)
    guard = check_environment(ROOT, os.environ)
    commands = Commands(directory)
    result = {"schema":"trnm.worker-automatic-replay-diagnostics.v2", "status":"FAIL",
              "environment_guard":guard, "v1_sources_preserved":True,
              "complete_filesystem_owner":False, "production_dispatch_changed":False,
              "allocator_panic_unwind_equivalence":False, "whole_worker_native":False}
    started = time.monotonic()
    try:
        result["corpus"] = corpus(directory)
        commands.call("native-build", [sys.executable, "-B", "-m",
            "hia.platform.worker_private_automatic_submission_v2.build_replay",
            "--output", directory / "native"], timeout=120)
        commands.call("original-build", [sys.executable, "-B", "-m", MODULE,
                                        "--phase", "original", "--output", directory], timeout=180)
        commands.call("native-corpus", [sys.executable, "-B", "-m", MODULE,
                                        "--phase", "native", "--output", directory], timeout=180)
        commands.call("native-controls", [sys.executable, "-B", "-m", MODULE,
                                          "--phase", "controls", "--output", directory], timeout=90)
        result["differential"] = rust_driver(directory, commands)
        result["native"] = json.loads((directory / "native-observations.json").read_bytes())
        result["controls"] = json.loads((directory / "controls.json").read_bytes())
        result["status"] = "PASS"
    except BaseException as error:
        result["error"] = repr(error)
        (directory / "failure.txt").write_text(traceback.format_exc())
        raise
    finally:
        after = sources()
        save(directory / "source-after.json", after)
        result["source_unchanged"] = before == after
        if before != after:
            result["status"] = "FAIL"
        result["seconds"] = time.monotonic() - started
        result["commands"] = commands.rows
        save(directory / "result.json", result)
    assert result["status"] == "PASS"
    print(json.dumps({"status":"PASS", "cases":result["corpus"]["cases"],
                      "seconds":result["seconds"], "source_unchanged":True},sort_keys=True))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    parser.add_argument("--phase", choices=("native", "controls", "original"))
    args = parser.parse_args()
    if args.phase == "native":
        native_worker(args.output)
    elif args.phase == "controls":
        controls_worker(args.output)
    elif args.phase == "original":
        original_worker(args.output)
    else:
        qualify(args.output)
