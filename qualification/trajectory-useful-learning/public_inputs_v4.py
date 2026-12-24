"""Versioned study profile excluding qualified external service dialogues."""
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import sys

from checkpoint_owner import closed
from checkpoint_transport import identity,canonical,decode,MAX_OBJECT_BYTES
import capacity_v3 as old
import capacity_v3_finite as finite
import capacity_v3_intent as intent
import public_inputs_v1 as initial
import public_inputs_v2 as base
import public_inputs_v3 as prev
import useful_learning_gate as gate

NS = "trajectory-useful-learning/finite-research-origin-witness-v4"
LOCK = "674e4882b2c53fbd18ab07d9ea4825fa1c17bb9574b9dc27d160b3b2b90281d9"
HEPTA = "668696166f04c95ac0508f7ec74e4123d0d8a86e"
REV = "e852981ae34990f4358979625854259302feaa78"
TAG = "hepta-sgd-exposure-v1"


def digest(value):
    return sha256(canonical(value)).hexdigest()


def key(split,printed):
    return digest([TAG,REV,split,printed])


@lru_cache(maxsize=1)
def _expand(raw):
    data = json.loads(raw)
    gate.require(data["profile"]==TAG and data["revision"]==REV and data["previous"]==prev.LOCK,
                 "dialogue ancestry")
    sizes = {"train":127,"test":34}
    gate.require(data["splits"].keys()==sizes.keys(),"dialogue splits")
    members = []
    for split,n in sizes.items():
        item = data["splits"][split]
        files = item["assets"]
        gate.require(set(files)=={f"dialogues_{i:03d}.json" for i in range(1,n+1)},
                     "dialogue file names")
        for value in files.values():
            gate.root(value)
        units = []
        for block,first,last in item["ranges"]:
            gate.integer(block,1,10000,"dialogue block")
            gate.integer(first,0,99999,"dialogue first")
            gate.integer(last,first,99999,"dialogue last")
            gate.require(len(units)+last-first+1<=128*n,"dialogue range")
            units.extend(key(split,f"{block}_{i:05d}") for i in range(first,last+1))
        gate.require(len(units)==item["count"] and digest(sorted(units))==item["units"],
                     "dialogue ID set")
        members.extend(units)
        members.extend(files.values())
    blocked = frozenset(members)
    known = initial.load()
    gate.require(len(blocked)==len(members) and blocked.isdisjoint(prev.extension()) and
                 blocked.isdisjoint(base.extension()) and
                 all(gate.digest(["capacity-v3/prior-identity",k]) not in known for k in blocked),
                 "duplicate dialogue exclusion")
    return blocked


def extension():
    raw = (old.HERE/"public_inputs_v4.json").read_bytes()
    gate.require(sha256(raw).hexdigest()==LOCK,"dialogue inventory drift")
    return _expand(raw)


def inventory(policy,rows):
    extension()
    return identity([NS,LOCK,HEPTA,prev.inventory(policy,rows)])


def count(report,events,origins):
    denied = extension()
    for item in origins:
        gate.require(denied.isdisjoint((item.identity,item.unit,*item.assets)),"exposed dialogue source")
    for event in events:
        if type(event) is finite.Manifest:
            gate.require(denied.isdisjoint(g.group_root for g in event.groups),"exposed dialogue group")
    total = report["exposed_identities"]+len(denied)
    gate.require(total<=gate.MAX_EXPOSURE_ROOTS,"dialogue capacity")
    return total


class Projection(prev.Projection):
    def snapshot(self):
        report = super().snapshot()
        total = count(report,self.events,self.origins)
        report.update(owner_profile=NS,dialogue_manifest=LOCK,exposed_identities=total,
                      additional_balanced_rounds=old.remaining_rounds(total))
        return report


class Owner(prev.Owner):
    def __init__(self,policy,client,objects,*,rows,registered):
        gate.require(registered==inventory(policy,rows),"wrong V4 roster")
        super().__init__(policy,client,objects,rows=rows,registered=prev.inventory(policy,rows))
        self._registered = registered
        self.profile = identity([NS,self.profile,registered,LOCK])

    def _new_projection(self):
        gate.require(inventory(self.policy,self._rows)==self._registered,"V4 catalogue drift")
        return Projection(self.policy,self._rows,self._registered)


class Witness(prev.Witness):
    def _checked_owner(self,client):
        return Owner(intent.OWNER,client,self.objects,rows=self.rows,registered=self.registered)

    def _registration(self):
        return dict(super()._registration(),schema=NS+"/enrollment",dialogue_inventory=LOCK)

    def apply(self,supplied):
        closed(supplied,"schema catalogue operation","catalogue request fields")
        gate.require(supplied["schema"]==NS+"/request" and supplied["catalogue"]==self.registered,
                     "V4 request catalogue mismatch")
        return intent.Witness.apply(self,supplied["operation"])


def run(binary,directory,stage,pin,message):
    response = base.run(binary,directory,stage,pin,message,agent_type=Witness,roster=inventory)
    if stage=="enroll":
        response["schema"] = NS
    return response


if __name__=="__main__":
    if len(sys.argv)!=5:
        raise SystemExit("supply probe, disposable fixture, stage and independent roster pin")
    try:
        reply = run(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],sys.argv[4],
                    decode(sys.stdin.buffer.read(MAX_OBJECT_BYTES+1)))
    except (ValueError,OSError,base.CompareFailed,base.NativeRefusal) as error:
        sys.stdout.buffer.write(canonical(dict(refused=type(error).__name__,detail=str(error))))
        raise SystemExit(2) from None
    sys.stdout.buffer.write(canonical(reply))
