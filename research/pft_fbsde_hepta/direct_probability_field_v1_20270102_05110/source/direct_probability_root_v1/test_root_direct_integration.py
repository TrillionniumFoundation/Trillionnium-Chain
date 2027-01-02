"""Three predeclared actual-byte producer/reader integrations; never pre-run."""
import hashlib
import json
import os
from pathlib import Path
import unittest
from fractions import Fraction as F
from direct_probability_field_v1.direct_fixtures import make_fixture, raw, rat
from direct_probability_field_v1.direct_producer import produce_field_bytes
from direct_probability_reader_v1.reader_verify import verify_field_bytes


def save_read_bytes(directory, name, value):
    """Create, flush, fsync and read back actual bytes without replacing a file."""
    if type(value) is not bytes or Path(name).name != name:
        raise ValueError("exact bytes and a bare filename required")
    path = Path(directory) / name
    with path.open("xb") as handle:
        if handle.write(value) != len(value):
            raise OSError("short original-byte write")
        handle.flush()
        os.fsync(handle.fileno())
    actual = path.read_bytes()
    if actual != value:
        raise OSError("original-byte readback differs")
    return actual, {"name": name, "bytes": len(actual),
                    "sha256": hashlib.sha256(actual).hexdigest(),
                    "create_only": True, "flushed": True, "fsync": True,
                    "actual_readback": True}


def run_fixed_case(name, fixture, tight):
    directory = Path(os.environ["PFT_DIRECT_INTEGRATION_OUTPUT"])
    directory.mkdir(parents=True, exist_ok=True)
    task_bytes, data_bytes = make_fixture(fixture)
    task = json.loads(task_bytes)
    task["operation_id"] = "root-direct-" + name
    if tight:
        task["epsilon"] = rat(1, 1024)
        task["solver_plan"].update({"tau": rat(1, 8192), "t": rat(1, 262144),
                                    "k": 16, "exp_bits": 32, "gate_bits": 32,
                                    "readout_bits": 20, "neumann_order": 12})
        task["limits"]["temporary_bits"] = 65536
    actual_task, task_io = save_read_bytes(str(directory), name + ".task.json", raw(task))
    actual_data, data_io = save_read_bytes(str(directory), name + ".dataset.json", data_bytes)
    produced = produce_field_bytes(actual_task, actual_data)
    actual_candidate, candidate_io = save_read_bytes(
        str(directory), name + ".candidate.json", produced["candidate_bytes"])
    verified = verify_field_bytes(actual_task, actual_data, actual_candidate)
    return {"case": name, "producer": produced, "reader": verified,
            "io": (task_io, data_io, candidate_io), "original_task": actual_task,
            "original_dataset": actual_data, "actual_candidate": actual_candidate,
            "actual_create_fsync_readback": True, "encoder_training_performed": False,
            "gradient_steps": 0, "matrix_inverse_used": False,
            "quality_experiment": False, "native_execution": False, "economic_credit": 0}


class RootDirectProbabilityIntegrationTests(unittest.TestCase):
    def check_common(self, result):
        producer, reader = result["producer"], result["reader"]
        self.assertTrue(reader["accepted"])
        self.assertEqual(reader["status"], "accepted")
        self.assertEqual(reader["candidate_sha256"], producer["candidate_sha256"])
        self.assertEqual(reader["candidate_sha256"], result["io"][2]["sha256"])
        self.assertTrue(all(row["actual_readback"] for row in result["io"]))
        self.assertFalse(reader["disk_readback_performed_by_this_function"])
        self.assertFalse(reader["producer_execution_history_verified"])
        self.assertFalse(producer["independent_reader_performed"])
        self.assertTrue(result["actual_create_fsync_readback"])
        self.assertFalse(result["matrix_inverse_used"])
        self.assertEqual(result["gradient_steps"], 0)
        self.assertEqual(result["economic_credit"], 0)
        return json.loads(result["actual_candidate"])

    def test_01_three_classes_nonbinary_target_actual_bytes(self):
        result = run_fixed_case("three-class-tie", "three_tie", False)
        candidate = self.check_common(result)
        self.assertEqual(candidate["target_denominator"], "384")
        self.assertEqual(candidate["target_numerators"], [["163", "163", "58"]])
        self.assertEqual(candidate["readout_numerators"], [["435", "435", "154"]])
        self.assertEqual(result["reader"]["gaussian_origin"]["e_phi"], F(0))
        self.assertEqual(result["reader"]["risk"]["residual_bound"], F(1, 1536))
        self.assertEqual(result["reader"]["risk"]["original_label_nll_excess_upper"], F(49, 192))

    def check_tight(self, result):
        candidate = self.check_common(result)
        gate = tuple(tuple(int(v) for v in row) for row in candidate["gate_numerators"])
        self.assertEqual(candidate["scale"], rat(16))
        self.assertTrue(0 < gate[0][1] < gate[0][0] < (1 << 32))
        self.assertEqual(gate[0], tuple(reversed(gate[1])))
        self.assertEqual(result["producer"]["readout_report"]["completed_neumann_levels"], 12)
        self.assertEqual(result["producer"]["readout_report"]["completed_dense_products"], 96)
        self.assertEqual(result["reader"]["gaussian_origin"]["exp_branches"],
                         {"zero_anchor": 2, "proved_tail": 0, "finite_taylor": 2})
        self.assertLessEqual(result["reader"]["risk"]["original_label_nll_excess_upper"], F(1, 1024))
        self.assertEqual(result["producer"]["original_label_risk_sufficient_upper"], F(9, 32768))
        return candidate

    def test_02_tight_nonzero_gaussian_gate(self):
        result = run_fixed_case("tight-two-hard", "two_hard", True)
        candidate = self.check_tight(result)
        self.assertEqual(candidate["target_denominator"], "65536")
        self.assertEqual(candidate["target_numerators"], [["57341", "8195"], ["8195", "57341"]])
        self.assertEqual(candidate["group_weights"], ["1", "1"])
        self.assertEqual(candidate["raw_to_group"], [0, 1])

    def test_03_tight_collision_and_zero_weight(self):
        result = run_fixed_case("tight-collision", "collision", True)
        candidate = self.check_tight(result)
        self.assertEqual(candidate["target_denominator"], "65536")
        self.assertEqual(candidate["target_numerators"], [["49150", "16386"], ["8195", "57341"]])
        self.assertEqual(candidate["group_weights"], ["4", "1"])
        self.assertEqual(candidate["raw_to_group"], [0, 0, 1, None])
        self.assertEqual(result["reader"]["total_weight"], F(5))
