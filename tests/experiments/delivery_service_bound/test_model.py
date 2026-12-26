"""Independent checks for integer clock guards, queue composition and strict margins."""
import json
from unittest import TestCase,main
from model import ROOT,clock_delay,serial,simulate,unroll,delta,min_rate,stretched
from bridge import example,trace
from verify import check_reports


class Bounds(TestCase):
    def test_ceiling(self):
        self.assertEqual(serial(100964,128000),6310250)
        self.assertEqual(serial(100964,10000000),80772)
        self.assertEqual(stretched(800000,100),800081)

    def test_equality(self):
        self.assertEqual(clock_delay(1,9,10,999999),0)
        self.assertEqual(clock_delay(1,10,10,1),2)

    def test_undefined(self):
        for v in (None,True,-1,1000000,1.1):
            with self.assertRaises(ValueError):
                stretched(1,v)

    def test_exact_threshold(self):
        for b,rate in [(1,95589),(4,382356)]:
            self.assertEqual(min_rate(100964,700071,50000,0,800081,10000000,b),rate)
            for r,want in [(rate-1,False),(rate,True)]:
                delay=delta(serial(100964,r),700071,50000,0,10000000,b)
                self.assertEqual(delay+800081<10000000,want)

    def test_unstable(self):
        self.assertIsNone(delta(11,9,1,0,10,1))
        self.assertIsNone(delta(9,11,1,0,10,1))
        self.assertEqual(delta(10,10,1,0,10,1),21)

    def test_strict_clock(self):
        self.assertIsNone(min_rate(4,2,0,5,3,10,1))
        self.assertIsNotNone(min_rate(4,2,0,4,3,10,1))

    def test_burst_realization(self):
        for x,y,e in ((2,3,0),(3,2,0),(2,2,5),(2,3,10)):
            case=[(0,x,y,1,e)]*4
            self.assertEqual(simulate(case),unroll(case))
            self.assertEqual(simulate(case)[-1],delta(x,y,1,e,3,4))

    def test_example(self):
        d=trace(example())
        self.assertEqual(d['bounds'],{'gamma':800081,'delta_pub':7060321,'maximum_weight':1})
        self.assertEqual(d['events'][-1]['time'],d['window']['end'])

    def test_burst_not_exported(self):
        w=example()
        w['burst']=4
        with self.assertRaisesRegex(ValueError,'regular'):
            trace(w)

    def test_refusal(self):
        reports=json.loads((ROOT/'upstream.json').read_text())
        reports['joint']['unknowns']-=1
        with self.assertRaisesRegex(ValueError,'source gate'):
            check_reports(reports)

    def test_releases(self):
        reports=json.loads((ROOT/'upstream.json').read_text())
        reports['finite_traces'][0]['paced']-=1
        with self.assertRaisesRegex(ValueError,'partition'):
            check_reports(reports)


if __name__=='__main__':
    main()
