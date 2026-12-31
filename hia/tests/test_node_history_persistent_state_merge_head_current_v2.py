"""Current serde157 persistent HIA writer/reader parity; historical owner tests remain exact."""
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct
import subprocess
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests import test_node_history_native_delta_row_current_v2 as retained
from hia.tests.node_history_persistent_current_scope_v2 import reader_sources as current_reader_sources

ROOT, NODE, RUST_ROOT = retained.ROOT, retained.NODE, retained.RUST_ROOT
SOURCE = ROOT / "hia/src/node/persistent_state_merge_head.hepta"
DRIVER = Path(__file__).with_name("rust_persistent_state_merge_head_reference.rs")
MERGE = NODE / "store/state_merge.rs"
EXEC = RUST_ROOT / "crates/trnm-mvcc-fee/src/pon_executor.rs"
EXTRA_PINS = {
    MERGE: "e7f840bd380e42cb7e4e1b32ab7220b104fc8895ad2f3eef8f0fbe215ce25b7f",
    EXEC: "86365541647e8ded120c87c43959074578ad78c933baeab4e4b0b9387b2c5059",
}
PAD, SCRATCH = b"\x9a" * 7, b"\xce" * 11


def exact_writer_sources():
    # Reuse the exact qualified original SQL/row/canonical decoder and its
    # single predicate replacement. The original write fence stays separate.
    reader = current_reader_sources(ROOT)
    reader_body = reader[reader.index(b"fn local<T>("):]
    reader_abi = retained.DRIVER.read_bytes()
    if sha256(reader_abi).hexdigest() != "828e06f4ba5081696d4bb162a53c94816595f9c45d0dbb3a4524475d4302cbd7":
        raise ValueError("Frozen retained-reader fixture ABI differs")
    abi_at = reader_abi.index(b"fn native_row_gate(")
    gate = reader_abi[abi_at:reader_abi.index(b"fn main() ->", abi_at)]
    for path, digest in EXTRA_PINS.items():
        if sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Frozen persistent delta source differs: {path.name}")
    merge = MERGE.read_bytes().split(b"#[cfg(test)]\nmod tests", 1)[0]
    start = merge.index(b"pub(super) fn entries<'a>")
    candidate = merge[start:].replace(b"fn entries<'a>", b"fn entries_with_native_head<'a>", 1)
    ls = candidate.index(b"        let order = ")
    le = candidate.index(b"        match order {", ls)
    original_choice = b"""        let order = match (left.peek(), right.peek()) {
            (None, None) => return None,
            (Some(_), None) => Ordering::Less,
            (None, Some(_)) => Ordering::Greater,
            (Some((a, _)), Some((b, _))) => a.cmp(b),
        };
"""
    if candidate[ls:le] != original_choice:
        raise ValueError("Exact original persistent head choice differs")
    native_choice = b"""        let order = match super::persistent_head(
            left.peek().map(|(key, _)| key.as_str()),
            right.peek().map(|(key, _)| key.as_str()),
        ) {
            0 => return None,
            1 => Ordering::Less,
            2 => Ordering::Equal,
            3 => Ordering::Greater,
            code => panic!("Malformed native head result in bounded original carrier: {code}"),
        };
"""
    candidate = candidate[:ls] + native_choice + candidate[le:]
    executor = EXEC.read_bytes()
    state_prefix = b"pub type State = "
    state_at = executor.index(state_prefix)
    state = executor[state_at:executor.index(b"\n", state_at) + 1]
    prog_at = executor.index(b"pub enum ExecutionProgress {")
    progress = executor[prog_at:executor.index(b"\n}", prog_at) + 2] + b"\n"
    ensure = retained.part("lib.rs", b"pub(crate) fn ensure(", b"pub fn digest(")
    canonical = retained.part("store.rs", b"fn canonical<T:", b"type ReorgRow")
    loop = retained.part("store.rs", b"            let mut expected_deltas = Vec::new();\n            {\n                let mut insert = tx.prepare_cached(\"INSERT INTO deltas", b"            // Authenticated admission otherwise reconstructs")
    if loop.count(b"state_merge::entries(") != 1:
        raise ValueError("Exact original INSERT loop differs")
    wrapper = b"""(
    tx: &Connection, id: Hash, prior: &State, after: &State,
    progress: &mut dyn FnMut(ExecutionProgress) -> Result<()>,
) -> Result<Vec<Delta>> {
    struct FixtureOutput<'a> { state: &'a State }
    let output = FixtureOutput { state: after };
"""
    return (state + progress + ensure + canonical + b"mod state_merge {\n" + merge + candidate
            + b"}\nfn write_original" + wrapper + loop + b"    Ok(expected_deltas)\n}\n"
            + b"fn write_candidate" + wrapper
            + loop.replace(b"state_merge::entries(", b"state_merge::entries_with_native_head(", 1)
            + b"    Ok(expected_deltas)\n}\n" + reader_body + gate)


def head_frame(left, right):
    return (struct.pack("<4sHH", b"SMH1", *(65535 if k is None else len(k) for k in (left, right)))
            + (left or b"") + (right or b""))


class NodeHistoryPersistentStateMergeHeadCurrentV2(unittest.TestCase):
    def test_current_delta_writer_reader_commit_rollback_and_cold_reopen(self):
        with tempfile.TemporaryDirectory(prefix="trnm-persistent-head-") as temp:
            root = Path(temp)
            original = retained.compile_original(root, extract_sources=exact_writer_sources, driver_path=DRIVER)
            for name in ("original", "direct", "selfhost"):
                with closing(sqlite3.connect(root / f"{name}.sqlite")) as conn:
                    self.assertEqual(conn.execute("PRAGMA journal_mode=WAL").fetchone(), ("wal",))
                    source = (NODE / "store.rs").read_text()
                    begin = source.index("CREATE TABLE deltas(")
                    conn.execute(source[begin:source.index(";", begin) + 1])
                    conn.commit()
            prior = {"a-del": None, "a-equal": [True], "k": {"n": 1},
                     "é": [], "λ": "before", "v\0z": 0, "z-float": -0.0}
            after = {"a-add": None, "a-equal": [True], "k": {"n": 1.0}, "é": [],
                     "λ": "after", "😀": False, "z-float": 0.0, "short" + "x" * 155: "bound"}
            large = {f"key:{i:04}": i for i in range(512)}
            shifted = {**large, "key:0001": None, "key:0512": "new"}
            cases = [(0, {}, {}, None), (1, prior, after, None), (2, prior, after, 2),
                     (3, large, shifted, None), (4, large, shifted, 100),
                     (1, {}, {"A-first": 7, "a-add": "duplicate"}, None),
                     (5, {}, {"z": 1}, 0), (2, prior, after, None)]
            req = json.dumps(cases).encode()
            markers = sorted({case[0] for case in cases})

            def run(name, libraries=(), *, cold=False):
                cmd = [original, root / f"{name}.sqlite"]
                payload = req
                if cold:
                    cmd.append("--cold-read")
                    payload = json.dumps(markers).encode()
                cmd.extend(libraries)
                p = subprocess.run(cmd, input=payload, capture_output=True, timeout=45)
                self.assertEqual(p.returncode, 0, p.stderr.decode(errors="replace"))
                self.assertFalse(p.stderr)
                return json.loads(p.stdout)

            expected = run("original")
            cold_original = run("original", cold=True)
            self.assertEqual(cold_original["native_reads"], 0)
            self.assertEqual(len(expected), len(cases))
            self.assertEqual(expected[0]["fresh"], [])
            self.assertGreater(len(expected[1]["fresh"]), 5)
            self.assertTrue(expected[2]["staged"])
            self.assertEqual(expected[2]["fresh"], [])
            self.assertEqual(expected[2]["status"]["message"], "PERSISTENT_DELTA_FIXTURE_CANCELLED")
            self.assertEqual(expected[3]["progress"], list(range(513)))
            self.assertEqual(len(expected[3]["fresh"]), 2)
            self.assertTrue(expected[4]["staged"])
            self.assertEqual(expected[4]["fresh"], [])
            self.assertTrue(expected[5]["status"]["message"].startswith("STORAGE:"))
            self.assertEqual(expected[5]["fresh"], expected[1]["fresh"])
            self.assertIn("A-first", [row[0] for row in expected[5]["staged"]])
            self.assertEqual(expected[6]["before"], expected[6]["staged"])
            self.assertEqual(expected[7]["fresh"], expected[1]["fresh"])
            self.assertTrue(all(row.pop("native_calls") == row.pop("native_reads") == 0
                                for row in expected))
            by_block = {row["block"]: row["reopened_readback"] for row in expected}
            self.assertEqual(cold_original["observed"],
                             [{"block": block, "receipt": by_block[block]} for block in markers])
            self.assertGreater(expected[4]["staged_readback"]["count"], 0)
            self.assertEqual(by_block[4]["count"], 0)  # Staged row vanished after rollback cold close.
            self.assertGreater(expected[5]["staged_readback"]["count"], by_block[1]["count"])
            self.assertEqual(len({row["correlation_sha256"] for row in expected}), len(cases))
            trace = sha256(json.dumps(
                [row["correlation_sha256"] for row in expected], separators=(",", ":")
            ).encode()).hexdigest()

            total_writes = total_reads = 0
            for backend in ("direct", "selfhost"):
                with (NativeModule(SOURCE, backend=backend, byte_exports=("f0",)) as native,
                      NativeModule(retained.SOURCE, backend=backend, byte_exports=("f0",)) as reader):
                    for module in (native, reader):
                        self.assertEqual(module.exports, frozenset({"f0"}))
                        self.assertEqual(module.receipt["chain_migration"]["backend"], backend)
                        self.assertEqual(sha256(module.library.read_bytes()).hexdigest(), module.artifact_sha256)
                    self.check_head_controls(native)
                    observed = run(backend, (native.library, reader.library))
                    writes = [row.pop("native_calls") for row in observed]
                    reads = [row.pop("native_reads") for row in observed]
                    self.assertEqual(writes, [len(row["progress"]) + ("inserted" in row["status"])
                                              for row in expected])
                    self.assertEqual(reads, [sum(len(row[field]) for field in ("before", "staged", "fresh"))
                                             for row in expected])
                    self.assertEqual(observed, expected)
                    cold = run(backend, (reader.library,), cold=True)
                    self.assertEqual(cold["native_reads"], sum(by_block[block]["count"] for block in markers))
                    self.assertEqual(cold["observed"], cold_original["observed"])
                    for module in (native, reader):
                        self.assertEqual(sha256(module.library.read_bytes()).hexdigest(), module.artifact_sha256)
                    binds = sha256(bytes.fromhex(native.artifact_sha256) +
                                   bytes.fromhex(reader.artifact_sha256) + bytes.fromhex(trace)).hexdigest()
                    print(f"Persistent WAL bridge {backend} pair/trace receipt SHA256={binds}", flush=True)
                    total_writes += sum(writes)
                    total_reads += sum(reads) + cold["native_reads"]
            print(f"Persistent WAL bridge: {len(cases)} correlated real transactions and "
                  f"{len(markers)} fresh-process cold readbacks per backend, "
                  f"{total_writes} linked writer and {total_reads} linked reader calls, "
                  f"common trace SHA256={trace}", flush=True)
        exact_writer_sources()

    def check_head_controls(self, native):
        keys = [None, b"", b"a", b"a\0", b"aaa", b"ab", b"z", "é".encode(), "λ".encode(),
                "😀".encode(), "\U0010ffff".encode(), b"x" * 159, b"x" * 160, b"y" * 160]
        cases = []
        for a in keys:
            for b in keys:
                code = (0 if b is None else 3) if a is None else (
                    1 if b is None or a < b else (2 if a == b else 3))
                cases.append((head_frame(a, b), code))
        valid = head_frame(b"a", b"b")
        cases.extend((valid[:limit], 256) for limit in range(len(valid)))
        cases.extend(((head_frame(b"x" * 161, b"a"), 256), (head_frame(None, b"x" * 161), 256),
                      (valid + b"a", 256), (b"BAD!" + valid[4:], 256)))
        for lo in range(0, len(cases), 64):
            batch = cases[lo:lo+64]
            results = native.call_many([("f0", (data, PAD, SCRATCH)) for data, _ in batch])
            for output, (data, code) in zip(results, batch, strict=True):
                output.require_returned()
                self.assertEqual((output.value, tuple(output.arguments)), (code, (data, PAD, SCRATCH)))
        print(f"Persistent state head ABI controls: {len(cases)}", flush=True)
