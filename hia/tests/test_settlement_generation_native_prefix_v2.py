"""Single native Prepare/Intent/BindJob prefix with durable original witnesses."""
from pathlib import Path
import struct
import tempfile
import unittest

from hia.tests.native_support import NativeModule
from hia.tests.test_settlement_generation_event_root_v2 import original
from hia.tests.test_settlement_generation_journal_boundary_v2 import ROOT, CONFIG
from hia.tests.test_settlement_generation_replay_prepare_v2 import flip

SOURCE = ROOT / "hia/src/service_settlement/generation_native_prefix_v2.hepta"


class GenerationNativePrefixTests(unittest.TestCase):
    def test_single_native_call_materializes_two_original_cold_reopened_prefixes(self):
        with tempfile.TemporaryDirectory(prefix="m12-native-prefix-") as directory:
            observations = original(Path(directory))
        self.assertEqual(len(observations),2)
        samples = []
        for _, rows, _, _ in observations:
            a, b, c = [row[1] for row in rows]
            self.assertEqual((a[0],b[0],c[0]),(0,1,2))
            self.assertEqual(b[1:33],c[1:33])
            packet = CONFIG + a + b + c
            job = c[33:]
            expected = struct.pack("<QB",len(job),7) + b[1:33] + a[218:250] + b[33:209] + job
            samples.append((packet,expected))
        for backend in ("direct","selfhost"):
            with NativeModule(SOURCE,byte_exports=("f0",),backend=backend) as replay:
                for raw,expected in samples:
                    for garbage in (b"\0",b"\xa5"):
                        args = [raw,b"x"*(len(expected)+5),garbage*1264+b"canary"]
                        got = replay.call("f0",args).require_returned()
                        self.assertEqual((got.value,got.arguments[0],got.arguments[1],got.arguments[2][-6:]),
                                         (0,raw,expected+b"xxxxx",b"canary"))
                raw, expected = samples[0]
                for mutated, capacity, scratch, code in (
                        (raw, len(expected)-1, 1264, 102),
                        (raw, len(expected), 1263, 102),
                        (raw[:1215], len(expected), 1264, 101),
                        (flip(raw,0), len(expected),1264,1001),
                        (flip(raw,967),len(expected),1264,2003),
                        (flip(raw,1216),len(expected),1264,3001),
                        (flip(raw,1215+33),len(expected),1264,3002),
                        (raw+b"x",len(expected)+1,1264,3101)):
                    args = [mutated,b"x"*capacity,b"w"*scratch]
                    got = replay.call("f0",args).require_returned()
                    self.assertEqual((got.value,got.arguments[:2]),(code,args[:2]))

    def test_actual_admitted_sqlite_rowset_feeds_native_semantic_prefix(self):
        import json
        import shutil
        import sqlite3
        import subprocess
        import sys

        from hia.platform.task_kernel.build_provider import ProviderBuild
        from hia.platform.task_kernel.readback_provider import Reader, check_provider
        from hia.tests.test_settlement_generation_event_root_v2 import expected as event_hash, raw_event
        from hia.tests.test_settlement_generation_sqlite_observation_v2 import provider_dependencies
        from hia.tests.test_settlement_generation_sqlite_snapshot_admitted_v2 import SOURCE as ADMITTED

        def unpack(raw):
            count = struct.unpack_from("<Q", raw, 132)[0]
            self.assertEqual(count, 3)
            cursor, chunks = 172, []
            for number in range(1, int(count)+1):
                seq, = struct.unpack_from("<Q", raw, cursor)
                size, = struct.unpack_from("<Q", raw, cursor+40)
                self.assertEqual(seq, number)
                chunks.append(raw[cursor+48:cursor+48+size])
                cursor += 48 + size
            self.assertEqual(cursor, len(raw))
            return raw[32:132] + b"".join(chunks)

        with tempfile.TemporaryDirectory(prefix="m12-sqlite-snapshot-prefix-") as tmp:
            root = Path(tmp).resolve()
            journal, rows, _, _ = original(root)[0]
            output = root/"provider"
            library = ProviderBuild(provider_dependencies(), output).run()
            provenance = Reader()
            check_provider(provenance.read, output, ROOT)
            digest = provenance.checked[str(library)]["sha256"]
            original_db = root/"events-1.sqlite"
            invalid_db = root/"wrong-record.sqlite"
            shutil.copyfile(original_db, invalid_db)
            seq, raw, _ = rows[-1]
            bad = raw[:1] + bytes(32) + raw[33:]
            changed = event_hash(raw_event(journal, rows[-2][2], seq, bad))
            with sqlite3.connect(invalid_db) as writer:
                writer.execute("UPDATE native_generation_events_v2 SET payload=?,root=? WHERE sequence=?",
                               (bad, changed, seq))
                writer.execute("UPDATE native_generation_meta_v2 SET root=?", (changed,))
            writer.close()

            def snapshot(reader, path):
                req = {"reader":[str(reader.library),reader.artifact_sha256],"provider":[str(library),digest],
                       "directory":str(root),"database":str(path),"identity":journal.hex(),"rewind_fixture":False}
                result = subprocess.run([sys.executable,"-B","-m","hia.platform.generation_sqlite_snapshot_v2.fixture_host"],
                                        cwd=ROOT,input=json.dumps(req),text=True,capture_output=True,timeout=40,check=False)
                self.assertFalse(result.stderr)
                self.assertEqual(result.returncode, 0)
                observed = json.loads(result.stdout)
                self.assertEqual((observed["status"],observed["released"]),(0,0))
                self.assertEqual(observed["transcript"][-1],[23,3,24,0])
                return unpack(bytes.fromhex(observed["result"]))

            for backend in ("direct","selfhost"):
                with NativeModule(ADMITTED,byte_exports=("f0",),backend=backend) as reader, NativeModule(
                        SOURCE,byte_exports=("f0",),backend=backend) as reducer:
                    actual, invalid = snapshot(reader,original_db), snapshot(reader,invalid_db)
                    self.assertEqual(actual, CONFIG+b"".join(row[1] for row in rows))
                    original_prepare, original_intent, original_bind = [row[1] for row in rows]
                    job = original_bind[33:]
                    expected = (struct.pack("<QB",len(job),7) + original_intent[1:33]
                                + original_prepare[218:250] + original_intent[33:209] + job)
                    positive = reducer.call("f0",[actual,bytes(len(expected)),bytes(1264)]).require_returned()
                    self.assertEqual((positive.value,positive.arguments[1]),(0,expected))
                    refusal = reducer.call("f0",[invalid,b"x"*len(expected),bytes(1264)]).require_returned()
                    self.assertEqual((refusal.value,refusal.arguments[1]),(3001,b"x"*len(expected)))
