"""Ordinary existing-journal acceptance with frozen original lifecycle fixtures.

This component check exercises normal execution. It does not replace a frozen
qualification, extend a failure/interruption result, or retire the Rust owner.
"""
from __future__ import annotations

import argparse
from contextlib import closing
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
import traceback

from hia.platform.generation_sqlite_owner_v7.build import LinkedOwner, bind_sources
from hia.platform.generation_sqlite_owner_v7.fixture_host import frame
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import expected as checkpoint
from hia.tests.test_settlement_generation_replay_dispatch_v2 import (
    REFERENCE as DISPATCH_REFERENCE, fixture as event_fixture, frame as projection, observe,
)
from hia.tests.test_settlement_generation_replay_local_v2 import reference
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_settlement_generation_sqlite_owner_v2 import (
    CANARY, cold_reference, install_history, root_after,
)
from hia.tests.test_settlement_generation_sqlite_owner_v4 import connection_reference, delete_mode

BRANCHES = (
    ("payment", (0, 1, 2, 3, 6, 7), (1, 3, 7, 15, 79, 207)),
    ("failure", (0, 1, 2, 4, 5), (1, 3, 7, 23, 55)),
    ("cancel", (0, 5), (1, 33)),
)


def need(value, reason):
    if not value:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def physical(path):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        mode = db.execute("PRAGMA journal_mode").fetchone()[0]
        meta = db.execute(
            "SELECT journal,configuration,sequence,root FROM native_generation_meta_v2").fetchone()
        rows = db.execute(
            "SELECT sequence,payload,root FROM native_generation_events_v2 ORDER BY sequence").fetchall()
    return mode, meta, rows


def no_sidecars(path):
    return not any(path.with_name(path.name + suffix).exists()
                   for suffix in ("-wal", "-shm", "-journal"))


def checked_trace(raw):
    need(raw and len(raw) % 40 == 0, "Actual provider trace extent differs")
    rows = [list(words) for words in struct.iter_unpack("<5Q", raw)]
    for action, phase, op, width, code in rows:
        need(1 <= action <= 5 and 24 <= width <= 16408, "Actual provider trace escaped its bounds")
        if op == 7:
            need(code in (100, 101), "Successful SQLite STEP was neither ROW nor DONE")
        elif action == 1 and phase in (30, 31, 32, 33) and op == 15:
            # Exact gsf_stat contract: absent sidecars report real ENOENT.
            need(width == 24 and code in (0, 2), "Unexpected actual filesystem inspection result")
        else:
            need(code == 0, "Actual normal provider operation failed")
    opens = [row for row in rows if row[2] == 2]
    closes = [row for row in rows if row[2] == 3]
    need(opens == [[1, 1, 2, 24, 0]], "Existing owner did not acquire exactly one real handle")
    need(closes == [[5, 23, 3, 24, 0]] and rows[-1] == closes[0],
         "Final replay did not close the actual handle exactly once")
    need({row[0] for row in rows} == {1, 2, 3, 4, 5},
         "Snapshot, append, precommit, commit or final replay was omitted")
    policy = [row for row in rows if 60 <= row[1] <= 65]
    expected = [[1, 60, 4, 24, 0]]
    for query in range(7):
        expected += [[1, 61, 5, 24, 0], [1, 62, 7, 24, 101 if query == 0 else 100]]
        if query:
            expected += [[1, 63, 8, 27 if query == 5 else 32, 0], [1, 64, 7, 24, 101]]
        expected += [[1, 65, 9, 24, 0]]
    need(policy == expected, "Original policy response order, widths or statuses differ")
    return rows


def recorded_run(args, output, label, **options):
    try:
        done = subprocess.run(args, capture_output=True, check=False, **options)
    except subprocess.TimeoutExpired as error:
        for name in ("stdout", "stderr"):
            raw = getattr(error, name, None) or b""
            (output / (label + "." + name)).write_bytes(raw.encode() if isinstance(raw, str) else raw)
        raise
    (output / (label + ".stdout")).write_bytes(done.stdout)
    (output / (label + ".stderr")).write_bytes(done.stderr)
    return done


def invoke(image, directory, path, identity, event, output, label, observed):
    message = {"directory": str(directory), "database": str(path),
               "image": [str(image.library), image.artifact_sha256],
               "input": frame(identity, CONFIG, event, path).hex()}
    env = {key: value for key, value in os.environ.items() if not key.startswith("TRNM_GHO_")}
    args = [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v7.fixture_host"]
    raw_input = json.dumps(message, sort_keys=True).encode()
    (output / (label + ".stdin")).write_bytes(raw_input)
    trace = output / (label + "-trace.bin")
    if observed:
        with trace.open("xb") as stream:
            env["TRNM_GHO_TRACE_FD"] = str(stream.fileno())
            done = recorded_run(args, output, label, cwd=ROOT, input=raw_input,
                                timeout=45, env=env, pass_fds=(stream.fileno(),))
    else:
        done = recorded_run(args, output, label, cwd=ROOT, input=raw_input,
                            timeout=45, env=env)
    need(done.returncode == 0 and not done.stderr,
         f"Native fixture failed: {done.returncode}: {done.stderr!r}")
    value = json.loads(done.stdout)
    need(value["status"] == 0, f"Native normal operation refused: {value['status']}")
    public = bytes.fromhex(value["output"])
    need(len(public) == 64 and public[40:] == CANARY[40:], "Native output extent or suffix differs")
    raw = trace.read_bytes() if observed else None
    return public[:40], raw


def rust_run(args, output, label):
    done = recorded_run([str(item) for item in args], output, label, timeout=30)
    need(done.returncode == 0 and not done.stderr,
         f"Original Rust observation failed: {done.returncode}: {done.stderr!r}")
    return done.stdout


def cold_check(binary, path, identity, sequence, root, record, flags, output, label):
    raw = rust_run([binary, path, "16", record.hex()], output, label)
    context = hashlib.sha512(b"TRNM/M12/full-generation-recovery/context/v3\0"
                             + len(CONFIG).to_bytes(8, "big") + CONFIG + identity).digest()
    point = checkpoint(context, sequence, root)
    wanted = b"\0" + point[:8][::-1] + point[8:] + record + bytes([flags])
    need(raw == wanted, "Untouched original Rust cold replay/checkpoint/record flags differ")
    return sha(raw)


def original_policy(binary, path, identity, sequence, root, output, label, event=None):
    args = [binary, path]
    if event is not None:
        event_file = output / (label + ".event")
        event_file.write_bytes(event)
        args.append(event_file)
    raw = rust_run(args, output, label)
    need(len(raw) >= 29 and raw[0] == 0, "Original public open or update refused")
    policy = struct.unpack_from("<3Q", raw, 1)
    width = struct.unpack_from("<I", raw, 25)[0]
    mode = raw[29:29 + width]
    need(len(raw) == 101 + width and policy == (5000, 2, 0) and mode == b"wal",
         "Original connection policy differs")
    need(raw[29 + width:61 + width] == identity
         and struct.unpack_from("<Q", raw, 61 + width)[0] == sequence
         and raw[69 + width:101 + width] == root, "Original journal head differs")
    return {"busy_timeout_ms": policy[0], "synchronous": policy[1],
            "trusted_schema": policy[2], "journal_mode": mode.decode(), "stdout_sha256": sha(raw)}


def run(output, backends=("direct", "selfhost"), *, provider_directory=None):
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists(), "Fresh canonical output required")
    need(output != ROOT and ROOT not in output.parents, "Runtime output must be outside checkout")
    need(backends and len(set(backends)) == len(backends)
         and set(backends) <= {"direct", "selfhost"}, "Unknown normal backend selection")
    subprocess.run(["bash", str(ROOT / "scripts/project-preflight.sh"), "--dev"],
                   cwd=ROOT, check=True, capture_output=True, timeout=30)
    output.mkdir(parents=True, mode=0o700)
    receipt = {"schema": "trnm.hia.generation-owner-normal.v7", "status": "FAIL",
               "backends": list(backends), "cases": [], "source_before": {},
               "runtime_c_carrier": False, "frozen_v4_baseline_reexecuted": False,
               "native_invocations": 0, "original_full_qualification": False,
               "production_node_qualified": False, "rust_owner_retired": False,
               "public_make_replay_migrated": False, "database_initialization_qualified": False,
               "full_failure_qualification": False, "full_capacity_qualification": False}

    def progress(stage):
        print(json.dumps({"generation_owner_v7": stage}), flush=True)

    try:
        inputs = bind_sources()
        receipt["source_before"] = {str(path): sha(raw) for path, raw in inputs.items()}
        directory = Path(tempfile.mkdtemp(prefix="m12-sqlite-owner-v7-", dir=output)).resolve()
        originals = directory / "original"
        originals.mkdir(mode=0o700)
        progress("original_rust_histories")
        journals = original(originals)
        progress("original_rust_cold_and_public_connection")
        cold = cold_reference(directory)
        connection = connection_reference(directory)
        oracle_dir = directory / "oracle"
        oracle_dir.mkdir(mode=0o700)
        oracle = reference(oracle_dir, adapter=DISPATCH_REFERENCE)
        receipt["original_binaries"] = {
            str(path): sha(path.read_bytes())
            for path in (originals / "original-generation-event-root", cold, connection, oracle)}
        lifecycles = []
        for index, (identity, rows, context_hash, point) in enumerate(journals):
            events, context = event_fixture(rows[0][1])
            events[:3] = [row[1] for row in rows]
            record = context["record"]
            lifecycles.append((identity, events, record))
            fixture_row = {"identity": identity.hex(), "events": [event.hex() for event in events],
                           "record": record.hex(), "original_context": context_hash.hex(),
                           "original_checkpoint": point.hex()}
            (output / f"original-fixture-{index}.json").write_text(
                json.dumps(fixture_row, indent=2, sort_keys=True) + "\n")
            for branch, tags, _flags in BRANCHES:
                history = [events[tag] for tag in tags]
                results = observe(oracle, [projection(event, cfg=CONFIG[:96], cap=16)
                                          for event in history], history=True)
                need(len(results) == len(history) and all(code == 0 for code, _ in results),
                     "Frozen ordinary lifecycle differs from the original Rust replay")
                (output / f"original-dispatch-{index}-{branch}.json").write_text(json.dumps(
                    [{"status": code, "state": state.hex()} for code, state in results],
                    indent=2, sort_keys=True) + "\n")
        if provider_directory is None:
            progress("native_provider")
            provider = ProviderBuild(provider_dependencies(), output / "provider").run()
            receipt["provider_origin"] = "fresh_build"
        else:
            progress("check_explicit_retained_provider")
            provider_directory = Path(provider_directory).absolute()
            need(provider_directory.resolve(strict=True) == provider_directory,
                 "Canonical retained provider directory required")
            provider = provider_directory / "provider.so"
            receipt["provider_origin"] = "explicit_retained_build"
        reader = Reader()
        check_provider(reader.read, provider.parent, ROOT)
        provider_report = (provider.parent / "build.json").read_bytes()
        receipt.update(provider_sha256=sha(provider.read_bytes()),
                       provider_build_receipt_sha256=sha(provider_report),
                       provider_directory=str(provider.parent))
        observed_streams, unit_text, seen_tags = {}, {}, set()
        for backend in backends:
            for observed in (False, True):
                profile = backend + ("-observed" if observed else "-plain")
                progress("build_" + profile)
                with LinkedOwner(backend, provider.parent, observed=observed,
                                 output=output / profile) as image:
                    text = {role: row["text_sha256"] for role, row in image.receipt["units"].items()}
                    need(backend not in unit_text or unit_text[backend] == text,
                         "Plain/observed artifacts changed the frozen HIA units")
                    unit_text[backend] = text
                    index = int(observed)
                    identity, events, record = lifecycles[index]
                    case = {"backend": backend, "observed": observed, "profile": profile,
                            "journal_identity": identity.hex(), "artifact_sha256": image.artifact_sha256,
                            "branches": [], "original_public_updates": []}
                    receipt["cases"].append(case)
                    for branch, tags, flags in BRANCHES:
                        path = directory / (profile + "-" + branch + ".sqlite")
                        shutil.copyfile(originals / f"events-{index + 1}.sqlite", path)
                        install_history(path, identity, ())
                        delete_mode(path)
                        need(physical(path) == ("delete", (identity, CONFIG, 0, bytes(32)), []),
                             "Ordinary fixture is not an existing empty original journal in DELETE mode")
                        history_rows, previous = [], bytes(32)
                        branch_row = {"name": branch, "initial_mode": "delete", "operations": []}
                        case["branches"].append(branch_row)
                        progress("execute_" + profile + "_" + branch)
                        for sequence, (tag, bits) in enumerate(zip(tags, flags, strict=True), 1):
                            event = events[tag]
                            label = f"{profile}-{branch}-{sequence}"
                            public, actual_trace = invoke(
                                image, directory, path, identity, event, output, label, observed)
                            digest = root_after(identity, previous, sequence, event)
                            need(public == struct.pack("<Q", sequence) + digest,
                                 "Native committed sequence/root differs from original journal format")
                            history_rows.append((sequence, event, digest))
                            need(no_sidecars(path), "Native final close retained a journal sidecar")
                            live = ("wal", (identity, CONFIG, sequence, digest), history_rows)
                            need(physical(path) == live, "Actual native Event journal differs")
                            original_sha = cold_check(cold, path, identity, sequence, digest,
                                                      record, bits, output, label + "-cold")
                            need(no_sidecars(path) and physical(path) == live,
                                 "Original cold replay changed the native journal")
                            operation = {"sequence": sequence, "tag": tag, "event_sha256": sha(event),
                                         "root": digest.hex(), "record_flags": bits,
                                         "input_output_guards": True, "original_cold_reopen": True,
                                         "original_cold_stdout_sha256": original_sha}
                            if actual_trace is not None:
                                rows = checked_trace(actual_trace)
                                operation.update(actual_provider_trace=rows,
                                                 trace_sha256=sha(actual_trace),
                                                 one_open_one_close=True,
                                                 frozen_hia_policy_values_accepted=True)
                                observed_streams.setdefault((branch, sequence), {})[backend] = actual_trace
                            branch_row["operations"].append(operation)
                            receipt["native_invocations"] += 1
                            seen_tags.add(tag)
                            previous = digest
                        branch_row["original_policy"] = original_policy(
                            connection, path, identity, len(tags), previous,
                            output, profile + "-" + branch + "-original-open")
                        need(no_sidecars(path) and physical(path) == live,
                             "Original policy observation changed the native history")
                        branch_row["database_sha256"] = sha(path.read_bytes())
                    # Original public methods execute against matching native prefixes.
                    for name, prefix, event in (
                            ("bind_job", events[:2], events[2]),
                            ("cancel", events[:1], events[5])):
                        path = directory / (profile + "-original-" + name + ".sqlite")
                        shutil.copyfile(originals / f"events-{index + 1}.sqlite", path)
                        install_history(path, identity, prefix)
                        expected_rows, previous = [], bytes(32)
                        for sequence, payload in enumerate([*prefix, event], 1):
                            previous = root_after(identity, previous, sequence, payload)
                            expected_rows.append((sequence, payload, previous))
                        policy = original_policy(connection, path, identity, len(expected_rows), previous,
                                                 output, profile + "-original-" + name, event)
                        need(physical(path) == ("wal", (identity, CONFIG, len(expected_rows), previous),
                                                expected_rows), "Original public update journal differs")
                        case["original_public_updates"].append(
                            {"operation": name, "sequence": len(expected_rows),
                             "root": previous.hex(), "policy": policy,
                             "same_raw_events_and_root_as_native_prefix": True})
        need(seen_tags == set(range(8)), "Normal acceptance omitted an original Event variant")
        if set(backends) == {"direct", "selfhost"}:
            need(len(observed_streams) == 13 and all(
                set(streams) == set(backends) and streams["direct"] == streams["selfhost"]
                for streams in observed_streams.values()), "Observed backend provider streams differ")
            receipt["direct_selfhost_observed_streams_equal"] = True
        else:
            receipt["direct_selfhost_observed_streams_equal"] = False
        receipt["source_after"] = {str(path): sha(path.read_bytes()) for path in inputs}
        need(receipt["source_before"] == receipt["source_after"], "Source changed during normal acceptance")
        need((provider.parent / "build.json").read_bytes() == provider_report,
             "Provider build receipt changed during normal acceptance")
        check_provider(Reader().read, provider.parent, ROOT)
        bind_sources()
        receipt.update(status="PASS", all_eight_original_event_tags=True,
                       original_public_bind_cancel_parity=True,
                       original_cold_replay_after_every_native_event=True,
                       plain_observed_hia_machine_text_equal=True,
                       scope="bounded ordinary existing-journal component acceptance")
        progress("PASS")
        return receipt
    except BaseException as error:
        receipt["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        if isinstance(error, (subprocess.CalledProcessError, subprocess.TimeoutExpired)):
            for name in ("stdout", "stderr"):
                raw = getattr(error, name, None)
                if raw is not None:
                    (output / ("failure-" + name)).write_bytes(raw.encode() if isinstance(raw, str) else raw)
        raise
    finally:
        (output / "normal.json").write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--backend", choices=("direct", "selfhost"), action="append")
    parser.add_argument("--provider", type=Path, help="Explicit retained provider build; fully rechecked")
    args = parser.parse_args()
    run(args.output, tuple(args.backend) if args.backend else ("direct", "selfhost"),
        provider_directory=args.provider)


if __name__ == "__main__":
    main()
