"""Offline fixture tests. Fabricated timers here are excluded from the measured evidence."""
from collections import Counter
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import tempfile
import unittest

from reuse import evaluate, reuse
from run import select
from verify import HERE, LIBS, ORDERS, PATHS, PIN, expected, sha, summarize, verify_folder, verify_trial


def fixture(process,edit=None):
    prior=json.loads((HERE/"pins.json").read_bytes())["prior"]
    cases=[]
    for position in range(8):
        c=(position+2*process)%8
        item=expected(c)
        item.update(prior[(0,1,3,4)[c%4]])
        if c not in (2,3):
            item["root"]=sha256(f"output {c}".encode()).hexdigest()
        item.update(parent=prior[3]["parent"] if c<4 else "d"*64,process=process,case=c,seed_ns=80,
                    seed_charge=240000,samples=[])
        for r in range(5):
            for a in ORDERS[(process+c+r)%4]:
                duration=[40,120,100,50][a] if r else 3000
                obs=None if not a else [*PATHS[a],800000,900000,None if a==1 else 240000,*item["changed"]]
                item["samples"].append([r,a,duration,10 if a else 0,10,20,256,
                                        256 if c%4==3 else 1,256,0,obs])
        cases.append(item)
    if edit:
        edit(cases)
    raw=b"".join((json.dumps(row)+"\n").encode() for row in cases)
    return verify_trial(raw,dict(stdout=sha256(raw).hexdigest(),exit=0,stderr_bytes=0,
                                 process=process,wall_ns=2_000_000,process_cpu_ns=1_000_000))


class RootCosts(unittest.TestCase):
    def test_repeated_design(self):
        for col in zip(*ORDERS):
            self.assertEqual(sorted(col),[0,1,2,3])
        transitions=Counter((a,b) for row in ORDERS for a,b in zip(row,row[1:]))
        self.assertEqual(transitions,Counter(permutations(range(4),2)))

    def test_state_and_delta(self):
        for c in range(4):
            small,large=expected(c),expected(c+4)
            self.assertEqual(small["changed"][0],(5,67,259,514)[c])
            self.assertEqual(large["changed"][0],small["changed"][0])
            self.assertEqual(large["changed"][1]-small["changed"][1],2)
            self.assertEqual(large["payload_bytes"][0]-small["payload_bytes"][0],1536*104+1)

    def test_timers_and_exclusion(self):
        traces=[fixture(i) for i in range(4)]
        self.assertTrue(all(f==traces[0][0] for f,_ in traces))
        report=summarize(traces[0][0],[g for _,g in traces])
        self.assertEqual(len(report),8)
        for v in report.values():
            self.assertEqual(v["timing"]["direct"]["binding_ms"],None)
            self.assertEqual(v["full_over_prior"]["median"],2.4)
            self.assertEqual(v["cold_over_prior"]["by_process"],[2]*4)
            self.assertEqual(v["direct_over_prior"]["faster"],0)

    def test_incomplete_or_unmatched(self):
        edits=[lambda r:r.pop(),lambda r:r[2].update(root="9"*64),
               lambda r:r[3].update(receipts="1"*64),lambda r:r[1]["samples"].pop(),
               lambda r:r[4]["changed"].reverse(),lambda r:r[2].update(fees=0),
               lambda r:r[0]["samples"][1][-1].__setitem__(0,"CheckedApply"),
               lambda r:r[0]["samples"][2][-1].__setitem__(4,0)]
        for edit in edits:
            with self.assertRaises(ValueError):
                fixture(0,edit)

    def test_missing_retention_is_not_a_zero_cost(self):
        def missing(rows):
            rows[0]["samples"][2][-1][4]=None
        with self.assertRaises((TypeError,ValueError)):
            fixture(0,missing)

    def test_execution_obligations(self):
        for k in range(10):
            def wrong(rows):
                rows[1]["samples"][3][k]=-1
            with self.assertRaises(ValueError):
                fixture(0,wrong)

    def test_seed_prefixes_allow_reversal(self):
        costs=reuse([(50,[(80,40),(80,40),(80,120),(80,10)])]*4)
        self.assertEqual([costs[str(i)]["faster_with_seed"] for i in range(1,5)],[0,4,0,4])
        self.assertEqual(costs["4"]["seeded_ns"],[260]*4)
        with self.assertRaises(ValueError):
            reuse([(50,[(80,40)])]*4)

    def test_artifact_selection(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            manifest=root/"trillionnium/crates/trnm-mvcc-fee/Cargo.toml"
            deps=root/"target/release/deps"
            deps.mkdir(parents=True)
            records=[]
            for i,name in enumerate(LIBS):
                path=deps/f"lib{name}-{i}.rlib"
                path.write_text(str(i))
                record=dict(target=dict(name=name), reason="compiler-artifact", filenames=[str(path)],
                            features=["default"],
                            manifest_path=str(manifest), profile=dict(test=False,opt_level="3"))
                records.append(record)
            done=dict(reason="build-finished",success=True)
            stream=root/"unit.jsonl"
            def emit(parts):
                stream.write_text("".join(json.dumps(item)+"\n" for item in parts))
            emit(records+[done])
            self.assertEqual(set(select(stream,root)[0]),set(LIBS))
            emit(records[:-1]+[done])
            with self.assertRaises(ValueError):
                select(stream,root)
            emit(records[1:]+[done])
            with self.assertRaises(ValueError):
                select(stream,root)
            emit(records)
            with self.assertRaises(ValueError):
                select(stream,root)

    def test_manifest(self):
        self.assertEqual(sha(HERE/"pins.json"),PIN)
        self.assertEqual(len(json.loads((HERE/"pins.json").read_bytes())["inputs"]),15)


class Retained(unittest.TestCase):
    def test_current_receipts(self):
        summary=verify_folder(HERE/"observations")
        self.assertEqual(summary,json.loads((HERE/"summary.json").read_bytes()))
        self.assertEqual(sum(v["cold_over_prior"]["faster"] for v in summary.values()),128)
        self.assertEqual(summary["514_distinct_256"]["full_stage_over_prior_stage"]["faster"],2)
        self.assertEqual(summary["2050_distinct_256"]["full_stage_over_prior_stage"]["faster"],16)

    def test_parent_reuse(self):
        rows=evaluate(HERE/"observations")
        self.assertEqual(rows,json.loads((HERE/"reuse.json").read_bytes()))
        for count,total,better,least in [(1,128,64,-10717027),(2,192,192,7103981),
                                         (3,128,128,19534607),(4,32,32,31027881)]:
            samples=[v[str(count)]["all_subsets"] for v in rows.values()]
            self.assertEqual(sum(x["trials"] for x in samples),total)
            self.assertEqual(sum(x["faster_with_seed"] for x in samples),better)
            self.assertEqual(min(x["savings_ns_range"][0] for x in samples),least)
        self.assertEqual(sum(v["1"]["faster_with_seed"] for v in rows.values()),13)

    def test_previous_scaling_fixture(self):
        previous=HERE.parent/"v10b_executor_scaling"/"observations"
        metadata=json.loads((HERE/"observations/receipt.json").read_bytes())
        prior=json.loads((previous/"receipt.json").read_bytes())
        for k in ("revision","rustc","profile","helpers","linked","cargo_json"):
            self.assertEqual(metadata[k],prior[k])
        pin=json.loads((HERE/"pins.json").read_bytes())["prior"]
        cases=list(map(json.loads,(previous/"run-0.jsonl").read_bytes().splitlines()))
        self.assertEqual(pin,[{k:r[k] for k in pin[0]} for r in cases])


if __name__=="__main__":
    unittest.main()
