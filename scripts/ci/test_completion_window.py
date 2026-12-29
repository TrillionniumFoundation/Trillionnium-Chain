"""Only hand-built, value-free examples on a fictional common clock."""
from hashlib import sha256
from itertools import permutations
import json
from pathlib import Path
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

TOOL = Path(__file__).resolve().with_name("completion_window.py")
evaluate = runpy.run_path(str(TOOL))["evaluate"]
UNIT = 1_000_000_000
KEY = dict(job_id="toy-1", generation=3, artifact_sha256="a"*64,
           consumer_id="reader", policy_id="rule-1")
KEY2 = dict(KEY,job_id="toy-2")
STATE = dict(D="delivered", R="replayed", Q="quality_passed",
             F="finalized", U="independent_first_use")


def plan(*jobs, watermark=12, snapshot=16, full=True):
    return dict(schema="service-window-v1",clock="simulation",start_ns=2*UNIT,end_ns=12*UNIT,
                complete_before_ns=watermark*UNIT,as_of_ns=snapshot*UNIT,roster_complete=full,
                jobs=[dict(identity=key,submitted_ns=3*UNIT) for key in jobs])


def fact(kind,t,*,seen=None,key=KEY,attempt="A",serial="",outcome=None):
    prefix = key["job_id"]+"."+attempt+"."
    row = dict(identity=key, clock="simulation", receipt_id=prefix+kind+serial,
               event_ns=t*UNIT, kind=kind, outcome=outcome or STATE[kind])
    if kind!="D":
        row["delivery_id"] = prefix+"D"
    if kind not in ("D","R"):
        row["replay_id"] = prefix+"R"
    return dict(statement=row,source_sha256=sha256(json.dumps(row).encode()).hexdigest(),
                seen_ns=(t if seen is None else seen)*UNIT,path=[])


def cycle(key=KEY,attempt="A"):
    return [fact(kind,i+4,key=key,attempt=attempt) for i,kind in enumerate("DRUFQ")]


class Observe(unittest.TestCase):
    def test_arrival_permutations(self):
        events = cycle()
        reference = evaluate(plan(KEY),events)
        self.assertEqual(reference["cohort_jobs_per_second"],"1/10")
        self.assertEqual(reference["jobs"]["toy-1"]["completion_ns"],8*UNIT)
        for attempt in permutations(events):
            self.assertEqual(evaluate(plan(KEY),attempt),reference)

    def test_ordered_milestones_and_retries(self):
        for order in permutations("QFU"):
            events = cycle()[:2]+[fact(kind,t+7) for t,kind in enumerate(order)]
            self.assertEqual(evaluate(plan(KEY),events)["observed_complete"],1)
        reports = cycle()+cycle()+cycle(attempt="B")+[fact("U",10,serial="later")]
        result = evaluate(plan(KEY),reports)
        self.assertEqual(result["receipts"]["duplicate_lines"],5)
        self.assertEqual(result["jobs"]["toy-1"]["complete_paths"],2)
        self.assertEqual(result["count_bounds"],[1,1])

    def test_partial_receipts_stay_with_attempt(self):
        events = cycle()[:4]+cycle(attempt="B")[:2]+[fact("Q",10,attempt="B")]
        report = evaluate(plan(KEY),events)
        self.assertEqual(report["exact_count"],0)
        self.assertEqual(report["jobs"]["toy-1"]["missing_on_selected_path"],["Q"])
        self.assertEqual(report["states"],{"incomplete":1})

    def test_two_jobs_and_independent_finalization(self):
        second = cycle(KEY2)
        second[3] = fact("F",7,key=KEY2,outcome="confirmed")
        observed = evaluate(plan(KEY,KEY2),cycle()+second)
        self.assertEqual(observed["states"],{"complete":1,"incomplete":1})
        self.assertEqual(observed["receipts"]["other_outcomes"],1)
        self.assertEqual(observed["jobs"]["toy-2"]["missing_on_selected_path"],["F"])
        self.assertIsNone(observed["qualified_useful_throughput"])
        self.assertFalse(observed["production_activation"])

    def test_late_and_delayed(self):
        delayed = cycle()[:-1]+[fact("Q",11,seen=13)]
        beyond = cycle(KEY2)[:-1]+[fact("Q",12,key=KEY2)]
        before = evaluate(plan(KEY,KEY2,watermark=10,snapshot=12),delayed+beyond)
        self.assertEqual(before["count_bounds"],[0,2])
        self.assertEqual(before["states"],{"censored":2})
        self.assertIsNone(before["exact_count"])
        self.assertIsNone(before["cohort_jobs_per_second"])
        after = evaluate(plan(KEY,KEY2),delayed+beyond)
        self.assertEqual(after["states"],{"complete":1,"late":1})
        self.assertEqual(after["jobs"]["toy-1"]["selected_path_seen_ns"],13*UNIT)
        self.assertEqual(after["receipts"]["delayed_observations"],1)
        self.assertEqual(after["receipts"]["outside_deadline"],1)
        self.assertEqual(after["jobs"]["toy-2"]["earliest_complete_event_ns_as_of"],12*UNIT)

    def test_prior_generation_and_incomplete_roster(self):
        reports = cycle()[:2]+[fact("U",6,key=dict(KEY,generation=2))]
        unknown = evaluate(plan(KEY,full=False),reports)
        self.assertEqual(unknown["count_bounds"],[0,None])
        self.assertEqual(unknown["receipts"]["outside_binding"],1)
        self.assertEqual(unknown["jobs"]["toy-1"]["missing_on_selected_path"],["Q","F","U"])

    def test_all_pairs_of_partial_paths(self):
        # Every subset of five milestones, independently for each of two attempts.
        pool = cycle() + cycle(attempt="B")
        for mask in range(1 << len(pool)):
            chosen = [row for i,row in enumerate(pool) if (mask >> i) & 1]
            complete = int((mask & 31) == 31) + int((mask >> 5) == 31)
            row = evaluate(plan(KEY),chosen)
            self.assertEqual(row["jobs"]["toy-1"]["complete_paths"],complete)
            self.assertEqual(row["exact_count"],min(1,complete))

    def test_cli_source_links(self):
        # One source document, one position per statement.
        events = cycle()
        source = json.dumps(dict(records=[e["statement"] for e in events])).encode()
        pin = sha256(source).hexdigest()
        for index,e in enumerate(events):
            e.update(path=["records",index], source_sha256=pin)
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root/(pin+".json")).write_bytes(source)
            cohort,receipts = root/"cohort.json",root/"rows.jsonl"
            cohort.write_text(json.dumps(plan(KEY)),encoding="utf-8")
            receipts.write_text("".join(json.dumps(e)+"\n" for e in events),encoding="utf-8")
            raw = subprocess.check_output([sys.executable,"-ISBO",TOOL,cohort,receipts,
                                           "--sources",root])
            result = json.loads(raw)
            self.assertEqual(result,evaluate(plan(KEY),events,root))
            self.assertTrue(result["source_bytes_checked"])
            self.assertFalse(result["independent_evidence_verified"])


if __name__ == "__main__":
    unittest.main()
