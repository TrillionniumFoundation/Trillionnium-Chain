"""Normal original-public differential for the v8 historical HIA value core.

This gate does not migrate SQLite open/snapshot/close or a live recovery fence.
All databases are disposable fixtures. The host only transports raw snapshots
and compares returned values; the HIA core owns admission, replay, and projection.
"""
from __future__ import annotations

from contextlib import ExitStack, closing
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import tomllib
import traceback

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from hia.platform.generation_sqlite_readback_v8.wire import (
    FIELD_NAMES, MAX_PUBLICATION, WORK_BYTES, compare_original_fields,
    publication, request, require,
)
from hia.tests.locked_cargo_target import locked_cargo_build
from hia.tests.native_support import NativeModule, unlinked_path
from hia.tests.test_settlement_generation_replay_dispatch_v2 import fixture
from hia.tests.test_settlement_generation_sqlite_owner_v2 import install_history

CORE = HERE / "core.hepta"
REFERENCE = ROOT / "hia/tests/rust_generation_sqlite_readback_v8_reference.rs"
ORIGINAL_FIXTURE = ROOT / "hia/tests/rust_generation_event_root_v2_reference.rs"
COMPILER_SHA256 = "87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54"
CONFIGURATION = bytes([1]) * 32 + bytes([2]) * 32 + bytes([3]) * 32 + struct.pack("<I", 16)
TEST = ROOT / "hia/tests/test_settlement_generation_sqlite_readback_v8.py"
BODY_HEADER = 112


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def file_identity(path):
    return identity(unlinked_path(path).read_bytes())


def save(path, value):
    with Path(path).open("x", encoding="utf-8") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def source_snapshot():
    bindings = json.loads((HERE / "frozen-inputs.json").read_bytes())
    require(bindings["schema"] == "trnm.generation-readback-core-frozen-inputs.v8",
            "frozen input schema")
    sources = {}
    for name, pin in bindings["files"].items():
        path = ROOT / name
        observed = file_identity(path)
        require(observed == {key: pin[key] for key in ("bytes", "sha256")},
                "frozen source changed: " + name)
        sources[name] = observed
    original_row = (ROOT / "hia/src/service_settlement/generation_journal_row_v2.hepta").read_bytes()
    expected_row = (b"hia-asm.v1 hepta.hia.program.v8 trnm_generation_sqlite_readback_row_binding_v8\n"
                    + original_row.split(b"\n", 1)[1].replace(b"fn f0(", b"fn gr8_row(", 1))
    require((HERE / "row_binding.hepta").read_bytes() == expected_row,
            "row binding must be an exact function rename")
    fragment = json.loads((HERE / "component-fragment.json").read_bytes())
    manifest = json.loads((ROOT / "hia/components.json").read_bytes())
    for name, includes in fragment.items():
        require(manifest["includes"].get(name) == includes, "unregistered exact component: " + name)
    own = [*sorted(HERE.glob("*.hepta")), *sorted(HERE.glob("*.py")),
           *sorted(HERE.glob("*.json")), HERE / "README.md", REFERENCE, TEST,
           ROOT / "hia/components.json", ROOT / "hia/toolchain.lock.json"]
    for path in own:
        sources[path.relative_to(ROOT).as_posix()] = file_identity(path)
    return sources


class Commands:
    def __init__(self, output):
        self.output = output
        self.directory = output / "commands"
        self.directory.mkdir()
        self.rows = []

    def __call__(self, command, *, timeout=60, env=None, input=None):
        argv = [os.fspath(value) for value in command]
        number = len(self.rows)
        label = f"{number:03d}"
        started = time.monotonic()
        stdout = stderr = b""
        code = None
        timed_out = False
        problem = None
        try:
            options = dict(cwd=ROOT, capture_output=True, timeout=timeout, env=env)
            if input is None:
                options["stdin"] = subprocess.DEVNULL
            else:
                options["input"] = input
            result = subprocess.run(argv, **options)
            stdout, stderr, code = result.stdout, result.stderr, result.returncode
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b"", error.stderr or b""
            timed_out, problem = True, error
        except BaseException as error:
            problem = error
        finally:
            (self.directory / (label + ".stdout.raw")).write_bytes(stdout)
            (self.directory / (label + ".stderr.raw")).write_bytes(stderr)
            row = {
                "argv": argv, "cwd": str(ROOT), "timeout_seconds": timeout,
                "returncode": code, "timed_out": timed_out,
                "seconds": time.monotonic() - started,
                "stdout": identity(stdout), "stderr": identity(stderr),
                "stdout_path": "commands/" + label + ".stdout.raw",
                "stderr_path": "commands/" + label + ".stderr.raw",
            }
            if problem is not None:
                row["exception"] = repr(problem)
            if env is not None:
                row["selected_environment"] = {
                    key: env[key] for key in ("RUSTC", "CARGO_HOME", "CARGO_BUILD_JOBS", "TMPDIR")
                    if key in env
                }
            self.rows.append(row)
            save(self.directory / (label + ".json"), row)
        if problem is not None:
            raise problem
        result.check_returncode()
        return result


def originals(output, execute):
    rustc = os.environ.get("TRNM_HIA_RUSTC", "rustc")
    cargo = os.environ.get("TRNM_HIA_CARGO", "cargo")
    pinned = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require(execute([rustc, "--version"]).stdout.decode().split()[1] == pinned,
            "original reference requires the pinned actual Rust")
    _, events = locked_cargo_build(ROOT, rustc=rustc, cargo=cargo,
                                  package="trnm-service-settlement", execute=execute)

    def library(name):
        [event] = [row for row in events if row.get("reason") == "compiler-artifact"
                   and row["target"]["name"] == name and row["target"]["kind"] == ["lib"]
                   and not row["profile"]["test"]]
        [path] = [unlinked_path(value) for value in event["filenames"] if value.endswith(".rlib")]
        return path, event

    settlement, event = library("trnm_service_settlement")
    require(Path(event["target"]["src_path"]) == ROOT / "trillionnium/crates/trnm-service-settlement/src/lib.rs"
            and event["features"] == ["default"], "unexpected original Settlement library")
    borsh, _ = library("borsh")
    serde, _ = library("serde_json")
    [sqlite] = [row for row in events if row.get("reason") == "build-script-executed"
                and row["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [native] = sqlite["linked_paths"]
    require(native.startswith("native=") and sqlite["linked_libs"] == ["static=sqlite3"],
            "expected original locked bundled SQLite")
    unlinked_path(native[7:], directory=True)
    common = [rustc, "--edition=2024", "-Dwarnings", "--extern",
              f"trnm_service_settlement={settlement}",
              "-L", f"dependency={settlement.parent / 'deps'}", "-L", native]
    generator = output / "original-journal-writer"
    reference = output / "original-public-readback"
    execute([*common, "--extern", f"serde_json={serde}", ORIGINAL_FIXTURE, "-o", generator], timeout=120)
    execute([*common, "--extern", f"borsh={borsh}", REFERENCE, "-o", reference], timeout=120)
    directory = output / "original-journals"
    directory.mkdir()
    generated = execute([generator, directory])
    require(not generated.stderr and len(generated.stdout) == 2 * 168,
            "original disposable writer output differs")
    journals = []
    for index in range(2):
        path = directory / f"events-{index + 1}.sqlite"
        journal = generated.stdout[168 * index:168 * index + 32]
        snapshot, metadata, rows = physical_snapshot(path)
        require(metadata[:2] == (journal, CONFIGURATION), "original fixture identity/configuration differs")
        require(metadata[2] == 3 and [row[0] for row in rows] == [1, 2, 3],
                "original fixture event sequence differs")
        require(metadata[3] == rows[-1][2], "original fixture head differs")
        journals.append((path, journal, rows))
        (directory / f"snapshot-{index + 1}.raw").write_bytes(snapshot)
    return reference, journals, {
        "writer": file_identity(generator), "reference": file_identity(reference),
        "settlement_library": file_identity(settlement),
        "borsh_library": file_identity(borsh), "serde_json_library": file_identity(serde),
        "sqlite_library": file_identity(Path(native[7:]) / "libsqlite3.a"),
    }


def physical_snapshot(path):
    # Only this gate transports its own disposable SQLite fixtures. This Python
    # transport is not part of the HIA runtime and is not a migrated public owner.
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("BEGIN")
        [metadata] = connection.execute(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchall()
        rows = connection.execute(
            "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall()
        connection.rollback()
    journal, configuration, sequence, root = metadata
    raw = journal + configuration + struct.pack("<Q", sequence) + root
    raw += b"".join(struct.pack("<Q", number) + digest + struct.pack("<Q", len(event)) + event
                    for number, event, digest in rows)
    return raw, metadata, rows


def normal_cases(output, journals):
    directory = output / "cases"
    directory.mkdir()
    cases = []
    configuration = output / "configuration.borsh"
    configuration.write_bytes(CONFIGURATION)

    def add(name, template, history, key, *, reobserve=False):
        path, journal, _ = template
        target = directory / (name + ".sqlite")
        shutil.copyfile(path, target)
        install_history(target, journal, history, CONFIGURATION)
        snapshot, metadata, rows = physical_snapshot(target)
        raw = request(journal, CONFIGURATION, key, snapshot)
        (directory / (name + ".request.raw")).write_bytes(raw)
        cases.append({"name": name, "database": target, "journal": journal, "query": key,
                      "snapshot": snapshot, "request": raw, "physical": (metadata, rows),
                      "reobserve": reobserve})
    for index, template in enumerate(journals):
        events, context = fixture(template[2][0][1])
        add(f"original-public-journal-{index + 1}", template,
            [row[1] for row in template[2]], context["record"])

    template = journals[0]
    events, context = fixture(template[2][0][1])
    key = context["record"]
    # These are ordinary typed replay fixtures, using the original complete
    # State::apply through public open/readback as the independent admission.
    # Distinct legal measurements make a mistaken reservation fallback visible.
    events[3] = events[3][:-32] + struct.pack("<4Q", 7, 9, 11, 13)
    paid_tags = (0, 1, 2, 3, 6, 7)
    for length in range(1, len(paid_tags) + 1):
        add(f"paid-history-prefix-{length}", template,
            [events[tag] for tag in paid_tags[:length]], key, reobserve=length == 6)

    failures = (
        ("unknown-full-reservation", b"\x02" + b"u" * 32 + b"\x00"),
        ("measured-zero", b"\x01" + b"z" * 32 + b"\x01" + bytes(32)),
        ("measured-overrun", b"\x03" + b"o" * 32 + b"\x01" + struct.pack("<4Q", 1500, 2500, 4000, 8000)),
    )
    for name, payload in failures:
        history = [events[0], events[1], events[2], b"\x04" + key + payload]
        add(name, template, history, key)
        add(name + "-then-cancel", template, history + [events[5]], key)
    add("some-zero-cancellation", template, [events[0], b"\x05" + key + bytes(32)], key)
    add("cancel-after-verified-keeps-measurement", template,
        [events[tag] for tag in (0, 1, 2, 3, 5)], key)

    # A genuine second original statement advances the global observed anchor.
    # The first record's payment must retain its own earlier 176-byte anchor.
    second, second_context = fixture(journals[1][2][0][1])
    later_anchor = (second[0][1:97] + bytes([44]) * 32 + bytes([45]) * 32
                    + struct.pack("<QQ", 2, 2))
    later_prepare = b"\x00" + later_anchor + second[0][177:]
    complete = [events[tag] for tag in paid_tags] + [later_prepare]
    add("historical-payment-keeps-event-anchor", template, complete, key)
    add("second-record-unprepared-fields-remain-absent", template, complete, second_context["record"])
    require(len(cases) == 18, "normal fixture roster changed")
    return configuration, cases


def qualify(output):
    output = Path(output)
    require(output.is_absolute() and not output.exists() and not output.is_symlink(),
            "evidence directory must be absolute and fresh")
    output.mkdir(parents=True)
    started = time.monotonic()
    report = {
        "schema": "trnm.generation-readback-core-normal.v8", "status": "RUNNING",
        "scope": "historical-readback-core-normal-domain-only",
        "full_public_api_migrated": False, "native_sqlite_snapshot_owner": False,
        "live_recovery_fence_authorization": False, "all_error_equivalence": False,
        "fault_injection": False, "stress_or_fuzz": False,
        "runtime_host_business_proxy": False, "fresh_original_public_reference": False,
        "cases": [], "native_builds": {}, "commands": [],
    }
    commands = Commands(output)
    try:
        require(not sys.flags.optimize and os.environ.get("PYTHONOPTIMIZE") in (None, "", "0"),
                "normal qualification refuses optimized Python")
        compiler = os.environ.get("HIA_NATIVE_COMPILER")
        require(compiler and os.environ.get("HIA_NATIVE_COMPILER_SHA256") == COMPILER_SHA256,
                "explicit pinned actual HIA compiler required")
        require(file_identity(compiler)["sha256"] == COMPILER_SHA256, "HIA compiler bytes differ")
        report["compiler"] = {"path": compiler, **file_identity(compiler)}
        report["source_before"] = source_snapshot()
        head = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        report["git_before"] = head
        reference, journals, original = originals(output, commands)
        report["original"] = original
        config, cases = normal_cases(output, journals)
        native_results = {case["name"]: {} for case in cases}
        with ExitStack() as stack:
            for backend in ("selfhost", "direct"):
                image = stack.enter_context(NativeModule(CORE, byte_exports=("f0",), backend=backend))
                copy = output / (backend + ".so")
                shutil.copyfile(image.library, copy)
                require(file_identity(copy)["sha256"] == image.artifact_sha256, "retained native image differs")
                save(output / (backend + "-build.json"), image.receipt)
                report["native_builds"][backend] = {
                    "image": file_identity(copy), "image_path": copy.name,
                    "receipt": file_identity(output / (backend + "-build.json")),
                    "receipt_path": backend + "-build.json",
                }
                for case in cases:
                    buffer = b"\xa5" * (MAX_PUBLICATION + 11)
                    work = b"\x6b" * (WORK_BYTES + 9)
                    got = image.call("f0", [case["request"], buffer, work], timeout=60).require_returned()
                    (output / "cases" / (case["name"] + "." + backend + ".output.raw")).write_bytes(got.arguments[1])
                    require(got.value == 0, "normal HIA readback refused: " + case["name"])
                    require(got.arguments[0] == case["request"], "readback changed captured input")
                    size = BODY_HEADER + int.from_bytes(got.arguments[1][4:8], "little")
                    raw = got.arguments[1][:size]
                    require(got.arguments[1][size:] == buffer[size:], "native output suffix changed")
                    require(got.arguments[2][WORK_BYTES:] == work[WORK_BYTES:], "native work suffix changed")
                    fields = publication(raw, expected_journal=case["journal"],
                                         expected_query=case["query"], expected_snapshot=case["snapshot"])
                    native_results[case["name"]][backend] = {"raw": raw, "fields": fields}
        # Native calls are complete before the original readback values are
        # obtained. They are never used as a native selector or proposed state.
        for case in cases:
            arguments = [reference, case["database"], config, case["query"].hex()]
            before = commands(arguments)
            require(not before.stderr, "original public readback wrote diagnostics")
            repeat = commands([*arguments, "--reobserve-public" if case["reobserve"] else "--repeat-public"])
            require(not repeat.stderr and repeat.stdout == before.stdout,
                    "original public replay/reobservation changed historical readback")
            snapshot_after, metadata_after, rows_after = physical_snapshot(case["database"])
            require(snapshot_after == case["snapshot"] and (metadata_after, rows_after) == case["physical"],
                    "normal public replay appended or changed history")
            row = {"name": case["name"], "query": case["query"].hex(),
                   "request": identity(case["request"]), "original_body": identity(before.stdout),
                   "original_repeat_body": identity(repeat.stdout),
                   "original_public_reobservation": case["reobserve"], "backends": {}}
            for backend, result in native_results[case["name"]].items():
                fields = compare_original_fields(result["raw"][BODY_HEADER:], before.stdout)
                require(tuple(fields) == FIELD_NAMES, "complete readback fields missing")
                row["backends"][backend] = {"publication": identity(result["raw"]), "fields": fields}
            require(native_results[case["name"]]["selfhost"]["raw"]
                    == native_results[case["name"]]["direct"]["raw"],
                    "native backends disagree")
            report["cases"].append(row)
        report["source_after"] = source_snapshot()
        report["git_after"] = commands(["git", "rev-parse", "HEAD", "HEAD^{tree}"]).stdout.decode().splitlines()
        require(report["source_before"] == report["source_after"] and head == report["git_after"],
                "qualification source interval changed")
        report.update(status="NORMAL_CORE_PASS", fresh_original_public_reference=True,
                      normal_cases=18, native_calls=36, complete_original_fields=9,
                      original_public_replay_checks=18, original_public_reobservations=1,
                      unicode_job_preserved=True, opaque_settlement_wire_preserved=True,
                      historical_payment_own_anchor_preserved=True,
                      resource_priority_and_unclipped_measurements_compared=True,
                      source_unchanged=True)
    except BaseException:
        report.update(status="FAIL", traceback=traceback.format_exc())
        raise
    finally:
        report["commands"] = commands.rows
        report["seconds"] = time.monotonic() - started
        save(output / "result.json", report)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = qualify(args.output)
    print(json.dumps({key: report[key] for key in ("status", "normal_cases", "native_calls")}, sort_keys=True))


if __name__ == "__main__":
    main()
