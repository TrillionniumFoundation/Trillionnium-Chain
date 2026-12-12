"""Complete native filesystem-to-set/membership against unchanged original code."""
from pathlib import Path
import fcntl
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from hia.platform.worker_journal_ack_lookup import build, original
from hia.platform.worker_journal_typed_read.observe import compare as compare_typed_error

U64 = (1 << 64) - 1
HERE = build.HERE


def row(task, status="accepted", *, reason=None):
    return {"ts_unix_ms": (1 << 128) - 1, "task_id": task, "status": status,
            "commit_tx_hash": "", "reveal_tx_hash": None,
            "reason_code": reason, "run_id": "先行🙂"}


def journal(records):
    return b"".join(json.dumps(r, ensure_ascii=False, separators=(",", ":")).encode() + b"\n" for r in records)


class WorkerJournalAckLookupTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        retained = os.environ.get("TRNM_JOURNAL_ACK_LOOKUP_EVIDENCE")
        cls.output = Path(retained).resolve() if retained else Path(tempfile.mkdtemp(prefix="trnm-ack-lookup-")) / "qualification"
        cls.output.mkdir(parents=True, exist_ok=False)
        cls.before = build.sources()
        build.save(cls.output / "source-before.json", cls.before)
        cls.native, cls.build_proof = build.build(cls.output / "native",
            typed_output=os.environ.get("TRNM_JOURNAL_ACK_LOOKUP_TYPED_BUILD"))
        cls.original, cls.original_proof = original.compile_original(cls.output / "original")
        cls.rows = []

    @classmethod
    def tearDownClass(cls):
        after = build.sources()
        build.save(cls.output / "source-after.json", after)
        if after != cls.before:
            raise AssertionError("Ack lookup source changed during complete qualification")
        build.save(cls.output / "summary.json", {
            "schema": "trnm.worker-journal-ack-lookup-qualification.v2",
            "dependency_profile": original.dependency_profile(),
            "original": cls.original_proof,
            "original_input_readback": original.verify_original(cls.output / "original"),
            "status": "OBSERVATIONS_COMPLETE", "source_inputs": cls.before,
            "cases": cls.rows, "complete_original_filesystem_read": True,
            "genuine_hia_filter_sort_deduplicate_membership": True,
            "whole_worker_native": False, "production_activation": False,
            "historical_independent_loader_gate_closed": False})

    def observe(self, name, raw, queries=(0, U64), mode="regular", **extra):
        out = self.output / name
        out.mkdir()
        path = out / "journal.jsonl"
        (out / "source.raw").write_bytes(raw)
        if mode == "directory":
            path.mkdir()
        elif mode == "symlink":
            (out / "actual.jsonl").write_bytes(raw)
            path.symlink_to(out / "actual.jsonl")
        elif mode != "missing":
            path.write_bytes(raw)
            path.chmod(0o600 if mode != "writable" else 0o666)
        request = {"library": str(self.native), "sha256": build.identity(self.native)["sha256"],
                   "path_hex": os.fsencode(path).hex(), "queries": list(queries), **extra}
        build.save(out / "native.request.json", request)
        holder = open(path, "rb") if mode == "locked" else None
        try:
            if holder:
                fcntl.flock(holder.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            original_argv = [str(self.original), str(path), *map(str, queries)]
            started = time.monotonic()
            op = subprocess.run(original_argv, capture_output=True, timeout=150)
            original_seconds = time.monotonic() - started
            native_argv = [sys.executable, "-I", "-S", "-B", str(HERE / "observe.py")]
            started = time.monotonic()
            np = subprocess.run(native_argv, input=json.dumps(request).encode(), capture_output=True, timeout=150)
            native_seconds = time.monotonic() - started
        finally:
            if holder:
                holder.close()
        for label, result, argv, seconds in (("original", op, original_argv, original_seconds),
                                             ("native", np, native_argv, native_seconds)):
            (out / (label + ".stdout.raw")).write_bytes(result.stdout)
            (out / (label + ".stderr.raw")).write_bytes(result.stderr)
            build.save(out / (label + ".command.json"), {"argv": argv, "exit_code": result.returncode,
                "seconds": seconds, "timeout_seconds": 150,
                "stdout": build.identity(out / (label + ".stdout.raw")),
                "stderr": build.identity(out / (label + ".stderr.raw"))})
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
            self.assertFalse(result.stderr)
        expected, actual = json.loads(op.stdout), json.loads(np.stdout)
        if expected["ok"]:
            self.assertEqual(actual["status"], 0)
            self.assertEqual(actual["values"], expected["values"])
            self.assertEqual(actual["members"], expected["members"])
            self.assertTrue(actual["read_only_mapping"] and actual["file_lock_released"] and actual["released"])
            self.assertEqual(actual["owner_header"][6], 0 if mode == "missing" else len(raw))
            result = {"name": name, "ok": True, "unique": len(actual["values"]),
                      "input_records": actual["owner_header"][3], "queries": len(queries),
                      "native_set_sha256": actual["set_sha256"], "raw_bytes": len(raw)}
        else:
            self.assertNotEqual(actual["status"], 0)
            self.assertTrue(actual["owner_unchanged"] and actual["direct_result_unchanged"])
            comparison = compare_typed_error({"kind": 1, "name": name, "mode": mode},
                (expected["phase"], json.dumps(expected).encode()),
                (actual["status"], bytes.fromhex(actual["error_hex"]), b""), raw)
            result = {"name": name, **comparison}
        build.save(out / "comparison.json", result)
        self.rows.append(result)
        return result

    def test_exact_status_unsigned_duplicates_and_seeded_sets(self):
        for field, value in (("schema", "trnm.original-worker-journal-ack-lookup.v1"),
                             ("dependency_profile", {})):
            with self.subTest(current_reference_field=field), self.assertRaises(ValueError):
                original.verify_original(self.output / "original", override={**self.original_proof, field: value})
        boolean_exit = json.loads(json.dumps(self.original_proof))
        boolean_exit["compiler_command"]["exit_code"] = False
        with self.assertRaises(ValueError):
            original.verify_original(self.output / "original", override=boolean_exit)
        statuses = ["accepted", "Accepted", "accepted ", " accepted", "accepted\0", "accepted🙂",
                    "accepted\n", "rejected", "", "aсcepted"]
        for i, status in enumerate(statuses):
            self.observe("status-" + str(i), journal([row(0, status), row(U64, status)]))
        self.observe("duplicates", journal([row(0), row(U64), row(1 << 63), row(0, "rejected"), row(U64)]),
                     (0, 17, 1 << 63, U64))
        rng = random.Random(0xACCE7712)
        for i in range(8):
            keys = [rng.getrandbits(64) for _ in range(16)] + [0, 1 << 63, U64]
            records = [row(rng.choice(keys), rng.choice(statuses)) for _ in range(150)]
            self.observe("seeded-" + str(i), journal(records), tuple(keys[:4]) + (0, U64))

    def test_complete_decode_precedes_match_and_reader_errors_survive(self):
        accepted = journal([row(7)])
        result = self.observe("late-typed-failure", accepted + b'{"ts_unix_ms":0}\n', (7,))
        self.assertEqual(result["phase"], 2)
        self.assertEqual(result["outer_words"][3], 2)
        for name, raw in (("late-json-failure", accepted + b'{\n'),
                          ("utf8-before-typed", b'{}\n\xff\n'),
                          ("terminal-lf-before-utf8", accepted + b'\xff'),
                          ("record-limit-before-json", b'{}\n' * 100001),
                          ("byte-limit-before-json", b'{' * ((64 << 20) + 1))):
            self.observe(name, raw, (7,))

    def test_empty_missing_filesystem_admission_and_shared_lock(self):
        self.observe("empty", b"")
        self.observe("missing", b"", mode="missing")
        for mode in ("directory", "symlink", "writable", "locked"):
            self.observe("filesystem-" + mode, journal([row(0)]), mode=mode)

    def test_immutable_owner_outlives_source_file(self):
        raw = journal([row(0), row(U64), row(1 << 63), row(0, "rejected")])
        self.observe("source-replaced", raw, (0, 1 << 63, U64), replace_after_load=True)
        self.observe("source-unlinked", raw, (0, 1 << 63, U64), unlink_after_load=True)

    def test_complete_record_and_byte_capacities(self):
        records = [[0, ((i % 50000) * 0x9E3779B97F4A7C15) & U64,
                    "accepted" if i % 3 != 1 else "rejected", None, None, None, None]
                   for i in range(100000)]
        large = self.observe("record-limit-100000", journal(records), (0, U64))
        self.assertEqual(large["input_records"], 100000)
        self.assertEqual(large["unique"], 50000)
        small = journal([row(U64, reason="")])
        raw = journal([row(U64, reason="x" * ((64 << 20) - len(small)))])
        self.assertEqual(len(raw), 64 << 20)
        full = self.observe("exact-64mib", raw, (U64,))
        self.assertEqual(full["unique"], 1)

    def test_ordinary_c11_cpp17_public_api(self):
        path = self.output / "public-journal.jsonl"
        path.write_bytes(journal([row(0), row(1 << 63), row(U64), row(0, "rejected")]))
        for compiler, language in (("gcc", "c11"), ("g++", "c++17")):
            for level in ("O0", "O2"):
                out = self.output / (language.replace("+", "p") + "-" + level)
                out.mkdir()
                binary = out / "caller"
                argv = [shutil.which(compiler), "-std=" + language, "-" + level, "-Wall", "-Wextra", "-Werror",
                        str(HERE / "caller.c"), str(self.native), "-o", str(binary)]
                compiled = subprocess.run(argv, capture_output=True, timeout=30)
                (out / "compile.stdout.raw").write_bytes(compiled.stdout)
                (out / "compile.stderr.raw").write_bytes(compiled.stderr)
                self.assertEqual(compiled.returncode, 0, compiled.stderr.decode(errors="replace"))
                self.assertFalse(compiled.stdout or compiled.stderr)
                observed = subprocess.run([str(binary), str(path)], capture_output=True, timeout=30)
                (out / "caller.stdout.raw").write_bytes(observed.stdout)
                (out / "caller.stderr.raw").write_bytes(observed.stderr)
                self.assertEqual(observed.returncode, 0, observed.stderr.decode(errors="replace"))
                self.assertFalse(observed.stderr)
                self.assertEqual(json.loads(observed.stdout), {"status": "PASS", "public_calls": 6})
                build.save(out / "receipt.json", {"compile_argv": argv, "compile_exit": compiled.returncode,
                    "caller_exit": observed.returncode, "caller": build.identity(binary),
                    "library": build.identity(self.native), "public_calls": 6})


if __name__ == "__main__":
    unittest.main()
