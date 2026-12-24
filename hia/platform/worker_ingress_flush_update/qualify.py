"""Execute original Rust and genuine HIA; retain every complete command stream."""
from __future__ import annotations
import argparse
from collections import Counter
import json
import lzma
from pathlib import Path
import struct
import subprocess
import time
import traceback
from unittest.mock import patch
from hia.tests import native_support
from hia.tools.toolchain import pinned_toolchain
from . import build, cases, original

require, identity, save = build.require, build.identity, build.save
FILL = b"\xa7"
WORK = 256


def retain(path, raw):
    """Store a lossless complete raw stream, with both raw and stored hashes."""
    raw = raw.encode() if isinstance(raw, str) else raw
    packed = lzma.compress(raw, preset=1)
    Path(path).write_bytes(packed)
    require(lzma.decompress(Path(path).read_bytes()) == raw, "Raw evidence readback differs")
    return {"raw": identity(raw), "xz": identity(packed), "path": str(path)}


class Commands:
    def __init__(self, output):
        self.output = Path(output); self.output.mkdir(parents=True, exist_ok=False)
        self.records = []; self.actual_run = subprocess.run

    def run(self, name, argv, **kwargs):
        directory = self.output / name; directory.mkdir()
        timeout = kwargs.get("timeout")
        require(timeout is not None and 0 < timeout <= 60, "Command timeout differs from original fixed bound")
        started = time.monotonic(); failure = None
        try:
            result = self.actual_run(argv, **kwargs)
            stdout, stderr, code, timed_out = result.stdout, result.stderr, result.returncode, False
        except subprocess.TimeoutExpired as error:
            stdout, stderr, code, timed_out = error.stdout or b"", error.stderr or b"", None, True
            failure = error
        except OSError as error:
            stdout, stderr, code, timed_out = b"", b"", None, False
            failure = error
        row = {"argv": list(map(str, argv)), "timeout_seconds": timeout,
               "cwd": str(kwargs.get("cwd", Path.cwd())), "exit_code": code,
               "timed_out": timed_out, "launch_error": repr(failure) if isinstance(failure, OSError) else None,
               "seconds": time.monotonic() - started,
               "stdin": retain(directory / "stdin.raw.xz", kwargs.get("input", b"")),
               "stdout": retain(directory / "stdout.raw.xz", stdout),
               "stderr": retain(directory / "stderr.raw.xz", stderr)}
        self.records.append(row); save(directory / "command.json", row)
        save(self.output / "commands.json", self.records)
        if failure is not None:
            raise failure
        return result

    def native(self, name, module, rows):
        before = len(self.records)
        def observed(argv, **kwargs):
            return self.run(name, argv, **kwargs)
        with patch.object(native_support.subprocess, "run", observed):
            result = module.call_many(rows, timeout=60)
        require(len(self.records) == before + 1, "Native batch did not make exactly one real process call")
        return result


def check_original(directory):
    directory = Path(directory)
    receipt = json.loads((directory / "result.json").read_bytes())
    driver, modules, proof = original.source()
    require(receipt["status"] == "PASS" and receipt["original_tests"] == 7
            and receipt["original_sources"] == proof and receipt["driver"] == identity(driver),
            "Original executed build does not bind the unchanged source")
    project = directory / "project"
    require((project / "src/main.rs").read_bytes() == driver
            and identity((project / "Cargo.lock").read_bytes()) == receipt["projected_lock"],
            "Original retained driver or locked graph changed")
    for name, raw in modules.items():
        require((project / "src/trnm_types/request_status" / name).read_bytes() == raw,
                "Original retained state module changed")
    require(all(row["exit_code"] == 0 and not row["timed_out"] for row in receipt["commands"]),
            "Original build contains a failed command")
    metadata = json.loads((directory / "commands/metadata/stdout.raw").read_bytes())
    require(original.registry_inputs(metadata, (project / "Cargo.lock").read_bytes(), directory / "registry")
            == receipt["registry"], "Original complete registry source differs from locked archives")
    artifact = Path(receipt["artifact"]["path"])
    require(identity(artifact.read_bytes()) == {k: receipt["artifact"][k] for k in ("bytes", "sha256")},
            "Original executable changed")
    return artifact, receipt


def original_observations(commands, artifact, rows):
    packets = [row.request() for row in rows]
    raw = struct.pack("<Q", len(rows)) + b"".join(struct.pack("<Q", len(p)) + p for p in packets)
    got = commands.run("original-typed", [artifact], input=raw, capture_output=True, timeout=60)
    require(got.returncode == 0 and not got.stderr, "Actual original operation did not complete")
    values, cursor = [], 0
    for case in rows:
        require(cursor + 24 <= len(got.stdout), "Missing original operation observation")
        status, count, size = struct.unpack_from("<3Q", got.stdout, cursor); cursor += 24
        require(size <= len(got.stdout) - cursor and count == len(case.records) and status in range(4),
                "Original regular typed result is incomplete or outside case domain")
        payload = got.stdout[cursor:cursor + size]; cursor += size
        values.append((status, count, payload))
    require(cursor == len(got.stdout), "Trailing original operation observation")
    return values


def expectation(case, observed):
    status, count, payload = observed
    error = case.first_error()
    if status == 0:
        require(error is None and case.matching() > 0, "Original success disagrees with independent metadata")
        expected, index, source = case.successful_wire(), cases.MAX_U64, 255
    elif status == 1:
        require(error is None and case.matching() == 0 and not payload, "Original no-match observation differs")
        expected, index, source = b"", cases.MAX_U64, 255
    else:
        require(error is not None and error[0] == status, "Original first-error kind differs")
        _, index, source, expected = error
        display_bytes = struct.unpack_from("<Q", expected, 40)[0]
        require(expected[64:64 + display_bytes] == payload,
                "Independent state record disagrees with real original display")
    meta = (int.from_bytes(b"WJIGFR01", "little"), status, count, case.matching(),
            len(expected), index, source, case.target)
    return expected, meta


def batches(values, limit=48, bytes_limit=2 << 20):
    current, size = [], 0
    for row in values:
        amount = sum(len(arg) for arg in row[1] if isinstance(arg, bytes))
        if current and (len(current) == limit or size + amount > bytes_limit):
            yield current
            current, size = [], 0
        current.append(row); size += amount
    if current:
        yield current


def check_update(case, observed, expected, metadata, capacity, workspace, result):
    result.require_returned()
    status = 103 if workspace < WORK else 102 if capacity < len(expected) else observed[0]
    require(result.value == status, "Update returned a different status: " + case.name)
    output = expected + FILL * (capacity - len(expected)) if status in (0, 2, 3) else FILL * capacity
    require(result.arguments[0] == case.request() and result.arguments[1] == output,
            "Update input/output bytes differ: " + case.name)
    actual_work = result.arguments[2]
    if workspace < WORK:
        require(actual_work == FILL * workspace, "Short workspace was modified: " + case.name)
    else:
        require(actual_work[WORK:] == FILL * (workspace - WORK)
                and struct.unpack_from("<8Q", actual_work) == metadata,
                "Update metadata or workspace suffix differs: " + case.name)
    return {"name": case.name, "group": case.group, "status": status, "capacity": capacity,
            "workspace": workspace, "metadata": metadata if workspace >= WORK else None,
            "input": identity(result.arguments[0]), "output": identity(result.arguments[1])}


def execute(output, native_directory, original_directory, *, fresh_original=False):
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic(); pinned_toolchain()
    before = build.sources(); save(out / "source-before.json", before)
    built = json.loads((Path(native_directory) / "result.json").read_bytes())
    require(built["status"] == "PASS" and built["sources"] == before,
            "Fresh native build sources differ from execution sources")
    native = build.module(native_directory, "update")
    encoder = build.module(native_directory, "encoder")
    artifact, original_receipt = check_original(original_directory)
    artifacts_before = {str(path): identity(path.read_bytes())
                        for path in (artifact, native.library, encoder.library)}
    commands = Commands(out / "commands")
    rows = cases.public_cases()
    observed = original_observations(commands, artifact, rows)
    expected = [expectation(row, value) for row, value in zip(rows, observed, strict=True)]
    observations, encoded = [], []
    plans = (("f0", [case.request(), FILL * (len(expect[0]) + 17), FILL * (WORK + 33)], index)
             for index, (case, expect) in enumerate(zip(rows, expected, strict=True)))
    for number, batch in enumerate(batches(plans)):
        actual = commands.native(f"update-{number:04}", native, [row[:2] for row in batch])
        for sent, result in zip(batch, actual, strict=True):
            index = sent[2]; case = rows[index]; payload, meta = expected[index]
            observations.append(check_update(case, observed[index], payload, meta, len(payload) + 17, WORK + 33, result))
            if observed[index][0] == 0:
                # Feed only the actual emitted native wire into the native encoder.
                encoded.append(("f0", [result.arguments[1][:len(payload)],
                                         FILL * (len(observed[index][2]) + 17), FILL * 160], index))
    for number, batch in enumerate(batches(encoded)):
        actual = commands.native(f"encode-{number:04}", encoder, [row[:2] for row in batch])
        for sent, result in zip(batch, actual, strict=True):
            result.require_returned(); index = sent[2]; wanted = observed[index][2]
            require(result.value == len(wanted) and result.arguments[0] == sent[1][0]
                    and result.arguments[1] == wanted + FILL * 17 and result.arguments[2][128:] == FILL * 32,
                    "Actual native update+encode differs from original complete JSON: " + rows[index].name)
    save(out / "typed-observations.json", observations)
    capacity_count = capacity_controls(commands, native, rows, observed, expected, out)
    private_count, workspace_count = private_controls(commands, native, rows, observed, expected, out)
    after = build.sources(); save(out / "source-after.json", after)
    artifact_after, original_after = check_original(original_directory)
    require(before == after and artifact_after == artifact and original_after == original_receipt,
            "Source or original build changed during execution")
    require(artifacts_before == {path: identity(Path(path).read_bytes()) for path in artifacts_before},
            "An actual executable changed during qualification")
    require(all(row["exit_code"] == 0 and not row["timed_out"] for row in commands.records),
            "Qualification included a failed process")
    result = {"status": "PASS", "seconds": time.monotonic() - started,
              "typed_original_cases": len(rows), "native_encoder_cases": len(encoded),
              "original_status_counts": dict(Counter(value[0] for value in observed)),
              "groups": dict(Counter(row.group for row in rows)), "capacity_controls": capacity_count,
              "private_refusals": private_count, "workspace_controls": workspace_count,
              "commands": len(commands.records), "all_command_timeouts_seconds": 60,
              "sources": before, "source_unchanged": True, "artifacts": artifacts_before,
              "original_tests": 7, "original_built_in_same_gate": fresh_original,
              "original_build": original_receipt, "native_build": str(native_directory),
              "raw_streams_losslessly_retained": True, "allocation_panic_order_qualified": False,
              "large_64mib_gate_executed": False, "os_owner_qualified": False,
              "whole_worker_native": False, "production_activation": False}
    save(out / "result.json", result)
    return result


def capacity_controls(commands, native, rows, observed, expected, out):
    def plans():
        for index, (case, (payload, _)) in enumerate(zip(rows, expected, strict=True)):
            for capacity in sorted({0, max(0, len(payload) - 1), len(payload)}):
                yield ("f0", [case.request(), FILL * capacity, FILL * (WORK + 33)], (index, capacity))
    observations = []
    for number, batch in enumerate(batches(plans())):
        actual = commands.native(f"capacity-{number:04}", native, [row[:2] for row in batch])
        for sent, result in zip(batch, actual, strict=True):
            index, capacity = sent[2]; payload, meta = expected[index]
            observations.append(check_update(rows[index], observed[index], payload, meta,
                                             capacity, WORK + 33, result))
    save(out / "capacity-observations.json", observations)
    return len(observations)


def private_controls(commands, native, rows, observed, expected, out):
    malformed = cases.private_cases()
    observations = []
    plans = (("f0", [raw, FILL * capacity, FILL * (WORK + 33)], (name, capacity))
             for name, raw in malformed for capacity in (0, 513))
    for number, batch in enumerate(batches(plans)):
        actual = commands.native(f"private-{number:04}", native, [row[:2] for row in batch])
        for sent, result in zip(batch, actual, strict=True):
            result.require_returned(); name, capacity = sent[2]
            require(result.value == 100 and result.arguments[0] == sent[1][0]
                    and result.arguments[1] == FILL * capacity and result.arguments[2][WORK:] == FILL * 33,
                    "Private malformed input was accepted or published output: " + name)
            observations.append({"name": name, "capacity": capacity, "status": result.value,
                                 "input": identity(sent[1][0]), "output_unchanged": True})
    save(out / "private-observations.json", observations)
    representatives = {}
    for index, value in enumerate(observed):
        representatives.setdefault(value[0], index)
    require(set(representatives) == {0, 1, 2, 3}, "Incomplete result-kind workspace coverage")
    plans = (("f0", [rows[index].request(), FILL * (len(expected[index][0]) + 17), FILL * workspace],
              (index, workspace))
             for index in representatives.values() for workspace in (*range(256), 256, 257))
    workspace_observations = []
    for number, batch in enumerate(batches(plans)):
        actual = commands.native(f"workspace-{number:04}", native, [row[:2] for row in batch])
        for sent, result in zip(batch, actual, strict=True):
            index, workspace = sent[2]; payload, meta = expected[index]
            workspace_observations.append(check_update(rows[index], observed[index], payload, meta,
                                                       len(payload) + 17, workspace, result))
    save(out / "workspace-observations.json", workspace_observations)
    return len(observations), len(workspace_observations)


def qualify(output):
    out = Path(output); out.mkdir(parents=True, exist_ok=False)
    started = time.monotonic()
    try:
        native, _ = build.build(out / "native")
        original.build(out / "original")
        result = execute(out / "execution", native, out / "original", fresh_original=True)
        from . import large
        result["large_gate"] = large.qualify(out / "large", native, out / "original")
        result["large_64mib_gate_executed"] = True
        result["total_seconds"] = time.monotonic() - started
        save(out / "result.json", result)
        return result
    except BaseException as error:
        save(out / "result.json", {"status": "FAIL", "error": repr(error), "traceback": traceback.format_exc(),
                                   "existing_evidence_preserved": True, "whole_worker_native": False})
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    arguments = parser.parse_args()
    result = qualify(arguments.output)
    print(json.dumps({key: result[key] for key in ("status", "typed_original_cases", "native_encoder_cases",
                                                   "capacity_controls", "private_refusals", "workspace_controls", "seconds")}))
