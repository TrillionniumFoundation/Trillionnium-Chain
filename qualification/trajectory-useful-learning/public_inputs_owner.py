"""A separately pinned V3F profile with mandatory rechecks on append and restart."""
from dataclasses import asdict
from types import MappingProxyType

import capacity_v3_owner as ledger
import public_inputs_v1 as guard
import useful_learning_gate as gate
from checkpoint_transport import identity

NS = "trajectory-useful-learning/finite-research-origin-owner-v1"


def inventory(policy, rows):
    gate.require(type(rows) is tuple and 0 < len(rows)<=gate.MAX_EXPOSURE_ROOTS,"catalogue length")
    for r in rows:
        gate.require(type(r) is guard.Origin and type(r.assets) is tuple and
                     1 <= len(r.assets) <= 32,"immutable origin")
        for v in (r.identity,r.unit,*r.assets):
            gate.root(v)
        gate.require(r.assets==tuple(sorted(set(r.assets))),"canonical asset order")
    keys = [r.identity for r in rows]
    gate.require(keys==sorted(set(keys)),"canonical source order")
    return identity([NS,policy.root,guard.LOCK,[asdict(r) for r in rows]])


class _Checked(ledger._Projection):
    def __init__(self,policy,rows,catalogue):
        super().__init__(policy)
        self.catalogue = catalogue
        self.rows = MappingProxyType({r.identity:r for r in rows})
        self.events = ()
        self.origins = ()
        self.prior = self.pin
        self.prior_count = 0

    def advance(self,request,scope,profile):
        # This instance is thrown away on failure. No object or CAS has been issued yet.
        step = ledger._event(request["kind"],request["body"])
        keys = tuple(guard.sources((step,)))
        gate.require(all(k in self.rows for k in keys),"source not registered")
        self.prior = self.pin
        self.prior_count = len(self.origins)
        self.events += (step,)
        self.origins += tuple(self.rows[k] for k in keys)
        return super().advance(request,scope,profile)

    def snapshot(self):
        # The catalogue is fixed for this profile. Prefix seals follow deterministically
        # from the registered mapping and the native predecessor sequence.
        m = guard.review(self.policy,self.events,previous=self.prior,expected=self.pin,
                         origins=self.origins,draws=self.replay.draw_head,
                         prior_registration=guard.seal(self.policy,self.prior,self.origins[:self.prior_count]),
                         registered=guard.seal(self.policy,self.pin,self.origins))
        m.update(catalogue=self.catalogue,owner_profile=NS)
        return m


class CatalogueOwner(ledger.FiniteOwner):
    """Use the same per-policy scope. Never silently switch an initialized profile."""

    def __init__(self,policy,client,objects,*,rows,registered):
        super().__init__(policy,client,objects)
        gate.root(registered)
        gate.require(inventory(policy,rows)==registered,"different issuer catalogue")
        self._rows,self._registered = rows,registered
        self.profile = identity([NS,self.profile,registered,guard.LOCK])

    def _new_projection(self):
        gate.require(inventory(self.policy,self._rows)==self._registered,"catalogue drift")
        return _Checked(self.policy,self._rows,self._registered)

    # Mirror the pinned V3F history reader with one different projection factory.
    def _load(self):
        raw = self.client.load(self.scope)
        projection = self._new_projection()
        chain = []
        while raw is not None:
            cp = ledger.decode_checkpoint(raw, self.scope, self.profile)
            gate.require(cp.generation < self.policy.maximum_operations, "operation ceiling")
            if chain:
                gate.require(cp.generation + 1 == chain[-1][0].generation, "generation discontinuity")
            record = self.objects.get(cp.event_root)
            ledger.closed(record, "schema previous request", "event fields")
            gate.require(record["schema"] == ledger.NS + "/event", "event namespace")
            chain.append((cp, record))
            parent = record["previous"]
            gate.require((parent is None) == (cp.generation == 0), "missing predecessor")
            if parent is not None:
                gate.require(type(parent) is str and len(parent) == len(raw) * 2, "predecessor type")
            raw = None if parent is None else bytes.fromhex(parent)
        for cp, record in reversed(chain):
            actual, state = projection.advance(record["request"], self.scope, self.profile)
            gate.require(projection.checkpoint.raw == cp.raw and ledger.canonical(actual) == ledger.canonical(record),
                         "native history mismatch")
            gate.require(ledger.canonical(self.objects.get(cp.state_root)) == ledger.canonical(state),
                         "committed state mismatch")
        self.objects.revalidate()
        return projection

    def status(self):
        return dict(super().status(),schema=NS)
