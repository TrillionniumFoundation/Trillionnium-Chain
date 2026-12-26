"""Cross-check tick-level service, active-floor membership and integer thresholds."""
import argparse
from itertools import product
import json
from pathlib import Path
import unittest

import bootstrap as b
import cohort

ROOT=None


def ticking(jobs,start,path):
    # Tick-level service advances the two machines separately. A receiver
    # may use only a transfer finished on or before the current cut.
    link=[]
    out=[]
    bytes_left=work_left=0
    time=start
    while len(out)<len(jobs):
        j=len(out)
        if j<len(link) and time>=link[j]+path and time>=jobs[j].eligible:
            work_left=(work_left or jobs[j].service)-1
            if not work_left:
                out.append(time+1)
        i=len(link)
        if i<len(jobs) and time>=jobs[i].ready:
            bytes_left=(bytes_left or jobs[i].transfer)-1
            if not bytes_left:
                link.append(time+1)
        time+=1
        if time>100:
            raise AssertionError("small domain exhausted")
    return list(zip(link,[max(t+path,j.eligible) for t,j in zip(link,jobs,strict=True)],out,strict=True))


def active(jobs,times,entry):
    qualified=sum(t[2]<=entry for t in times)
    previous=sum(j.due<entry for j in jobs)
    if qualified<previous:
        return False
    for i,job in enumerate(jobs):
        if job.due>=entry and sum(t[2]<=job.due for t in times)<i+1:
            return False
    return True


class Service(unittest.TestCase):
    def test_discrete(self):
        schedules=0
        for widths in product((1,2),repeat=6):
            for start,delay,path,offset in product((0,2,5,7),(1,3,5),(0,1),(0,3)):
                jobs=[b.Job(h,h+delay,widths[i],widths[3+i],h+(offset if i==1 else 0))
                      for i,h in enumerate((1,3,5))]
                events=ticking(jobs,start,path)
                self.assertEqual(b.schedule(jobs,start,path=path),events)
                first=b.earliest(jobs,events,start)
                for q in range(start,max(events[-1][2],jobs[-1].due)+2):
                    self.assertEqual(active(jobs,events,q),q>=first)
                for cut in (max(start,jobs[1].due),events[-1][2]+2):
                    k=b.slack(jobs,events,cut)[0]
                    self.assertEqual(k>=0,first<=cut)
                    if k>=0:
                        self.assertTrue(active(jobs,b.schedule(jobs,start,path=path,extra=k),cut))
                        self.assertFalse(active(jobs,b.schedule(jobs,start,path=path,extra=k+1),cut))
                schedules+=1
        self.assertEqual(schedules,3072)

    def test_inherited_cut(self):
        jobs=[b.Job(1,5,2,2,1),b.Job(6,10,2,3,6)]
        times=b.schedule(jobs,1)
        self.assertEqual([t[2] for t in times],[5,11])
        self.assertTrue(active(jobs[:1],times[:1],5))
        self.assertEqual(b.earliest(jobs,times,1),11)
        self.assertFalse(active(jobs,times,10))

    def test_exact_rates(self):
        for load,p,evidence in b.profiles():
            self.assertEqual(len(p.service),128)
            for d in b.BUDGETS:
                for backlog in b.COUNTS:
                    lo=p.minimum(backlog,d)
                    if lo is None:
                        self.assertFalse(p.qualifies(backlog,8*max(p.sizes)*b.SECOND,d))
                    else:
                        self.assertTrue(p.qualifies(backlog,lo,d))
                        self.assertFalse(p.qualifies(backlog,lo-1,d))
                        for same in (True,False):
                            doc=cohort.trace(p,backlog,lo,d,same)
                            self.assertEqual(len(doc["events"]),514)
                            self.assertEqual(doc["window"]["end"],128*b.SPACING+d)

    def test_recomputation(self):
        self.assertEqual(b.report(),(b.HERE/"summary.json").read_bytes())

    def test_bridge(self):
        receipt=json.loads((b.HERE/"cohort.json").read_bytes())
        self.assertEqual(receipt["inputs"],cohort.SOURCES)
        self.assertEqual(receipt["qualification"],"HOLD_NO_GO")
        self.assertEqual(len(receipt["records"]),56)
        if ROOT is None:
            self.skipTest("pass --source for direct comparison to the V10b authority boundary")
        self.assertEqual(cohort.report(ROOT),(b.HERE/"cohort.json").read_bytes())


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source",type=Path)
    args,tail=parser.parse_known_args()
    ROOT=args.source.resolve() if args.source else None
    unittest.main(argv=[__file__,*tail])
