"""Normal actual-provider handoff and rescan of unchanged original Rust journals."""
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from hia.platform.generation_sqlite_held_snapshot_v3.binding import bind_sources
from hia.platform.task_kernel.readback_provider import Reader, check_provider
from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_sqlite_append_v2 import cold_probe
from hia.tests.test_settlement_generation_sqlite_snapshot_v2 import (
    ROOT, expected, original, provider_dependencies,
)

SOURCE = ROOT / "hia/platform/generation_sqlite_held_snapshot_v3/snapshot.hepta"


class HeldGenerationSnapshotV3Tests(unittest.TestCase):
    def test_same_handle_write_rescan_and_postcommit_read(self):
        pinned = bind_sources()
        with ExitStack() as stack:
            fixture = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="m12-sqlite-held-"))).resolve()
            originals = original(fixture)
            cold = cold_probe(fixture)
            provider_directory = fixture / "provider"
            environment = dict(os.environ)
            environment.pop("LD_LIBRARY_PATH", None)
            built = subprocess.run(
                [sys.executable, "-B", "-m", "hia.platform.task_kernel.build_provider",
                 "--dependency", str(provider_dependencies()), "--output", str(provider_directory)],
                cwd=ROOT, env=environment, capture_output=True, text=True, timeout=120, check=True)
            self.assertFalse(built.stderr)
            self.assertEqual(json.loads(built.stdout)["status"], "PASS")
            provenance = Reader()
            check_provider(provenance.read, provider_directory, ROOT)
            provider = provider_directory / "provider.so"
            provider_sha = hashlib.sha256(provider.read_bytes()).hexdigest()
            self.assertEqual(provider_sha, provenance.checked[str(provider)]["sha256"])
            count = 0
            for backend in ("selfhost", "direct"):
                native = stack.enter_context(NativeModule(SOURCE, byte_exports=("f0",), backend=backend))
                for index, (journal, rows, _, point) in enumerate(originals, 1):
                    path = fixture / f"events-{index}.sqlite"
                    original_bytes = path.read_bytes()
                    full = expected(journal, rows)
                    # The second journal exercises the original load contract:
                    # postcommit observation may include a valid later suffix.
                    read_rows = rows if index == 1 else rows[:2]
                    message = {
                        "directory": str(fixture), "database": str(path), "identity": journal.hex(),
                        "write_head": full[:172].hex(), "read_head": expected(journal, read_rows)[:172].hex(),
                        "reader": [str(native.library), native.artifact_sha256],
                        "provider": [str(provider), provider_sha],
                    }
                    run = subprocess.run(
                        [sys.executable, "-B", "-m", "hia.platform.generation_sqlite_held_snapshot_v3.fixture_host"],
                        cwd=ROOT, input=json.dumps(message), capture_output=True, text=True,
                        timeout=55, check=False)
                    self.assertEqual(run.returncode, 0, run.stderr)
                    self.assertFalse(run.stderr)
                    result = json.loads(run.stdout)
                    self.assertEqual(result["snapshots"], [full.hex()] * 3)
                    self.assertGreater(result["handles"][0], 0)
                    self.assertEqual(result["handles"], [result["handles"][0]] * 2 + [0])
                    self.assertEqual(result["released"], 0)
                    self.assertEqual(result["inspected"], ["", "-journal", "-wal", "-shm"])
                    self.assertEqual(result["fixture_commit"], [[5, 0], [7, 101], [9, 0]])
                    self.assertFalse(result["fixture_commit_is_native_leaf"])
                    commands = [(stage, text) for stage, _, text in result["native_sql"]
                                if text in ("BEGIN DEFERRED", "BEGIN IMMEDIATE", "COMMIT")]
                    self.assertEqual(commands, [(0, "BEGIN IMMEDIATE"), (2, "BEGIN DEFERRED"), (2, "COMMIT")])
                    for stage in (0, 1):
                        observed = [item for item in result["transcript"] if item[0] == stage]
                        self.assertEqual(observed[-1][1:], [19, 9, 24, 0])
                        self.assertFalse(any(row[2] == 3 or 20 <= row[1] <= 23 for row in observed))
                    self.assertEqual(result["transcript"][-1], [2, 23, 3, 24, 0])
                    checked = subprocess.run([cold, path], capture_output=True, timeout=55, check=True)
                    self.assertEqual((checked.stdout, checked.stderr), (point, b""))
                    self.assertEqual(path.read_bytes(), original_bytes)
                    count += 1
                print(json.dumps({"held_snapshot": backend, "artifact_sha256": native.artifact_sha256,
                                  "native_functions": len(native.document["functions"]),
                                  "normal_scenarios": 2, "held_scans": 6}), flush=True)
            self.assertEqual(count, 4)
        self.assertTrue(all(path.read_bytes() == raw for path, raw in pinned.items()))
