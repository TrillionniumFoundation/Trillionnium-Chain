"""Distinct development units, service schemas and reproducible crash recovery."""
from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

import capacity_v3 as old
import capacity_v3_finite as finite
from capacity_v3_owner_experiment import OWNER
from checkpoint_transport import canonical
from test_capacity_v3_finite import fixture
from test_public_inputs_owner import catalog
from test_public_inputs_v4 import exercise
import public_inputs_v4 as prev
import public_inputs_v5 as v
import useful_learning_gate as gate


def load():
    return json.loads((old.HERE/"public_inputs_v5.json").read_bytes())


def sample():
    data = load()
    yield from data["schemas"].values()
    yield next(iter(data["assets"].values()))
    block,start,_ = data["ranges"][0]
    yield prev.key("dev",f"{block}_{start:05d}")


class Catalogue(unittest.TestCase):
    def test_members(self):
        self.assertEqual(len(v.extension()),2504)
        self.assertEqual(len(set(sample())),4)
        self.assertTrue(set(sample()).issubset(v.extension()))
        self.assertTrue(v.extension().isdisjoint(prev.extension()))

    def test_roles(self):
        events,_,_ = fixture()
        rows = catalog(events)
        groups = events[2].groups
        for k in sample():
            for bad in (dict(unit=k),dict(assets=(k,)),dict(identity=k)):
                with self.assertRaisesRegex(ValueError,"exposed catalogue source"):
                    v.count(dict(exposed_identities=20927),events,(replace(rows[0],**bad),))
            changed = replace(events[2],groups=(replace(groups[0],group_root=k),*groups[1:]))
            with self.assertRaisesRegex(ValueError,"exposed catalogue group"):
                v.count(dict(exposed_identities=20927),(changed,),rows)

    def test_reject(self):
        for key,value,why in (("schemas",{},"schemas"),("split","test","ancestry"),
                              ("ranges",[[1,0,2482]],"range"),("units","0"*64,"ID set"),
                              ("assets",{},"files")):
            with self.assertRaisesRegex(ValueError,why):
                v._expand(canonical(dict(load(),**{key:value})))
        dup = load()
        dup["schemas"]["dev"] = dup["schemas"]["train"]
        with self.assertRaisesRegex(ValueError,"duplicate"):
            v._expand(canonical(dup))
        v.extension()
        with patch.object(Path,"read_bytes",return_value=b"{}"):
            with self.assertRaisesRegex(ValueError,"drift"):
                v.extension()

    def test_registration(self):
        rows = catalog(fixture()[0])
        old_pin = prev.inventory(OWNER,rows)
        self.assertNotEqual(old_pin,v.inventory(OWNER,rows))
        with self.assertRaisesRegex(ValueError,"wrong V5 roster"):
            v.Owner(OWNER,None,None,rows=rows,registered=old_pin)
        free = gate.MAX_EXPOSURE_ROOTS-len(v.extension())
        self.assertEqual(v.count(dict(exposed_identities=free),(),()),gate.MAX_EXPOSURE_ROOTS)
        with self.assertRaisesRegex(ValueError,"catalogue capacity"):
            v.count(dict(exposed_identities=free+1),(),())


if __name__=="__main__":
    print(json.dumps({m:exercise(Path(sys.argv[1]),m,v,prev,sample,20992,
                     "method_manifest","exposed catalogue source")
                     for m in (finite.FIXED,finite.RANDOM)},sort_keys=True,indent=2))
