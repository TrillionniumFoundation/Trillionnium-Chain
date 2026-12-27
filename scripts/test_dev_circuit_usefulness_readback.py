"""Composed file-relation controls; fixtures are not model or payment results.

The existing complete paired-row fixture supplies retained records. Only the
separately tested owned-process cost reader is replaced in these tests. The
actual owned v3 input/delivery checks and semantic row replay both execute.
"""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
import stat
import unittest
from unittest.mock import patch

import dev_circuit_evaluation as circuit
import dev_circuit_usefulness_readback as joined
import dev_funded_owned_evaluation as funded
import test_dev_paired_performance_fresh as paired_fixture


class ComposedCircuitReadbackTests(unittest.TestCase):
    def setUp(self):
        self.fixture = paired_fixture.FreshPairedReadback()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.job = self.fixture.job
        self.request = self.fixture.request
        self.request.update(schema="hepta.paired-cold.request.v1", timeout_seconds=12)
        runtime = self.job / "runtime" / "cell_experiments"
        runtime.mkdir(parents=True)
        for name in ("data.py", "runner.py", "paired_cold.py"):
            (runtime / name).write_text("# synthetic parser fixture: " + name + "\n")
        listing = circuit.source_files(runtime)
        verifier = next(row["sha256"] for row in listing if row["path"] == "data.py")
        for rows in self.fixture.rows.values():
            for row in rows:
                outcome = row["outcome"]
                outcome["verifier_source_sha256"] = verifier
                outcome["receipt_sha256"] = circuit.digest({
                    k: v for k, v in outcome.items() if k not in ("receipt_sha256", "success")})
        frozen = {key: deepcopy(self.request[key])
                  for key in ("parent", "candidate", "retention", "timeout_seconds")}
        frozen["schema"] = "hepta.paired-cold.freeze.v1"
        self.write("SOURCE.json", listing)
        self.write("FROZEN.json", frozen)
        self.write("PAIRED_INPUT.json", self.request)
        self.write("evaluation/REQUEST.json", self.request)
        self.terms = dict(schema=circuit.OWNED_CIRCUIT_ADMISSION,
            output_schema=circuit.OWNED_CIRCUIT_DELIVERY,
            pins=dict(freeze=circuit.digest(frozen), request=circuit.digest(self.request),
                      candidate=circuit.digest(self.request["candidate"])),
            parent=circuit.digest(self.request["parent"]), evaluated_examples=4)
        self.admission = self.write("ADMISSION.json", self.terms)
        self.reservation = self.write("RESERVATION.json",
                                      dict(task="synthetic-only", request=self.admission))
        for name in (funded.INTENT_FILE, funded.ATTEMPT_FILE):
            self.write(name, {"synthetic": "separate process-cost reader replaced in this test"})
        (self.job / funded.DIRECTORY).mkdir()
        self.write(funded.DIRECTORY + "/MEASUREMENT_RESULT.json", {"synthetic": True})
        sources = self.job / funded.SOURCES
        sources.mkdir()
        (sources / "synthetic_cost_reader.py").write_text("# synthetic separately tested cost scope\n")
        self.fixture.result["request_sha256"] = self.terms["pins"]["request"]
        self.publish()

    def write(self, name, value):
        path = self.job / name
        if path.exists():
            path.unlink()
        return circuit.record(path, value)

    def publish(self):
        self.fixture.publish_fixture()
        result_hash = self.write("evaluation/RESULT.json", self.fixture.result)
        cost_hash = self.write("COST.json", dict(schema=circuit.OWNED_CIRCUIT_COST,
            evaluated_examples=4, cpu_ns=10, wall_ns=20,
            circuit_work=deepcopy(self.fixture.result["measured_circuit_work"]),
            evaluation_attempt_sha256="synthetic", cpu_scope="synthetic-only",
            cost_completeness_verified=False))
        self.write("DELIVERY.json", dict(schema=circuit.OWNED_CIRCUIT_DELIVERY,
            request=self.admission, task="synthetic-only", reservation_sha256=self.reservation,
            model=self.terms["pins"]["candidate"], paired_request=self.terms["pins"]["request"],
            result_sha256=result_hash, cost_sha256=cost_hash,
            raw_evaluation_files=circuit.owned_evaluation_files(self.job / "evaluation")))

    def cost_scope(self):
        return patch.object(funded, "verify_cost", return_value={"synthetic_cost_fixture": True})

    def test_complete_composition_preserves_row_scores_and_false_authority(self):
        with self.cost_scope():
            result = joined.review_owned_circuit_usefulness(self.job)
        self.assertEqual(result["paired_row_readback"]["future_success_count_delta"], 1)
        self.assertEqual(len(result["paired_row_readback"]["rows"]), 2)
        self.assertTrue(result["complete_paired_rows_replayed"])
        for key in ("atomic_read_snapshot_verified", "net_usefulness_established", "useful_work_authorized",
                    "improvement_reward_authorized", "consensus_credit_authorized",
                    "adoption_authorized", "settlement_authorized", "production_activation"):
            self.assertIs(result[key], False)

    def test_unbalanced_arms_pass_old_count_but_fail_composition(self):
        moved = self.fixture.rows["candidate"].pop()
        self.fixture.rows["parent"].append(moved)
        self.publish()
        with self.cost_scope():
            self.assertEqual(circuit.verify_owned_circuit_v3(self.job)["evaluated_examples"], 4)
            with self.assertRaisesRegex(ValueError, "cold arm or row count differs"):
                joined.review_owned_circuit_usefulness(self.job)

    def test_rehashed_duplicate_row_fails_task_binding(self):
        self.fixture.rows["candidate"][1] = deepcopy(self.fixture.rows["candidate"][0])
        self.publish()
        with self.cost_scope():
            circuit.verify_owned_circuit_v3(self.job)
            with self.assertRaisesRegex(ValueError, "cold row differs"):
                joined.review_owned_circuit_usefulness(self.job)

    def test_self_consistent_but_wrong_aggregate_is_recomputed(self):
        self.fixture.result["future_success_count_delta"] = 2
        self.publish()
        with self.cost_scope():
            circuit.verify_owned_circuit_v3(self.job)
            with self.assertRaisesRegex(ValueError, "aggregate differs"):
                joined.review_owned_circuit_usefulness(self.job)

    def test_changed_answer_with_rehashed_receipts_is_regraded(self):
        outcome = self.fixture.rows["parent"][0]["outcome"]
        outcome["result"] = dict(success=True, reason="structure_equal")
        outcome["success"] = True
        outcome["receipt_sha256"] = circuit.digest({
            k: v for k, v in outcome.items() if k not in ("receipt_sha256", "success")})
        self.publish()
        with self.cost_scope():
            with self.assertRaisesRegex(ValueError, "answer replay"):
                joined.review_owned_circuit_usefulness(self.job)

    def test_failed_owned_cost_stops_before_semantic_replay(self):
        with patch.object(funded, "verify_cost", side_effect=ValueError("original cost failed")), \
                patch.object(joined, "paired_performance") as replay:
            with self.assertRaisesRegex(ValueError, "original cost failed"):
                joined.review_owned_circuit_usefulness(self.job)
            replay.assert_not_called()

    def test_concurrent_change_between_readers_is_refused(self):
        original = joined.paired_performance

        def mutate_after_replay(*args):
            value = original(*args)
            with (self.job / "SOURCE.json").open("ab") as stream:
                stream.write(b" ")
            return value

        with self.cost_scope(), patch.object(joined, "paired_performance", side_effect=mutate_after_replay):
            with self.assertRaisesRegex(ValueError, "inputs changed during composed readback"):
                joined.review_owned_circuit_usefulness(self.job)

    def test_cli_writes_private_output_once_and_prints_only_status(self):
        output = self.job / "composed.json"
        stdout = io.StringIO()
        with self.cost_scope(), redirect_stdout(stdout):
            joined.main([str(self.job), "--private-output", str(output)])
        self.assertEqual(set(json.loads(stdout.getvalue())), {"schema", "status"})
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
        self.assertEqual(json.loads(output.read_text())["schema"], joined.SCHEMA)
        before = output.read_bytes()
        with self.cost_scope(), self.assertRaises(FileExistsError):
            joined.main([str(self.job), "--private-output", str(output)])
        self.assertEqual(output.read_bytes(), before)

    def test_measurement_evaluator_change_between_readers_is_refused(self):
        original = joined.paired_performance

        def mutate_after_replay(*args):
            value = original(*args)
            source = self.job / funded.SOURCES / "synthetic_cost_reader.py"
            with source.open("ab") as stream:
                stream.write(b"# retained evaluator changed\n")
            return value

        with self.cost_scope(), patch.object(joined, "paired_performance", side_effect=mutate_after_replay):
            with self.assertRaisesRegex(ValueError, "inputs changed during composed readback"):
                joined.review_owned_circuit_usefulness(self.job)


if __name__ == "__main__":
    unittest.main()
