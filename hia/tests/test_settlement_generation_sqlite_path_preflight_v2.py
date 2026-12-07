"""Native policy consumes real lstat responses from the pinned provider."""
import errno
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

from hia.platform.task_kernel.build_provider import ProviderBuild
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_sqlite_observation_v2 import ROOT, provider_dependencies

SOURCE = ROOT / "hia/platform/generation_sqlite_path_preflight_v2/preflight.hepta"
SUFFIXES = ("", "-journal", "-wal", "-shm")


class GenerationPathPreflightTests(unittest.TestCase):
    def test_real_fs_admission_with_both_native_emitters(self):
        with tempfile.TemporaryDirectory(prefix="m12-sqlite-preflight-") as name:
            fixture = Path(name).resolve()
            output = fixture / "provider"
            provider = ProviderBuild(provider_dependencies(), output).run()
            provenance = Reader()
            check_provider(provenance.read, output, ROOT)
            digest = provenance.checked[str(provider)]["sha256"]
            paths = [fixture / ("store.sqlite" + suffix) for suffix in SUFFIXES]
            db = paths[0]
            other = fixture / "protected-target"
            other.write_bytes(b"original bytes")
            non_directory = fixture / "not-directory"
            non_directory.write_bytes(b"not a directory")

            def invoke(native, path=db):
                request = {"reader": [str(native.library), native.artifact_sha256],
                           "provider": [str(provider), digest], "directory": str(fixture),
                           "database": str(path)}
                completed = subprocess.run(
                    [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_path_preflight_v2.fixture_host"],
                    cwd=ROOT, input=json.dumps(request), text=True, capture_output=True,
                    timeout=30, check=True)
                self.assertEqual(completed.stderr, "")
                status, transcript, released = json.loads(completed.stdout)
                self.assertEqual(released, 0)
                self.assertEqual([(r[0], r[1]) for r in transcript],
                                 list(enumerate(SUFFIXES[:len(transcript)], 1)))
                self.assertEqual(other.read_bytes(), b"original bytes")
                return status, transcript

            for backend in ("direct", "selfhost"):
                with self.subTest(backend=backend), NativeModule(
                        SOURCE, byte_exports=("f0",), backend=backend) as native:
                    for bad in (b"", b"x\0y", b"x"*4097):
                        got = native.call("f0", [bad, bytes(8192), bytes(8)]).require_returned()
                        self.assertEqual((got.value, got.arguments[1]), (100, bytes(8192)))
                    status, rows = invoke(native)
                    self.assertEqual(status, 0)
                    self.assertEqual([r[2:] for r in rows], [[errno.ENOENT, 0, 0]] * 4)
                    try:
                        for i, path in enumerate(paths):
                            path.write_bytes(b"x" * (i+1))
                        status, rows = invoke(native)
                        self.assertEqual(status, 0)
                        self.assertEqual([(r[2], stat.S_IFMT(r[3]), r[4]) for r in rows],
                                         [(0, stat.S_IFREG, i) for i in range(1, 5)])
                        paths[1].unlink()
                        paths[3].unlink()
                        status, rows = invoke(native)
                        self.assertEqual((status, [r[2] for r in rows]),
                                         (0, [0, errno.ENOENT, 0, errno.ENOENT]))
                    finally:
                        for path in paths:
                            path.unlink(missing_ok=True)

                    for i, path in enumerate(paths, 1):
                        for target in (other, fixture / "missing-target"):
                            with self.subTest(suffix=path.name, target=target.name):
                                path.symlink_to(target)
                                try:
                                    status, rows = invoke(native)
                                    self.assertEqual((status, len(rows), rows[-1][2],
                                                      stat.S_IFMT(rows[-1][3])),
                                                     (100, i, 0, stat.S_IFLNK))
                                finally:
                                    path.unlink()
                    paths[2].mkdir()
                    try:
                        status, rows = invoke(native)
                        self.assertEqual((status, len(rows), stat.S_IFMT(rows[-1][3])),
                                         (100, 3, stat.S_IFDIR))
                    finally:
                        paths[2].rmdir()
                    os.mkfifo(paths[1])
                    try:
                        status, rows = invoke(native)
                        self.assertEqual((status, len(rows), stat.S_IFMT(rows[-1][3])),
                                         (100, 2, stat.S_IFIFO))
                    finally:
                        paths[1].unlink()
                    status, rows = invoke(native, non_directory / "store.sqlite")
                    self.assertEqual((status, rows), (100, [[1, "", errno.ENOTDIR, 0, 0]]))


if __name__ == "__main__":
    unittest.main()
