"""Research-only cumulative public exposure filter above the V1 witnessed profile."""
from hashlib import sha256
import json
from pathlib import Path
import sys

import capacity_v3 as old
import capacity_v3_finite as finite
import capacity_v3_intent as intent
from capacity_v3_owner_experiment import NativeRefusal
from checkpoint_owner import closed
from checkpoint_transport import CompareFailed,ImmutableObjects,MAX_OBJECT_BYTES,canonical,decode,identity
import public_inputs_intent as witness
import public_inputs_owner as catalogue
import public_inputs_v1 as prior
import useful_learning_gate as gate

NS = "trajectory-useful-learning/finite-research-origin-witness-v2"
LOCK = "143ea12a62c569be4ba5047c020b190db29377378c450e68c3b532919326fef7"
HEPTA = "e65787073474576435c4a99f43221fb9a0c3dcd9"


def extension():
    raw = (old.HERE/"public_inputs_v2.json").read_bytes()
    gate.require(sha256(raw).hexdigest()==LOCK,"new public inventory changed")
    value = json.loads(raw)
    gate.require(value["profile"]=="hepta-slurp-exposure-v1" and value["previous"]==prior.LOCK
                 and value["rows"]=={"train":11514,"test":2974},"exposure ancestry")
    items = value["units"]+list(value["assets"].values())
    gate.require(len(items)==len(set(items))==62,"exposure size")
    for key in items:
        gate.root(key)
    keys = {gate.digest(["capacity-v3/prior-identity",v]) for v in items}
    gate.require(len(keys)==62 and keys.isdisjoint(prior.load()),"duplicate exposures")
    return frozenset(items)


def inventory(policy,rows):
    extension()
    return identity([NS,prior.LOCK,LOCK,HEPTA,catalogue.inventory(policy,rows)])


def count(report,events,origins):
    denied = extension()
    for item in origins:
        gate.require(denied.isdisjoint((item.identity,item.unit,*item.assets)),"exposed SLURP source")
    for event in events:
        if type(event) is finite.Manifest:
            gate.require(denied.isdisjoint(g.group_root for g in event.groups),"exposed SLURP group")
    total = report["exposed_identities"]+len(denied)
    gate.require(total<=gate.MAX_EXPOSURE_ROOTS,"expanded capacity")
    return total


class Projection(catalogue._Checked):
    def snapshot(self):
        report = super().snapshot()
        total = count(report,self.events,self.origins)
        report.update(owner_profile=NS,additional_public_manifest=LOCK,
                      exposed_identities=total,additional_balanced_rounds=old.remaining_rounds(total))
        return report


class Owner(catalogue.CatalogueOwner):
    def __init__(self,policy,client,objects,*,rows,registered):
        gate.require(registered==inventory(policy,rows),"wrong V2 roster")
        super().__init__(policy,client,objects,rows=rows,registered=catalogue.inventory(policy,rows))
        self._registered = registered
        self.profile = identity([NS,self.profile,registered,LOCK])

    def _new_projection(self):
        gate.require(inventory(self.policy,self._rows)==self._registered,"V2 catalogue drift")
        return Projection(self.policy,self._rows,self._registered)


class Witness(witness.CatalogueWitness):
    def _checked_owner(self,client):
        return Owner(intent.OWNER,client,self.objects,rows=self.rows,registered=self.registered)

    def _registration(self):
        return dict(super()._registration(),schema=NS+"/enrollment",additional_inventory=LOCK)

    def apply(self,supplied):
        closed(supplied,"schema catalogue operation","catalogue request fields")
        gate.require(supplied["schema"]==NS+"/request" and supplied["catalogue"]==self.registered,
                     "V2 request catalogue mismatch")
        return intent.Witness.apply(self,supplied["operation"])


def run(binary,base,stage,pin,message,*,agent_type=Witness,roster=inventory):
    gate.require(stage in ("enroll","normal","after-intent","exit-before-export","exit-after-export"),
                 "unknown stage")
    closed(message,"rows request","V2 message")
    rows = witness._rows(message["rows"])
    gate.require(pin==roster(intent.OWNER,rows),"invalid registered profile")
    probe = intent.MeteredProbe(binary,base,dict(native_calls=0,copied_bytes=0),stage)
    objects = ImmutableObjects(base/"objects")
    try:
        agent = agent_type(probe,objects,base/"witness",rows=rows,registered=pin)
        if stage=="enroll":
            gate.require(message["request"]=={},"enrollment request")
            agent.enroll_empty_fixture()
            return dict(schema=NS,route="enrolled")
        route,receipt = agent.apply(message["request"])
        return dict(schema=NS,route=route,receipt=receipt)
    finally:
        objects.close()


def cli(agent_type,roster):
    if len(sys.argv)!=5:
        raise SystemExit("supply probe, disposable fixture, stage and independent roster pin")
    try:
        reply = run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4],
                    decode(sys.stdin.buffer.read(MAX_OBJECT_BYTES+1)),agent_type=agent_type,roster=roster)
    except (ValueError,OSError,CompareFailed,NativeRefusal) as error:
        sys.stdout.buffer.write(canonical(dict(refused=type(error).__name__,detail=str(error))))
        raise SystemExit(2) from None
    sys.stdout.buffer.write(canonical(reply))


if __name__=="__main__":
    cli(Witness,inventory)
