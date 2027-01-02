"""Six fixed producer groups. Source-only until the unique root-managed run."""
import copy
import json
import unittest
from common_dyadic_heat_v1.heat_independent_budget import OracleRefusal
from .sparse_fixtures import fixture, canonical, digest, rational
from .sparse_producer import produce_sparse_field_bytes


class SparseProducerTests(unittest.TestCase):
    def reject(self, arguments, code):
        with self.assertRaises(OracleRefusal) as caught:
            produce_sparse_field_bytes(*arguments)
        self.assertEqual(caught.exception.code, code)
        progress = caught.exception.producer_progress
        self.assertTrue(progress["original_exception_preserved"])
        self.assertFalse(progress["scientific_retry_performed"])
        self.assertGreater(progress["codec_accounting"]["attempted"], 0)
        return progress

    def test_01_single_active_and_zero_weight(self):
        result = produce_sparse_field_bytes(*fixture("A"))
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["active_label_ids"], [42])
        self.assertEqual(candidate["raw_to_group"], [0, None])
        self.assertEqual(candidate["active_target_numerators"], [["41906495"]])
        self.assertEqual(candidate["target_denominator"], "206045184")
        self.assertEqual(candidate["active_readout_numerators"], [["5364031360"]])
        self.assertEqual(candidate["inactive_readout_numerator"], "417664")
        self.assertEqual(candidate["readout_denominator"], "26373783552")
        self.assertEqual(result["vocabulary_report"]["covered_ids"], 50304)
        self.assertGreater(result["vocabulary_codec_accounting"]["admitted"], 50304)
        self.assertFalse(result["independent_reader_performed"])
        self.assertFalse(result["original_label_risk_actually_evaluated"])

    def test_02_collision_full_V_kkt(self):
        result = produce_sparse_field_bytes(*fixture("B"))
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["active_label_ids"], [2, 50000])
        self.assertEqual(candidate["group_weights"], ["4"])
        self.assertEqual(candidate["raw_to_group"], [0, 0, None])
        self.assertEqual(candidate["target_denominator"], "412090368")
        self.assertEqual(candidate["active_target_numerators"], [["62864125", "20955391"]])
        self.assertEqual(candidate["active_readout_numerators"], [["4023304000", "1341145024"]])
        self.assertEqual(result["targets"]["inactive_count"], 50302)

    def test_03_two_hard_states_fixed_L17(self):
        result = produce_sparse_field_bytes(*fixture("C"))
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["gate_numerators"], [["4294967296", "0"], ["0", "4294967296"]])
        self.assertEqual(candidate["active_readout_numerators"],
                         [["5364031360", "417664"], ["417664", "5364031360"]])
        self.assertEqual(result["readout_report"]["completed_neumann_levels"], 17)
        self.assertEqual(result["readout_report"]["completed_dense_products"], 136)
        self.assertEqual(len(result["readout_report"]["level_trace"]), 18)
        self.assertFalse(result["matrix_inverse_used"])
        self.assertEqual(result["gradient_steps"], 0)
        self.assertFalse(result["native_execution"])
        self.assertEqual(result["economic_credit"], 0)

    def test_04_complete_active_support(self):
        result = produce_sparse_field_bytes(*fixture("D"))
        candidate = json.loads(result["candidate_bytes"])
        self.assertEqual(candidate["inactive_count"], 0)
        self.assertIsNone(candidate["inactive_target_numerator"])
        self.assertEqual(candidate["target_denominator"], "2")
        self.assertEqual(candidate["active_readout_numerators"], [["65536", "65536"]])
        self.assertEqual(candidate["readout_denominator"], "131072")
        self.assertEqual(candidate["inactive_readout_numerator"], "22528")

    def test_05_invalid_source_contracts(self):
        task_raw, data_raw, vocab_raw = fixture("D")
        task, data, vocab = map(json.loads, (task_raw, data_raw, vocab_raw))
        mutations = []
        changed = copy.deepcopy(task); changed["extra"] = 1
        mutations.append(((canonical(changed), data_raw, vocab_raw), "sparse_object_keys"))
        changed = copy.deepcopy(task); changed["family"] = "other"
        mutations.append(((canonical(changed), data_raw, vocab_raw), "sparse_task_family"))
        changed = copy.deepcopy(task); changed["solver_plan"]["log_terms"] = 31
        mutations.append(((canonical(changed), data_raw, vocab_raw), "sparse_small_integer"))
        changed = copy.deepcopy(data)
        for row in changed["examples"]:
            row["weight"] = "0"
        new_data = canonical(changed); changed_task = copy.deepcopy(task)
        changed_task["dataset_sha256"] = digest(new_data)
        mutations.append(((canonical(changed_task), new_data, vocab_raw), "sparse_zero_total_weight"))
        mutations.append(((task_raw, data_raw + b" ", vocab_raw), "sparse_dataset_binding"))
        changed_vocab = copy.deepcopy(vocab); changed_vocab["entries"][1]["id"] = 0
        new_vocab = canonical(changed_vocab)
        changed_data = copy.deepcopy(data); changed_data["vocabulary_manifest_sha256"] = digest(new_vocab)
        new_data = canonical(changed_data); changed_task = copy.deepcopy(task)
        changed_task["dataset_sha256"] = digest(new_data)
        changed_task["vocabulary_manifest_sha256"] = digest(new_vocab)
        mutations.append(((canonical(changed_task), new_data, new_vocab), "sparse_small_integer"))
        changed_vocab = copy.deepcopy(vocab); changed_vocab["entries"][0]["token_bytes_base64"] = "AB=="
        new_vocab = canonical(changed_vocab)
        changed_data = copy.deepcopy(data); changed_data["vocabulary_manifest_sha256"] = digest(new_vocab)
        new_data = canonical(changed_data); changed_task = copy.deepcopy(task)
        changed_task["dataset_sha256"] = digest(new_data)
        changed_task["vocabulary_manifest_sha256"] = digest(new_vocab)
        mutations.append(((canonical(changed_task), new_data, new_vocab), "sparse_vocabulary_base64"))
        for arguments, code in mutations:
            with self.subTest(code=code):
                self.reject(arguments, code)

    def test_06_budget_precision_support_and_serialization(self):
        task_raw, data_raw, vocab_raw = fixture("D")
        task = json.loads(task_raw)
        changed = copy.deepcopy(task); changed["limits"]["work_units"] = 1
        progress = self.reject((canonical(changed), data_raw, vocab_raw), "oracle_work_limit")
        self.assertGreater(progress["numeric_accounting"]["refused"], 0)
        changed = copy.deepcopy(task); changed["limits"]["document_bytes"] = 1024
        progress = self.reject((canonical(changed), data_raw, vocab_raw), "sparse_output_bytes")
        self.assertIn("fixed_neumann_and_readout_save", progress["completed_stages"])
        self.assertIsNone(progress["candidate_bytes_if_completed"])
        changed = copy.deepcopy(task); changed["solver_plan"]["readout_scale_bits"] = 5
        self.reject((canonical(changed), data_raw, vocab_raw), "sparse_grid_integrality_plan")
        task_raw, data_raw, vocab_raw = fixture("C"); task = json.loads(task_raw)
        changed = copy.deepcopy(task); changed["solver_plan"]["neumann_order"] = 4
        self.reject((canonical(changed), data_raw, vocab_raw), "sparse_neumann_order")
        changed = copy.deepcopy(task); changed["solver_plan"]["exp_bits"] = 1
        self.reject((canonical(changed), data_raw, vocab_raw), "sparse_gate_precision")
        task_raw, data_raw, vocab_raw = fixture("A")
        task, data = json.loads(task_raw), json.loads(data_raw)
        data["examples"] = [{"id": "support-" + str(v), "x": [rational(0)],
                             "label": v, "weight": "1"} for v in range(33)]
        data_raw = canonical(data); task["dataset_sha256"] = digest(data_raw)
        self.reject((canonical(task), data_raw, vocab_raw), "sparse_active_cap")
