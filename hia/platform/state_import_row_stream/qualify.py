"""Real SQLite chunks, original Rust rows, and the private native stream owner.

This file is qualification orchestration. The candidate ELF alone allocates,
orders, hashes, commits, seals, clones, and destroys its rows. The SQLite probe
uses the existing native digest continuation to choose every SQL operation;
the probe's column-to-command translation is explicitly a test adapter, not a
production snapshot custody boundary.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import time
import traceback

from .build import Build, HERE, REPOSITORY, identity
from hia.platform.execution_state.native_io import Session, command
from hia.platform.state_import_delta.qualify import DeltaPrivate, Journal
from hia.platform.state_import_rows.qualify import (
    RESERVED, finish_fault, info, need, original, original_build, row_bytes,
)
from hia.platform.state_import_sqlite.qualification_host import bind, sealed_library
from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_state_import_snapshot_shadow import _build_original

MAX_ROWS = 100_000_000
MAX_VALUE = 16 * 1024 * 1024
EXTENT = 1 << 20


def run_original(executable, output, name, *args):
    result = subprocess.run([str(executable), *map(str, args)], capture_output=True,
                            timeout=90, check=False)
    (output / (name + ".stdout")).write_bytes(result.stdout)
    (output / (name + ".stderr")).write_bytes(result.stderr)
    need(result.returncode == 0 and not result.stderr,
         (name, result.returncode, result.stderr[-3000:]))
    return result.stdout


def parse_snapshot(raw):
    need(len(raw) >= 272, "Original snapshot extent")
    metadata, rows, at = raw[:240], [], 272
    while at < len(raw):
        n, k, v = struct.unpack_from("<3I", raw, at)
        digest = raw[at + 12:at + 44]
        at += 44
        need(at + n + k + v <= len(raw), "Truncated original row")
        ns, key, value = raw[at:at+n], raw[at+n:at+n+k], raw[at+n+k:at+n+k+v]
        at += n + k + v
        rows.append(((ns, key, value), digest))
    need(at == len(raw) and int.from_bytes(metadata[192:200], "big") == len(rows),
         "Original snapshot count")
    return metadata, rows


def sqlite_chunks(native, provider_path, provider_digest, database, child, output,
                  *, advance=None):
    """Execute native SQL; retain real raw provider requests and replies.

    The fixture copies row header/chunk data into the public native stream ABI.
    It never supplies a hash result, accepted-row flag, pointer, allocator state,
    or transfer ticket; all such state is created or checked by the candidate.
    """
    output.mkdir(mode=0o700)
    journal = (output / "operations.jsonl").open("x")
    requests = (output / "requests.raw").open("xb")
    replies = (output / "replies.raw").open("xb")
    rows = chunks = 0
    pending = None
    handle = None
    observed = None
    advanced = False
    transcript = []
    with sealed_library(native.library, native.artifact_sha256) as reader, \
            sealed_library(provider_path, provider_digest) as provider:
        ptr, u64 = ctypes.c_void_p, ctypes.c_uint64
        step = bind(reader, "f0", u64, ptr, u64, ptr, u64, ptr, u64)
        fetch = bind(provider, "trnm_task_provider", u64, ptr, u64, ptr, u64, ptr, u64)
        make = bind(provider, "trnm_task_provider_new", ptr)
        reset = bind(provider, "trnm_task_provider_reset", u64, ptr)
        free = bind(provider, "trnm_task_provider_free", None, ptr)
        state = ctypes.create_string_buffer(EXTENT)
        work = ctypes.create_string_buffer(EXTENT)
        response = ctypes.create_string_buffer(EXTENT)
        raw = (b"0A" * 32 + b"0B" * 32) + os.fsencode(database)
        owner = make()
        need(owner, "Real provider allocation")
        try:
            for index in range(85000):
                argument = ctypes.create_string_buffer(raw)
                status = step(argument, len(raw), state, EXTENT, work, EXTENT)
                phase, op, length, published = struct.unpack_from("<4Q", state)
                if status != 198:
                    need(status == 0 and phase == 18 and published == 489,
                         ("Native digest continuation", status, phase, published))
                    observed = ctypes.string_at(ctypes.addressof(state) + 4096, published)
                    break
                need(not published and op in (2, 3, 5, 7, 8, 9) and 8 <= length <= 1544,
                     "Native SQL request escaped read-only fixture")
                request = ctypes.string_at(ctypes.addressof(state) + 256, length)
                if op == 2:
                    flags, n = struct.unpack_from("<2Q", request)
                    need(flags == 16777217 and request[16:] == os.fsencode(database)
                         and n == len(request) - 16, "Owned real database OPEN")
                if (phase, op) == (11, 5) and advance is not None:
                    need(not advanced, "Exactly one held generation interleave")
                    run_original(advance, output, "concurrent-original-advance", "advance", database)
                    advanced = True
                requests.write(struct.pack("<2Q", op, len(request)) + request)
                amount = fetch(owner, op, ctypes.addressof(state) + 256, length, response, EXTENT)
                need(amount <= EXTENT, "Provider response fits mechanical buffer")
                raw = ctypes.string_at(response, amount)
                replies.write(struct.pack("<Q", amount) + raw)
                record = {"index": index, "phase": phase, "op": op,
                          "request": identity(request), "response": identity(raw)}
                journal.write(json.dumps(record, sort_keys=True) + "\n")
                transcript.append((phase, op, amount))
                if (phase, op) != (13, 8):
                    continue
                code, tag, count = struct.unpack_from("<3Q", raw)
                need(code == 0 and count == len(raw) - 24, "Actual typed SQLite column")
                remaining = struct.unpack_from("<Q", state, 80)[0]
                if remaining == 0:
                    need(pending is None and tag == 3, "Actual native row header")
                    ns, key, width = raw[24:].rstrip(b"\n").split(b":")
                    ns, key, width = bytes.fromhex(ns.decode()), bytes.fromhex(key.decode()), int(width, 16)
                    if handle is None:
                        expected = struct.unpack_from("<Q", state, 72)[0]
                        answer = child.request(2, data=struct.pack("<Q", expected))
                        need(answer["status"] == 0, ("Rowset begin", answer))
                        handle = answer["result"]
                    answer = child.request(9, a=handle,
                                           data=struct.pack("<3Q", len(ns), len(key), width) + ns + key)
                    need(answer["status"] == 0 and answer["result"], ("Stream begin", answer))
                    pending = [answer["result"], 0, width]
                else:
                    need(pending is not None and tag == 4 and 0 < count <= 65536,
                         "Actual bounded SQLite value chunk")
                    ticket, offset, width = pending
                    answer = child.request(10, a=handle, b=ticket, arg=offset, data=raw[24:])
                    need(answer["status"] == 0 and answer["result"] == offset + count,
                         ("Native private append", answer))
                    pending[1] += count
                    chunks += 1
                if pending[1] == pending[2]:
                    answer = child.request(11, a=handle, b=pending[0])
                    rows += 1
                    need(answer["status"] == 0 and answer["result"] == rows,
                         ("Native atomic row finish", answer))
                    pending = None
            else:
                raise AssertionError("Actual native digest continuation did not terminate")
            need(pending is None, "No unfinished private row at SQLITE_DONE")
            if handle is None:
                need(rows == 0, "No hidden rows")
                answer = child.request(2, data=struct.pack("<Q", 0))
                need(answer["status"] == 0, "Empty native rowset")
                handle = answer["result"]
            answer = child.request(4, a=handle)
            need(answer["status"] == 0 and answer["result"] != handle, "Private rowset seal consumes builder")
            handle = answer["result"]
            fields, digests, _ = info(child, handle)
            native_metadata = observed.rstrip(b"\n").split(b":")
            need(fields[2] == rows and digests[64:] == bytes.fromhex(native_metadata[4].decode()),
                 "Private full rows equal independently native-scanned metadata commitment")
            released = reset(owner)
            need(released == 0 and reset(owner) == 0, "Native digest scan closed every SQLite resource")
            need(transcript[-1] == (18, 3, 24), "Actual CLOSE precedes terminal native digest result")
        finally:
            free(owner)
            for file in (journal, requests, replies):
                file.flush()
                file.close()
    result = {"rows": rows, "chunks": chunks, "advanced": advanced,
              "provider_resources_after_close": released,
              "digest_result": observed.decode(), "native_digest_artifact": native.artifact_sha256,
              "provider_artifact": provider_digest, "transport_is_qualification_only": True,
              "single_production_snapshot_owner": False,
              "files": {name: identity((output / name).read_bytes()) for name in
                        ("operations.jsonl", "requests.raw", "replies.raw")}}
    (output / "report.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return handle, result


def qualify(output, *, provider_directory=None):
    output = Path(output).absolute()
    output.mkdir(mode=0o700)
    builder = None
    controls, processes, oracle_cases, command_logs, source_errors, sqlite_cases = [], [], [], [], [], []
    live = []
    primary = None
    original_receipt = None
    private_receipt = None
    semantic_pass = False
    physical_started = False
    physical_pass = False
    started = time.monotonic_ns()

    def passed(name, **facts):
        controls.append({"name": name, "status": "PASS", **facts})
        (output / "controls.json").write_text(json.dumps(controls, indent=2, sort_keys=True) + "\n")
        print(json.dumps({"control": name, "status": "PASS"}, sort_keys=True), flush=True)

    def session(name, **kw):
        child = Session(builder.executable, output / name, **kw)
        child.commands = Journal(child.output / "commands.jsonl")
        live.append(child)
        return child

    def finish(child, fault=False):
        try:
            receipt = finish_fault(child) if fault else child.finish(allow_failure=not child.closed)
            processes.append(receipt)
            return receipt
        finally:
            command_logs.append(child.commands.close())
            live.remove(child)

    def ask(child, op, *, expected=0, **kw):
        result = child.request(op, **kw)
        need(result["status"] == expected, (op, expected, result))
        return result

    def reference(name, rows):
        status, digest, receipt = original(oracle, oracle_dir, name, 2, [row_bytes(r, 2) for r in rows])
        oracle_cases.append({"name": name, **receipt})
        return status, digest

    def begin(child, count):
        return ask(child, 2, data=struct.pack("<Q", count))["result"]

    def start(child, handle, row, expected=0):
        ns, key, value = row
        return ask(child, 9, a=handle, data=struct.pack("<3Q", len(ns), len(key), len(value)) + ns + key,
                   expected=expected)["result"]

    def append(child, handle, row, chunk_size=65536):
        ticket = start(child, handle, row)
        for offset in range(0, len(row[2]), chunk_size):
            part = row[2][offset:offset+chunk_size]
            need(ask(child, 10, a=handle, b=ticket, arg=offset, data=part)["result"] == offset + len(part),
                 "Exact monotonic private chunk progress")
        return ask(child, 11, a=handle, b=ticket)["result"]

    def check_rows(child, handle, rows, commitments):
        fields, actual, _ = info(child, handle)
        need(fields == (2, len(rows), len(rows), sum(sum(map(len, r)) for r in rows), 1),
             ("Complete private row metadata", fields))
        need(actual == commitments, "All three actual original row commitments")
        for index, row in enumerate(rows):
            raw = bytes.fromhex(ask(child, 6, a=handle, arg=index)["data_hex"])
            need(raw[:-32] == row_bytes(row, 2), ("Complete retained row differs", index))
        ask(child, 6, a=handle, arg=len(rows), expected=86)

    try:
        builder = Build(output / "build")
        builder.build()
        oracle_dir = output / "original"
        oracle, original_receipt = original_build(oracle_dir)
        snapshot, dependency = _build_original(oracle_dir)
        original_receipt["snapshot_adapter"] = identity((REPOSITORY / "hia/tests/rust_state_import_snapshot_shadow_reference.rs").read_bytes())
        original_receipt["snapshot_executable"] = identity(snapshot.read_bytes())
        if provider_directory is None:
            provider_directory = output / "provider"
            provider_path = ProviderBuild(dependency, provider_directory).run()
        else:
            provider_directory = Path(provider_directory).resolve(strict=True)
            provider_path = provider_directory / "provider.so"
        provenance = Reader()
        check_provider(provenance.read, provider_directory, REPOSITORY)
        provider_digest = provenance.checked[str(provider_path)]["sha256"]
        need(hashlib.sha256(provider_path.read_bytes()).hexdigest() == provider_digest,
             "Retained exact bundled SQLite provider")
        passed("captured-native-owner-original-rust-and-real-provider")

        child = session("ordinary-lifetimes")
        rows = [(b"app", b"a", b""), (b"app", b"b", b"abcdefghijk"),
                (bytes([255]) * 128, bytes([255]) * 65536, b"\0\xff")]
        for label, values in (("empty", []), ("ordinary", rows)):
            status, commitment = reference(label, values)
            need(status == 0, "Original accepted valid complete rows")
            handle = begin(child, len(values))
            for index, row in enumerate(values):
                need(append(child, handle, row, 3) == index + 1, "Complete streamed append count")
            sealed = ask(child, 4, a=handle)["result"]
            ask(child, 7, a=handle, expected=65)
            check_rows(child, sealed, values, commitment)
            clone = ask(child, 5, a=sealed)["result"]
            ask(child, 8, a=sealed)
            check_rows(child, clone, values, commitment)
            ask(child, 8, a=clone)
            now = ask(child, 0)
            need(now["live_objects"] == now["live_blocks"] == 0, "All row allocations released")
        ask(child, 26)
        finish(child)
        passed("empty-binary-boundaries-seal-clone-drop-and-native-growth")

        child = session("stream-refusals")
        row = (b"app", b"k", b"12345")
        handle = begin(child, 1)
        before = info(child, handle)[:2]
        ticket = start(child, handle, row)
        for op, kw, status in (
            (3, {"data": row_bytes(row, 2)}, 88), (4, {}, 88), (5, {}, 68), (6, {}, 68),
            (10, {"b": ticket, "arg": 1, "data": b"1"}, 90),
            (10, {"b": ticket + 1, "data": b"1"}, 91),
            (10, {"b": ticket, "data": b""}, 64),
            (10, {"b": ticket, "data": bytes(65537)}, 64),
            (10, {"b": ticket, "data": b"123456"}, 92),
            (11, {"b": ticket}, 89),
        ):
            ask(child, op, a=handle, expected=status, **kw)
            need(info(child, handle)[:2] == before, "Refused operation changed published rows")
        start(child, handle, row, expected=88)
        ask(child, 10, a=handle, b=ticket, data=b"12")
        ask(child, 10, a=handle, b=ticket, data=b"12", expected=90)
        ask(child, 12, a=handle, b=ticket)
        need(info(child, handle)[:2] == before, "Cancel changed the committed group")
        new_ticket = start(child, handle, row)
        need(ticket != new_ticket, "Canceled transfer ticket never reused")
        for op, kw in ((10, {"data": b"x"}), (11, {}), (12, {})):
            ask(child, op, a=handle, b=ticket, expected=91, **kw)
        ask(child, 10, a=handle, b=new_ticket, data=row[2])
        ask(child, 11, a=handle, b=new_ticket)
        ask(child, 11, a=handle, b=new_ticket, expected=91)
        start(child, handle, row, expected=83)
        sealed = ask(child, 4, a=handle)["result"]
        status, commitment = reference("refusal-recovered-row", [row])
        need(status == 0, "Original recovered row")
        check_rows(child, sealed, [row], commitment)
        start(child, sealed, row, expected=68)
        ask(child, 8, a=sealed)
        ask(child, 26)
        finish(child)
        passed("pending-invisibility-offset-ticket-replay-cancel-and-recovery")

        child = session("framing-and-legacy-source")
        handle = begin(child, 1)
        before = info(child, handle)[:2]
        for payload in (b"", bytes(23), struct.pack("<3Q", 1, 1, 0) + b"x",
                        struct.pack("<3Q", 1, 1, 0) + b"xyx"):
            ask(child, 9, a=handle, data=payload, expected=64)
        for field in range(3):
            dims = [1, 1, 0]
            dims[field] = (1 << 64) - 1
            ask(child, 9, a=handle, data=struct.pack("<3Q", *dims) + b"xy", expected=80)
        for op, kw in ((9, {"b": 1}), (9, {"arg": 1}), (9, {"key": b"x"}),
                       (11, {"data": b"x"}), (12, {"arg": 1}), (13, {})):
            ask(child, op, a=handle, expected=64, **kw)
        need(info(child, handle)[:2] == before, "Malformed frames changed private rows")
        ask(child, 8, a=handle)
        source_row = (b"ordinary", b"source", b"retained-original-source-append")
        status, commitment, receipt = original(oracle, oracle_dir, "legacy-source", 1,
                                                [row_bytes(source_row, 1)])
        oracle_cases.append({"name": "legacy-source", **receipt})
        need(status == 0, "Actual original source checksum and authority predicate")
        handle = ask(child, 1, data=struct.pack("<Q", 1) + commitment[:32])["result"]
        start(child, handle, source_row, expected=68)
        ask(child, 3, a=handle, data=row_bytes(source_row, 1))
        handle = ask(child, 4, a=handle)["result"]
        fields, got, _ = info(child, handle)
        need(fields[0] == 1 and got == commitment, "Unchanged source row commitments")
        need(bytes.fromhex(ask(child, 6, a=handle)["data_hex"]) == row_bytes(source_row, 1),
             "Unchanged complete source row export")
        ask(child, 26)
        finish(child)
        passed("exact-new-framing-and-unchanged-source-row-lifecycle")

        child = session("interleaved-pending-and-close")
        a, b = begin(child, 1), begin(child, 1)
        ra, rb = (b"app", b"a", b"abcd"), (b"app", b"b", b"wxyz")
        ta, tb = start(child, a, ra), start(child, b, rb)
        ask(child, 10, a=a, b=tb, data=b"ab", expected=91)
        ask(child, 10, a=a, b=ta, data=b"ab")
        ask(child, 10, a=b, b=tb, data=b"wx")
        ask(child, 8, a=a)
        ask(child, 10, a=a, b=ta, arg=2, data=b"cd", expected=65)
        ask(child, 10, a=b, b=tb, arg=2, data=b"yz")
        ask(child, 11, a=b, b=tb)
        b = ask(child, 4, a=b)["result"]
        status, commitment = reference("interleaved-independent", [rb])
        need(status == 0, "Original independent rows")
        check_rows(child, b, [rb], commitment)
        c, d = begin(child, 1), begin(child, 1)
        tc, td = start(child, c, ra), start(child, d, rb)
        ask(child, 10, a=c, b=tc, data=b"a")
        ask(child, 10, a=d, b=td, data=b"w")
        ask(child, 26)
        finish(child)
        passed("interleaved-custody-drop-and-close-zero-entire-native-arena")

        child = session("original-invalid-target-rows")
        invalid = [(b"", b"k", b""), (bytes(129), b"k", b""), (b"app", b"", b""),
                   (b"app", bytes(65537), b""), (b"app", b"k", bytes(MAX_VALUE + 1))]
        invalid += [(name + b"\0\xff", b"k", b"v") for name in RESERVED]
        for index, row in enumerate(invalid):
            status, _ = reference("invalid-" + str(index), [row])
            need(status == 80, ("Original invalid target row", index, status))
            handle = begin(child, 1)
            prior_info = info(child, handle)
            before = prior_info[:2]
            start(child, handle, row, expected=status)
            after = info(child, handle)
            need(after[:2] == before and after[2]["live_blocks"] == prior_info[2]["live_blocks"],
                 "Invalid row allocated or changed the group")
            ask(child, 8, a=handle)
        first = (b"b", b"z", b"v")
        for index, bad in enumerate((first, (b"a", b"z", b"v"), (b"b", b"y", b"v"))):
            status, _ = reference("order-" + str(index), [first, bad])
            need(status == 82, "Original strict tuple order")
            handle = begin(child, 2)
            append(child, handle, first)
            before = info(child, handle)[:2]
            start(child, handle, bad, expected=status)
            need(info(child, handle)[:2] == before, "Refused tuple changed native commitment")
            ask(child, 8, a=handle)
        handle = begin(child, MAX_ROWS)
        append(child, handle, first)
        ask(child, 4, a=handle, expected=83)
        ask(child, 8, a=handle)
        ask(child, 2, data=struct.pack("<Q", MAX_ROWS + 1), expected=83)
        ask(child, 26)
        finish(child)
        passed("original-invalid-row-prefix-order-and-full-count-admission",
               admitted_count=MAX_ROWS, capacity_rows_executed=1)

        owned = output / "owned"
        owned.mkdir(mode=0o700)
        database = owned / "stream.db"
        run_original(snapshot, oracle_dir, "seed-stream", "seed-stream", database)
        raw = run_original(snapshot, oracle_dir, "export-stream-before", "export", database)
        metadata, expected = parse_snapshot(raw)
        rows = [row for row, _digest in expected]
        status, commitment = reference("sqlite-full-values", rows)
        need(status == 0 and [len(r[2]) for r in rows] == [0, 1, 65535, 65536, 65537, MAX_VALUE],
             "Full original SQLite value boundary corpus")
        with NativeModule(REPOSITORY / "hia/platform/state_import_sqlite/digest_scan.hepta",
                          byte_exports=("f0",), backend="selfhost") as native:
            retained_scan = output / "native-digest-scan.so"
            retained_scan.write_bytes(native.library.read_bytes())
            need(hashlib.sha256(retained_scan.read_bytes()).hexdigest() == native.artifact_sha256,
                 "Retained exact auxiliary native scan image")
            (output / "native-digest-scan-build.json").write_text(json.dumps({
                "retained_artifact": str(retained_scan), "artifact": identity(retained_scan.read_bytes()),
                "native_build": native.receipt,
            }, indent=2, sort_keys=True) + "\n")
            for name, advance, expected_rows, expected_commitment in (
                ("sqlite-cold-full", None, rows, commitment),
                ("sqlite-held-full", snapshot, rows, commitment),
            ):
                child = session(name, seconds=240)
                handle, result = sqlite_chunks(native, provider_path, provider_digest,
                                               database, child, output / (name + "-provider"), advance=advance)
                sqlite_cases.append(result)
                need(result["chunks"] == 261 and result["rows"] == 6,
                     "Real zero/64KiB/full16MiB chunk counts")
                check_rows(child, handle, expected_rows, expected_commitment)
                for index, (_row, digest) in enumerate(expected):
                    got = bytes.fromhex(ask(child, 6, a=handle, arg=index)["data_hex"])
                    need(got[-32:] == digest, "Every retained native row hash equals original export")
                ask(child, 8, a=handle)
                ask(child, 26)
                finish(child)
            later_raw = run_original(snapshot, oracle_dir, "export-stream-after", "export", database)
            later_metadata, later = parse_snapshot(later_raw)
            need(later_metadata != metadata, "Original writer actually committed successor during held read")
            later_rows = [row for row, _digest in later]
            status, later_commitment = reference("sqlite-cold-successor", later_rows)
            need(status == 0, "Actual original successor rows")
            child = session("sqlite-cold-successor")
            handle, result = sqlite_chunks(native, provider_path, provider_digest, database, child,
                                           output / "sqlite-cold-successor-provider")
            sqlite_cases.append(result)
            check_rows(child, handle, later_rows, later_commitment)
            ask(child, 26)
            finish(child)
        passed("actual-sqlite-full-16mib-cold-held-wal-and-successor-private-rows",
               max_value_bytes=MAX_VALUE, held_generation_original_writer=True)

        private = DeltaPrivate(builder.images["owner"], output / "private-controls.jsonl")
        try:
            # Serial exhaustion is an internal fixture mutation; no wire operation
            # can set allocator fields or counters.
            handle = private.ask(2, data=struct.pack("<Q", 1))["result"]
            private.counter(48, (1 << 64) - 1)
            row = (b"app", b"k", b"x")
            ticket = private.ask(9, a=handle, data=struct.pack("<3Q", 3, 1, 1) + b"appk")["result"]
            need(ticket == (1 << 64) - 1, "Last native ticket serial")
            private.ask(10, a=handle, b=ticket, data=b"x")
            private.ask(12, a=handle, b=ticket)
            private.ask(9, a=handle, data=struct.pack("<3Q", 3, 1, 1) + b"appk", expected=67)
            private.ask(8, a=handle)
            private.ask(26)
            need(not any(private.heap.read()), "All private arena bytes zero after pending lifecycle")
        finally:
            private_receipt = private.close()
        passed("private-nonwrapping-transfer-ticket-and-guarded-zero-release")
        semantic_pass = True
        (output / "semantic.json").write_text(json.dumps({
            "status": "PASS", "controls_total": len(controls), "oracle_cases": len(oracle_cases),
            "physical_status": "PENDING", "full_qualification_passed": False,
            "single_production_snapshot_owner": False,
        }, indent=2, sort_keys=True) + "\n")

        # These remain mandatory. A host which denies ptrace must retain a
        # physical FAIL; completing semantic controls never upgrades it to PASS.
        physical_started = True
        child = session("actual-mremap-growth", trace=True)
        handle = begin(child, 1)
        append(child, handle, (b"app", b"k", bytes(131073)))
        handle = ask(child, 4, a=handle)["result"]
        got = bytes.fromhex(ask(child, 6, a=handle)["data_hex"])
        need(got[:-32] == row_bytes((b"app", b"k", bytes(131073)), 2), "Actual resized native row")
        ask(child, 26)
        finish(child)
        trace = (output / "actual-mremap-growth/syscalls.raw").read_text()
        need("mremap(" in trace, "Actual native mapping growth syscall")
        passed("actual-kernel-mremap-growth")

        child = session("actual-mremap-enomem", trace=True, inject_mremap=True)
        try:
            handle = begin(child, 1)
            start(child, handle, (b"app", b"k", bytes(MAX_VALUE)))
            raise AssertionError("Injected real native allocation unexpectedly succeeded")
        except (RuntimeError, BrokenPipeError):
            pass
        receipt = finish(child, fault=True)
        trace = (output / "actual-mremap-enomem/syscalls.raw").read_text()
        need(receipt["exit_code"] == 72 and "ENOMEM" in trace and "(INJECTED)" in trace,
             "Real mremap ENOMEM exits allocation failure without successful row publication")
        passed("actual-kernel-allocation-refusal")
        physical_pass = True
    except BaseException as error:
        primary = repr(error)
        (output / "failure.txt").write_text(traceback.format_exc())
    finally:
        for child in list(live):
            try:
                finish(child)
            except BaseException as error:
                source_errors.append("native cleanup: " + repr(error))
        if builder is not None:
            try:
                builder.check()
            except BaseException as error:
                source_errors.append(repr(error))
        report = {"schema": "trnm.state-import-row-stream-qualification.v1",
                  "status": "PASS" if primary is None and not source_errors else "FAIL",
                  "primary_error": primary, "source_after": {"status": "PASS" if not source_errors else "FAIL", "errors": source_errors},
                  "elapsed_ns": time.monotonic_ns() - started, "controls_total": len(controls),
                  "semantic_status": "PASS" if semantic_pass else "FAIL",
                  "physical_status": "PASS" if physical_pass else ("FAIL" if physical_started else "NOT_EXECUTED"),
                  "controls": controls, "processes": processes, "oracle_cases": oracle_cases,
                  "original": original_receipt, "private_controls": private_receipt,
                  "command_logs": command_logs, "sqlite_cases": sqlite_cases,
                  "build": getattr(builder, "report", None),
                  "source_finality_verified": False, "verified_source_checkpoint_issued": False,
                  "application_root_recomputed": False, "single_production_snapshot_owner": False,
                  "full_100m_capacity_executed": False, "production_activation": False}
        (output / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--provider-directory", type=Path)
    args = parser.parse_args()
    report = qualify(args.output, provider_directory=args.provider_directory)
    print(json.dumps({key: report[key] for key in ("status", "primary_error", "controls_total")}, sort_keys=True))
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
