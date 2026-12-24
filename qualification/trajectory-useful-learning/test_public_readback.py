"""Offline measurement checks. Pass the original panel path for a full V2 replay."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

import public_readback as read
import public_readback_run as runner


HERE = Path(__file__).resolve().parent
SAVED = HERE / "public_readback_results.json"


class MeterEvidence(unittest.TestCase):
    def setUp(self):
        self.data = read.panel_io.load_json(SAVED)
        self.record = self.data["records"][0]
        self.packet = self.record["packet"]
        self.capture = self.record["capture"]

    def test_tree_protocol_and_methods(self):
        d = self.data
        self.assertEqual((d["hepta_remote"], d["hepta_local"], d["hepta_tree"]),
                         (read.HEPTA, read.LOCAL, read.TREE))
        self.assertEqual((d["plan"], d["protocol_sha256"]), (read.PLAN, read.PROTOCOL))
        self.assertEqual(d["sources"], runner.HEPTA_FILES)
        self.assertEqual(d["gate_files"], runner.CHAIN_FILES)
        for key, expected in runner.CHAIN_FILES.items():
            self.assertEqual(runner.cpu.digest(HERE/key), expected)
        self.assertEqual(d["binaries"], read.BINS)
        self.assertEqual(d["meter_schema"], read.schema())
        self.assertEqual(read.panel_io.sha256_json(d["illustrative_caps"]), read.LIMIT_VALUES)
        self.assertEqual(d["local_diagnostic_costs"], read.summarize(d["records"]))

    def test_no_production_or_history_changes(self):
        d = self.data
        self.assertEqual(d["old_pins"], read.PINS)
        self.assertEqual(d["old_decision"], "Aborted")
        self.assertEqual(d["costs"], dict.fromkeys(read.COST_FIELDS))
        self.assertEqual(d["known_excluded"], 358)
        self.assertIsNone(d["net_benefit"])
        self.assertFalse(d["different_controller_authenticated"])
        for key in ("new_independent_groups", "additional_alpha_ppm", "new_trial_attempts"):
            self.assertEqual(d[key], 0)
        self.assertFalse(d["consumer_counterexample"]["transferable"])
        self.assertEqual(d["consumer_counterexample"]["meter_as_context_rejections"], 3)
        self.assertEqual(d["consumer_counterexample"]["consumer_context_refusal"], "CONSUMER_CONTEXT_COUNT")
        for record in d["records"]:
            result = record["diagnostics"]
            for view in (d, result["no_budget"], result["illustrative"]):
                self.assertEqual(view["disposition"], "Refused")
                for key, value in read.scope("test").items():
                    if value is False:
                        self.assertIs(view[key], False)
            self.assertEqual(result["no_budget"]["gate_decision"], "Aborted")
            self.assertEqual(result["illustrative"]["gate_decision"], "NoUpdate")
            self.assertEqual(result["illustrative"]["passed_checks"], 0)
            self.assertEqual(result["illustrative"]["resource_failures"], [])
            self.assertEqual(result["resource_controls"], {k: [k] for k in read.COST_FIELDS})
            self.assertEqual(len(result["refusals"]), 7)
            self.assertTrue(all(result["refusals"].values()))

    def test_meter_links_and_aggregate_do_not_trust_packet_values(self):
        for k in read.COST_FIELDS:
            for field in ("unit", "phase", "method_root", "coverage_root", "work_context_root",
                          "receipt_root", "value"):
                bad = deepcopy(self.packet)
                bad["meters"][k][field] = 1 if field == "value" else "a"*64
                with self.assertRaises(ValueError):
                    read.verify(bad, 1, self.capture)
            bad = deepcopy(self.packet)
            del bad["meters"][k]
            with self.assertRaises(ValueError):
                read.verify(bad, 1, self.capture)
            for bad_value in (None, False, 0, -2, 2**63, 0.5):
                payload = deepcopy(self.packet["payload"])
                payload["report"]["costs"][k] = bad_value
                with self.assertRaises(ValueError):
                    read.totals(payload)

    def test_reprice_signed_inputs_and_rounding(self):
        payload = self.packet["payload"]
        values = read.totals(payload)
        files = payload["report"]["retained"]
        exposure = sum(size*elapsed for _, size, elapsed in files)
        upper = values["retained_byte_seconds"]*10**9
        self.assertTrue(upper-10**9 < exposure <= upper)
        for mutate in (
            lambda p: p["report"]["calls"].pop(),
            lambda p: p["report"]["calls"][0].__setitem__(1, 1),
            lambda p: p["report"]["retained"].reverse(),
            lambda p: p["report"]["retained"][0].__setitem__(1, 1),
            lambda p: p["usage"]["cpu_ns"][1].__setitem__(0, 0),
            lambda p: p["usage"]["peak_kib"].pop(),
            lambda p: p["report"]["local_p95_ns"].clear(),
            lambda p: p["report"].update(externally_authenticated=True),
            lambda p: p["report"]["measured"].update(models="b"*64),
            lambda p: p.update(user="not allowed"),
        ):
            bad = deepcopy(payload)
            mutate(bad)
            with self.assertRaises(ValueError):
                read.totals(bad)

    def test_cross_round_and_snapshot(self):
        for index, witness in ((2, self.capture), (True, self.capture), (1, "0"*64),
                               (1, self.data["records"][1]["capture"])):
            with self.assertRaises(ValueError):
                read.verify(self.packet, index, witness)
        # The absolute CPU counters can move together without changing deltas.
        # This preserves totals but must change the externally fixed snapshot.
        bad = deepcopy(self.packet["payload"])
        for pair in bad["usage"]["cpu_ns"]:
            pair[0] += 1000
        self.assertEqual(read.totals(bad), read.totals(self.packet["payload"]))
        with self.assertRaises(ValueError):
            read.verify(read.bind(1, bad), 1, self.capture)
        with self.assertRaises(ValueError):
            read.summarize(self.data["records"][::-1])

    def test_default_deny_and_live_scope(self):
        default = read.review(self.packet, None)
        self.assertEqual(default["disposition"], "Refused")
        self.assertIsNone(default["gate_decision"])
        expected = read.context(1)
        for view in (None, read.View(expected, True, False), read.View(expected, 2, False),
                     read.View(expected, 1, True), read.View(read.context(2), 1, False)):
            with self.assertRaisesRegex(ValueError, "withdrawn"):
                read.review(self.packet, None, index=1, capture=self.capture, read_current=lambda: view)

    def test_no_duplicate_keys_floats_or_oversized_capture(self):
        for raw in (b'{"x":0,"x":1}', b'{"t":0.1}', b'{"x":NaN}', b' '*262145):
            with self.assertRaises(ValueError):
                runner.parse(raw)


def replay_archived(panel_path):
    """Check saved aggregate against a locally held, pinned original action panel."""
    data = read.panel_io.load_json(SAVED)
    panel = read.panel_io.load_json(panel_path)
    for i, record in zip(read.ROUNDS, data["records"], strict=True):
        actual = runner.exercise(record["packet"], record["capture"], i, panel, data["illustrative_caps"])
        read.require(actual == record["diagnostics"], "archived gate replay drift")
    print("Three historical meter records, all controls and V2 receipts match")


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1].endswith(".json"):
        replay_archived(Path(sys.argv[1]))
    else:
        unittest.main()
