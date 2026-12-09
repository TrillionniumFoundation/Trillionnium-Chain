"""Exercise real syscall-owned proc bytes, independent original I/O and limits."""
from pathlib import Path
import tempfile
import unittest

from hia.platform.worker_proc_identity.qualify import qualify


class WorkerProcIdentityOwnerTests(unittest.TestCase):
    def test_actual_pid_owned_descriptor_original_io_and_boundaries(self):
        with tempfile.TemporaryDirectory(prefix="trnm-worker-proc-owner-") as directory:
            proof = qualify(Path(directory) / "qualification")
            self.assertEqual(proof["status"], "PASS")
            self.assertEqual(proof["observation_count"], 36)
            self.assertEqual(proof["independent_original_matches"], 28)
            self.assertEqual(proof["build"]["fixture_differing_byte_offsets"], [24])
            self.assertEqual(proof["build"]["emitter_atomic_refusals"], 9)


if __name__ == "__main__":
    unittest.main()
