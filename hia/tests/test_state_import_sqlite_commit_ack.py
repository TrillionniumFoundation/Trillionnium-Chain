"""Classify an unconfirmed SQLite COMMIT with a genuine original cold reader."""
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_state_import_snapshot_shadow import ADAPTER, CRATE, LOCK, MANIFEST, _build_original
from hia.tests.test_state_import_sqlite_checked_write import write_proposal
from hia.tests.test_state_import_sqlite_cold_read import EXPECTED, OWNER, ROOT, projection


class StateImportSqliteCommitAckTests(unittest.TestCase):
    def test_real_commit_can_outlive_shortened_ack(self):
        paths = (MANIFEST, LOCK, ADAPTER, CRATE / "Cargo.toml", CRATE / "src/lib.rs",
                 OWNER / "checked_write.hepta", OWNER / "qualification_host.py")
        before_hashes = [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
        with tempfile.TemporaryDirectory(prefix="m13-sqlite-checked-write-") as folder:
            directory = Path(folder).resolve()
            executable, dependency = _build_original(directory)
            provider = ProviderBuild(dependency, directory / "provider").run()
            reader = Reader()
            check_provider(reader.read, provider.parent, ROOT)
            provider_digest = reader.checked[str(provider)]["sha256"]
            owned = directory / "owned"
            owned.mkdir(mode=0o700)

            def original(mode, path, *args):
                completed = subprocess.run([executable, mode, path, *args], capture_output=True,
                                           timeout=30)
                self.assertEqual((completed.returncode, completed.stderr), (0, b""))
                return completed.stdout

            source = owned / "original.sqlite"
            self.assertEqual(original("seed", source, "3"), b"")
            predecessor = original("export", source)
            self.assertEqual(original("mixed-advance", source), b"")
            successor = original("export", source)
            self.assertNotEqual(predecessor, successor)
            proposal, writes = write_proposal(predecessor, successor, "mixed")
            self.assertEqual(len(writes), 3)

            for backend in ("direct", "selfhost"):
                with NativeModule(OWNER / "checked_write.hepta", byte_exports=("f0",),
                                  backend=backend) as image:
                    for phase, operation, code, result, expected in (
                        (15, 5, 0, 100, predecessor),
                        (16, 7, 101, 106, successor),
                        (17, 9, 0, 106, successor),
                        (18, 3, 0, 106, successor),
                        (None, None, None, 0, successor),
                    ):
                        with self.subTest(backend=backend, phase=phase):
                            db = owned / f"{backend}-{phase}.sqlite"
                            self.assertEqual(original("seed", db, "3"), b"")
                            request = {"directory": str(owned), "database": str(db),
                                       "reader": [str(image.library), image.artifact_sha256],
                                       "provider": [str(provider), provider_digest],
                                       "expected": EXPECTED, "checked_write": True,
                                       "empty_delta": proposal.hex(), "advance": None,
                                       "replay_terminal": True, "shorten_commit_ack_at": phase}
                            proc = subprocess.run(
                                [sys.executable, "-I", "-S", "-B", str(OWNER / "qualification_host.py")],
                                input=json.dumps(request), capture_output=True, text=True, timeout=60,
                            )
                            self.assertEqual((proc.returncode, proc.stderr), (0, ""), proc.stdout)
                            report = json.loads(proc.stdout)
                            self.assertEqual(report["status"], result)
                            self.assertEqual(report["remaining"], 0)
                            self.assertEqual(report["terminal_replay"],
                                             {"status": 100, "published": 0, "gate": 3})
                            if phase is not None:
                                self.assertEqual(report["shortened_ack"], [phase, operation, 24, code])
                                self.assertIsNone(report["result"])
                                self.assertEqual(report["transcript"][-1], [phase, operation, 24])
                            else:
                                self.assertEqual(report["released"], 0)
                                self.assertEqual(report["result"], projection(successor))
                            self.assertEqual(original("export", db), expected)
                    # The old unknown gate and corrupted new gate combinations
                    # cannot restart a private writer or schedule any provider call.
                    for gate, phase, operation in ((4, 0, 0), (5, 0, 0),
                                                   (5, 15, 5), (5, 16, 5)):
                        state = bytearray(1 << 20)
                        struct.pack_into("<QQ", state, 0, phase, operation)
                        struct.pack_into("<Q", state, 224, gate)
                        valid_input = proposal + bytes.fromhex(EXPECTED).hex().upper().encode() + b"/unused"
                        returned = image.call("f0", [valid_input, bytes(state), bytes(1 << 20)]).require_returned()
                        self.assertEqual(returned.value, 100)
                        self.assertEqual(struct.unpack_from("<Q", returned.arguments[1], 24)[0], 0)
                        self.assertEqual(struct.unpack_from("<Q", returned.arguments[1], 224)[0], 3)
                    print(json.dumps({"backend": backend, "image_sha256": image.artifact_sha256,
                                      "verified_real_ack_cuts": 4, "original_cold_reopen_cases": 5},
                                     sort_keys=True), flush=True)
        self.assertEqual([hashlib.sha256(p.read_bytes()).hexdigest() for p in paths], before_hashes)
