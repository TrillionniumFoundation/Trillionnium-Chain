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
import public_inputs_v3 as mini
import public_inputs_v4 as prev
import useful_learning_gate as gate

NS = "trajectory-useful-learning/finite-research-origin-witness-v5"
LOCK = "c950aca30eb23764298ffcb536adbd52fdb105c8e538282f435ff7cc252702cb"
HEPTA = "17f02a6cbe5614b0d40174927c1abf9c6aaa9a92"


@lru_cache(maxsize=1)
def _expand(raw):
    data = json.loads(raw)
    gate.require(data["profile"]==prev.TAG and data["revision"]==prev.REV and
                 data["previous"]==prev.LOCK and data["split"]=="dev","catalogue ancestry")
    gate.require(set(data["schemas"])=={"dev","train"},"catalogue schemas")
    files = data["assets"]
    gate.require(set(files)=={f"dialogues_{i:03d}.json" for i in range(1,21)},"catalogue files")
    members = list(files.values())+list(data["schemas"].values())
    for value in members:
        gate.root(value)
    units = []
    for block,first,last in data["ranges"]:
        gate.integer(block,1,10000,"catalogue block")
        gate.integer(first,0,99999,"catalogue first")
        gate.integer(last,first,99999,"catalogue last")
        gate.require(len(units)+last-first+1<=2482,"catalogue range")
        units.extend(prev.key("dev",f"{block}_{i:05d}") for i in range(first,last+1))
    gate.require(len(units)==data["count"]==2482 and prev.digest(sorted(units))==data["units"],
                 "catalogue ID set")
    members.extend(units)
    blocked = frozenset(members)
    known = initial.load()
    gate.require(len(blocked)==len(members) and blocked.isdisjoint(prev.extension()) and
                 blocked.isdisjoint(mini.extension()) and blocked.isdisjoint(base.extension()) and
                 all(gate.digest(["capacity-v3/prior-identity",k]) not in known for k in blocked),
                 "duplicate catalogue exclusion")
    return blocked


def extension():
    raw = (old.HERE/"public_inputs_v5.json").read_bytes()
    gate.require(sha256(raw).hexdigest()==LOCK,"catalogue inventory drift")
    return _expand(raw)


def inventory(policy,rows):
    extension()
    return identity([NS,LOCK,HEPTA,prev.inventory(policy,rows)])


def count(report,events,origins):
    denied = extension()
    for item in origins:
        gate.require(denied.isdisjoint((item.identity,item.unit,*item.assets)),"exposed catalogue source")
    for event in events:
        if type(event) is finite.Manifest:
            gate.require(denied.isdisjoint(g.group_root for g in event.groups),"exposed catalogue group")
    total = report["exposed_identities"]+len(denied)
    gate.require(total<=gate.MAX_EXPOSURE_ROOTS,"catalogue capacity")
    return total


class Projection(prev.Projection):
    def snapshot(self):
        report = super().snapshot()
        total = count(report,self.events,self.origins)
        report.update(owner_profile=NS,method_manifest=LOCK,exposed_identities=total,
                      additional_balanced_rounds=old.remaining_rounds(total))
        return report


class Owner(prev.Owner):
    def __init__(self,policy,client,objects,*,rows,registered):
        gate.require(registered==inventory(policy,rows),"wrong V5 roster")
        super().__init__(policy,client,objects,rows=rows,registered=prev.inventory(policy,rows))
        self._registered = registered
        self.profile = identity([NS,self.profile,registered,LOCK])

    def _new_projection(self):
        gate.require(inventory(self.policy,self._rows)==self._registered,"V5 catalogue drift")
        return Projection(self.policy,self._rows,self._registered)


class Witness(prev.Witness):
    def _checked_owner(self,client):
        return Owner(intent.OWNER,client,self.objects,rows=self.rows,registered=self.registered)

    def _registration(self):
        return dict(super()._registration(),schema=NS+"/enrollment",method_inventory=LOCK)

    def apply(self,supplied):
        closed(supplied,"schema catalogue operation","catalogue request fields")
        gate.require(supplied["schema"]==NS+"/request" and supplied["catalogue"]==self.registered,
                     "V5 request catalogue mismatch")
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
