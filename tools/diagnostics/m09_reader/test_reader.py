"""Ordinary source selection, default calls, and lossless reconstruction."""
from pathlib import Path
import tempfile
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import project_m09 as build
import restore_m09 as restore


class Tests(unittest.TestCase):
    def test_module_edges(self):
        kids = build.dependencies("src/cell/x.rs",
                                  b"mod peer;\n#[cfg(test)]\npub(super) mod tests;\n")
        self.assertEqual(kids, ["src/cell/x/peer.rs", "src/cell/x/tests.rs"])
        self.assertTrue(build.existing_test(kids[1]))
        self.assertTrue(build.existing_test("src/cell/x/tests/round.rs"))
        self.assertFalse(build.existing_test(kids[0]))

    def test_default_calls(self):
        raw = (b"    normal_phase_scope!(ReceiverReadback);\n"
               b"    normal_phase_measure!(Check, check(buf, deadline()))?;\n"
               b"    match normal_phase_io!(SocketWrite, stream.write(&v)) {}\n")
        data, audit = build.plain_operations(raw)
        self.assertEqual(data, b"    check(buf, deadline())?;\n    match stream.write(&v) {}\n")
        self.assertEqual([audit["sites"], audit["calls"]], [3, 2])

    def test_one_batch(self):
        raw = (b"ready_batch_measure!(session.operation_id(), binding.manifest_id(), &chunks, "
               b"normal_batch_publication_measure!(chunks.len(), publish(&chunks, deadline())))?;")
        body, proof = build.plain_operations(raw)
        self.assertEqual(body, b"publish(&chunks, deadline())?;")
        self.assertEqual((proof["sites"], proof["calls"]), (2, 1))

    def test_development_adapter(self):
        first = b"    #[cfg(test)]\n    fn load_chunk<'b>(\n"
        before = b"        deadline: Instant,\n"
        extra = b"        work: &mut Option<&mut SourceWorkBudget>,\n"
        call = b"    ) -> CellResultV1<&'b SourceChunk> {\n"
        tail = b"self.source_view().load_chunk(index, source, deadline, work)\n    }"
        next_method = b"\nfn ordinary_path() { original() }\n"
        raw = first + before + extra + call + tail + next_method
        expected = first + before + call + tail.replace(b", work)", b", &mut None)").replace(b".load_chunk", b"\n            .load_chunk") + next_method
        self.assertEqual(build.test_helper(raw), expected)

    def test_sparse_union(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "new"
            base = {"src/lib.rs": (0o644, b"first"), "src/peer.rs": (0o644, b"old")}
            delta = {"src/peer.rs": (0o644, b"fresh"), "src/peer/m.rs": (0o644, b"more")}
            restore.materialize(base | delta, dest)
            self.assertEqual(restore.read(dest), base | delta)
            self.assertEqual(restore.summary(restore.read(dest))["files"], 3)

    def test_blob_batch(self):
        with tempfile.TemporaryDirectory() as temp:
            subprocess.run(["git", "init", "-q", temp], check=True)
            expected = {}
            for data in (b"one\n", b"two\0", b""):
                oid = build.git(temp, "hash-object", "-w", "--stdin", data=data).decode().strip()
                expected[oid] = data
            self.assertEqual(build.read_blobs(temp, list(expected) * 2), expected)


if __name__ == "__main__":
    unittest.main()
