"""Pure offline test records, in memory. These are never WAN observations or grants."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import test_pn5_paired as previous
import pn5_continuity as T

F,H,W=previous.F,T.H,T.W
S,E=T.S,T.E
HOUR=3_600_000
DURATION=73*HOUR


def instance(index, shift):
    """Reuse the branch's own synthetic pairing fixture with an independent epoch label."""
    def factory(count):
        m,rows,side=previous.rotated(count)
        if not index:return m,rows,side
        def adjust(item,fields):
            for k in fields:item[k]+=shift
        adjust(m,(S,E,"preregistered_unix_ms"))
        validity=("valid_from_unix_ms","valid_until_unix_ms")
        adjust(m["control_registry"],validity)
        for x in m["control_registry"]["evidence"]:adjust(x,validity)
        F.seal(m)
        for w in m["windows"]:adjust(w,(S,E,"report_by_unix_ms"))
        for t,r in zip(m["schedule"],rows,strict=True):
            t["operation_sha256"]=r["operation_sha256"]=H([index,t["id"]])
            adjust(t,("scheduled_unix_ms",))
            adjust(r,("started_unix_ms","terminal_unix_ms","recorded_unix_ms"))
        for r in side["monitoring"]:adjust(r,(S,E))
        for w in side["profile"]["pressure_windows"]:
            adjust(w,(S,E))
            w["operations"]=[H([index,v]) for v in w["operations"]]
        for r in side["pressure_observations"]:
            adjust(r,("started_unix_ms","terminal_unix_ms"))
            r["operation_sha256"]=H([index,r["operation_sha256"]])
        return m,rows,side
    def labeled(x):
        # Domain-separate this synthetic test interruption; application identities are untouched.
        return H([index,x]) if index and x in (F.SRC,"interrupted effect") else H(x)
    with patch.object(F,"fixture",factory),patch.object(F,"H",labeled):
        return F.Synthetic()


class Toy:
    def __init__(self,count=1,pause=0):
        self.samples=[instance(i,i*(DURATION+pause)) for i in range(count)]
        f=self.samples[0]
        storage=W.decode(f.store[f.side["profile"]["qualification_refs"]["two_version_storage_plan"]])
        self.config=dict(schema="local-pn5-continuity-v1",collector_sha256=H("synthetic-collector"),
                         max_probe_gap_ms=W.V2_DURATION_MS,max_restore_ms=W.V2_DURATION_MS+5_000,
                         storage=storage,epochs=[])
        self.packets=[]
        for item in self.samples:
            self.config["epochs"].append(dict(manifest=item.m,profile=item.side["profile"],
                    registration=item.reg,pairs=previous.panel(item)))
            self.packets.append(dict(registration_sha256=item.root,observations=list(item.rows.values()),
                    monitoring=item.side["monitoring"],pressure_observations=item.side["pressure_observations"],
                    journal=item.journal,acknowledgments=[]))
        self.seal()

    def seal(self):
        self.pin=H(self.config)
        for f,p in zip(self.samples,self.packets):
            p["acknowledgments"]=[self.ack(f,row) for row in p["observations"]]

    def ack(self,f,row,clock=None):
        return f.put(dict(schema="local-pn5-collector-v1",registration_sha256=f.root,
                    collector_sha256=self.config["collector_sha256"],series_sha256=self.pin,
                    id=row["id"],operation_sha256=row["operation_sha256"],row_sha256=H(row),
                    raw_receipt_sha256=row["raw_receipt_sha256"],
                    ack_unix_ms=row["recorded_unix_ms"] if clock is None else clock))

    def fetch(self,k):
        for f in self.samples:
            if k in f.store:return f.store[k]

    def run(self):
        return T.review(self.config,self.packets,self.pin,self.fetch)


def lose(toy, key, index=0):
    p=toy.packets[index]
    i=next(i for i,r in enumerate(p["observations"]) if r["id"]==key)
    p["observations"].pop(i)
    p["acknowledgments"].pop(i)


class Continuity(unittest.TestCase):
    def test_native_replay_and_all_denominators(self):
        x=Toy(2)
        r=x.run()
        self.assertTrue(r["local_checks_met"])
        self.assertEqual(r["status"],"HOLD_NO_GO")
        for key,value in T.DENIED.items():
            self.assertEqual(r[key],value)
        self.assertEqual(r["totals"]["scheduled"],98)
        self.assertEqual(r["totals"]["fixed_version_slots"],50)
        self.assertEqual(r["totals"]["supported_fixed_version_slots"],48)
        self.assertEqual(r["totals"]["ack_and_timely"],96)
        self.assertEqual(r["totals"]["pairs_met"],12)
        self.assertEqual(r["totals"]["pressure_timely"],18)
        self.assertEqual(len(r["streams"]),12)
        for index,(f,e) in enumerate(zip(x.samples,r["epochs"])):
            original=previous.report(f,previous.panel(f))
            self.assertEqual(H(original),e["native_report_sha256"])
            self.assertEqual(e["declared_v4_cohorts"],original["base"]["declared"]["v4"]["cohorts"])
            self.assertEqual(e["receipt_present"]["terminal_not_timely"],1)
            self.assertEqual(e["acknowledged_reconciliations"],1)
            self.assertEqual(len(e["fixed_version_groups"]),24)
            self.assertEqual(e["generation"],index+1)

    def test_pinned_argument_mapping(self):
        x=Toy()
        f=x.samples[0]
        p=previous.panel(f)
        output=T.split_campaign(f.m,list(f.rows.values()),f.side,f.reg,f.journal,f.root,p,H(p),
                                x.packets[0]["acknowledgments"])
        self.assertEqual(output,(x.config["epochs"][0],x.packets[0]))

    def test_one_ms_between_epochs(self):
        r=Toy(2,pause=1).run()
        self.assertTrue(all(d["native_local_checks_met"] for d in r["epochs"]))
        self.assertEqual(r["simultaneous_monitor"]["missing_ms"],1)
        self.assertEqual(r["simultaneous_monitor"]["longest_covered_ms"],DURATION)
        self.assertEqual(r["failure_codes"],["MONITOR_GAP"])

    def test_one_ms_between_segments(self):
        x=Toy()
        f=x.samples[0]
        r=x.packets[0]["monitoring"][1]
        r[S]+=1
        f.monitor(r,list(range(r[S],r[E],HOUR))+[r[E]])
        report=x.run()
        self.assertEqual(report["simultaneous_monitor"]["missing_ms"],1)
        self.assertIn("MONITOR_GAP",report["failure_codes"])

    def test_clip_sample_end(self):
        x=Toy()
        f=x.samples[0]
        r=f.side["monitoring"][0]
        f.monitor(r,[r[S],r[E]-1])
        out=x.run()
        self.assertIn("DECLARED_MONITOR_ENDPOINT_MISMATCH",out["failure_codes"])
        self.assertEqual(out["simultaneous_monitor"]["missing_ms"],1)

    def test_tick_gap_beyond_limit_discards_segment(self):
        x=Toy()
        f=x.samples[0]
        row=f.side["monitoring"][1]
        ticks=list(range(row[S],row[E],HOUR))+[row[E]]
        ticks[1]+=1
        f.monitor(row,ticks)
        out=x.run()
        self.assertIn("MONITOR_SEGMENT_UNSUPPORTED",out["failure_codes"])
        self.assertEqual(out["simultaneous_monitor"]["missing_ms"],DURATION-4000)

    def test_missing_epoch_all_rows_retained(self):
        x=Toy(2)
        x.packets.pop(0)
        out=x.run()
        self.assertEqual(out["observed_generations"],1)
        self.assertEqual(out["totals"]["scheduled"],98)
        self.assertEqual(out["totals"]["recorded"],49)
        self.assertEqual(out["totals"]["pairs_unmeasured"],6)
        self.assertEqual(out["totals"]["pressure_missing"],9)
        self.assertEqual(out["simultaneous_monitor"]["missing_ms"],DURATION)
        self.assertIn("ABSENT_EPOCH",out["failure_codes"])
        self.assertEqual(out["epochs"][0]["acknowledgments"]["classification"]["missing_row"],49)

    def test_all_epochs_missing(self):
        x=Toy(2)
        x.packets=[]
        r=x.run()
        self.assertEqual(r["totals"]["ack_and_timely"],0)
        self.assertEqual(sum(s["return_after_non_success"]["open"] for s in r["streams"]),50)
        self.assertEqual(r["simultaneous_monitor"]["missing_ms"],2*DURATION)
        self.assertFalse(r["local_checks_met"])

    def test_reorder_epochs(self):
        x=Toy(2)
        old=x.run()
        x.packets.reverse()
        self.assertEqual(x.run(),old)

    def test_supported_missing_row(self):
        x=Toy()
        lose(x,"cell_retrieval-o1-late-1")
        out=x.run()
        self.assertEqual(out["totals"]["scheduled"],49)
        self.assertEqual(out["totals"]["recorded"],48)
        self.assertEqual(sum(s["return_after_non_success"]["open"] for s in out["streams"]),1)
        self.assertIn("NO_SUPPORTED_VERSION_SAMPLE_IN_WINDOW",out["failure_codes"])

    def test_missing_raw_retains_declared(self):
        x=Toy()
        f=x.samples[0]
        del f.store[f.rows["cell_retrieval-o0-early-1"]["raw_receipt_sha256"]]
        r=x.run()
        self.assertEqual(r["totals"]["recorded"],49)
        self.assertEqual(r["totals"]["raw_present"],48)
        self.assertEqual(r["epochs"][0]["acknowledgments"]["classification"]["unsupported_row"],1)
        self.assertIn("OBJECT_MISSING_OR_DIGEST_MISMATCH",r["failure_codes"])

    def test_missing_ack_preserves_original(self):
        x=Toy()
        x.packets[0]["acknowledgments"].pop()
        r=x.run()
        self.assertTrue(r["epochs"][0]["native_local_checks_met"])
        self.assertEqual(r["totals"]["ack_by_cutoff"],48)
        self.assertEqual(r["epochs"][0]["acknowledged_reconciliations"],0)
        self.assertIn("ACK_RECONCILIATION_OPEN",r["failure_codes"])

    def test_unavailable_ack(self):
        x=Toy()
        del x.samples[0].store[x.packets[0]["acknowledgments"][0]]
        r=x.run()["epochs"][0]["acknowledgments"]
        self.assertEqual((r["submitted"],r["invalid_objects"],r["verified_shape"]),(49,1,48))
        self.assertEqual(r["classification"]["missing_ack"],1)

    def test_cutoff_inclusive_and_late(self):
        x=Toy()
        f=x.samples[0]
        p=x.packets[0]
        row=p["observations"][0]
        until=f.m["windows"][0]["report_by_unix_ms"]
        p["acknowledgments"][0]=x.ack(f,row,until)
        self.assertTrue(x.run()["local_checks_met"])
        p["acknowledgments"][0]=x.ack(f,row,until+1)
        out=x.run()
        self.assertEqual(out["epochs"][0]["acknowledgments"]["classification"]["late_ack"],1)
        self.assertFalse(out["local_checks_met"])

    def test_clock_order(self):
        x=Toy()
        row=x.packets[0]["observations"][0]
        x.packets[0]["acknowledgments"][0]=x.ack(x.samples[0],row,row["recorded_unix_ms"]-1)
        with self.assertRaisesRegex(ValueError,"ACK_CLOCK"):x.run()

    def test_native_late_and_resource_accounting(self):
        x=Toy()
        f=x.samples[0]
        row=x.packets[0]["observations"][0]
        row["recorded_unix_ms"]=f.m["windows"][0]["report_by_unix_ms"]+1
        row["resources"]["cpu_ns"]=15_000
        f.receipt(row)
        x.seal()
        r=x.run()
        entry=next(i for i in r["epochs"][0]["supported_v4_cohorts"] if
                   all(i[k]==row[k] for k in ("operator","cohort","window")))
        self.assertEqual(entry["late_records"],1)
        self.assertEqual(entry["reported_resources"]["cpu_ns"],16_000)
        self.assertEqual(entry["eligible_success_only_tail_samples"],1)
        self.assertEqual(entry["scheduled"],2)
        self.assertFalse(entry["resource_limits_met"])

    def test_censored_interruption_is_not_success(self):
        x=Toy()
        lose(x,F.SRC)
        r=x.run()
        recovery=r["epochs"][0]["interruption"]
        self.assertEqual(recovery["missing_after_interrupt"],[F.SRC])
        self.assertEqual(recovery["open_pairs"],[F.SRC])
        self.assertEqual(r["epochs"][0]["receipt_present"]["failed_or_missing"],1)

    def test_original_failure_not_erased_after_reobservation(self):
        x=Toy()
        r=x.run()
        stream=next(s for s in r["streams"] if s["return_after_non_success"]["unsuccessful"])
        debt=stream["return_after_non_success"]
        self.assertEqual(debt["restored"],1)
        self.assertEqual(debt["slowest_observed_return_ms"],W.V2_DURATION_MS+5000)
        self.assertEqual(r["epochs"][0]["receipt_present"]["failed_or_missing"],1)
        x.config["max_restore_ms"]-=1
        x.seal()
        self.assertIn("LATE_OR_OPEN_REOBSERVATION",x.run()["failure_codes"])

    def test_ten_second_rule_preserved(self):
        x=Toy()
        x.config["max_restore_ms"]=10_000
        x.seal()
        out=x.run()
        self.assertFalse(out["local_checks_met"])
        self.assertEqual(out["failure_codes"],["LATE_OR_OPEN_REOBSERVATION"])
        self.assertEqual(sum(s["return_after_non_success"]["restored_late"] for s in out["streams"]),1)

    def test_less_than_72h_service_cadence(self):
        x=Toy()
        x.config["max_probe_gap_ms"]-=1
        x.seal()
        self.assertEqual(x.run()["failure_codes"],["VERSION_PROBE_GAP"])

    def test_duplicate_packet(self):
        x=Toy()
        x.packets*=2
        with self.assertRaisesRegex(ValueError,"DUPLICATE_PACKET"):x.run()

    def test_absent_one_of_three_pressure_records(self):
        x=Toy()
        x.packets[0]["pressure_observations"].pop()
        r=x.run()
        self.assertEqual(r["totals"]["pressure_scheduled"],9)
        self.assertEqual(r["totals"]["pressure_missing"],1)
        self.assertEqual(r["totals"]["pressure_timely"],8)
        self.assertIn("PRESSURE_PHASE_INCOMPLETE",r["failure_codes"])

    def test_same_collector_unknown_time_is_not_accepted(self):
        x=Toy()
        x.config["max_probe_gap_ms"]+=1
        with self.assertRaisesRegex(ValueError,"SERIES_PIN"):x.run()

    def test_conflicting_proof_rows(self):
        x=Toy()
        x.packets[0]["acknowledgments"].append(x.packets[0]["acknowledgments"][0])
        with self.assertRaisesRegex(ValueError,"DUPLICATE"):x.run()

    def test_receipt_object_ceiling(self):
        cache=T.Cache(lambda key:b"x"*(T.MAX_OBJECT+1))
        with self.assertRaisesRegex(OverflowError,"OBJECT_BYTES"):cache(H("test"))

    def test_interval_overlaps_rejected(self):
        x=Toy(2,pause=-1)
        with self.assertRaisesRegex(ValueError,"EPOCH_START"):x.run()

    def test_capacity(self):
        x=Toy()
        x.config["epochs"]*=T.MAX_EPOCHS+1
        x.pin=H(x.config)
        with self.assertRaisesRegex(ValueError,"EPISODES"):x.run()


class Reopen(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"local.sqlite"
        self.x=Toy(2)

    def apply(self,n,prior,packets):
        return T.checkpoint(self.path,self.x.config,packets,self.x.pin,self.x.fetch,n,prior)

    def test_reopen_replay_and_append(self):
        x=self.x
        first=self.apply(1,x.pin,x.packets[:1])
        self.assertFalse(first["complete"])
        self.assertEqual(self.apply(1,first["head_sha256"],x.packets[:1]),first)
        final=self.apply(2,first["head_sha256"],x.packets)
        self.assertTrue(final["complete"])
        self.assertTrue(final["local_checks_met"])
        self.assertEqual(self.apply(2,final["head_sha256"],x.packets),final)

    def test_absent_epoch_cannot_be_replaced(self):
        x=self.x
        first=self.apply(1,x.pin,[])
        with self.assertRaisesRegex(ValueError,"CHANGED_PREFIX"):
            self.apply(2,first["head_sha256"],x.packets)
        final=self.apply(2,first["head_sha256"],x.packets[1:])
        self.assertFalse(final["local_checks_met"])
        self.assertEqual(final["totals"]["recorded"],49)

    def test_object_presence_recheck_after_reopen(self):
        x=self.x
        first=self.apply(1,x.pin,x.packets[:1])
        del x.samples[0].store[x.packets[0]["acknowledgments"][0]]
        with self.assertRaisesRegex(ValueError,"CHANGED_PREFIX"):
            self.apply(2,first["head_sha256"],x.packets)

    def test_checkpoint_identity(self):
        x=self.x
        first=self.apply(1,x.pin,x.packets[:1])
        with self.assertRaisesRegex(ValueError,"STALE_CHECKPOINT"):self.apply(2,x.pin,x.packets)
        self.assertTrue(self.apply(2,first["head_sha256"],x.packets)["complete"])

    def test_no_future_records_in_prefix(self):
        with self.assertRaisesRegex(ValueError,"FUTURE_PACKET"):self.apply(1,self.x.pin,self.x.packets)

    def test_no_skipped_checkpoint(self):
        with self.assertRaisesRegex(ValueError,"CHANGED_PREFIX"):self.apply(2,self.x.pin,self.x.packets)


class CommandLine(unittest.TestCase):
    def test_in_memory_envelope(self):
        import contextlib
        import io
        import sys
        import json
        x=Toy()
        def read(path,limit=T.LIMIT):
            if path.name=="series":return T.blob(x.config)
            if path.name=="packets":return T.blob(x.packets)
            return x.fetch(path.name)
        argv=["pn5_continuity.py","series","packets","--series-sha256",x.pin,"--objects","memory"]
        for code in (0,2):
            out=io.StringIO()
            with patch.object(sys,"argv",argv),patch.object(T,"bounded",read),contextlib.redirect_stdout(out):
                self.assertEqual(T.main(),code)
            report=json.loads(out.getvalue())
            self.assertEqual(report["status"],"HOLD_NO_GO")
            self.assertFalse(report["pn5_accepted"])
            self.assertEqual(report["local_checks_met"],not code)
            x.packets=[]

    def test_native_absent_ack_does_not_create_authority(self):
        x=Toy()
        x.packets[0]["acknowledgments"]=[]
        out=x.run()
        self.assertEqual(out["totals"]["raw_present"],49)
        self.assertEqual(out["totals"]["ack_and_timely"],0)
        self.assertTrue(out["epochs"][0]["native_local_checks_met"])
        self.assertFalse(out["local_checks_met"])

    def test_multi_phase_cross_window_return(self):
        x=Toy(2)
        lose(x,"cell_retrieval-o0-late-1")
        r=x.run()
        row=next(s for s in r["streams"] if s["operator"]=="o0"
                 and s["kind"]=="cell_retrieval" and s["version"]=="test1")
        self.assertEqual(row["return_after_non_success"]["restored"],1)
        self.assertEqual(row["return_after_non_success"]["slowest_observed_return_ms"],HOUR+500)
        self.assertEqual(r["epochs"][0]["receipt_present"]["missing"],1)
        self.assertFalse(r["local_checks_met"])
