"""Original path admission and real SQLite writes in one native continuation."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import signal
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_state_import_snapshot_shadow import _build_original
from hia.tests.test_state_import_sqlite_cold_read import EXPECTED, OWNER, ROOT, projection
from hia.tests.test_state_import_sqlite_delete_write import original_rows
from hia.tests.test_state_import_sqlite_mixed_write import proposal_record
from hia.tests.test_state_import_sqlite_vector_write import rollback_bad_successor


def write_proposal(before, after, kind):
    """Frame actual original observations; this function cannot authorize a write."""
    previous = {row[:2]: row for row in original_rows(before)}
    successor = {row[:2]: row for row in original_rows(after)}
    count = int.from_bytes(after[192:200], "big")
    records = []
    for key in sorted(previous.keys() | successor.keys()):
        old, new = previous.get(key), successor.get(key)
        if old == new:
            continue
        if new is None:
            tag, value = b"DEL1M13!", b""
        elif old is None:
            tag, value = b"INS1M13!", new[3]
            old = (*key, bytes(32), b"")
        else:
            tag, value = b"UPD1M13!", new[3]
        records.append(proposal_record(tag, old, value, after, count))
    if kind == "empty":
        if records:
            raise ValueError("Expected the unchanged original rowset")
        prefix = b""
    elif kind in ("delete", "insert", "update"):
        if len(records) != 1:
            raise ValueError("Expected one original row effect")
        prefix = records[0][:256] if kind == "delete" else records[0]
    elif kind == "mixed":
        if [row[:8] for row in records] != [b"DEL1M13!", b"INS1M13!", b"UPD1M13!"]:
            raise ValueError("Original mixed fixture changed")
        prefix = b"BAT1M13!" + b"".join(records)
    elif kind == "vector":
        if not 1 <= len(records) <= 8:
            raise ValueError("Expected the retained one-to-eight fixture profile")
        prefix = b"VEC1M13!" + struct.pack("<Q", len(records)) + b"".join(records)
    else:
        raise ValueError("Unknown retained original write fixture")
    metadata = (projection(before)[:489] + projection(after)[:489]).encode()
    return prefix + metadata + after[96:128] + after[208:240], records


class StateImportSqliteCheckedWrite(unittest.TestCase):
    def test_original_all_write_modes_retain_checked_path_and_transaction_behavior(self):
        started = time.monotonic()
        evidence_name = os.environ.get("HIA_CHECKED_WRITE_EVIDENCE")
        evidence = Path(evidence_name) if evidence_name is not None else None
        if evidence is not None:
            self.assertTrue(evidence.is_absolute())
            evidence.mkdir(mode=0o700)

        def record(kind, value):
            if evidence is not None:
                with (evidence / "observations.jsonl").open("a") as stream:
                    stream.write(json.dumps({"kind": kind, "value": value}, sort_keys=True) + "\n")

        counts = {"native": 0, "original": 0, "accepted": 0, "refused": 0, "process_kills": 0}
        with tempfile.TemporaryDirectory(prefix="m13-sqlite-checked-write-") as tmp, NativeModule(
            OWNER / "checked_write.hepta", byte_exports=("f0",), backend="selfhost"
        ) as image:
            directory = Path(tmp).resolve()
            original, dependency = _build_original(directory)
            provider = ProviderBuild(dependency, directory / "provider").run()
            checked = Reader()
            check_provider(checked.read, provider.parent, ROOT)
            provider_digest = checked.checked[str(provider)]["sha256"]
            owned = directory / "owned"
            owned.mkdir(mode=0o700)
            record("native-build", image.receipt)
            record("provider-provenance", checked.checked)
            record("original-executable", {
                "sha256": hashlib.sha256(original.read_bytes()).hexdigest(),
                "bytes": original.stat().st_size,
            })

            def original_call(mode, db, *args, success=True):
                child = subprocess.run([original, mode, db, *map(str, args)],
                                       capture_output=True, timeout=30)
                counts["original"] += 1
                record("original", {"mode": mode, "database": str(db), "args": list(args),
                                    "returncode": child.returncode,
                                    "stdout_hex": child.stdout.hex(), "stderr_hex": child.stderr.hex()})
                if success:
                    self.assertEqual((child.returncode, child.stderr), (0, b""))
                else:
                    self.assertNotEqual(child.returncode, 0)
                    self.assertEqual(child.stdout, b"")
                return child.stdout

            def seed(name, count):
                db = owned / (name + ".db")
                self.assertEqual(original_call("seed", db, count), b"")
                return db

            def export(db):
                return original_call("export", db)

            def invoke(db, proposal, *, cut=None):
                message = {
                    "checked_write": True,
                    "reader": [str(image.library), image.artifact_sha256],
                    "provider": [str(provider), provider_digest],
                    "directory": str(owned), "database": str(db), "expected": EXPECTED,
                    "empty_delta": proposal.hex(), "advance": None,
                    "replay_terminal": True,
                    "kill_after_update": cut == "metadata",
                    "kill_before_empty_readback_commit": cut == "replay",
                    "kill_after_row_index": cut if type(cut) is int else None,
                }
                child = subprocess.run(
                    [sys.executable, "-I", "-S", "-B", str(OWNER / "qualification_host.py")],
                    input=json.dumps(message), capture_output=True, text=True, check=False, timeout=45,
                )
                counts["native"] += 1
                record("native", {"database": str(db), "proposal_hex": proposal.hex(), "cut": cut,
                                  "returncode": child.returncode, "stdout": child.stdout, "stderr": child.stderr})
                if cut is not None:
                    self.assertEqual((child.returncode, child.stdout, child.stderr), (-signal.SIGKILL, "", ""))
                    counts["process_kills"] += 1
                    return None
                self.assertEqual((child.returncode, child.stderr), (0, ""), child.stdout)
                result = json.loads(child.stdout)
                self.assertEqual(result["remaining"], 0)
                self.assertEqual(result["terminal_replay"], {"status": 100, "published": 0, "gate": 3})
                if result["status"] == 0:
                    self.assertEqual(result["released"], 0)
                    counts["accepted"] += 1
                else:
                    self.assertEqual((result["status"], result["result"]), (100, None))
                    counts["refused"] += 1
                return result

            def path_sequence(db):
                return [db, *db.parents, *(str(db) + suffix for suffix in ("-wal", "-shm", "-journal"))]

            def admitted_path(observation, db):
                expected = [[15, os.fsencode(p).hex()] for p in path_sequence(db)]
                expected.append([2, os.fsencode(db).hex()])
                self.assertEqual(observation["path_calls"], expected)
                self.assertEqual([op for _, op, _ in observation["transcript"][:len(expected)]],
                                 [op for op, _ in expected])

            fixtures = [(kind, count) for kind, values in (
                ("empty", (0, 17)), ("delete", (1, 17)), ("insert", (0, 17)),
                ("update", (1, 17)), ("mixed", (3, 17)),
                ("vector", (0, 11, 17, 22, 23, 25, 26, 27)),
            ) for count in values]
            retained = {}
            for kind, count in fixtures:
                with self.subTest(kind=kind, count=count):
                    oracle = seed(f"original-{kind}-{count}", count)
                    before = export(oracle)
                    self.assertEqual(original_call(kind + "-advance", oracle), b"")
                    after = export(oracle)
                    proposal, rows = write_proposal(before, after, kind)
                    retained[kind, count] = (before, after, proposal, rows)
                    candidate = seed(f"native-{kind}-{count}", count)
                    result = invoke(candidate, proposal)
                    self.assertEqual((result["status"], result["result"]), (0, projection(after)))
                    admitted_path(result, candidate)
                    self.assertEqual(result["transcript"][-1], [18, 3, 24])
                    self.assertEqual(result["transcript"].count([28, 10, 24]), 1)
                    self.assertEqual(result["transcript"].count([35, 10, 24]), len(rows))
                    self.assertEqual(export(candidate), after)
                    if kind == "empty":
                        replay = invoke(candidate, proposal)
                        self.assertEqual((replay["status"], replay["result"]), (0, projection(after)))
                        admitted_path(replay, candidate)
                        self.assertNotIn([28, 10, 24], replay["transcript"])
                        self.assertNotIn([35, 10, 24], replay["transcript"])
                        self.assertEqual(export(candidate), after)
                        invoke(candidate, proposal, cut="replay")
                        self.assertEqual(export(candidate), after)
                    else:
                        stale = invoke(candidate, proposal)
                        self.assertEqual((stale["status"], stale["result"]), (100, None))
                        self.assertGreater(stale["released"], 0)
                        admitted_path(stale, candidate)
                        self.assertNotIn([35, 10, 24], stale["transcript"])
                        self.assertEqual(export(candidate), after)
                    if count == 17:
                        cuts = sorted({1, len(rows)}) if rows else []
                        for cut in [*cuts, "metadata"]:
                            interrupted = seed(f"interrupted-{kind}-{cut}", count)
                            invoke(interrupted, proposal, cut=cut)
                            self.assertEqual(export(interrupted), before)

            # A valid native canonical commitment to an incorrect successor
            # must still roll back all actual writes in the held transaction.
            before, after, proposal, rows = retained["vector", 17]
            rollback = seed("wrong-physical-successor", 17)
            wrong = rollback_bad_successor(proposal, rows, before, after)
            refused = invoke(rollback, wrong)
            admitted_path(refused, rollback)
            self.assertEqual((refused["status"], refused["result"]), (100, None))
            self.assertGreater(refused["released"], 0)
            self.assertEqual(refused["transcript"].count([35, 10, 24]), 8)
            self.assertNotIn([15, 5, 24], refused["transcript"])
            self.assertEqual(export(rollback), before)

            # Native proposal admission remains before path I/O. Changing the
            # canonical delta while retaining its exact private frame cannot
            # cause even one lstat or SQLite operation.
            invalid = proposal[:-1] + bytes((proposal[-1] ^ 1,))
            no_io = invoke(rollback, invalid)
            self.assertEqual((no_io["status"], no_io["path_calls"], no_io["transcript"]), (100, [], []))
            self.assertEqual(no_io["released"], 0)
            self.assertEqual(export(rollback), before)

            path_before, _, path_proposal, _ = retained["empty", 17]
            real = seed("path-real", 17)

            def denied(path, expected_paths):
                original_call("empty-advance", path, success=False)
                observed = invoke(path, path_proposal)
                self.assertEqual((observed["status"], observed["result"]), (100, None))
                self.assertEqual(observed["released"], 0)
                self.assertEqual(observed["path_calls"], [[15, os.fsencode(p).hex()] for p in expected_paths])
                self.assertTrue(all(op == 15 for _, op, _ in observed["transcript"]))
                self.assertEqual(export(real), path_before)

            missing = owned / "missing.db"
            denied(missing, [missing])
            directory_path = owned / "not-a-file"
            directory_path.mkdir()
            denied(directory_path, [directory_path])
            fifo = owned / "fifo"
            os.mkfifo(fifo, 0o600)
            denied(fifo, [fifo])
            link = owned / "linked-file.db"
            link.symlink_to(real)
            denied(link, [link])
            dangling = owned / "dangling.db"
            dangling.symlink_to(missing)
            denied(dangling, [dangling])
            inner = owned / "inner"
            inner.mkdir()
            nested_db = inner / "nested.db"
            self.assertEqual(original_call("seed", nested_db, 17), b"")
            parent_link = owned / "linked-parent"
            parent_link.symlink_to(inner, target_is_directory=True)
            linked_db = parent_link / nested_db.name
            denied(linked_db, [linked_db, parent_link])
            self.assertEqual(export(nested_db), path_before)

            suffixes = ("-wal", "-shm", "-journal")
            target = owned / "sidecar-target"
            target.write_bytes(b"owned non-database symlink target")
            for index, suffix in enumerate(suffixes):
                side_db = seed(f"sidecar-{index}", 17)
                side = Path(str(side_db) + suffix)
                self.assertFalse(side.exists())
                side.symlink_to(target if index != 2 else missing)
                try:
                    denied(side_db, [side_db, *side_db.parents,
                                     *(str(side_db) + s for s in suffixes[:index + 1])])
                finally:
                    side.unlink()
                self.assertEqual(export(side_db), path_before)

            # An ordinary sidecar directory passes the original pathname
            # predicate but SQLite itself must reject it. The native path
            # gate must not silently strengthen that predicate or claim a
            # successful transaction from the observation alone.
            side_directory_db = seed("ordinary-sidecar-directory", 17)
            side_directory = Path(str(side_directory_db) + "-wal")
            side_directory.mkdir()
            try:
                original_call("empty-advance", side_directory_db, success=False)
                side_failure = invoke(side_directory_db, path_proposal)
                admitted_path(side_failure, side_directory_db)
                self.assertEqual((side_failure["status"], side_failure["result"]), (100, None))
                self.assertNotIn([28, 10, 24], side_failure["transcript"])
            finally:
                side_directory.rmdir()
            self.assertEqual(export(side_directory_db), path_before)

            # A held pre-write reader remains at the original generation even
            # after the checked native writer commits and closes its handle.
            held_db = seed("held-reader", 17)
            before, after, held_proposal, _ = retained["vector", 17]
            with closing(sqlite3.connect(held_db)) as held:
                held.execute("BEGIN DEFERRED")
                old_rows = held.execute("SELECT namespace,key,value FROM migration_delta_rows_v0 ORDER BY namespace,key").fetchall()
                old_meta = held.execute("SELECT * FROM migration_delta_meta_v0").fetchall()
                changed = invoke(held_db, held_proposal)
                self.assertEqual(changed["status"], 0)
                self.assertEqual(held.execute("SELECT namespace,key,value FROM migration_delta_rows_v0 ORDER BY namespace,key").fetchall(), old_rows)
                self.assertEqual(held.execute("SELECT * FROM migration_delta_meta_v0").fetchall(), old_meta)
                held.commit()
            self.assertEqual(export(held_db), after)

            # SQLite's pinned Unix VFS reserves eight bytes for the journal
            # suffix. The pathname predicate still admits up to 512 bytes;
            # SQLite itself refuses lengths above 504. Use the exact bytes of
            # an actual original closed store, because original initialize
            # additionally needs room for its temporary publication filename.
            long_parent = owned / ("p" * 180) / ("q" * 180)
            long_parent.mkdir(parents=True)
            closed_store = real.read_bytes()
            for path_bytes in (504, 505, 512):
                basename_size = path_bytes - len(os.fsencode(long_parent)) - 1
                self.assertTrue(3 < basename_size <= 255)
                boundary_db = long_parent / ("d" * (basename_size - 3) + ".db")
                boundary_db.write_bytes(closed_store)
                self.assertEqual(len(os.fsencode(boundary_db)), path_bytes)
                if path_bytes == 504:
                    original_boundary = long_parent / ("o" * (basename_size - 3) + ".db")
                    original_boundary.write_bytes(closed_store)
                    self.assertEqual(original_call("empty-advance", original_boundary), b"")
                    expected_boundary = export(original_boundary)
                    self.assertEqual(expected_boundary, retained["empty", 17][1])
                else:
                    original_call("empty-advance", boundary_db, success=False)
                boundary = invoke(boundary_db, path_proposal)
                admitted_path(boundary, boundary_db)
                self.assertEqual(len(bytes.fromhex(boundary["path_calls"][-2][1])), path_bytes + 8)
                if path_bytes == 504:
                    self.assertEqual((boundary["status"], boundary["result"]),
                                     (0, projection(expected_boundary)))
                    self.assertEqual(export(boundary_db), expected_boundary)
                else:
                    self.assertEqual((boundary["status"], boundary["result"]), (100, None))
                    self.assertEqual(boundary["transcript"][-1][:2], [1, 2])
                    self.assertEqual(boundary_db.read_bytes(), closed_store)
            counts["path_boundary_observations"] = 3

            # Test malformed private paths on the actual image before any
            # provider can be called; the owned mutable spans remain private.
            prefix = path_proposal + bytes.fromhex(EXPECTED).hex().upper().encode()
            for bad in (b"", b"/", b"relative", b"/a/../b", b"/a//b", b"/a/./b", b"/a/b/", b"/a/\x00b", b"/" + b"x" * 512):
                returned = image.call("f0", [prefix + bad, bytes(1 << 20), bytes(1 << 20)]).require_returned()
                self.assertEqual(returned.value, 100)
                self.assertEqual(struct.unpack_from("<Q", returned.arguments[1], 24)[0], 0)
                terminal = image.call("f0", [prefix + os.fsencode(real), *returned.arguments[1:]]).require_returned()
                self.assertEqual(terminal.value, 100)
                self.assertEqual(struct.unpack_from("<Q", terminal.arguments[1], 24)[0], 0)
                self.assertEqual(struct.unpack_from("<Q", terminal.arguments[1], 224)[0], 3)
                record("native-invalid-path", {"path_hex": bad.hex(), "status": returned.value})
            counts["malformed_paths"] = 9
            unknown_stage = bytearray(1 << 20)
            struct.pack_into("<Q", unknown_stage, 224, 4)
            unknown = image.call("f0", [prefix + os.fsencode(real), bytes(unknown_stage), bytes(1 << 20)]).require_returned()
            self.assertEqual(unknown.value, 100)
            self.assertEqual(struct.unpack_from("<Q", unknown.arguments[1], 224)[0], 3)
            self.assertEqual(unknown.arguments[1][:32], bytes(32))
            record("private-unknown-stage", {"initial_stage": 4, "status": unknown.value})
            for state_span, work_span in ((b"", bytes(1 << 20)),
                                          (b"\xa5" * ((1 << 20) - 1), bytes(1 << 20)),
                                          (bytes(1 << 20), b"\xa5" * ((1 << 20) - 1))):
                spans = [prefix + os.fsencode(real), state_span, work_span]
                short = image.call("f0", spans).require_returned()
                self.assertEqual((short.value, short.arguments), (100, spans))
                record("native-short-buffer", {"state_bytes": len(state_span),
                                               "work_bytes": len(work_span), "status": short.value})
            counts["short_private_buffers"] = 3
            self.assertEqual(sorted(len(value[3]) for (kind, _), value in retained.items()
                                    if kind == "vector"), list(range(1, 9)))
        if evidence is not None:
            (evidence / "report.json").write_text(json.dumps({
                "status": "PASS", "counts": counts, "elapsed_seconds": time.monotonic() - started,
                "production_activation": False, "authenticated_application_root": False,
            }, sort_keys=True, indent=2) + "\n")
