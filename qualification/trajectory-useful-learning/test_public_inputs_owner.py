from dataclasses import replace
import json
from pathlib import Path
import sys
import unittest

import capacity_v3 as old
import capacity_v3_finite as finite
from capacity_v3_owner_experiment import OWNER, fresh, connect, refused, operation, root
import public_inputs_owner as owner
import public_inputs_v1 as guard
from test_capacity_v3_finite import fixture
from test_public_inputs_v1 import lineages
import useful_learning_gate as gate


def catalog(events):
    return tuple(sorted(lineages(events),key=lambda x:x.identity))


def wrapped(base,rows):
    return owner.CatalogueOwner(OWNER,base.client,base.objects,rows=rows,registered=owner.inventory(OWNER,rows))


class CatalogueTests(unittest.TestCase):
    def test_canonical(self):
        ev,_,_ = fixture()
        rows = catalog(ev)
        for bad in (list(rows),(),rows[::-1],rows+rows[:1],(replace(rows[0],assets=[]),)):
            with self.assertRaises(ValueError):
                owner.inventory(OWNER,bad)

    def test_wrong_registration(self):
        ev,_,_ = fixture()
        with self.assertRaises(ValueError):
            owner.CatalogueOwner(OWNER,None,None,rows=catalog(ev),registered=root("wrong"))

    def test_commitment_covers_unit_and_asset(self):
        ev,_,_ = fixture()
        rows = catalog(ev)
        for alt in (replace(rows[0],unit=root("alt")),replace(rows[0],assets=(root("alt"),))):
            self.assertNotEqual(owner.inventory(OWNER,rows),owner.inventory(OWNER,(alt,)+rows[1:]))


def exercise(binary,mode):
    base,batch,draws = fixture(mode)
    rows = catalog(base)
    events = base+(finite.Observe(batch),old.Stop(),old.Close())
    denied = json.loads((old.HERE/"public_inputs_v1.json").read_bytes())
    with fresh(binary) as (directory,legacy):
        checked = wrapped(legacy,rows)
        receipt = checked.apply(operation(0),None,events[0])
        first = receipt["current_checkpoint"]
        with refused(ValueError,"source not registered"):
            checked.apply(operation(1),first,replace(events[1],training=(root("unregistered"),)))
        gate.require(checked.client.count()==1,"unknown origin reached native log")
        # An existing checked scope must not silently open through the old profile.
        with refused(ValueError):
            legacy.status()
        with refused(ValueError):
            wrapped(legacy,rows[1:]).status()
        prev = first
        for i,e in enumerate(events[1:],1):
            with connect(binary,directory) as cold:
                checked = wrapped(cold,rows)
                slot = draws[-1] if draws and type(e) is finite.Observe else None
                value = checked.apply(operation(i),prev,e,slot)
                again = checked.apply(operation(i),prev,e,slot)
                gate.require(value==again and checked.client.count()==i+1,"non-idempotent append")
                prev = value["current_checkpoint"]
        with connect(binary,directory) as cold:
            checked = wrapped(cold,rows)
            status = checked.status()
            gate.require(status["report"]["exposed_identities"]==423,"exposure loss")
            gate.require(not status["report"]["credit_authorized"],"credit")
    blocked = []
    for case,patch in [("archive",dict(assets=(denied["assets"]["bitext"][0],))),
                       ("telecom",dict(unit=denied["telecom_tasks"][0]))]:
        with fresh(binary) as (_,legacy):
            checked = wrapped(legacy,(replace(rows[0],**patch),)+rows[1:])
            prev = None
            for i,e in enumerate(events[:2]):
                prev = checked.apply(operation(i),prev,e)["current_checkpoint"]
            before = checked.status()
            with refused(ValueError,"exposed origin"):
                checked.apply(operation(2),prev,events[2])
            gate.require(before==checked.status() and checked.client.count()==2,"refusal changed owner")
            blocked.append(case)
    return dict(checkpoint=status["checkpoint"],mode=mode,
                blocked_before_manifest=blocked,steps=len(events),report=status["report"])


if __name__=="__main__":
    print(json.dumps([exercise(Path(sys.argv[1]),mode) for mode in (finite.FIXED,finite.RANDOM)],
                     sort_keys=True,indent=2))
