"""Catalogue guards and real restart tests on a disposable native probe."""
from dataclasses import asdict,replace
import json
from pathlib import Path
import subprocess
import sys
import unittest

from capacity_v3_owner import _request
from capacity_v3_owner_experiment import OWNER,connect,fresh,operation,refused,root
from checkpoint_transport import canonical,decode
from test_capacity_v3_finite import fixture
from test_public_inputs_intent import contents,wire as older
from test_public_inputs_owner import catalog,wrapped
import public_inputs_v2 as v
import public_inputs_v1 as legacy
import capacity_v3 as old
import capacity_v3_finite as finite
import useful_learning_gate as gate


class ExpandedTests(unittest.TestCase):
    def test_scope(self):
        self.assertEqual(len(v.extension())+len(legacy.load()),420)
        events,_,_ = fixture()
        rows = catalog(events)
        self.assertNotEqual(v.inventory(OWNER,rows),v.catalogue.inventory(OWNER,rows))
        with self.assertRaisesRegex(ValueError,"wrong V2"):
            v.Owner(OWNER,None,None,rows=rows,registered=v.catalogue.inventory(OWNER,rows))

    def test_own_additions(self):
        ev,_,_ = fixture()
        rows = catalog(ev)
        for key in v.extension():
            for fields in (dict(unit=key),dict(identity=key),dict(assets=(key,))):
                with self.assertRaisesRegex(ValueError,"SLURP source"):
                    v.count(dict(exposed_identities=358),ev,(replace(rows[0],**fields),))
            g = ev[2].groups
            m = replace(ev[2],groups=(replace(g[0],group_root=key),*g[1:]))
            with self.assertRaisesRegex(ValueError,"SLURP group"):
                v.count(dict(exposed_identities=358),(m,),rows)

    def test_capacity(self):
        cap = gate.MAX_EXPOSURE_ROOTS
        self.assertEqual(v.count(dict(exposed_identities=cap-62),(),()),cap)
        with self.assertRaisesRegex(ValueError,"expanded capacity"):
            v.count(dict(exposed_identities=cap-61),(),())


def exercise(binary,mode,*,version=v,more=()):
    initial,batch,draws = fixture(mode)
    spec = json.loads((old.HERE/"public_inputs_v2.json").read_bytes())
    bad = [legacy.Origin(root("test archived slurp"),root("unseen intent"),(spec["assets"]["test"],)),
           legacy.Origin(root("new alias"),spec["units"][0],(root("new file"),))]
    cases = [(b,"exposed SLURP source") for b in bad]+list(more)
    rows = tuple(sorted((*catalog(initial),*(b for b,_ in cases)),key=lambda x:x.identity))
    pin = version.inventory(OWNER,rows)
    checks = []
    with fresh(binary) as (directory,unused):
        def call(req,stage="normal",code=0,api=version):
            message = dict(rows=[asdict(r) for r in rows],
                           request={} if stage=="enroll" else
                           dict(schema=api.NS+"/request",catalogue=api.inventory(OWNER,rows),operation=req))
            p = subprocess.run([sys.executable,"-B",api.__file__,binary,
                                directory,stage,api.inventory(OWNER,rows)],input=canonical(message),capture_output=True,timeout=30)
            gate.require(p.returncode==code,f"{stage} {p.returncode} {p.stdout[:160]} {p.stderr[:500]}")
            if code in (82,84):
                gate.require(not p.stdout,"crash response")
                return
            return decode(p.stdout)

        call({},"enroll")
        previous = None
        events = initial+(finite.Observe(batch),old.Stop(),old.Close())
        for i,event in enumerate(events):
            slot = draws[-1] if draws and type(event) is finite.Observe else None
            req = _request(operation(i),previous,event,slot)
            if i==0:
                before = contents(directory)
                older(binary,directory,rows,v.catalogue.inventory(OWNER,rows),req,code=2)
                gate.require(contents(directory)==before,"V1 changed fixture")
                if more:
                    call(req,code=2,api=v)
                    gate.require(contents(directory)==before,"V2 changed fixture")
            if i==2:
                for alt,reason in cases:
                    fields = replace(event.groups[0],exposure_root=alt.identity)
                    fake = replace(event,groups=(fields,*event.groups[1:]))
                    before = contents(directory)
                    refusal = call(_request(operation(i),previous,fake,None),code=2)
                    gate.require(refusal["detail"]==reason,str(refusal))
                    gate.require(contents(directory)==before,"wrote before refusal")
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
            gate.require(again["receipt"]==response["receipt"] and again["route"]=="already-confirmed",
                         "duplicate acknowledgement")
            previous = again["receipt"]["current_checkpoint"]
        with connect(binary,directory) as client:
            with refused(ValueError):
                wrapped(client,rows).status()
            if more:
                with refused(ValueError):
                    v.Owner(OWNER,client.client,client.objects,rows=rows,
                            registered=v.inventory(OWNER,rows)).status()
            owner = version.Owner(OWNER,client.client,client.objects,rows=rows,registered=pin)
            status = owner.status()
            report = status["report"]
            gate.require(report["exposed_identities"]==485+len(more) and not report["credit_authorized"] and
                         client.client.count()==len(events),"native count or authority")
            return dict(recovered=checks,total=report["exposed_identities"],operations=len(events),
                        denied_without_write=["previous_profile","SLURP test","SLURP intent"]+
                        (["V2 profile","mini airline","mini retail","mini telecom"] if more else []),
                        credit=report["credit_authorized"])


if __name__=="__main__":
    print(json.dumps({k:exercise(Path(sys.argv[1]),k) for k in (finite.FIXED,finite.RANDOM)},
                     sort_keys=True,indent=2))
