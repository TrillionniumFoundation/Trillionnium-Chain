"""Read-only additional exposure checks on a pinned V3F history.

No durable state, reward or authenticated claim of corpus freshness.
"""
from dataclasses import dataclass, asdict
from hashlib import sha256
import json

import capacity_v3 as old
import capacity_v3_finite as finite
import useful_learning_gate as gate

HEPTA = "693bc7d962588b1114e9a4fd9eb8ec4af9ae6ca3"
LOCK = "c1372f7ae5689aeae4ce79c812f078456ba6a1b4fa43131f7f25a37c54481e8e"
NS = "hepta-research-round2-public-inputs-v1"
COUNTS = dict(tau_source=6,tau_telecom=11,retail_fixture=1,pendigits=1,
              clinc=2,coretab=3,bitext=1)


def load():
    raw = (old.HERE/"public_inputs_v1.json").read_bytes()
    gate.require(sha256(raw).hexdigest()==LOCK,"inventory changed")
    item = json.loads(raw)
    gate.require(item["profile"]==NS and {k:len(v) for k,v in item["assets"].items()}==COUNTS,
                 "inventory size")
    tasks = item["telecom_tasks"]
    gate.require(len(tasks)==114 and tasks==sorted(set(tasks)) and
                 sha256(json.dumps(tasks,separators=(",",":")).encode()).hexdigest()==item["task_set"],
                 "task roster")
    rows = tasks + sum(item["assets"].values(),[])
    for v in rows:
        gate.root(v)
    more = frozenset(gate.digest(["capacity-v3/prior-identity",v]) for v in rows)
    prior = old.frozen_prior()
    gate.require(len(more)==139 and more.isdisjoint(prior),"duplicate identities")
    return more | prior


@dataclass(frozen=True)
class Origin:
    identity: str
    # Canonical task or contributor and contributing asset(s), supplied independently.
    unit: str
    assets: tuple


def sources(events):
    for e in events:
        if type(e) is old.Reserve:
            yield from e.training
            yield from e.calibration
        elif type(e) is finite.Manifest:
            for g in e.groups:
                yield g.exposure_root


def seal(policy,head,origins):
    """For independent registration before reveal. A locally computed seal is not trust."""
    gate.require(type(origins) is tuple and len(origins)<=gate.MAX_EXPOSURE_ROOTS,"roster type")
    gate.require(all(type(v) is Origin for v in origins),"typed roster")
    return gate.digest([NS,HEPTA,LOCK,policy.root,asdict(head),[asdict(v) for v in origins]])


def review(policy,events,*,previous,expected,origins,registered,prior_registration,draws=None):
    gate.root(registered)
    gate.require(type(events) is tuple and len(events)<=policy.maximum_operations,"event count")
    gate.require(registered==seal(policy,expected,origins),"external roster mismatch")
    old._pin(previous,len(events))
    gate.root(prior_registration)
    prior_count = sum(1 for _ in sources(events[:previous.count]))
    gate.require(prior_registration==seal(policy,previous,origins[:prior_count]),"lineage changed since previous pin")
    denied = load()
    def fresh(v):
        gate.root(v)
        gate.require(gate.digest(["capacity-v3/prior-identity",v]) not in denied,"exposed origin")

    # Check completeness and alias continuity before using any positive signal.
    gate.require(tuple(sources(events))==tuple(v.identity for v in origins),"ordered origin coverage")
    units, identities, extra = {}, {}, set()
    for v in origins:
        gate.require(type(v.assets) is tuple and 1<=len(v.assets)<=32,"empty or excessive lineage")
        for digest in (v.identity,v.unit,*v.assets):
            fresh(digest)
        gate.require(v.assets==tuple(sorted(set(v.assets))),"asset list not canonical")
        gate.require(units.setdefault(v.unit,v.identity)==v.identity and
                     identities.setdefault(v.identity,v)==v,"alias or contradictory lineage")
        extra.update((v.unit,*v.assets))
    for source,record in identities.items():
        gate.require(source not in units or units[source]==source,"unit alias across roles")
    assets = {r for v in origins for r in v.assets}
    gate.require(assets.isdisjoint(units) and assets.isdisjoint(identities),"source reused as asset")
    for event in events:
        if type(event) is finite.Manifest:
            for g in event.groups:
                fresh(g.group_root)
                gate.require(g.group_root not in extra and g.group_root not in identities,
                             "group reused as an origin")
    result = finite.review(policy,events,previous=previous,expected=expected,draws=draws)
    # V3F charged all distinct source identities and group roots already.
    count = result["exposed_identities"] + len(denied)-len(old.frozen_prior()) + len(extra-identities.keys())
    gate.require(count<=gate.MAX_EXPOSURE_ROOTS,"combined capacity")
    result.update(schema=NS,history_schema=finite.NS,source_manifest=LOCK,
                  origin_registration=registered,source_truth_authenticated=False,
                  exposed_identities=count,additional_balanced_rounds=old.remaining_rounds(count),
                  additional_rounds_is_upper_bound=True)
    return result
