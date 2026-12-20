"""Observe the actual default/selected Worker clock entry under one libc fixture."""
from __future__ import annotations

import json
from pathlib import Path
import struct

from .static_build import HERE, identity, require, save

TEST = "tests_clock::active_clock_preserves_original_observation"
VALUE_PREFIX = b"TRNM_WORKER_CLOCK_OBSERVATION="
CALL_PREFIX = b"TRNM_WORKER_CLOCK_CALLS="
MASK = (1 << 64) - 1


def vectors():
    seconds = [-(1 << 63), -1, 0, 1, (1 << 31) - 1, 1 << 31,
               (1 << 32) - 1, 1 << 32, MASK // 1000, MASK // 1000 + 1, (1 << 63) - 1]
    rows = [{"mode": 1, "seconds": second, "nanoseconds": nanos, "errno": 0}
            for second in seconds for nanos in (0, 999999, 1000000, 999999999)]
    rows += [{"mode": 2, "seconds": 0, "nanoseconds": 0, "errno": error}
             for error in (0, 1, 5, 13, 22, -1, -(1 << 31), (1 << 31) - 1)]
    return rows


def prepare(commands, output):
    output = Path(output)
    output.mkdir()
    source = HERE / "qualification/ordinary_clock_fixture.c"
    before = identity(source.read_bytes())
    library = output / "ordinary-clock-fixture.so"
    commands.run("clock-fixture-compile", ["/usr/bin/gcc", "-std=c11", "-O2", "-Wall", "-Wextra",
        "-Werror", "-fPIC", "-shared", "-Wl,-z,noexecstack", source, "-o", library], timeout=30)
    require(identity(source.read_bytes()) == before, "Ordinary clock fixture source changed")
    record = {"source": before, "library": identity(library.read_bytes()),
              "qualification_only": True, "product_dependency": False}
    save(output / "fixture.json", record)
    return library


def observe(commands, output, binary, runtime, mode, fixture):
    output, binary, fixture = map(Path, (output, binary, fixture))
    output.mkdir()
    before = {"binary": identity(binary.read_bytes()), "fixture": identity(fixture.read_bytes())}
    rows = []
    for index, vector in enumerate(vectors()):
        raw = struct.pack("<4Q", vector["mode"], vector["seconds"] & MASK,
                          vector["nanoseconds"] & MASK, vector["errno"] & MASK)
        env = dict(runtime)
        require(not any(name in env for name in ("LD_PRELOAD", "LD_AUDIT", "TRNM_WORKER_CLOCK_VECTOR",
                                                 "TRNM_WORKER_CLOCK_OBSERVE")),
                "Ordinary clock fixture inherited another selection")
        env.update(LD_PRELOAD=str(fixture), TRNM_WORKER_CLOCK_OBSERVE="1",
                   TRNM_WORKER_CLOCK_VECTOR=raw.hex())
        process = commands.run(mode + "-clock-observe-" + str(index),
            [binary, "--exact", TEST, "--test-threads=1", "--nocapture"], env=env, timeout=15)
        observations = []
        for line in process.stdout.splitlines():
            if VALUE_PREFIX in line:
                observations.append(json.loads(line.split(VALUE_PREFIX, 1)[1]))
        counts = [line[len(CALL_PREFIX):] for line in process.stderr.splitlines() if line.startswith(CALL_PREFIX)]
        require(len(observations) == 1 and counts == [b"1"]
                and b"1 passed; 0 failed" in process.stdout,
                "Actual Worker clock observation or exact acquisition count differs")
        observed = observations[0]
        if vector["mode"] == 1:
            expected = max(0, vector["seconds"] * 1000 + vector["nanoseconds"] // 1000000)
            require(observed == {"kind": "value", "millis": str(expected)},
                    "Ordinary Worker clock full-width/epoch value differs")
        else:
            require(set(observed) == {"kind", "payload"} and observed["kind"] == "panic"
                    and observed["payload"].startswith("called `Result::unwrap()` on an `Err` value: "),
                    "Ordinary Worker clock refusal did not preserve the original panic class")
        rows.append({"request": vector, "observation": observed, "clock_gettime_calls": 1,
                     "command_directory": commands.records[-1]["directory"]})
    after = {"binary": identity(binary.read_bytes()), "fixture": identity(fixture.read_bytes())}
    require(after == before, "Actual Worker/clock fixture changed during paired observations")
    report = {"status": "PASS", "mode": mode, "inputs": before, "inputs_unchanged": True,
              "actual_crate_root_function": "now_ms", "observations": rows,
              "panic_location_equivalence_claimed": False}
    save(output / "result.json", report)
    return report


def compare(modes):
    rows = {mode: value["clock_observations"]["observations"] for mode, value in modes.items()}
    require(set(rows) == {"default", "selfhost"} and len(rows["default"]) == len(vectors()),
            "Ordinary clock paired roster is incomplete")
    for old, new in zip(rows["default"], rows["selfhost"]):
        require(old["request"] == new["request"] and old["observation"] == new["observation"]
                and old["clock_gettime_calls"] == new["clock_gettime_calls"] == 1,
                "Selected ordinary clock differs from its retained original observation")
    return {"status": "PASS", "paired_cases": len(rows["default"]),
            "exact_values_and_panic_payloads": True, "one_acquisition_each": True,
            "panic_location_equivalence_claimed": False}
