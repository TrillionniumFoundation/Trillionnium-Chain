"""Separate-process WAL lifecycle witness for the fixed stock held fold."""
from contextlib import closing
import ctypes
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
import resource
import sqlite3
import struct
import subprocess
import sys
import tempfile

spec = spec_from_file_location("history_held_fold", Path(__file__).with_name("fixture_host_fold_64.py"))
held = module_from_spec(spec)
spec.loader.exec_module(held)


def peer(path):
    path = Path(path)
    folder = path.parent
    if (path.name != "history.sqlite" or not folder.name.startswith("trnm-history-fold-wal-")
            or folder.resolve(strict=True) != folder or folder.stat().st_uid != os.getuid()
            or folder.stat().st_mode & 0o077 or path.exists() or path.is_symlink()):
        raise ValueError("Expected a new SQLite file in the owned disposable directory")
    # This runs in a distinct process: POSIX fcntl locks must not be used to
    # compare two separately linked copies of SQLite in one process.
    with closing(sqlite3.connect(path, isolation_level=None, timeout=0)) as db:
        if db.execute("PRAGMA journal_mode=WAL").fetchone() != ("wal",):
            raise ValueError("WAL was not enabled")
        db.execute("PRAGMA synchronous=FULL")
        if db.execute("PRAGMA synchronous").fetchone() != (2,):
            raise ValueError("WAL peer did not use FULL synchronization")
        db.execute("CREATE TABLE wal_peer(value INTEGER NOT NULL)")
        db.execute("INSERT INTO wal_peer VALUES(0)")
        db.execute("BEGIN IMMEDIATE")
        db.execute("UPDATE wal_peer SET value=2")
        print("ready", flush=True)
        if sys.stdin.readline() != "release\n":
            raise ValueError("Expected release handshake")
        db.execute("ROLLBACK")
        if db.execute("SELECT value FROM wal_peer").fetchone() != (0,):
            raise ValueError("Uncommitted peer write escaped rollback")
        print("released", flush=True)
        if sys.stdin.readline() != "advance\n":
            raise ValueError("Expected held-read handshake")
        db.execute("UPDATE wal_peer SET value=1")
        print(json.dumps(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()), flush=True)
        if sys.stdin.readline() != "verify\n":
            raise ValueError("Expected closed-read handshake")
        print(json.dumps(db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()), flush=True)


def drive_file(reader, provider):
    with tempfile.TemporaryDirectory(prefix="trnm-history-fold-wal-") as temp:
        path = Path(temp) / "history.sqlite"
        with subprocess.Popen([sys.executable, "-I", "-S", "-B", __file__, "peer", str(path)],
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True) as writer:
            try:
                return drive_owned_file(reader, provider, path, writer)
            finally:
                if writer.poll() is None:
                    writer.kill()


def drive_owned_file(reader, provider, path, writer):
    def command(value):
        writer.stdin.write(value + "\n")
        writer.stdin.flush()
        return writer.stdout.readline().strip()

    if writer.stdout.readline().strip() != "ready":
        raise ValueError("WAL writer did not acquire its transaction")
    before = path.stat()
    wire_path = os.fsencode(path)
    advance, timeout_controls = [], []

    def dispatch(owner, fetch, phase, op, request, response):
        if op == 2:
            request = struct.pack("<2Q", 6, len(wire_path)) + wire_path
        if (phase, op) == (2, 5) and request[16:] == b"COMMIT":
            # HIA has finished SELECT and staged the fold, not published it.
            # The committed writer frame cannot be checkpointed while the
            # stock reader still owns its transaction.
            advance.append(json.loads(command("advance")))
        buf = ctypes.create_string_buffer(request)
        n = fetch(owner, op, buf, len(request), response, len(response))
        if op == 2 and n == 24:
            code, handle, _ = struct.unpack_from("<3Q", response)
            if code == 0 and handle:
                timeout = ctypes.create_string_buffer(struct.pack("<2Q", handle, 5000))
                ack = ctypes.create_string_buffer(24)
                size = fetch(owner, 4, timeout, 16, ack, len(ack))
                if size != 24 or bytes(ack) != bytes(24):
                    raise ValueError("Cannot bind the node's 5-second busy timeout")
                timeout_controls.append(5000)
        return n

    refused = held.drive(reader, provider, 1, fixture_dispatch=dispatch)
    if command("release") != "released":
        raise ValueError("WAL writer did not release its transaction")
    recovered = held.drive(reader, provider, 1, fixture_dispatch=dispatch)
    after_checkpoint = json.loads(command("verify"))
    if writer.wait(timeout=5) != 0:
        raise ValueError("WAL peer failed")
    after = path.stat()
    if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
        raise ValueError("Retry did not use the same SQLite file")
    with closing(sqlite3.connect(path, timeout=0)) as readback:
        durable = readback.execute("SELECT value FROM wal_peer").fetchone()
        journal = readback.execute("PRAGMA journal_mode").fetchone()
    return dict(refused=refused, recovered=recovered, checkpoint_held=advance,
                checkpoint_after=after_checkpoint, timeout_controls=timeout_controls,
                durable=durable, journal=journal)


def main():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    msg = json.load(sys.stdin)
    if set(msg) != {"reader", "provider"}:
        raise ValueError("Only the process-owned file witness is supported")
    transport = held.base.fixture.transport
    with (transport.sealed_library(*msg["reader"]) as reader,
          transport.sealed_library(*msg["provider"]) as provider):
        print(json.dumps(drive_file(reader, provider)))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "peer":
        peer(sys.argv[2])
    elif len(sys.argv) == 1:
        main()
    else:
        raise ValueError("Unexpected fixture arguments")
