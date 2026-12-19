"""Normal component acceptance: actual initialization, held append and Rust reopen.

This is a new, narrowly scoped component check. It does not replace any frozen
qualification, failure-injection suite, production owner gate or retirement test.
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

from hia.platform.generation_sqlite_owner_v6.build import LinkedOwner, bind_sources
from hia.platform.generation_sqlite_owner_v6.fixture_host import frame
from hia.platform.generation_sqlite_owner_v6.binding import BASE, pinned, normal_trace
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.test_settlement_generation_event_root_v2 import original, expected, raw_event
from hia.tests.test_settlement_generation_recovery_checkpoint_v3 import expected as checkpoint
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_observation_v2 import CONFIG, ROOT, provider_dependencies
from hia.tests.test_task_operation_binding_v2 import execute

HERE = Path(__file__).resolve().parent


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


def normal_provider_status(row):
    action, phase, opcode, width, code = row
    if opcode == 7:
        return code in (100, 101)  # Real SQLite ROW / DONE.
    if action == 6 and phase in (40, 41, 42, 43) and opcode == 15:
        # The original initializer explicitly admits ENOENT for its fresh path
        # and absent sidecars. This is an actual filesystem result, not an error
        # substituted by the qualification driver.
        return width == 24 and code in (0, 2)
    return code == 0


def invoke(image, fixture, path, event, *, trace=None):
    message = {"directory": str(fixture), "database": str(path),
               "image": [str(image.library), image.artifact_sha256],
               "input": frame(CONFIG, event, path).hex()}
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("TRNM_GHO_")}
    args = [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_owner_v6.fixture_host"]
    if trace is None:
        done = subprocess.run(args, cwd=ROOT, input=json.dumps(message), text=True,
                              capture_output=True, timeout=45, env=env)
    else:
        with trace.open("xb") as stream:
            env["TRNM_GHO_TRACE_FD"] = str(stream.fileno())
            done = subprocess.run(args, cwd=ROOT, input=json.dumps(message), text=True,
                                  capture_output=True, timeout=45, env=env,
                                  pass_fds=(stream.fileno(),))
    path.with_suffix(".stdout").write_text(done.stdout)
    path.with_suffix(".stderr").write_text(done.stderr)
    need(done.returncode == 0 and not done.stderr,
         f"Native fixture failed: {done.returncode}: {done.stderr}")
    result = json.loads(done.stdout)
    need(result["status"] == 0, f"Native normal operation refused: {result['status']}")
    output = bytes.fromhex(result["output"])
    need(len(output) == 96 and output[72:] == b"\xa5" * 24,
         "Native normal output extent differs")
    return output[:72]


def run(output, backends=("direct", "selfhost"), *, provider_directory=None):
    output = Path(output).absolute()
    need(output.resolve() == output and not output.exists(), "Fresh canonical output required")
    need(output != ROOT and ROOT not in output.parents, "Runtime output must be outside checkout")
    need(backends and len(set(backends)) == len(backends)
         and set(backends) <= {"direct", "selfhost"}, "Unknown normal backend selection")
    subprocess.run(["bash", str(ROOT / "scripts/project-preflight.sh"), "--dev"],
                   cwd=ROOT, check=True, capture_output=True, timeout=30)
    output.mkdir(parents=True, mode=0o700)
    receipt = {"schema": "trnm.hia.generation-owner-normal.v6", "status": "FAIL",
               "backends": list(backends), "cases": [], "source_before": {},
               "same_connection_initialization_append": False,
               "runtime_c_carrier": False, "frozen_v5_baseline_reexecuted": False,
               "v5_normal_receipt_sha256": sha(pinned(BASE + "normal.json")),
               "original_full_qualification": False, "production_node_qualified": False,
               "rust_owner_retired": False}

    def progress(stage):
        print(json.dumps({"generation_owner_v6": stage}), flush=True)

    try:
        inputs = bind_sources()
        for file in (Path(__file__).resolve(), HERE / "fixture_host.py"):
            inputs[file] = file.read_bytes()
        receipt["source_before"] = {str(path): sha(raw) for path, raw in inputs.items()}
        fixture = Path(tempfile.mkdtemp(prefix="m12-sqlite-owner-v6-", dir=output)).resolve()
        original_dir = fixture / "original"
        original_dir.mkdir(mode=0o700)
        progress("original_rust_events")
        histories = original(original_dir)
        progress("original_rust_cold_probe")
        probe = cold_probe(fixture)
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
        receipt["provider_sha256"] = sha(provider.read_bytes())
        provider_report = (provider.parent / "build.json").read_bytes()
        receipt["provider_build_receipt_sha256"] = sha(provider_report)
        receipt["provider_directory"] = str(provider.parent)
        identities = set()
        for backend in backends:
            oracle = fixture / (backend + "-oracle")
            oracle.mkdir(mode=0o700)
            observed_rows = []
            for index, observed in enumerate((False, True), 1):
                profile = backend + ("-observed" if observed else "-plain")
                progress("build_" + profile)
                with LinkedOwner(backend, provider.parent, observed=observed,
                                 output=output / profile) as image:
                    path = fixture / (profile + ".sqlite")
                    if observed:
                        path.touch(mode=0o600)
                        need(path.stat().st_size == 0, "Expected a physically empty database")
                    else:
                        need(not path.exists(), "Expected a fresh absent database")
                    event = histories[index - 1][1][0][1]
                    trace = output / (profile + "-trace.bin") if observed else None
                    progress("execute_" + profile)
                    answer = invoke(image, fixture, path, event, trace=trace)
                    identity = answer[:32]
                    sequence = int.from_bytes(answer[32:40], "little")
                    root = answer[40:72]
                    need(identity != bytes(32) and identity not in identities,
                         "Independent initializations did not produce distinct stored identities")
                    identities.add(identity)
                    need(sequence == 1 and root == expected(raw_event(identity, bytes(32), 1, event)),
                         "Actual first event root differs from independent original format")
                    need(no_sidecars(path), "Native final close left an unobserved SQLite sidecar")
                    live = physical(path)
                    need(live == ("wal", (identity, CONFIG, 1, root), [(1, event, root)]),
                         "Actual native committed journal differs")
                    context = hashlib.sha512(b"TRNM/M12/full-generation-recovery/context/v3\0"
                                             + len(CONFIG).to_bytes(8, "big") + CONFIG + identity).digest()
                    cold = execute([probe, path])
                    need(not cold.stderr and cold.stdout == checkpoint(context, 1, root),
                         "Untouched original Rust could not cold-reopen the native journal")
                    need(no_sidecars(path) and physical(path) == live,
                         "Original cold read changed the logical native journal")
                    case = {"backend": backend, "observed": observed,
                            "initial_path": "physically_empty" if observed else "absent",
                            "artifact_sha256": image.artifact_sha256,
                            "journal_identity": identity.hex(), "event_sha256": sha(event),
                            "sequence": sequence, "root": root.hex(),
                            "database_sha256": sha(path.read_bytes()),
                            "original_cold_reopen": True, "input_output_guards": True}
                    if trace is not None:
                        raw = trace.read_bytes()
                        need(raw == normal_trace(backend),
                             "Actual provider flow differs from the frozen v5 normal trace")
                        case["frozen_v5_provider_trace_equal"] = True
                        need(raw and len(raw) % 40 == 0, "Actual provider trace extent differs")
                        rows = [list(words) for words in struct.iter_unpack("<5Q", raw)]
                        opens = [row for row in rows if row[2] == 2]
                        closes = [row for row in rows if row[2] == 3]
                        need(len(opens) == 1 and opens[0][0] == 6 and opens[0][4] == 0,
                             "Initialization did not own exactly one successful provider open")
                        need(len(closes) == 1 and closes[0][0] == 5 and closes[0][4] == 0,
                             "Final replay did not own exactly one successful provider close")
                        need(rows[-1] == closes[0] and all(normal_provider_status(row) for row in rows),
                             "Actual successful trace contains a failed or post-close operation")
                        need({1, 2, 3, 4, 5, 6} <= {row[0] for row in rows},
                             "Held snapshot, append, precommit, commit or final replay was omitted")
                        case["actual_provider_trace"] = rows
                        case["one_open_one_close"] = True
                    shutil.copyfile(path, oracle / f"events-{index}.sqlite")
                    observed_rows.append((identity, live[2], case))
                    receipt["cases"].append(case)
            progress("original_rust_continue_" + backend)
            continued = original(oracle)
            for (identity, rows, case), (rust_identity, rust_rows, _, _) in zip(
                    observed_rows, continued, strict=True):
                need(rust_identity == identity and rust_rows[:1] == rows,
                     "Original public Prepare replay did not preserve the native first event")
                need([row[0] for row in rust_rows] == [1, 2, 3],
                     "Original public Begin/Bind did not continue the native journal")
                case["original_public_prepare_replay_begin_bind"] = True
                case["original_continued_root"] = rust_rows[-1][2].hex()
        receipt["source_after"] = {str(path): sha(path.read_bytes()) for path in inputs}
        need(receipt["source_before"] == receipt["source_after"], "Source changed during normal acceptance")
        need((provider.parent / "build.json").read_bytes() == provider_report,
             "Provider build receipt changed during normal acceptance")
        after_provider = Reader()
        check_provider(after_provider.read, provider.parent, ROOT)
        bind_sources()
        receipt.update(status="PASS", same_connection_initialization_append=True)
        progress("PASS")
        return receipt
    except BaseException as error:
        receipt["failure"] = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
        if isinstance(error, subprocess.CalledProcessError):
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
    parser.add_argument("--provider", type=Path,
                        help="Explicit existing native provider build directory; fully rechecked")
    args = parser.parse_args()
    run(args.output, tuple(args.backend) if args.backend else ("direct", "selfhost"),
        provider_directory=args.provider)


if __name__ == "__main__":
    main()
