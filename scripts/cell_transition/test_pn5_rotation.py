"""Synthetic PN5 functional tests only. No services, model data or credentials."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from rotation_fixture import F, H, HOUR, T, Rotation, delayed, last_ms, absent_old_read, extend_new
import pn5_rotation as U


class RotationTests(unittest.TestCase):
    def test_original_readers_and_immutable_inputs(self):
        x=Rotation()
        original=deepcopy((x.plan,x.packets))
        r=x.run()
        self.assertEqual((x.plan,x.packets),original)
        self.assertEqual(r["campaigns"]["old"],x.old.run())
        self.assertEqual(r["campaigns"]["new"],x.new.run())
        self.assertTrue(r["local_checks_met"])
        self.assertEqual(r["versions"],["test0","test1","test2"])
        self.assertEqual(r["failure_codes"],[])
        for key,value in U.DENIED.items():
            self.assertEqual(r[key],value)
        self.assertEqual(r["status"],"HOLD_NO_GO")

    def test_frozen_identity(self):
        x=Rotation()
        pin=H(x.plan)
        x.plan["switch_unix_ms"]+=1
        with self.assertRaisesRegex(ValueError,"ROTATION_PIN"):
            U.review(x.plan,x.packets,pin,x.fetch)

    def test_repeated_campaign_is_not_rotation(self):
        with self.assertRaisesRegex(ValueError,"NOT_SAME_MIDDLE_VERSION"):
            Rotation(offset=0).run()

    def test_disjoint_campaigns(self):
        with self.assertRaisesRegex(ValueError,"NOT_SAME_MIDDLE_VERSION"):
            Rotation(offset=2).run()

    def test_different_base(self):
        with self.assertRaisesRegex(ValueError,"SHARED_BASE"):
            Rotation(base="different").run()

    def test_same_manifest_but_changed_dependency(self):
        x=Rotation(drift=True)
        self.assertTrue(x.new.run()["local_checks_met"])
        with self.assertRaisesRegex(ValueError,"NOT_SAME_MIDDLE_VERSION"):
            x.run()

    def test_collector_held_fixed(self):
        x=Rotation()
        x.new.config["collector_sha256"]=H("replacement")
        x.new.seal()
        with self.assertRaisesRegex(ValueError,"SAME_COLLECTOR"):
            x.run()

    def test_rotation_not_implied_by_two_passing_pn5_reports(self):
        r=Rotation(bridge=False).run()
        self.assertTrue(all(c["local_checks_met"] for c in r["campaigns"].values()))
        self.assertEqual(r["failure_codes"],["DUAL_SAMPLE_OR_GAP"])
        self.assertEqual(r["phases"],dict(required=48,pre=12,post=12,streams_required=24,streams_met=0))

    def test_no_future_reconciliation(self):
        r=Rotation(early=False).run()
        self.assertTrue(all(c["local_checks_met"] for c in r["campaigns"].values()))
        self.assertEqual(r["failure_codes"],["RECONCILED_AFTER_SWITCH_OR_OPEN"])
        self.assertEqual(sum(v["reconciled_before"] for v in r["prior"].values()),0)

    def test_gap_at_exact_maximum(self):
        x=Rotation()
        r=x.run()
        self.assertTrue(all(g["largest_gap_ms"]==HOUR for g in r["groups"]))
        x.plan["max_handoff_gap_ms"]-=1
        r=x.run()
        self.assertEqual(r["failure_codes"],["DUAL_SAMPLE_OR_GAP"])
        self.assertEqual((r["phases"]["pre"],r["phases"]["post"],r["phases"]["streams_met"]),(24,24,0))

    def test_missing_monitor_millisecond_hidden_in_union(self):
        x=Rotation()
        last_ms(x)
        r=x.run()
        p=r["monitor_partition"]
        self.assertEqual((p["both_ms"],p["neither_ms"],p["union_ms"]),(2*HOUR-1,0,144*HOUR))
        self.assertIn("DUAL_MONITOR_GAP",r["failure_codes"])

    def test_monitoring_union_and_both(self):
        p=Rotation().run()["monitor_partition"]
        self.assertEqual(p,dict(neither_ms=0,old_only_ms=71*HOUR,new_only_ms=71*HOUR,
                                both_ms=2*HOUR,union_ms=144*HOUR,elapsed_ms=144*HOUR))

    def test_minimum_overlap_one_ms_short(self):
        x=Rotation()
        x.plan["min_overlap_ms"]+=1
        r=x.run()
        self.assertEqual(r["failure_codes"],["DUAL_INTERVAL_SHORT"])

    def test_touching_is_no_overlap(self):
        r=Rotation(shift=73*HOUR).run()
        self.assertEqual(r["monitor_partition"]["both_ms"],0)
        self.assertEqual(r["monitor_partition"]["neither_ms"],0)
        self.assertIn("RETENTION_GEOMETRY",r["failure_codes"])
        self.assertEqual(r["phases"]["streams_met"],0)

    def test_gap_after_old(self):
        r=Rotation(shift=73*HOUR+1).run()
        self.assertEqual(r["monitor_partition"]["neither_ms"],1)
        self.assertFalse(r["local_checks_met"])

    def test_retention_exceeds_observed_period(self):
        x=Rotation()
        x.plan["retain_until_unix_ms"]+=1
        self.assertIn("RETENTION_GEOMETRY",x.run()["failure_codes"])

    def test_no_rolling_forward_at_retention_end(self):
        x=Rotation()
        x.plan["switch_unix_ms"]=x.plan["retain_until_unix_ms"]
        self.assertIn("RETENTION_GEOMETRY",x.run()["failure_codes"])

    def test_denominators_and_fixed_groups(self):
        r=Rotation().run()
        t=r["totals"]
        self.assertEqual((t["scheduled"],t["ack_by_cutoff"],t["ack_and_timely"]),(122,122,120))
        self.assertEqual((t["fixed_version_slots"],t["supported_fixed_version_slots"]),(74,72))
        self.assertEqual((t["pressure_scheduled"],t["pressure_timely"],t["pairs_met"]),(18,18,12))
        self.assertEqual((r["phases"]["pre"],r["phases"]["post"]),(24,24))
        self.assertEqual(sum(q["interrupted_before"] for q in r["prior"].values()),2)

    def test_later_bc_epoch_retained(self):
        x=Rotation()
        extend_new(x)
        r=x.run()
        self.assertTrue(r["local_checks_met"])
        self.assertEqual(r["monitor_partition"]["union_ms"],217*HOUR)
        self.assertEqual((r["totals"]["scheduled"],r["totals"]["ack_and_timely"]),(171,168))
        self.assertEqual(r["phases"]["required"],48)

    def test_absent_later_bc_does_not_disappear(self):
        x=Rotation()
        extend_new(x)
        x.new.packets.pop()
        r=x.run()
        self.assertFalse(r["local_checks_met"])
        self.assertEqual((r["totals"]["scheduled"],r["totals"]["recorded"]),(171,122))
        self.assertEqual(r["phases"]["streams_met"],24)
        self.assertIn("NEW_CONTINUITY",r["failure_codes"])

    def test_new_not_observed(self):
        x=Rotation()
        x.packets["new"]=[]
        r=x.run()
        self.assertEqual((r["totals"]["scheduled"],r["totals"]["recorded"]),(122,61))
        self.assertEqual((r["totals"]["pressure_missing"],r["totals"]["pairs_unmeasured"]),(9,6))
        self.assertEqual((r["phases"]["required"],r["phases"]["streams_met"]),(48,12))
        self.assertFalse(r["local_checks_met"])

    def test_old_after_cut_still_required(self):
        x=Rotation()
        F.lose(x.old,"cell_retrieval-o0-late-0")
        r=x.run()
        self.assertEqual((r["totals"]["scheduled"],r["totals"]["recorded"]),(122,121))
        self.assertEqual((r["phases"]["pre"],r["phases"]["post"]),(24,23))
        self.assertFalse(r["local_checks_met"])

    def test_pre_ack_on_cut_cannot_move_to_post(self):
        x=Rotation()
        delayed(x,"new","cell_retrieval-o0-early-1",x.plan["switch_unix_ms"])
        r=x.run()
        self.assertTrue(r["campaigns"]["new"]["local_checks_met"])
        self.assertEqual((r["phases"]["pre"],r["phases"]["post"]),(23,24))
        self.assertIn("PENDING_AT_SWITCH",r["failure_codes"])

    def test_pre_ack_one_ms_before_cut(self):
        x=Rotation()
        delayed(x,"new","cell_retrieval-o0-early-1",x.plan["switch_unix_ms"]-1)
        self.assertTrue(x.run()["local_checks_met"])

    def test_old_ack_on_retention_end(self):
        x=Rotation()
        delayed(x,"old","cell_retrieval-o0-late-0",x.plan["retain_until_unix_ms"])
        r=x.run()
        self.assertTrue(r["campaigns"]["old"]["local_checks_met"])
        self.assertEqual((r["phases"]["pre"],r["phases"]["post"]),(24,23))
        self.assertIn("DUAL_SAMPLE_OR_GAP",r["failure_codes"])

    def test_reopen_requires_unchanged_both_sides_and_head(self):
        x=Rotation()
        pin=H(x.plan)
        with TemporaryDirectory() as folder:
            file=Path(folder)/"history.sqlite3"
            def replay(prev):
                return U.checkpoint(file,x.plan,x.packets,pin,x.fetch,prev)
            r=replay(pin)
            head=r["head_sha256"]
            self.assertFalse(r["reopened"])
            self.assertEqual(replay(head),dict(r,reopened=True))
            with self.assertRaisesRegex(ValueError,"PREVIOUS_HEAD"):
                replay(pin)
            original=deepcopy(x.old.samples[0].store)
            absent_old_read(x)
            self.assertFalse(x.run()["local_checks_met"])
            with self.assertRaisesRegex(ValueError,"REPLAY_CHANGED"):
                replay(head)
            x.old.samples[0].store=original
            self.assertEqual(replay(head),dict(r,reopened=True))

    def test_reopened_hold_stays_hold(self):
        x=Rotation(bridge=False)
        pin=H(x.plan)
        with TemporaryDirectory() as folder:
            file=Path(folder)/"history.sqlite3"
            def replay(prev):
                return U.checkpoint(file,x.plan,x.packets,pin,x.fetch,prev)
            r=replay(pin)
            self.assertFalse(r["local_checks_met"])
            self.assertEqual(replay(r["head_sha256"]),dict(r,reopened=True))

    def test_missing_history_cannot_reopen_from_head_only(self):
        x=Rotation()
        pin=H(x.plan)
        with TemporaryDirectory() as folder:
            a,b=(Path(folder)/k for k in ("a.sqlite","b.sqlite"))
            r=U.checkpoint(a,x.plan,x.packets,pin,x.fetch,pin)
            with self.assertRaisesRegex(ValueError,"INITIAL_PIN"):
                U.checkpoint(b,x.plan,x.packets,pin,x.fetch,r["head_sha256"])


if __name__=="__main__":
    unittest.main()
