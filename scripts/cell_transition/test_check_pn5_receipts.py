"""Synthetic accounting only. No external requests and no campaign evidence."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import check_pn5_receipts as L
from test_check_pn5 import fixture, seal

C, H = L.C, L.H
S, E = L.START, L.END
SRC = "synthetic-interruption"
DST = "recovery-o0-late-0"
GAP = 3_600_000


class Synthetic:
    def __init__(self, n=3, *, custody=False, stale=False, grant_mismatch=False,
                 different_effect=False, same_dependency=False, shared_host=False):
        self.store = {}
        m, observations, side = fixture(n)
        self.m, self.side = m, side
        profile = side["profile"]
        if shared_host:
            profile["hosting_providers"]["o1"] = profile["hosting_providers"]["o0"]
        refs = profile["qualification_refs"]
        for key in refs:
            refs[key] = self.put("synthetic " + key)
        versions = [dict(id=f"test{i}", manifest_sha256=self.put(f"manifest{i}"),
                         payload_sha256=H(i), payload_bytes=100 + i,
                         dependency_sha256=H(["dependency", i if not same_dependency else 0]))
                    for i in range(2)]
        refs["two_version_storage_plan"] = self.put(dict(schema="local-pn5-storage-v1",
            shared_base_sha256=H("base"), versions=versions))
        registry = m["control_registry"]
        changes = {r["sha256"]: self.put("control " + r["sha256"]) for r in registry["evidence"]}
        for r in registry["evidence"]:
            r["sha256"] = changes[r["sha256"]]
        for r in registry["subjects"] + registry["controllers"]:
            r["evidence_sha256"] = changes[r["evidence_sha256"]]
        seal(m)
        for op in m["operators"]:
            op["external_attestation_sha256"] = self.put("external " + op["id"])
        for task, row in zip(m["schedule"], observations):
            if task["cohort"] in ("cell_retrieval", "replica_repair"):
                version = versions[int(task["id"][-1])]
                for k in L.CELL:
                    task["expected"][k] = row["result"][k] = version[k]
        self.tasks = {r["id"]: r for r in m["schedule"]}
        self.rows = {r["id"]: r for r in observations}
        # Synthetic SLO 2/3, still two successful samples for the tail. One
        # *additional* failed operation, never erased by later reconciliation.
        repair = next(c for c in m["cohorts"] if c["kind"] == "replica_repair")
        repair["minimum_timely_ppm"] = 666666
        template = "replica_repair-o0-early-0"
        task = deepcopy(self.tasks[template])
        task.update(id=SRC, operation_sha256=H(SRC), scheduled_unix_ms=m[S]+1000)
        task["expected"]["effect_sha256"] = H("interrupted effect")
        self.tasks[SRC] = task
        m["schedule"].append(task)
        self.rows[SRC] = dict(self.rows[template], id=SRC, operation_sha256=H(SRC), outcome="cancelled",
                              started_unix_ms=m[S]+1000, terminal_unix_ms=m[S]+1500,
                              recorded_unix_ms=m[S]+1501, result={})
        target = dict(target_receipt_sha256=self.put("synthetic target"),
                      effect_sha256=H("other" if different_effect else "interrupted effect"))
        self.tasks[DST]["expected"].update(target)
        self.rows[DST]["result"].update(target)
        profile["manifest_sha256"] = H(m)
        chosen = ["o0", "o1", "o2"]
        body = dict(schema="local-pn5-campaign-v1", profile_sha256=H(profile),
                    max_sample_gap_ms=GAP, operators=chosen,
                    interruptions=[dict(repair_id=SRC, recovery_id=DST)])
        self.reg = dict(body=body, grants={})
        for op in chosen:
            self.reg["grants"][op] = self.put(dict(schema="local-pn5-grant-v1", operator=op,
                body_sha256=H(None if grant_mismatch and op == "o0" else body),
                subject=m["operator_subjects"][op], issued_unix_ms=m["preregistered_unix_ms"],
                valid_from_unix_ms=m[S], valid_until_unix_ms=m[E]-int(stale and op == "o0"),
                custodian="shared" if custody else "custody-"+op, scope="pn5-wan-campaign",
                authorization_sha256=self.put("grant " + op)))
        self.root = H(self.reg)
        for row in side["monitoring"]:
            self.monitor(row, list(range(row[S], row[E], GAP)) + [row[E]])
        for row in list(self.rows.values()) + side["pressure_observations"]:
            self.receipt(row)
        self.journal = [self.event(SRC, "interrupted", m[S]+1250)]

    def put(self, obj):
        data = json.dumps(obj, sort_keys=True).encode()
        digest = sha256(data).hexdigest()
        self.store[digest] = data
        return digest

    def receipt(self, row):
        row["raw_receipt_sha256"] = self.put({k: v for k, v in row.items() if k != "raw_receipt_sha256"})

    def monitor(self, row, ticks):
        row["receipt_sha256"] = self.put(dict(schema="local-pn5-monitor-v1", registration_sha256=self.root,
                                              operator=row["operator"], ticks_unix_ms=ticks))

    def event(self, key, state, at):
        return self.put(dict(schema="local-pn5-event-v1", registration_sha256=self.root,
                        id=key, operation_sha256=self.tasks[key]["operation_sha256"], state=state,
                        at_unix_ms=at))

    def report(self):
        return L.review(self.m, list(self.rows.values()), self.side, self.reg,
                        self.journal, self.root, self.store.get)


class Closure(unittest.TestCase):
    def test_arithmetic_only_failure_not_erased_by_reconciliation(self):
        f = Synthetic()
        before = deepcopy(vars(f))
        report = f.report()
        self.assertEqual(before, vars(f))
        self.assertTrue(report["local_checks_met"], report["failure_codes"])
        self.assertEqual(report["repair"]["reconciled"], [SRC])
        for label in ("declared_totals", "receipt_present_totals"):
            self.assertEqual(report[label], dict(scheduled=49, terminal=49, missing=0, timely=48,
                                               terminal_not_timely=1, failed_or_missing=1))
        for layer in (report, report["declared"], report["receipt_present"]):
            for key, value in C.DISABLED.items():
                self.assertEqual(layer[key], value)

    def test_qualifications_and_grants_must_be_real_local_bytes(self):
        f = Synthetic()
        del f.store[f.side["profile"]["qualification_refs"]["joint_pn1_pn4"]]
        f.store[f.reg["grants"]["o0"]] = b"changed"
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertEqual(set(r["unavailable"]), {"joint_pn1_pn4", "grant"})
        self.assertFalse(r["local_checks_met"])

    def test_fixed_authorities(self):
        for arg, code in (("stale", "GRANT_TIME"), ("grant_mismatch", "GRANT_BINDING"),
                          ("custody", "THREE_DISTINCT_CUSTODIES_AND_DOCUMENTS_REQUIRED"),
                          ("same_dependency", "TWO_DIFFERENT_MANIFESTS_AND_DEPENDENCIES_REQUIRED")):
            with self.subTest(arg=arg):
                r = Synthetic(**{arg: True}).report()
                self.assertTrue(r["declared"]["local_checks_met"])
                self.assertIn(code, r["failure_codes"])

    def test_different_hepta_binary_breaks_frozen_pair(self):
        f = Synthetic()
        f.m["hepta_binary_sha256"] = H("different binary")
        with self.assertRaisesRegex(ValueError, "CONTEXT_BINDING"):
            f.report()

    def test_fixed_grantees_cannot_borrow_a_fourth_hosting_label(self):
        f = Synthetic(4, shared_host=True)
        for row in f.rows.values():
            if row["outcome"] == "repaired":
                row["result"]["complete_replica_operators"].append("o3")
                f.receipt(row)
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertIn("FIXED_TRIPLE_NOT_DISTINCT", r["failure_codes"])

    def test_frozen_registration(self):
        f = Synthetic()
        f.reg["body"]["max_sample_gap_ms"] += 1
        with self.assertRaisesRegex(ValueError, "FROZEN_REGISTRATION_MISMATCH"):
            f.report()

    def test_different_monitored_triple_cannot_replace_registered_three(self):
        f = Synthetic(4)
        for row in f.rows.values():
            if row["outcome"] == "repaired":
                row["result"]["complete_replica_operators"] = ["o1", "o2", "o3"]
                f.receipt(row)
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertIn("REPAIR_OUTSIDE_FIXED_TRIPLE", r["failure_codes"])

    def test_one_ms_missing_at_boundary_not_filled_by_labels(self):
        f = Synthetic()
        part = f.side["monitoring"][0]
        f.monitor(part, [part[S], part[E]-1])
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertIn("FIXED_TRIPLE_COVERAGE_GAP", r["failure_codes"])
        self.assertEqual(r["receipt_present"]["monitoring"]["o0"]["gaps_unix_ms"],
                         [[part[E]-1, part[E]]])

    def test_missing_monitor_samples(self):
        f = Synthetic()
        part = f.side["monitoring"][1]
        f.monitor(part, [part[S], part[E]])
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertIn("MONITOR_SEGMENT_UNSUPPORTED", r["failure_codes"])
        self.assertEqual(r["receipt_present"]["monitoring"]["o0"]["covered_ms"], 4000)

    def test_planned_span_can_differ_from_actual_started_span(self):
        f = Synthetic()
        for key in ("confirmation-o0-early-0", "confirmation-o0-early-1"):
            row = f.rows[key]
            row["started_unix_ms"] += 101
            f.receipt(row)
        r = f.report()
        self.assertTrue(r["declared"]["local_checks_met"])
        self.assertEqual(r["observed_start_spans_ms"]["o0"]["confirmation"], L.W.V2_DURATION_MS - 1)
        self.assertIn("RECORDED_START_SPAN_BELOW_72H", r["failure_codes"])

    def test_repair_and_recovery_must_agree_on_effect(self):
        with self.assertRaisesRegex(ValueError, "PAIR_EFFECT"):
            Synthetic(different_effect=True).report()

    def test_recovery_must_be_timely_and_avoid_new_payments_or_redispatch(self):
        for mode in ("deadline", "target_receipt_sha256", "new_payments", "redispatched_effects"):
            f = Synthetic()
            row = f.rows[DST]
            if mode == "deadline":
                for key in ("elapsed_ms", "terminal_unix_ms", "recorded_unix_ms"):
                    row[key] += 4501
            elif mode == "target_receipt_sha256":
                row["result"][mode] = H("other target")
            else:
                row["result"][mode] += 1
            f.receipt(row)
            r = f.report()
            self.assertEqual(r["repair"]["open_pairs"], [SRC])
            self.assertEqual(r["receipt_present_totals"]["failed_or_missing"], 2)

    def test_missing_observations_split_without_double_count(self):
        f = Synthetic()
        key = "confirmation-o2-early-1"
        f.journal.append(f.event(key, "unfinished", f.m[S]+200))
        for ident in (key, SRC, "replica_repair-o0-early-1"):
            del f.rows[ident]
        r = f.report()
        self.assertEqual(r["repair"]["unfinished"], [key])
        self.assertEqual(r["repair"]["missing_after_interrupt"], [SRC])
        self.assertEqual(r["repair"]["no_terminal_or_event"], ["replica_repair-o0-early-1"])
        self.assertEqual(r["receipt_present_totals"], dict(scheduled=49, terminal=46, missing=3,
                         timely=46, terminal_not_timely=0, failed_or_missing=3))
        self.assertFalse(r["local_checks_met"])

    def test_unavailable_receipts_preserve_both_original_denominators(self):
        f = Synthetic()
        del f.store[f.rows[DST]["raw_receipt_sha256"]]
        del f.store[f.side["pressure_observations"][0]["raw_receipt_sha256"]]
        r = f.report()
        self.assertEqual(r["declared_totals"]["timely"], 48)
        self.assertEqual(r["receipt_present_totals"]["timely"], 47)
        self.assertEqual(r["receipt_present_totals"]["scheduled"], 49)
        self.assertEqual(r["terminal_without_object"], [DST])
        self.assertEqual(r["receipt_present"]["pressure_phases"][0]["missing"], 1)
        self.assertEqual(r["repair"]["open_pairs"], [SRC])

    def test_missing_target_is_not_reconciled(self):
        f = Synthetic()
        del f.store[f.tasks[DST]["expected"]["target_receipt_sha256"]]
        report = f.report()
        self.assertTrue(report["declared"]["local_checks_met"])
        self.assertEqual(report["repair"]["open_pairs"], [SRC])
        self.assertIn("reconciliation_target", report["unavailable"])

    def test_interruption_after_terminal_is_inconsistent(self):
        f = Synthetic()
        f.journal = [f.event(SRC, "interrupted", f.rows[SRC]["terminal_unix_ms"] + 1)]
        report = f.report()
        self.assertIn("INTERRUPTION_TERMINAL_CONFLICT", report["failure_codes"])
        self.assertEqual(report["repair"]["open_pairs"], [SRC])

    def test_same_pending_request_cannot_be_counted_twice(self):
        f = Synthetic()
        f.journal *= 2
        with self.assertRaisesRegex(ValueError, "EVENT_CONTEXT"):
            f.report()

    def test_cli_ephemeral_synthetic_only(self):
        f = Synthetic()
        with TemporaryDirectory(dir=Path(__file__).parent) as d:
            p = Path(d)
            for key, raw in f.store.items():
                (p/key).write_bytes(raw)
            (p/"observations").write_text("\n".join(map(json.dumps, f.rows.values())))
            for k in ("m", "side", "reg", "journal"):
                (p/k).write_text(json.dumps(getattr(f, k)))
            for expected in (0, 2):
                if expected:
                    (p/f.reg["grants"]["o0"]).unlink()
                cp = subprocess.run([sys.executable, "-B", str(Path(L.__file__).resolve()),
                         "m", "observations", "side", "reg", "journal", "--objects", ".",
                         "--registration-sha256", f.root], capture_output=True, cwd=d)
                self.assertEqual(cp.returncode, expected, cp.stderr)
                out = json.loads(cp.stdout)
                self.assertEqual(out["status"], "HOLD_NO_GO")
                self.assertEqual(out["local_checks_met"], not expected)


if __name__ == "__main__":
    unittest.main()
