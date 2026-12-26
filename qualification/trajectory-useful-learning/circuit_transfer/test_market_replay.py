from fractions import Fraction as Q
import json
from pathlib import Path
import unittest

from market_data import calibration,fares
from market_replay import credit,exchange_frame,link


class ReplayTests(unittest.TestCase):
    def test_clock_and_capacity(self):
        def leg(a,b,day,arrival,leave,seats,fare):
            key="2024-05-%02d"%day
            seats={c:seats for c in ("basic_economy","economy","business")}
            return dict(origin=a,destination=b,scheduled_arrival_time_est=arrival,
                        scheduled_departure_time_est=leave,dates={key:dict(status="available",
                        available_seats=seats,prices={k:fare for k in seats})})
        first=leg("A","B",16,"01:00:00+1","23:00:00",6,150)
        second=leg("B","C",17,"04:00:00","02:00:00",5,100)
        prices=fares([first,second])
        self.assertEqual(prices["A","C",16,"economy",5],250)
        self.assertNotIn(("A","C",16,"economy",6),prices)
        second["scheduled_departure_time_est"]="01:00:00"
        self.assertFalse(fares([first,second]))

    def test_eligibility(self):
        d={1:[-1],2:[-4],3:[5]}
        self.assertEqual(link("choose",1,[1,3],d),[1])
        self.assertEqual(link("choose",2,[1,3],d),[3])
        self.assertEqual(link("choose",4,[1,3],d),[1])
        self.assertEqual(link("choose",5,[1,3],d),[3])
        self.assertEqual(link("choose",8,[1,3],d),[3])
        self.assertEqual(link("rotate",3,[2,3],d),[2])
        self.assertEqual(link("all",5,[],d),[])
        self.assertEqual(link("choose",0,[1,2,3],d),[])

    def test_payment(self):
        data=exchange_frame(5,0,3,[-1,256]+[0]*94)
        self.assertEqual(len(data),208)
        self.assertEqual(data[:8],b"LNK1\x05\x00\x03\x00")
        self.assertEqual(data[16:20],bytes([255,255,0,1]))
        self.assertEqual(credit("residual",4,1,None),Q(-2,3))
        self.assertEqual(credit("residual",4,1,-1),Q(38,3))
        self.assertEqual(credit("prediction",4,1,-1),Q(-2,3))

    def test_archived(self):
        v=json.loads(Path(__file__).with_name("market_check.json").read_bytes())
        self.assertEqual(v["source"]["valid_keys"],58)
        self.assertEqual(v["totals"]["policies"],96)
        self.assertEqual(v["totals"]["error_batches"],512)
        self.assertEqual(v["totals"]["alternatives"],16)
        self.assertEqual(v["net"]["forward_0"]["plain"],"122483/32")
