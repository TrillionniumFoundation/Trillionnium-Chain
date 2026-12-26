"""Offline tests with synthetic counters. None of these rows are native evidence."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import tempfile
import unittest

from run import select
from verify import HERE, LIBS, ORDERS, PIN, sha, summarize, verify_trial


def tag(s):
    return sha256(s.encode()).hexdigest()


def sample(process, with_time=False, edit=None):
    rows = []
    for j in range(5):
        k=(j+process)%5
        identity=2 if k==3 else k
        keys=[4,66,258,514,514][k]
        measurements=[]
        for r in range(9):
            for w in ORDERS[(process+k+r)%4]:
                duration=100_000 if r==0 else 8_000//w
                predicted=0 if w==1 else 256 if k==4 else 1
                measurements.append([r,w,duration,duration//2,10,8120 if with_time else None,
                                     256,predicted,0,256,w,int(w>1 and k!=4),w if w>1 else 0])
        rows.append(dict(case=k, process=process,state_keys=[keys,keys+2-(k>=3)], fees=76544,
                         root=tag(f"result-{k}"), parent=tag(f"parent-{min(k,3)}"),
                         input=tag(f"input-{identity}"),receipts=tag(f"receipts-{identity}"),
                         samples=measurements))
    if edit:
        edit(rows)
    raw = b"".join(json.dumps(s).encode()+b"\n" for s in rows)
    record=dict(process=process, stdout=sha256(raw).hexdigest(), exit=0, stderr_bytes=0,
                wall_ns=1_000_000_000,process_cpu_ns=900_000_000)
    return verify_trial(raw,record,with_time)


class Scaling(unittest.TestCase):
    def test_balanced_design(self):
        workers=[1,2,4,8]
        for column in zip(*ORDERS):
            self.assertEqual(sorted(column),workers)
        transitions=Counter((l,r) for row in ORDERS for l,r in zip(row,row[1:]))
        self.assertEqual(transitions,Counter(permutations(workers,2)))

    def test_all_pairs_exclude_warmup(self):
        for timed in (False,True):
            results=[sample(i,timed) for i in range(5)]
            self.assertTrue(all(r[0]==results[0][0] for r in results))
            metrics=summarize([r[1] for r in results])
            for group in metrics.values():
                self.assertEqual(group["8"]["process_medians"],[8]*5)
                self.assertEqual(group["4"]["faster_pairs"],40)
                self.assertEqual(group["1"]["faster_pairs"],0)
                self.assertEqual(group["2"]["cpu_ms"],0.0081 if timed else None)

    def test_incomplete_or_misscheduled_records(self):
        edits=[lambda r:r.pop(),lambda r:r[0]["samples"].pop(),
               lambda r:r[0]["samples"].reverse(),
               lambda r:r[3].update(parent=tag("different")),
               lambda r:r[2].update(receipts=tag("different")),
               lambda r:r[1].update(fees=0)]
        for edit in edits:
            with self.assertRaises(ValueError):
                sample(0,edit=edit)

    def test_native_work_obligations(self):
        for index in range(2,13):
            def change(rows):
                rows[4]["samples"][8][index]=-1
            with self.assertRaises(ValueError):
                sample(0,edit=change)

    def test_artifact_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            manifest=root/"trillionnium/crates/trnm-mvcc-fee/Cargo.toml"
            deps=root/"target/release/deps"
            deps.mkdir(parents=True)
            records=[]
            for i,name in enumerate((*LIBS,"rustix","rustix")):
                path=deps/f"lib{name}-{i}.rlib"
                path.write_text(str(i))
                record=dict(target=dict(name=name), reason="compiler-artifact", filenames=[str(path)],
                            features=["time" if name=="rustix" else "default"],
                            manifest_path=str(manifest), profile=dict(test=False,opt_level="3"))
                records.append(record)
            done=dict(reason="build-finished",success=True)
            stream=root/"unit.jsonl"
            def emit(parts):
                stream.write_text("".join(json.dumps(item)+"\n" for item in parts))
            emit(records+[done])
            self.assertEqual(set(select(stream,root)[0]),set(LIBS))
            emit(records[:-1]+[done])
            self.assertEqual(set(select(stream,root)[0]),set(LIBS)|{"rustix"})
            emit(records[1:]+[done])
            with self.assertRaises(ValueError):
                select(stream,root)
            emit(records)
            with self.assertRaises(ValueError):
                select(stream,root)

    def test_manifest(self):
        self.assertEqual(sha(HERE/"pins.json"),PIN)
        self.assertEqual(len(json.loads((HERE/"pins.json").read_bytes())["inputs"]),11)


if __name__=="__main__":
    unittest.main()
