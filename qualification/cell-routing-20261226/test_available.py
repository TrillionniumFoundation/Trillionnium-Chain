from copy import deepcopy
import json
from unittest import TestCase

from available_check import ALL,ROOT,bounds,internal,original,verify,verify_record


class Available(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=json.loads((ROOT/"available_offer.json").read_bytes())
        cls.data=original()
        cls.w={k:internal(t,0) for k,t in cls.data.items()}

    def test_all_deviations(self):
        self.assertEqual(verify(self.doc,self.data),[2583]*9)
        self.assertEqual(bounds(self.data,self.w,0),dict(known=1,total=30,mask=46))

    def test_old_standby_is_not_useful_work(self):
        for e,value,drop in ((0,15,2),(1,12,6)):
            t=internal(self.data["v_seen"],e)
            self.assertEqual(t[15][15],value)
            self.assertEqual(t[15^drop][15],value)
            self.assertEqual(drop.bit_count(),1+e)

    def test_budget_and_exit_do_not_imply_marginal_incentive(self):
        item=deepcopy(self.doc["records"][3])
        table=next(p for d,k,p in item["pay"] if d==2 and k=="dev")
        table[:]=[0,1,2,0]
        dev=self.w["dev"]
        self.assertEqual(sum(table),dev[2][15])
        for s in ALL:
            self.assertGreaterEqual(sum(x for j,x in enumerate(table) if s&(1<<j)),dev[2][s])
        self.assertLess(5*table[1],3*(dev[2][15]-dev[0][15]))
        with self.assertRaises(ValueError):
            verify_record(item,self.data,self.w)

    def test_observable_state_and_capacity(self):
        for j in range(7):
            item=deepcopy(self.doc["records"][1])
            if j==0:
                item["pay"].pop()
            elif j==1:
                item["pay"].append(item["pay"][0])
            elif j==2:
                item["pay"][0][1]="dev"
            elif j==3:
                item["pay"][0][2][0]=False
            elif j==4:
                item["plans"][15]=self.doc["records"][0]["plans"][15]
            elif j==5:
                item["plans"][0]=[[3,2,4,8]]
            else:
                item["reserve"]=29
            with self.assertRaises(ValueError):
                verify_record(item,self.data,self.w)

    def test_wrong_cost_and_record_identity(self):
        item=deepcopy(self.doc)
        item["records"][0]["cost"]=1
        with self.assertRaises(ValueError):
            verify(item,self.data)
        item=deepcopy(self.doc)
        item["records"][0]["cost"]=False
        with self.assertRaises(ValueError):
            verify(item,self.data)

    def test_rates_floor_and_unit(self):
        for key,value in (("rate","2/3"),("denominator",3),("minimum",2),("reserve",1)):
            item=deepcopy(self.doc["records"][3])
            item[key]=value
            with self.assertRaises(ValueError):
                verify_record(item,self.data,self.w)
