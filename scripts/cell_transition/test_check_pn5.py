"""All rows in this suite are synthetic. No hosts, deployments or WAN activity."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import check_pn5 as C
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ci"))
from test_pon_wan_control_domains import alias, fixture_v4, seal


def fixture(operator_count=3):
    manifest, rows = fixture_v4(operator_count)
    manifest["cohorts"][0]["max_completion_ms"] = 4_000
    plan = dict(manifest_sha256=C.canonical_sha256(manifest),
                qualification_refs={name: f"{i+7000:064x}" for i, name in enumerate(sorted(C.REQUIRED_REFS))},
                hosting_providers={x["id"]: f"synthetic-{i}" for i, x in enumerate(manifest["operators"])},
                service_cohorts=["confirmation"], pressure_windows=[])
    side = dict(schema=C.SIDECAR, profile=plan, monitoring=[], pressure_observations=[])
    start, end = manifest["start_unix_ms"], manifest["end_unix_ms"]
    for i, operator in enumerate(manifest["operators"]):
        for j, (a, b) in enumerate(((start, start+4_000), (start+4_000, end))):
            side["monitoring"].append(dict(operator=operator["id"], start_unix_ms=a, end_unix_ms=b,
                                          receipt_sha256=f"{8000+2*i+j:064x}"))
    for i, attackers in enumerate([0, 24, 24]):
        at = start + 40_000*i
        ops = [f"{9000+3*i+j:064x}" for j in range(3)]
        plan["pressure_windows"].append(dict(start_unix_ms=at, end_unix_ms=at+30_000,
                                             attackers=attackers, operations=ops))
        for j, ident in enumerate(ops):
            side["pressure_observations"].append(dict(operation_sha256=ident, raw_receipt_sha256=f"{9500+3*i+j:064x}",
                started_unix_ms=at+5_000*j, terminal_unix_ms=at+10_000*(j+1), outcome="confirmed", confirmed_depth=6))
    return manifest, rows, side


def evaluate(manifest, rows, side):
    side["profile"]["manifest_sha256"] = C.canonical_sha256(manifest)
    return C.review(manifest, rows, side, C.canonical_sha256(side["profile"]))


class TestPn5(unittest.TestCase):
    def test_positive_arithmetic_never_launches_or_certifies(self):
        data = fixture()
        before = copy.deepcopy(data)
        result = evaluate(*data)
        self.assertEqual(before, data)
        self.assertTrue(result["local_checks_met"])
        self.assertEqual(result["continuously_monitored_triple"], ["o0", "o1", "o2"])
        self.assertEqual(result["service_scheduled"], 12)
        self.assertEqual([x["timely"] for x in result["pressure_phases"]], [3, 3, 3])
        for key, value in C.DISABLED.items():
            self.assertEqual(result[key], value)
        self.assertFalse(result["v4"]["pn5_accepted"])

    def test_alias_defeats_three_names(self):
        m, rows, side = fixture()
        alias(m, 0, 1)
        result = evaluate(m, rows, side)
        self.assertEqual(result["shared_control_operators"], ["o0", "o1"])
        self.assertEqual(result["declared_domain_triple"], [])
        self.assertEqual(result["v4"]["operator_joint_control_failure_domain_count"], 2)

    def test_stale_group_gets_no_credit(self):
        m, rows, side = fixture()
        m["control_registry"]["evidence"][0]["valid_until_unix_ms"] = m["end_unix_ms"]-1
        seal(m)
        result = evaluate(m, rows, side)
        self.assertFalse(result["local_checks_met"])
        self.assertIn("o0", result["v4"]["unknown_control_operators"])

    def test_shared_hosting_is_separate_from_control_matching(self):
        m, rows, side = fixture()
        side["profile"]["hosting_providers"]["o2"] = "synthetic-1"
        result = evaluate(m, rows, side)
        self.assertTrue(result["v4"]["all_cohort_arithmetic_slos_met"])
        self.assertIn("NO_SIMULTANEOUS_OPERATOR_TRIPLE", result["failure_codes"])

    def test_declared_span_does_not_fill_one_millisecond_gap(self):
        m, rows, side = fixture()
        side["monitoring"][1]["start_unix_ms"] += 1
        result = evaluate(m, rows, side)
        self.assertTrue(result["v4"]["all_cohort_arithmetic_slos_met"])
        self.assertIn("NO_CONTINUOUS_OPERATOR_TRIPLE", result["failure_codes"])
        self.assertEqual(result["monitoring"]["o0"]["covered_ms"], 73*3_600_000-1)

    def test_monitor_overlap_never_double_counts(self):
        m, rows, side = fixture()
        side["monitoring"][1]["start_unix_ms"] -= 1
        side["monitoring"].reverse()
        result = evaluate(m, rows, side)
        self.assertTrue(result["local_checks_met"])
        self.assertEqual(result["monitoring"]["o0"]["max_contiguous_ms"], 73*3_600_000)

    def test_absent_monitor_at_both_edges(self):
        m, rows, side = fixture()
        side["monitoring"][0]["start_unix_ms"] += 1
        side["monitoring"][1]["end_unix_ms"] -= 1
        result = evaluate(m, rows, side)
        self.assertEqual(len(result["monitoring"]["o0"]["gaps_unix_ms"]), 2)
        self.assertFalse(result["local_checks_met"])

    def test_missing_joint_acceptance_prevents_eligibility(self):
        m, rows, side = fixture()
        del side["profile"]["qualification_refs"]["joint_pn1_pn4"]
        result = evaluate(m, rows, side)
        self.assertEqual(result["missing_qualification_refs"], ["joint_pn1_pn4"])
        self.assertIn("QUALIFICATION_REFERENCES_MISSING", result["failure_codes"])

    def test_pressure_budget_cannot_replace_confirmation(self):
        m, rows, side = fixture()
        m["cohorts"][0]["max_completion_ms"] = 30_000
        result = evaluate(m, rows, side)
        self.assertTrue(result["v4"]["all_cohort_arithmetic_slos_met"])
        self.assertIn("FOUR_SECOND_CONFIRMATION_POLICY_MISSING", result["failure_codes"])

    def test_confirmation_delay_clock_keeps_scheduled_origin(self):
        m, rows, side = fixture()
        rows[0]["started_unix_ms"] += 3_501
        rows[0]["elapsed_ms"] += 3_501
        rows[0]["terminal_unix_ms"] += 3_501
        rows[0]["recorded_unix_ms"] += 3_501
        result = evaluate(m, rows, side)
        self.assertEqual(result["service_timely_under_manifest_policy"], 11)
        self.assertIn("V4_ARITHMETIC_SLO_UNMET", result["failure_codes"])

    def test_phase_clock_cannot_restart_when_last_confirmation_starts(self):
        m, rows, side = fixture()
        third = side["pressure_observations"][2]
        third["terminal_unix_ms"] += 1
        self.assertLess(third["terminal_unix_ms"]-third["started_unix_ms"], 30_000)
        result = evaluate(m, rows, side)
        self.assertEqual(result["pressure_phases"][0]["late"], 1)
        self.assertEqual(result["pressure_phases"][0]["timely"], 2)
        self.assertIn("PRESSURE_PHASE_INCOMPLETE", result["failure_codes"])

    def test_phase_failures_and_missing_counted(self):
        m, rows, side = fixture()
        side["pressure_observations"].pop()
        side["pressure_observations"][6]["confirmed_depth"] = 5
        side["pressure_observations"][7]["outcome"] = "timeout"
        result = evaluate(m, rows, side)
        self.assertEqual(result["pressure_phases"][2], dict(attackers=24, scheduled=3, missing=1,
                                                             timely=0, late=0, failed=2))
        self.assertFalse(result["local_checks_met"])

    def test_wrong_phase_budget_rejected(self):
        m, rows, side = fixture()
        side["profile"]["pressure_windows"][0]["end_unix_ms"] += 1
        with self.assertRaisesRegex(ValueError, "PRESSURE_WINDOW_OR_LOAD"):
            evaluate(m, rows, side)

    def test_missing_original_request_in_denominator(self):
        m, rows, side = fixture()
        rows.pop(0)
        result = evaluate(m, rows, side)
        self.assertEqual(result["v4"]["missing"], 1)
        self.assertEqual(result["service_scheduled"], 12)
        self.assertFalse(result["local_checks_met"])

    def test_storage_three_copy_criteria_required(self):
        m, rows, side = fixture()
        m["cohorts"][2]["success_criteria"].update(minimum_complete_replicas=2,
                minimum_administrators=2, minimum_failure_domains=2)
        with self.assertRaisesRegex(ValueError, "minimum_"):
            evaluate(m, rows, side)

    def test_repair_inventory_is_checked_individually(self):
        m, rows, side = fixture(4)
        side["profile"]["hosting_providers"]["o2"] = "synthetic-1"
        result = evaluate(m, rows, side)
        self.assertEqual(result["continuously_monitored_triple"], ["o0", "o1", "o3"])
        self.assertTrue(result["v4"]["all_cohort_arithmetic_slos_met"])
        self.assertIn("REPAIR_WITHOUT_MONITORED_DOMAIN_TRIPLE", result["failure_codes"])
        self.assertEqual(len(result["repairs_without_monitored_triple"]), 16)

    def test_no_repairs_is_a_missing_cohort(self):
        m, rows, side = fixture()
        m["cohorts"].pop(2)
        m["schedule"] = [r for r in m["schedule"] if r["cohort"] != "replica_repair"]
        rows = [r for r in rows if r["cohort"] != "replica_repair"]
        report = evaluate(m, rows, side)
        self.assertEqual(report["missing_typed_cohorts"], ["replica_repair"])
        self.assertIn("MISSING_TYPED_COHORT", report["failure_codes"])

    def test_review_pinned_to_original_manifest_and_profile(self):
        m, rows, side = fixture()
        frozen = C.canonical_sha256(side["profile"])
        m["cohorts"][0]["max_completion_ms"] = 4100
        with self.assertRaisesRegex(ValueError, "FROZEN_MANIFEST_MISMATCH"):
            C.review(m, rows, side, frozen)
        side["profile"]["manifest_sha256"] = C.canonical_sha256(m)
        with self.assertRaisesRegex(ValueError, "FROZEN_PROFILE_MISMATCH"):
            C.review(m, rows, side, frozen)

    def test_cli_input_roundtrip_and_failure(self):
        m, rows, side = fixture()
        with tempfile.TemporaryDirectory() as directory:
            files = [Path(directory)/name for name in ("manifest.json", "rows.jsonl", "sidecar.json")]
            files[0].write_text(json.dumps(m))
            files[1].write_text("\n".join(map(json.dumps, rows)))
            command = [sys.executable, "-B", C.__file__, *files, "--profile-sha256", C.canonical_sha256(side["profile"])]
            for expected in (0, 2):
                files[2].write_text(json.dumps(side))
                before = [path.read_bytes() for path in files]
                p = subprocess.run(command, capture_output=True, text=True)
                self.assertEqual(p.returncode, expected, p.stderr)
                self.assertFalse(json.loads(p.stdout)["launch_authorized"])
                self.assertEqual(before, [path.read_bytes() for path in files])
                side["monitoring"].pop()


if __name__ == "__main__":
    unittest.main()
