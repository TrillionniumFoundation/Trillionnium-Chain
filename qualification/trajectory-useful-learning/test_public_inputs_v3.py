from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

from capacity_v3_owner_experiment import OWNER,root
import capacity_v3 as old
import capacity_v3_finite as finite
import public_inputs_v1 as prior
import public_inputs_v2 as prev
import public_inputs_v3 as v
from test_capacity_v3_finite import fixture
from test_public_inputs_owner import catalog
from test_public_inputs_v2 import exercise
import useful_learning_gate as gate


class MiniInventory(unittest.TestCase):
    def test_version(self):
        self.assertEqual(len(v.extension())+len(prev.extension())+len(prior.load()),423)
        events,_,_ = fixture()
        rows = catalog(events)
        with self.assertRaisesRegex(ValueError,"wrong V3"):
            v.Owner(OWNER,None,None,rows=rows,registered=prev.inventory(OWNER,rows))
        self.assertNotEqual(prev.inventory(OWNER,rows),v.inventory(OWNER,rows))

    def test_archive_roles(self):
        ev,_,_ = fixture()
        rows = catalog(ev)
        for key in v.extension():
            for values in (dict(unit=key),dict(identity=key),dict(assets=(key,))):
                with self.assertRaisesRegex(ValueError,"exposed mini source"):
                    v.count(dict(exposed_identities=420),ev,(replace(rows[0],**values),))
            g = ev[2].groups
            m = replace(ev[2],groups=(replace(g[0],group_root=key),*g[1:]))
            with self.assertRaisesRegex(ValueError,"exposed mini group"):
                v.count(dict(exposed_identities=420),(m,),rows)

    def test_budget(self):
        cap = gate.MAX_EXPOSURE_ROOTS
        self.assertEqual(v.count(dict(exposed_identities=cap-3),(),()),cap)
        with self.assertRaisesRegex(ValueError,"mini capacity"):
            v.count(dict(exposed_identities=cap-2),(),())


def run(binary):
    assets = json.loads((old.HERE/"public_inputs_v3.json").read_bytes())["assets"]
    bad = [(prior.Origin(root("alias-"+d),root("unit-"+d),(key,)),"exposed mini source")
           for d,key in sorted(assets.items())]
    gate.require(len(bad)==3 and {b.assets[0] for b,_ in bad}==v.extension(),"test coverage")
    return {k:exercise(binary,k,version=v,more=bad) for k in (finite.FIXED,finite.RANDOM)}


if __name__=="__main__":
    print(json.dumps(run(Path(sys.argv[1])),sort_keys=True,indent=2))
