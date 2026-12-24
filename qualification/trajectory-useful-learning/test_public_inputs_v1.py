from dataclasses import replace
import json
import unittest

import capacity_v3 as old
import capacity_v3_finite as finite
import public_inputs_v1 as guard
from test_capacity_v3_finite import OWNER, fixture, pin, root


def lineages(events):
    return tuple(guard.Origin(s,s,(root("new simulation archive"),)) for s in guard.sources(events))


def check(events,rows=None,sealed=None):
    if rows is None:
        rows = lineages(events)
    previous = pin(events[:-1])
    end = pin(events)
    return guard.review(OWNER,events,previous=previous,expected=end,origins=rows,
                        prior_registration=guard.seal(OWNER,previous,lineages(events[:-1])),
                        registered=guard.seal(OWNER,end,rows) if sealed is None else sealed)


class RoundTwo(unittest.TestCase):
    def setUp(self):
        self.events,self.batch,_ = fixture()
        self.rows = lineages(self.events)
        self.db = json.loads((old.HERE/"public_inputs_v1.json").read_bytes())

    def test_preserves_known_history_and_bound(self):
        self.assertEqual(len(guard.load()),358)
        empty = check(())
        self.assertEqual(empty["additional_balanced_rounds"],32678)
        events = self.events+(finite.Observe(self.batch),)
        x = check(events)
        self.assertFalse(x["credit_authorized"] or x["adoption_authorized"])
        self.assertEqual(x["exposed_identities"],358+64+1)
        self.assertFalse(x["source_truth_authenticated"])

    def test_different_teacher_and_variant_do_not_create_new_tasks(self):
        for key in self.db["telecom_tasks"]:
            rows = (replace(self.rows[0],unit=key),)+self.rows[1:]
            with self.assertRaisesRegex(ValueError,"exposed origin"):
                check(self.events,rows)

    def test_file_level_derivation(self):
        for raw in sum(self.db["assets"].values(),[]):
            rows = (replace(self.rows[0],assets=(raw,)),)+self.rows[1:]
            with self.assertRaisesRegex(ValueError,"exposed origin"):
                check(self.events,rows)

    def test_missing_or_changed_origins(self):
        rows = self.rows
        sealed = guard.seal(OWNER,pin(self.events),rows)
        for v in (rows[1:],rows[::-1],(replace(rows[0],assets=()),)+rows[1:],
                  (replace(rows[0],unit=rows[1].unit),)+rows[1:]):
            with self.assertRaises(ValueError):
                check(self.events,v)
        with self.assertRaisesRegex(ValueError,"external roster mismatch"):
            check(self.events,(replace(rows[0],unit=root("different")),)+rows[1:],sealed)

    def test_reject_before_opening_labels(self):
        opened,reserve,manifest = self.events
        k = self.db["telecom_tasks"][0]
        for field in ("training","calibration"):
            with self.assertRaisesRegex(ValueError,"exposed origin"):
                check((opened,replace(reserve,**{field:(k,)})))
        for field in ("group_root","exposure_root"):
            g = replace(manifest.groups[0],**{field:k})
            events = (opened,reserve,replace(manifest,groups=(g,)+manifest.groups[1:]))
            with self.assertRaisesRegex(ValueError,"exposed origin"):
                check(events)

    def test_existing_unextended_review_misses_new_panel(self):
        # Shows why the additional interface must be invoked; no deploy authorization.
        opened,reserve,_ = self.events
        events = (opened,replace(reserve,training=(self.db["telecom_tasks"][0],)))
        v = finite.review(OWNER,events,previous=pin(events[:1]),expected=pin(events))
        self.assertEqual(v["spent_attempts"],1)
        with self.assertRaisesRegex(ValueError,"exposed origin"):
            check(events)

    def test_external_roster_cannot_rewrite_earlier_prefix(self):
        events = self.events+(finite.Observe(self.batch),)
        altered = (replace(self.rows[0],unit=root("another")),)+self.rows[1:]
        with self.assertRaisesRegex(ValueError,"lineage changed"):
            check(events,altered)

    def test_shared_asset_allowed_but_cross_role_alias_rejected(self):
        a,b,*rest = self.rows
        for change in [replace(a,assets=(b.identity,)),replace(a,unit=b.identity)]:
            with self.assertRaises(ValueError):
                check(self.events,(change,b,*rest))

    def test_local_seal_does_not_establish_source_truth(self):
        # A false origin that an issuer certifies cannot be distinguished locally.
        rows = (replace(self.rows[0],unit=root("unverified declaration")),)+self.rows[1:]
        decision = check(self.events,rows)
        self.assertFalse(decision["source_truth_authenticated"])
        self.assertFalse(decision["credit_authorized"])
