"""Controls for the actual three-entry Worker source transformation."""
from pathlib import Path
import shutil
import tempfile
import unittest

from hia.platform.worker_private_consumer_v3 import transform as t


class WorkerPrivateConsumerV3(unittest.TestCase):
    def test_complete_four_source_inverse_and_original_clock(self):
        output = t.preview()
        self.assertEqual(len(output), 9)
        original = {name: (t.ROOT / name).read_bytes() for name in t.ORIGINALS}
        self.assertEqual(t.inverse(output), original)
        # All three selections use one compile-time predicate and one facade.
        dispatch = output[t.WORKER + "src/private_submission_dispatch.rs"]
        self.assertEqual(dispatch.count(b"crate::now_ms,"), 2)
        self.assertIn(b"native::append_raw(path, line)", dispatch)
        self.assertIn(b"native::append_typed(", dispatch)
        self.assertIn(b"native::journal_automatic(", dispatch)
        self.assertNotIn(b"LOCAL_OWNER", dispatch)
        self.assertNotIn(b"catch_unwind", dispatch)
        self.assertNotIn(b"unwrap_or", dispatch)

    def test_one_complete_unmodified_custodian_and_original_module_bodies(self):
        output = t.preview()
        custody = output[t.WORKER + "src/private_native_v6/custody.rs"]
        original = (t.ROOT / t.INPUTS["custody"]).read_bytes()
        self.assertTrue(custody.startswith(original))
        self.assertEqual(custody.count(b"static CUSTODIAN:"), 1)
        for name in ("automatic", "manual", "automatic_v5"):
            self.assertEqual(custody.count(f"pub mod {name};".encode()), 1)
        library = output[t.WORKER + "src/private_submission_v6.rs"]
        for name in ("private_owner", "pending_error_bridge", "manual_pending_error_bridge",
                     "automatic_poison_error_bridge", "private_submission_facade"):
            self.assertEqual(library.count(f"pub mod {name};".encode()), 1)
        # No existing Worker tests are edited or removed by the transform.
        self.assertFalse(any("/tests" in name for name in output))

    def test_inverse_refuses_any_ordinary_function_change(self):
        original = t.preview()
        for name in t.ORIGINALS:
            with self.subTest(path=name):
                mutated = dict(original)
                mutated[name] += b"\n// unreviewed source change\n"
                with self.assertRaises(ValueError):
                    t.inverse(mutated)

    def test_inverse_refuses_partial_selection(self):
        output = t.preview()
        main = t.WORKER + "src/main.rs"
        output[main] = output[main].replace(t.TYPED_SELECTION, b"", 1)
        with self.assertRaises(ValueError):
            t.inverse(output)
        output = t.preview()
        commit = t.WORKER + "src/commit_salt.rs"
        output[commit] = output[commit].replace(t.CFG_ORIGINAL, b"", 1)
        with self.assertRaises(ValueError):
            t.inverse(output)

    def test_preview_refuses_mutated_original_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for name in (*t.ORIGINALS, "trillionnium/Cargo.lock"):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(t.ROOT / name, path)
            for name in t.ORIGINALS:
                with self.subTest(path=name):
                    path = root / name
                    raw = path.read_bytes()
                    path.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "Original Worker source changed"):
                        t.preview(root)
                    path.write_bytes(raw)

    def test_admission_binds_generated_consumers_and_build_selection(self):
        output = t.preview()
        with tempfile.TemporaryDirectory() as temporary:
            candidate = Path(temporary)
            for name, raw in output.items():
                path = candidate / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw)
            observed = t.admit(t.ROOT, candidate)
            self.assertEqual(len(observed["candidate_sources"]), 9)
            for name in output:
                with self.subTest(path=name):
                    path = candidate / name
                    original = path.read_bytes()
                    path.write_bytes(original + b"\n")
                    with self.assertRaisesRegex(ValueError, "Effective candidate source differs"):
                        t.admit(t.ROOT, candidate)
                    path.write_bytes(original)


if __name__ == "__main__":
    unittest.main()
