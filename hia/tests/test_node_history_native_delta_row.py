"""Compare a linked HIA delta-row gate in the exact original Node SQLite read path."""
from contextlib import closing
from hashlib import sha256
import json
import os
import shlex
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import tomllib
import unittest

from hia.tests import current_cell_reference as current_cell
from hia.tests.native_support import NativeModule
from hia.tests.test_cell_model_artifact import ROOT, RUST_ROOT, ORIGINAL, execute

NODE = RUST_ROOT / "crates/trnm-pon-node/src"
SOURCE = ROOT / "hia/src/node/native_delta_row.hepta"
DRIVER = Path(__file__).with_name("rust_native_delta_row_reference.rs")
PINS = {
    RUST_ROOT / "Cargo.lock": current_cell.CURRENT_LOCK_SHA256,
    NODE / "lib.rs": "baafb16f125fda88b09d2342a0b6badb253497742c9a106921e8416e930f108d",
    NODE / "store.rs": "9d79fd3c37db4a664d0a01b89e943276e07d2800cc64cb4986a1452ccf8fb820",
    NODE / "error.rs": "0f7952a02aca0dfc9d6da3f38e6a1883b7943ad5b9ab94cfef9b4036dd1395fc",
    NODE / "store/native_authenticated.rs": "48ef6eea4a08a8fd30c0391b8b6a4741e4fef30a3a1bd057f5b4ca3b56161397",
}
ORIGINAL_GATE = b"""previous.as_ref().is_none_or(|key| key < &row.0)
                    && row.1 != row.2
                    && count < 131_072"""
NATIVE_GATE = b"native_row_gate(previous.as_deref(), &row, count)"
PAD = b"\xa5" * 7
SCRATCH = b"\x8f" * 11


def part(name, first, last):
    raw = (NODE / name).read_bytes()
    start = raw.index(first)
    return raw[start:raw.index(last, start)]


def exact_sources():
    for path, digest in PINS.items():
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen original Node delta source differs: {path.name}")
    if execute(["git", "-C", ROOT, "rev-parse", "HEAD:trillionnium"]).stdout.strip().decode() != ORIGINAL:
        raise ValueError("Original Node workspace tree differs")
    execute(["git", "-C", ROOT, "diff", "--quiet", "HEAD", "--", "trillionnium"])
    ensure = part("lib.rs", b"pub(crate) fn ensure(", b"pub fn digest(")
    canonical = part("store.rs", b"fn canonical<T:", b"type ReorgRow")
    local = part("store/native_authenticated.rs", b"fn local<T>(", b"fn complete(")
    sql_and_visit = part("store/native_authenticated.rs", b"const DELTA_ROWS_SQL:", b"pub(crate) fn deltas(")
    visit = sql_and_visit[sql_and_visit.index(b"fn visit_deltas("):]
    if visit.count(ORIGINAL_GATE) != 1:
        raise ValueError("Frozen Rust native-delta relational gate differs")
    candidate = visit.replace(b"fn visit_deltas(", b"fn visit_deltas_with_native_gate(", 1)
    candidate = candidate.replace(ORIGINAL_GATE, NATIVE_GATE, 1)
    return ensure + canonical + local + sql_and_visit + candidate


@current_cell.admitted
def compile_original(out, *, extract_sources=exact_sources, driver_path=DRIVER):
    frozen = extract_sources()
    error = (NODE / "error.rs").read_bytes()
    driver = driver_path.read_bytes()
    (out / "frozen_native_delta.rs").write_bytes(frozen)
    (out / "frozen_error.rs").write_bytes(error)
    (out / "reference.rs").write_bytes(driver)
    requested = os.environ.get("TRNM_HIA_RUSTC", os.environ.get("RUSTC", "rustc"))
    pinned = tomllib.loads((ROOT / "rust-toolchain.toml").read_text())["toolchain"]["channel"]
    version = execute([requested, "--version"]).stdout
    sysroot = Path(execute([requested, "--print", "sysroot"]).stdout.decode().strip())
    rustc, cargo = sysroot / "bin/rustc", sysroot / "bin/cargo"
    if (not sysroot.is_absolute() or version.decode().split()[:2] != ["rustc", pinned]
            or execute([rustc, "--version"]).stdout != version
            or execute([cargo, "--version"]).stdout.decode().split()[:2] != ["cargo", pinned]):
        raise ValueError("Wrong pinned original Node Rust/Cargo pair")
    target = out / "cargo-target"
    env = {**os.environ, "RUSTC": str(rustc), "CARGO_BUILD_JOBS": "2",
           "CARGO_INCREMENTAL": "0", "CARGO_PROFILE_DEV_DEBUG": "0"}
    evidence = execute([cargo, "build", "-vv", "--locked", "--offline", "--no-default-features",
                        "--lib", "-p", "trnm-pon-node", "--manifest-path", RUST_ROOT / "Cargo.toml",
                        "--target-dir", target, "--message-format=json"],
                       env=env, timeout=360)
    # -vv also prints prefixed build-script diagnostics to stdout.
    rows = [json.loads(line) for line in evidence.stdout.splitlines() if line.startswith(b"{")]
    if rows[-1] != {"reason": "build-finished", "success": True}:
        raise ValueError("No successful locked original Node build")
    find = lambda name: [row for row in rows if row.get("reason") == "compiler-artifact"
                         and row["target"]["name"] == name and "lib" in row["target"]["kind"]]
    [node] = find("trnm_pon_node")
    if node["fresh"] or node["features"] or Path(node["target"]["src_path"]) != NODE / "lib.rs":
        raise ValueError("Original Node build/source scope differs")
    # Cargo may compile multiple versions or feature sets of the same crate.
    # Follow the exact original Node rustc --extern paths, not the first hit.
    prefix = "Running `"
    runner = [line.strip() for line in evidence.stderr.decode().splitlines()
              if line.strip().startswith(prefix) and "--crate-name trnm_pon_node " in line]
    [command] = runner
    if not command.endswith("`"):
        raise ValueError("Malformed original Node Rust invocation")
    argv = shlex.split(command[len(prefix):-1])
    extern = dict(argv[i + 1].split("=", 1) for i, value in enumerate(argv)
                  if value == "--extern" and "=" in argv[i + 1])
    args = []
    for name in ("rusqlite", "serde", "serde_json", "sha2", "trnm_transport"):
        [artifact] = [m for m in find(name) if extern[name] in m["filenames"]]
        if name == "rusqlite" and not (
                artifact["package_id"].endswith("rusqlite@0.41.1")
                and {"bundled", "fallible_uint", "hooks"} <= set(artifact["features"])):
            raise ValueError("Original locked SQLite features/version differ")
        if name == "serde_json" and not artifact["package_id"].endswith("serde_json@1.0.157"):
            raise ValueError("Original locked JSON version differs")
        if name == "sha2" and not artifact["package_id"].endswith("sha2@0.10.9"):
            raise ValueError("Original locked Node SHA-2 version differs")
        [rlib] = [Path(path) for path in artifact["filenames"] if path.endswith(".rlib")]
        if not rlib.resolve(strict=True).is_relative_to(target):
            raise ValueError("Original linked library escaped private target")
        args.extend(("--extern", f"{name}={rlib}"))
    [sqlite] = [row for row in rows if row.get("reason") == "build-script-executed"
                and row["package_id"].endswith("libsqlite3-sys@0.39.1")]
    [link] = sqlite["linked_paths"]
    if (sqlite["linked_libs"] != ["static=sqlite3"] or not link.startswith("native=")
            or not Path(link[7:]).resolve(strict=True).is_relative_to(target)):
        raise ValueError("Missing exact bundled SQLite build")
    output = out / "native-delta-original"
    execute([rustc, "--edition=2021", out / "reference.rs", *args, "-L", link,
             "-L", f"dependency={target / 'debug/deps'}", "-o", output], env=env, timeout=90)
    if (extract_sources() != frozen or (out / "frozen_native_delta.rs").read_bytes() != frozen
            or (out / "frozen_error.rs").read_bytes() != error
            or (out / "reference.rs").read_bytes() != driver or driver_path.read_bytes() != driver):
        raise ValueError("Frozen original changed while building native delta reference")
    return output


def frame(previous, key, before, after, ordinal=0):
    spans = (previous, key, before, after)
    return struct.pack("<4sI4H", b"TDY1", ordinal,
                       *(0xFFFF if value is None else len(value) for value in spans)) + b"".join(
                           value for value in spans if value is not None)


def file_digests(db):
    return tuple(sha256(path.read_bytes()).hexdigest()
                 for path in (db, db.with_name(db.name + "-wal")))


class NodeHistoryNativeDeltaRow(unittest.TestCase):
    def test_actual_original_locked_wal_row_gate_composition(self):
        with tempfile.TemporaryDirectory(prefix="trnm-native-delta-history-") as temp:
            path = Path(temp)
            original = compile_original(path)
            modules = []
            try:
                for backend in ("direct", "selfhost"):
                    modules.append((backend, NativeModule(SOURCE, backend=backend, byte_exports=("f0",))))
                self.check_atomic_controls(modules)
                self.check_wal(original, modules, path / "retained.sqlite")
            finally:
                for _, module in modules:
                    module.close()
        exact_sources()

    def check_atomic_controls(self, modules):
        controls = []
        key_payload = b'"' + b"A" * 4094 + b'"'
        value_payload = b'"' + b"A" * 4095 + b'"'
        def add(code, *args):
            controls.append((frame(*args), code))

        add(0, None, b"", None, b"")
        add(0, b"", b"\0", b"", None)
        add(0, b"a", b"aa", b"0", b"1", 131_071)
        add(0, b"a" * 159, b"a" * 160, key_payload, None)
        add(0, b"a" * 160, b"b" * 160, key_payload, key_payload[:-2] + b'B"')
        add(2, b"aa", b"a", b"0", b"1")
        add(2, b"a", b"a", b"0", b"1")
        add(2, None, b"a", b"", b"")
        add(2, None, b"a", None, None)
        add(2, None, b"a", key_payload, key_payload)
        add(2, None, b"a", None, b"1", 131_072)
        add(2, None, b"a", None, b"1", 2**32 - 1)
        add(1, b"z", b"a" * 161, None, None, 131_072)
        add(1, b"a" * 160, b"b" * 161, value_payload, value_payload)
        add(1, None, b"a", value_payload, b"")
        add(1, None, b"a", b"", value_payload)
        add(256, b"x" * 161, b"b", None, b"0")
        add(256, None, b"a" * 162, None, b"0")
        for bad in (b"\xc1\x80", b"\xe0\x9f\x80", b"\xed\xa0\x80",
                    b"\xf0\x8f\x80\x80", b"\xf4\x90\x80\x80", b"\xf5\x80",
                    b"\x80", b"\xf4\x8f\xbf"):
            add(256, None, bad, None, b"1")
            add(256, bad, b"z", None, b"1")
        for low, high in ((0x7f, 0x80), (0x7ff, 0x800), (0xd7ff, 0xe000),
                          (0xffff, 0x10000), (0x10fffe, 0x10ffff)):
            start, end = chr(low).encode(), chr(high).encode()
            add(0, start, end, b"0", b"1")
            add(2, end, start, b"0", b"1")
        valid = frame(None, b"a", b"0", b"1")
        controls.extend((valid[:i], 256) for i in range(len(valid)))
        controls.extend(((b"NDX!" + valid[4:], 256), (valid + b"x", 256),
                         (valid + b"x" * 8531, 256)))
        for name, native in modules:
            self.assertEqual(native.exports, frozenset({"f0"}))
            calls = native.call_many([("f0", (data, PAD, SCRATCH)) for data, _ in controls])
            for outcome, (data, code) in zip(calls, controls, strict=True):
                outcome.require_returned()
                self.assertEqual((outcome.value, tuple(outcome.arguments)), (code, (data, PAD, SCRATCH)), name)
        print(f"Native delta atomic frame/shape controls: {len(controls)} per backend", flush=True)

    def check_wal(self, original, modules, db):
        with closing(sqlite3.connect(db)) as write:
            self.assertEqual(write.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
            write.execute("PRAGMA wal_autocheckpoint=0")
            store = (NODE / "store.rs").read_text()
            first = store.index("CREATE TABLE deltas(")
            write.execute(store[first:store.index(";", first) + 1])

            def row(block, key, before, after):
                write.execute("INSERT INTO deltas VALUES (?,?,?,?)", (bytes([block]) * 32, key, before, after))

            for key in ("a", "a\0b", "aaa", "ab", "z", "\x80", "\u0800", "\U0010ffff"):
                row(1, key, None, b'{"a":1}')
            row(2, "a", b"{}", b"{}")                       # same BLOB
            row(3, "a", None, b"")                         # empty BLOB is present
            row(4, "a", "", b"1" * 4097)                   # extent precedes SQLite type
            row(5, "a", "0", b"1")                         # SQLite wrong type
            row(6, "a", b'{"a": 1}', b"1")                 # canonical bytes remain original
            row(7, "é" * 80, b'"' + b"a" * 4094 + b'"', None)
            row(8, "é" * 81, "not a BLOB", None)           # byte (not scalar) extent first
            row(9, "a", b"", b"")                          # relation before JSON parsing
            row(10, b"a", None, b"1")                      # SQLite BLOB key is not TEXT
            row(11, "a", b"0", b"1")
            row(11, "b", b"0", b"0")                       # accepted prefix, then stop
            write.execute("INSERT INTO deltas VALUES (?,CAST(x'F480' AS TEXT),NULL,x'31')",
                          (bytes([12]) * 32,))             # original UTF-8 type decode
            row(15, "", None, b"1")                         # original empty key projects to NULL
            for block, count in ((13, 300), (14, 131_073)):
                write.execute("""WITH RECURSIVE n(i) AS (
                                   SELECT 0 UNION ALL SELECT i+1 FROM n WHERE i+1 < ?
                                 )
                                 INSERT INTO deltas
                                 SELECT ?, printf('%08d',i), NULL, x'31' FROM n""",
                              (count, bytes([block]) * 32))
            write.commit()

            def observe(cases):
                raw = json.dumps(cases).encode()
                run = lambda cmd: subprocess.run(cmd, input=raw, capture_output=True, check=True, timeout=90)
                frozen = file_digests(db)
                legacy = run([original, db])
                self.assertFalse(legacy.stderr)
                baseline = json.loads(legacy.stdout)
                for name, m in modules:
                    self.assertEqual(sha256(m.library.read_bytes()).hexdigest(), m.artifact_sha256)
                    probe = run([original, db, m.library])
                    self.assertFalse(probe.stderr)
                    results = json.loads(probe.stdout)
                    self.assertEqual(len(results), len(baseline))
                    for result, expected in zip(results, baseline, strict=True):
                        self.assertEqual(expected["native_calls"], 0)
                        got = result.pop("native_calls")
                        small_id = expected["id"]
                        # Shape refusals and cancellation-before-read never
                        # borrow the native candidate. Relational or canonical
                        # refusals include the one final failing row call.
                        visited = expected["visited"]
                        if small_id in (2, 3, 6, 9, 11, 14):
                            visited += 1
                        self.assertEqual(got, visited, (name, expected))
                        self.assertEqual(result, {k: v for k, v in expected.items() if k != "native_calls"},
                                         (name, expected))
                    self.assertEqual(file_digests(db), frozen)
                    self.assertEqual(sha256(m.library.read_bytes()).hexdigest(), m.artifact_sha256)
                return baseline

            cases = [(i, None) for i in range(16)] + [(13, 1), (13, 2), (13, 3)]
            first = observe(cases)
            statuses = [entry["status"] for entry in first]
            self.assertEqual(statuses[0], {"count": 0})
            self.assertEqual(statuses[1], {"count": 8})
            self.assertEqual(statuses[2]["message"], "NATIVE_STATE_DELTA")
            self.assertTrue(statuses[3]["message"].startswith("JSON:"))
            self.assertEqual(statuses[4]["message"], "NATIVE_STATE_DELTA_LIMIT")
            self.assertTrue(statuses[5]["message"].startswith("STORAGE:"))
            self.assertEqual(statuses[6]["message"], "NATIVE_STATE_DELTA_BYTES")
            self.assertEqual(statuses[7], {"count": 1})
            self.assertEqual(statuses[8]["message"], "NATIVE_STATE_DELTA_LIMIT")
            self.assertEqual(statuses[9]["message"], "NATIVE_STATE_DELTA")
            self.assertTrue(statuses[10]["message"].startswith("STORAGE:"))
            self.assertEqual(first[11]["visited"], 1)
            self.assertTrue(statuses[12]["message"].startswith("STORAGE:"))
            self.assertEqual((statuses[13], first[13]["progress"]), ({"count": 300}, 3))
            self.assertEqual((statuses[14]["message"], first[14]["visited"], first[14]["progress"]),
                             ("NATIVE_STATE_DELTA", 131_072, 513))
            self.assertTrue(statuses[15]["message"].startswith("STORAGE: Invalid column type Null"))
            self.assertEqual([entry["visited"] for entry in first[-3:]], [0, 256, 300])
            self.assertEqual([row["message"] for row in statuses[-3:]],
                             ["NATIVE_DELTA_FIXTURE_CANCELLED"] * 3)
            write.execute("UPDATE deltas SET after=x'32' WHERE block=? AND key='a'",
                          (bytes([1]) * 32,))
            write.commit()
            fresh = observe([(1, None), (8, None)])
            self.assertEqual(fresh[0]["status"], {"count": 8})
            self.assertNotEqual(fresh[0]["ordered_sha256"], first[1]["ordered_sha256"])
            self.assertEqual(fresh[1], first[8])
        print("Native delta exact locked read-only WAL: 21 snapshot/progress cases per backend, "
              "131,072 retained-row frontier, empty BLOB / NULL and durable DB + WAL bytes unchanged.",
              flush=True)
