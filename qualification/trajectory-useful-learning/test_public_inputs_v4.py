"""No network or secrets. Invoke the script with a locally built disposable probe."""
from dataclasses import asdict,replace
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import capacity_v3 as old
import capacity_v3_finite as finite
from capacity_v3_owner import _request
from capacity_v3_owner_experiment import OWNER,connect,fresh,operation,refused,root
from checkpoint_transport import canonical,decode
from test_capacity_v3_finite import fixture
from test_public_inputs_owner import catalog
from test_public_inputs_intent import contents
import public_inputs_v1 as initial
import public_inputs_v3 as prev
import public_inputs_v4 as v
import useful_learning_gate as gate


def load():
    return json.loads((old.HERE/"public_inputs_v4.json").read_bytes())


def sample():
    data = load()
    for split,profile in data["splits"].items():
        raw = next(iter(profile["assets"].values()))
        block,start,_ = profile["ranges"][0]
        yield raw
        yield v.key(split,f"{block}_{start:05d}")


class DialogueProfiles(unittest.TestCase):
    def test_members(self):
        d = load()["splits"]
        total = sum(len(r["assets"])+r["count"] for r in d.values())
        self.assertEqual(len(v.extension()),total)
        self.assertLess(423+total,gate.MAX_EXPOSURE_ROOTS)
        self.assertNotEqual(v.key("train","1_00000"),v.key("test","1_00000"))
        self.assertEqual(len(set(sample())),4)
        self.assertTrue(set(sample()).issubset(v.extension()))

    def test_roles(self):
        events,_,_ = fixture()
        rows = catalog(events)
        groups = events[2].groups
        for k in sample():
            for bad in (dict(unit=k),dict(assets=(k,)),dict(identity=k)):
                with self.assertRaisesRegex(ValueError,"exposed dialogue source"):
                    v.count(dict(exposed_identities=423),events,(replace(rows[0],**bad),))
            changed = replace(events[2],groups=(replace(groups[0],group_root=k),*groups[1:]))
            with self.assertRaisesRegex(ValueError,"exposed dialogue group"):
                v.count(dict(exposed_identities=423),(changed,),rows)

    def test_malformed(self):
        dat = load()
        dat["splits"]["test"]["ranges"][0][2] = 99999
        with self.assertRaisesRegex(ValueError,"range"):
            v._expand(canonical(dat))
        dat = load()
        dat["splits"]["train"]["units"] = "0"*64
        with self.assertRaisesRegex(ValueError,"ID set"):
            v._expand(canonical(dat))
        v.extension()
        with patch.object(Path,"read_bytes",return_value=b"{}"):
            with self.assertRaisesRegex(ValueError,"drift"):
                v.extension()

    def test_registration(self):
        events,_,_ = fixture()
        rows = catalog(events)
        old_pin = prev.inventory(OWNER,rows)
        self.assertNotEqual(old_pin,v.inventory(OWNER,rows))
        with self.assertRaisesRegex(ValueError,"wrong V4 roster"):
            v.Owner(OWNER,None,None,rows=rows,registered=old_pin)
        free = gate.MAX_EXPOSURE_ROOTS-len(v.extension())
        self.assertEqual(v.count(dict(exposed_identities=free),(),()),gate.MAX_EXPOSURE_ROOTS)
        with self.assertRaisesRegex(ValueError,"dialogue capacity"):
            v.count(dict(exposed_identities=free+1),(),())


def exercise(binary,mode,v,prev,sample,base_count,manifest,denial):
    initial_events,batch,draws = fixture(mode)
    fake = [initial.Origin(root("dialogue source "+str(i)),k,(root("clean"),)) if i%2
            else initial.Origin(root("dialogue source "+str(i)),root("synthetic "+str(i)),(k,))
            for i,k in enumerate(sample())]
    rows = tuple(sorted((*catalog(initial_events),*fake),key=lambda row:row.identity))
    pin = v.inventory(OWNER,rows)
    checks = []
    with fresh(binary) as (directory,_):
        def call(request,stage="normal",expected=0,api=v):
            registered = api.inventory(OWNER,rows)
            message = dict(rows=[asdict(row) for row in rows],request={} if stage=="enroll" else
                dict(schema=api.NS+"/request",catalogue=registered,operation=request))
            proc = subprocess.run([sys.executable,"-B",api.__file__,binary,directory,stage,registered],
                input=canonical(message),capture_output=True,timeout=45)
            gate.require(proc.returncode==expected,f"{stage} {proc.stdout[:180]} {proc.stderr[:300]}")
            if expected in (82,84):
                gate.require(not proc.stdout,"premature receipt")
                return
            return decode(proc.stdout)
        gate.require(call({},"enroll")["schema"]==v.NS,"enrollment version")
        previous = None
        events = initial_events+(finite.Observe(batch),old.Stop(),old.Close())
        for i,event in enumerate(events):
            slot = draws[-1] if draws and type(event) is finite.Observe else None
            req = _request(operation(i),previous,event,slot)
            if i==0:
                before = contents(directory)
                call(req,expected=2,api=prev)
                gate.require(contents(directory)==before,"prior profile changed checkpoint")
            if i==2:
                for row in fake:
                    group = replace(event.groups[0],exposure_root=row.identity)
                    changed = replace(event,groups=(group,*event.groups[1:]))
                    before = contents(directory)
                    refusal = call(_request(operation(i),previous,changed,None),expected=2)
                    gate.require(refusal["detail"]==denial,"wrong denial")
                    gate.require(contents(directory)==before,"wrote before rejecting source")
            if i in (1,3):
                stage,code,route = (("after-intent",84,"original-retried") if i==1 else
                                   ("exit-after-export",82,"target-verified"))
                call(req,stage,code)
                response = call(req)
                gate.require(response["route"]==route,"wrong recovery")
                checks.append(route)
            else:
                response = call(req)
            again = call(req)
            gate.require(response["receipt"]==again["receipt"] and
                         again["route"]=="already-confirmed","receipt changed")
            previous = again["receipt"]["current_checkpoint"]
        with connect(binary,directory) as client:
            with refused(ValueError):
                prev.Owner(OWNER,client.client,client.objects,rows=rows,
                           registered=prev.inventory(OWNER,rows)).status()
            report = v.Owner(OWNER,client.client,client.objects,rows=rows,registered=pin).status()["report"]
            gate.require(report["exposed_identities"]==base_count+len(v.extension()) and
                         report[manifest]==v.LOCK and report["owner_profile"]==v.NS and
                         client.client.count()==len(events) and not report["credit_authorized"],"scope")
            return dict(profile=v.NS,denied_without_writes=len(fake),prior_denied=True,recovery=checks,
                operations=len(events),identities=report["exposed_identities"],credit=False)


def execute(binary,mode):
    return exercise(binary,mode,v,prev,sample,488,"dialogue_manifest","exposed dialogue source")


if __name__=="__main__":
    print(json.dumps({m:execute(Path(sys.argv[1]),m) for m in (finite.FIXED,finite.RANDOM)},
                     sort_keys=True,indent=2))
