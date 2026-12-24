"""Exact trusted-lock routing; original artifact identities stay frozen."""
from pathlib import Path
import hashlib
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.execution_state import rust_oracle as state
from hia.platform.execution_prepare import rust_oracle as prepare
from hia.tools import qualify_batch_ci as batch
from hia.tools import qualify_node_pool_ci as node

ROOT = Path(__file__).resolve().parents[2]
OLD_SHA = "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
NEW_SHA = "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
OLD_CHECKSUM = b"83fc039473c5595ace860d8c4fafa220ff474b3fc6bfdb4293327f1a37e94d86"
NEW_CHECKSUM = b"debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"


def exact_test_locks():
    # Only a test fixture for the known exact lock projection. We never edit
    # the current checkout or rewrite any retained historical evidence.
    raw = (ROOT / "trillionnium/Cargo.lock").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest == NEW_SHA:
        new = raw
        old = new.replace(b'name = "serde_json"\nversion = "1.0.157"',
                          b'name = "serde_json"\nversion = "1.0.149"').replace(NEW_CHECKSUM, OLD_CHECKSUM)
    elif digest == OLD_SHA:
        old = raw
        new = old.replace(b'name = "serde_json"\nversion = "1.0.149"',
                          b'name = "serde_json"\nversion = "1.0.157"').replace(OLD_CHECKSUM, NEW_CHECKSUM)
    else:
        raise AssertionError("This profile test needs an explicitly qualified workspace lock")
    assert hashlib.sha256(old).hexdigest() == OLD_SHA
    assert hashlib.sha256(new).hexdigest() == NEW_SHA
    return old, new


class ExactExecutionSerdeLockProfiles(unittest.TestCase):
    def test_both_producers_agree_on_exact_historical_and_current_roles(self):
        old, new = exact_test_locks()
        for raw, role, version, checksum in ((old, "historical-v1", "1.0.149", OLD_CHECKSUM),
                                             (new, "current-v2", "1.0.157", NEW_CHECKSUM)):
            actual = state.locked_serde_profile(raw)
            self.assertEqual(actual, prepare.locked_serde_profile(raw))
            self.assertEqual(actual[0], role)
            self.assertEqual(actual[1]["version"], version)
            self.assertEqual(actual[1]["checksum"], checksum.decode())

    def test_unknown_lock_or_mixed_archive_checksum_is_refused(self):
        old, new = exact_test_locks()
        for producer in (state, prepare):
            for raw in (old + b"\n", new + b"\n", old.replace(OLD_CHECKSUM, NEW_CHECKSUM),
                        new.replace(NEW_CHECKSUM, OLD_CHECKSUM)):
                with self.subTest(producer=producer.__name__, hash=hashlib.sha256(raw).hexdigest()):
                    with self.assertRaisesRegex(ValueError, "Unqualified workspace dependency lock"):
                        producer.locked_serde_profile(raw)

    def test_cross_profile_metadata_refused_before_registry_source_access(self):
        old, new = exact_test_locks()
        for raw, other in ((old, new), (new, old)):
            with tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp)
                (fixture / "trillionnium").mkdir()
                (fixture / "trillionnium/Cargo.lock").write_bytes(raw)
                wrong = state.locked_serde_profile(other)[1]
                metadata = {"packages": [{"name": "serde_json", "version": wrong["version"]}],
                            "resolve": {"nodes": []}}
                for producer in (state, prepare):
                    with self.assertRaisesRegex(ValueError, "locked serde_json package changed"):
                        producer.capture_serde_graph(metadata, fixture, fixture / "unused")

    def test_cross_profile_archive_claim_refused_by_both_independent_readers(self):
        old, new = exact_test_locks()
        for raw, other in ((old, new), (new, old)):
            with tempfile.TemporaryDirectory() as tmp:
                fixture = Path(tmp)
                (fixture / "trillionnium").mkdir()
                (fixture / "trillionnium/Cargo.lock").write_bytes(raw)
                wrong = state.locked_serde_profile(other)[1]
                claim = {"locked_package": wrong,
                         "registry_archive": {"sha256": wrong["checksum"]}}
                with self.assertRaisesRegex(ValueError, "Captured registry differs from trusted lock profile"):
                    batch.check_captured_registry(fixture / "absent", claim, fixture)
                with patch.object(node, "REPOSITORY", fixture):
                    with self.assertRaisesRegex(ValueError, "Captured registry differs from trusted lock profile"):
                        node.check_captured_registry(fixture / "absent", claim)


if __name__ == "__main__":
    unittest.main()
