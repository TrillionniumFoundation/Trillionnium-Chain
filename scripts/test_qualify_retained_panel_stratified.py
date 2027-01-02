#!/usr/bin/env python3
"""Regression for the current authored inputs of the ordinary native V3 driver."""
from pathlib import Path
import hashlib
import json
import struct
import tempfile
import unittest
from unittest.mock import patch

import qualify_retained_panel_stratified as driver

ROOT = Path(__file__).resolve().parent.parent


class CurrentInputTests(unittest.TestCase):
    def test_current_artifact_bytes_and_numeric_control_are_preserved(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "inputs"
            labels = driver.fresh_current_inputs(ROOT, output)
            heads = {}
            for arm in ("parent", "candidate"):
                raw = (output / (arm + ".json")).read_bytes()
                self.assertEqual(raw, (ROOT / driver.CURRENT_FIXTURE / ("unsigned-" + arm + ".json")).read_bytes())
                heads[arm] = json.loads(raw)
            pair = json.loads((output / "pair.json").read_bytes())
            template = json.loads((ROOT / driver.CURRENT_FIXTURE / "unsigned-contract.json").read_bytes())
            self.assertEqual({k: v for k, v in pair.items() if k != "rows"},
                             {k: v for k, v in template.items() if k != "rows"})
            # Small independent exact arithmetic oracle, used only by this test.
            # The qualification worker receives inputs and declares its own output.
            expected_logits = {
                ("parent", "future-one"): [8388609, -3495253],
                ("candidate", "future-one"): [-8388609, -3495253],
                ("parent", "retention-one"): [0, 2097152],
                ("candidate", "retention-one"): [0, 2097152],
            }
            actions = {}
            for row in pair["rows"]:
                for arm, head in heads.items():
                    values = []
                    width = head["input_width"]
                    for i, bias in enumerate(head["bias_q24"]):
                        total = bias * (1 << 24) + sum(
                            x * w for x, w in zip(row["input_q24"],
                                head["weights_q24"][i * width:(i + 1) * width], strict=True))
                        values.append((1 if total >= 0 else -1) * (abs(total) // (1 << 24)))
                    self.assertEqual(values[:2], expected_logits[arm, row["request_id"]])
                    self.assertEqual(values[2:], [-4194304, 8388608])
                    self.assertLessEqual(values[-1], head["abstain_threshold_q24"])
                    actions[arm, row["request_id"]] = max(range(2), key=values.__getitem__)
            self.assertEqual(actions, {("parent", "future-one"): 0, ("candidate", "future-one"): 1,
                                      ("parent", "retention-one"): 1, ("candidate", "retention-one"): 1})
            self.assertEqual([x["expected_action_id"] for x in labels["rows"]],
                             [pair["candidate_ids"][1]] * 2)
            self.assertEqual(set(p.name for p in output.iterdir()),
                             {"parent.json", "candidate.json", "pair.json", "worker.json",
                              "labels.json", "exposure.json", "ORIGIN.json"})
            self.assertFalse(json.loads((output / "ORIGIN.json").read_bytes())["expected_numerical_results_loaded"])

    def test_panel_context_and_wire_pins_bind_exact_declared_inputs(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "inputs"
            labels = driver.fresh_current_inputs(ROOT, output)
            raw = {name: (output / (name + ".json")).read_bytes()
                   for name in ("parent", "candidate", "pair", "worker", "labels", "exposure")}
            parsed = {name: json.loads(value) for name, value in raw.items()}
            pin = lambda value: list(hashlib.sha256(value).digest())
            self.assertTrue(all(driver.native_wire(parsed[name]) == value for name, value in raw.items()))
            self.assertEqual(parsed["worker"]["pair_contract_sha256"], pin(raw["pair"]))
            self.assertEqual(labels["worker_request_sha256"], pin(raw["worker"]))
            self.assertEqual(labels["known_inputs_sha256"], pin(raw["exposure"]))
            for name in ("parent", "candidate"):
                self.assertEqual(labels["pair"][name + "_sha256"], pin(raw[name]))
            pair, parent = parsed["pair"], parsed["parent"]
            context = hashlib.sha256(b"trnm-hepta-head-q24-input-context-v1\0"
                + bytes(pair["source_profile_digest"]) + bytes(parent["encoder_digest"])
                + struct.pack(">Q", parent["input_width"])).digest()
            fingerprints = [pin(b"trnm-hepta-head-q24-input-v1\0" + context
                + struct.pack(">Q", len(row["input_q24"]))
                + b"".join(struct.pack(">q", x) for x in row["input_q24"])) for row in pair["rows"]]
            self.assertNotEqual(fingerprints[0], fingerprints[1])
            self.assertEqual([x["input_digest"] for x in labels["rows"]], fingerprints)
            self.assertEqual(parsed["exposure"]["known_input_digests"], [fingerprints[1]])
            self.assertEqual(parsed["exposure"]["input_context_digest"], list(context))

    def test_no_historical_constructor_or_run_dependency(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch.object(driver.Campaign, "__init__", side_effect=AssertionError("old constructor called")), \
                 patch.object(driver, "file_digest", return_value="ab" * 32):
                panel = driver.OrdinaryNativePanel(ROOT, Path("/never-executed-native-fixture"), Path(temp) / "native")
            self.assertFalse(hasattr(panel, "run"))
            self.assertEqual(panel.sequence, 0)
            self.assertEqual(list((panel.output / "commands").iterdir()), [])
            self.assertFalse(json.loads((panel.output / "INTENT.json").read_bytes())["historical_constructor_called"])

    def test_changed_current_input_is_refused_before_output_creation(self):
        with tempfile.TemporaryDirectory() as temp:
            root, output = Path(temp), Path(temp) / "output"
            fixture = root / driver.CURRENT_FIXTURE
            fixture.mkdir(parents=True)
            for name in driver.CURRENT_FIXTURE_PINS:
                data = (ROOT / driver.CURRENT_FIXTURE / name).read_bytes()
                (fixture / name).write_bytes(data + (b" " if name == "unsigned-parent.json" else b""))
            with self.assertRaisesRegex(ValueError, "current authored fixture pin differs"):
                driver.fresh_current_inputs(root, output)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
