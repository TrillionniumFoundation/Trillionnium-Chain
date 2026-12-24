"""A separately registered research history after opening three Mini archives."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from checkpoint_owner import closed
from checkpoint_transport import identity
import capacity_v3 as old
import capacity_v3_finite as finite
import capacity_v3_intent as intent
import public_inputs_v1 as prior
import public_inputs_v2 as prev
import useful_learning_gate as gate

NS = "trajectory-useful-learning/finite-research-origin-witness-v3"
LOCK = "01297420d1bee9241f1c3aa0e20abc0da9d9dd560fc1d2cba540d4eba5e28d31"
HEPTA = "655504fc6a6740e8c4ed1f9a28cde7af1d002cb3"


def extension():
    raw = (old.HERE/"public_inputs_v3.json").read_bytes()
    gate.require(sha256(raw).hexdigest()==LOCK,"mini inventory drift")
    data = json.loads(raw)
    gate.require(data["profile"]=="hepta-mini-public-exposure-v1" and
                 data["previous"]==prev.LOCK,"mini ancestry")
    domains = {"airline":50,"retail":114,"telecom":114}
    gate.require(set(data["panels"])==set(data["assets"])==set(domains),"mini domains")
    for d,n in domains.items():
        roster = data["panels"][d]
        gate.root(roster["roster"])
        gate.require(roster["repeated"]==roster["tasks"]==n,"mini trial overlap")
    assets = frozenset(data["assets"].values())
    for item in assets:
        gate.root(item)
    keys = {gate.digest(["capacity-v3/prior-identity",v]) for v in assets}
    gate.require(len(keys)==3 and keys.isdisjoint(prior.load()) and
                 assets.isdisjoint(prev.extension()),"reused asset versions")
    return assets


def inventory(policy,rows):
    extension()
    return identity([NS,LOCK,HEPTA,prev.inventory(policy,rows)])


def count(report,events,origins):
    blocked = extension()
    for item in origins:
        gate.require(blocked.isdisjoint((item.identity,item.unit,*item.assets)),"exposed mini source")
    for e in events:
        if type(e) is finite.Manifest:
            gate.require(blocked.isdisjoint(g.group_root for g in e.groups),"exposed mini group")
    total = report["exposed_identities"]+len(blocked)
    gate.require(total<=gate.MAX_EXPOSURE_ROOTS,"mini capacity")
    return total


class Projection(prev.Projection):
    def snapshot(self):
        report = super().snapshot()
        total = count(report,self.events,self.origins)
        report.update(owner_profile=NS,assistant_manifest=LOCK,exposed_identities=total,
                      additional_balanced_rounds=old.remaining_rounds(total))
        return report


class Owner(prev.Owner):
    def __init__(self,policy,client,objects,*,rows,registered):
        gate.require(registered==inventory(policy,rows),"wrong V3 roster")
        super().__init__(policy,client,objects,rows=rows,registered=prev.inventory(policy,rows))
        self._registered = registered
        self.profile = identity([NS,self.profile,registered,LOCK])

    def _new_projection(self):
        gate.require(inventory(self.policy,self._rows)==self._registered,"V3 catalogue drift")
        return Projection(self.policy,self._rows,self._registered)


class Witness(prev.Witness):
    def _checked_owner(self,client):
        return Owner(intent.OWNER,client,self.objects,rows=self.rows,registered=self.registered)

    def _registration(self):
        return dict(super()._registration(),schema=NS+"/enrollment",assistant_inventory=LOCK)

    def apply(self,supplied):
        closed(supplied,"schema catalogue operation","catalogue request fields")
        gate.require(supplied["schema"]==NS+"/request" and supplied["catalogue"]==self.registered,
                     "V3 request catalogue mismatch")
        return intent.Witness.apply(self,supplied["operation"])


if __name__=="__main__":
    prev.cli(Witness,inventory)
