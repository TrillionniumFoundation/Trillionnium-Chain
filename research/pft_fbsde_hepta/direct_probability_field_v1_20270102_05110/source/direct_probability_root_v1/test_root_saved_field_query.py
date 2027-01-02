"""One end-to-end group consumes the saved tight field; no training replay."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from fractions import Fraction as F
from direct_probability_inference_v1.inference_load import prepare_field_bytes
from direct_probability_inference_v1.inference_api import query_field_bytes
from .test_root_direct_integration import save_read_bytes


def read_saved_training():
    directory = Path(os.environ["PFT_DIRECT_INTEGRATION_OUTPUT"])
    names = tuple("tight-two-hard." + suffix + ".json" for suffix in ("task", "dataset", "candidate"))
    originals = tuple((directory / name).read_bytes() for name in names)
    entries = tuple({"name": name, "bytes": len(raw),
                     "sha256": hashlib.sha256(raw).hexdigest(), "actual_read": True}
                    for name, raw in zip(names, originals))
    return originals, entries


def run_saved_field_queries():
    originals, training_io = read_saved_training()
    context, load_report = prepare_field_bytes(*originals)
    if context is None:
        raise AssertionError("saved root training field was not accepted for loading")
    directory = os.environ["PFT_DIRECT_INTEGRATION_OUTPUT"]
    reports = []
    for label, point in (("midpoint", F(1, 2)), ("quarter", F(1, 4)), ("right", F(2))):
        obj = {"schema": "hepta.direct-probability-field.query.v1",
               "numeric_profile": "exact-rational-shifted-exp-lr-query-v1",
               "query_id": "root-saved-field-" + label,
               "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
               "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
               "t": {"n": "0", "d": "1"},
               "x": [{"n": str(point.numerator), "d": str(point.denominator)}],
               "precision": {"exp_bits": 32, "gate_bits": 32},
               "limits": {"input_bits": 64, "temporary_bits": 65536,
                          "work_units": 2000000, "document_bytes": 65536}}
        query_bytes = json.dumps(obj, sort_keys=True, separators=(",", ":"),
                                 ensure_ascii=True).encode("ascii")
        actual_query, query_io = save_read_bytes(directory, label + ".query.json", query_bytes)
        result = query_field_bytes(context, actual_query)
        actual_result, result_io = save_read_bytes(directory, label + ".query-result.json",
                                                   result["result_bytes"])
        reports.append({"label": label, "query_bytes": actual_query,
                        "result_bytes": actual_result, "execution": result["execution"],
                        "io": (query_io, result_io)})
    return {"training_io": training_io, "load_report": load_report, "queries": tuple(reports),
            "prepared_context_count": 1, "successful_query_count": len(reports),
            "training_replayed": False, "actual_saved_field_consumed": True,
            "quality_experiment": False, "native_execution": False, "economic_credit": 0}


def exact_rat(obj):
    return F(int(obj["n"]), int(obj["d"]))


class RootSavedFieldQueryTests(unittest.TestCase):
    def test_04_actual_saved_field_to_unseen_queries(self):
        result = run_saved_field_queries()
        self.assertEqual(result["prepared_context_count"], 1)
        self.assertEqual(result["successful_query_count"], 3)
        self.assertFalse(result["training_replayed"])
        self.assertTrue(result["load_report"]["prepared"])
        self.assertGreater(result["load_report"]["reader_new_numeric_admitted_operations"], 0)
        self.assertEqual(result["training_io"][2]["sha256"], result["load_report"]["candidate_sha256"])
        decoded = {}
        for item in result["queries"]:
            value = json.loads(item["result_bytes"])
            decoded[item["label"]] = value
            self.assertEqual(value["candidate_sha256"], result["training_io"][2]["sha256"])
            self.assertEqual(item["execution"]["result_sha256"], item["io"][1]["sha256"])
            self.assertFalse(item["execution"]["load_repeated"])
            self.assertFalse(item["execution"]["load_cost_included_in_query_totals"])
            semantic = value["semantic"]
            denominator = int(semantic["probability_denominator"])
            probabilities = tuple(F(int(n), denominator) for n in semantic["probability_numerators"])
            self.assertEqual(sum(probabilities), F(1))
            self.assertTrue(all(F(1, 8) <= p <= F(7, 8) for p in probabilities))
            for p, bounds in zip(probabilities, semantic["ideal_probability_enclosures"]):
                self.assertLessEqual(exact_rat(bounds["lower"]), p)
                self.assertLessEqual(p, exact_rat(bounds["upper"]))
            self.assertFalse(value["scope"]["time_integration_used"])
            self.assertFalse(value["scope"]["gradient_used"])
        middle = decoded["midpoint"]
        q = int(middle["semantic"]["probability_denominator"])
        self.assertEqual(middle["semantic"]["probability_numerators"], [str(q // 2), str(q // 2)])
        self.assertEqual(middle["argmax"]["status"], "proved_tie")
        self.assertEqual(exact_rat(middle["kernel"]["gate_row_l1_error_upper"]), F(0))
        self.assertEqual(decoded["quarter"]["argmax"]["status"], "unique")
        self.assertEqual(decoded["quarter"]["argmax"]["unique_index"], 0)
        self.assertEqual(decoded["quarter"]["kernel"]["exp_branches"],
                         {"zero_anchor": 1, "proved_tail": 0, "finite_taylor": 1})
        self.assertEqual(decoded["right"]["argmax"]["status"], "unique")
        self.assertEqual(decoded["right"]["argmax"]["unique_index"], 1)
        self.assertEqual(decoded["right"]["kernel"]["exp_branches"],
                         {"zero_anchor": 1, "proved_tail": 1, "finite_taylor": 0})
