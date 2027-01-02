"""One predeclared sparse end-to-end case; original 19 groups remain unchanged."""
import hashlib
import json
import os
from pathlib import Path
import time
import unittest

from direct_probability_sparse_v2.sparse_fixtures import fixture, query_bytes
from direct_probability_sparse_v2.sparse_producer import produce_sparse_field_bytes
from direct_probability_sparse_reader_v2.sparse_independent_reader import verify_sparse_field_bytes
from direct_probability_sparse_v2.sparse_load import prepare_sparse_field_bytes
from direct_probability_sparse_v2.sparse_query_api import query_sparse_field_bytes

MAX_IO_BYTES = 8 * 1024 * 1024


def save_read_bytes(directory, filename, value):
    """Create only, fsync file and directory, then compare complete bytes."""
    start_wall, start_cpu = time.perf_counter_ns(), time.process_time_ns()
    phase = "admission"
    path = None
    written = False
    try:
        if type(directory) is not str or type(filename) is not str:
            raise TypeError("literal directory and filename required")
        if "/" in filename or "\\" in filename or filename in ("", ".", ".."):
            raise ValueError("single filename required")
        if type(value) is not bytes or len(value) > MAX_IO_BYTES:
            raise ValueError("bounded exact bytes required")
        path = Path(directory) / filename
        phase = "create_write"
        with path.open("xb") as handle:
            if handle.write(value) != len(value):
                raise OSError("short original-artifact write")
            handle.flush()
            os.fsync(handle.fileno())
        written = True
        phase = "directory_fsync"
        descriptor = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        phase = "full_readback"
        with path.open("rb") as handle:
            saved = handle.read(MAX_IO_BYTES + 1)
        if saved != value:
            raise ValueError("complete original-artifact readback mismatch")
        receipt = {"filename": filename, "bytes": len(saved),
                   "sha256": hashlib.sha256(saved).hexdigest(),
                   "create_only": True, "file_fsync": True, "directory_fsync": True,
                   "full_byte_readback_equal": True,
                   "inclusive_wall_ns": time.perf_counter_ns() - start_wall,
                   "inclusive_cpu_ns": time.process_time_ns() - start_cpu}
        return saved, receipt
    except BaseException as error:
        try:
            error.sparse_saved_io_progress = {
                "phase": phase, "path": None if path is None else str(path),
                "write_and_file_fsync_completed": written,
                "partial_file_may_exist": phase != "admission",
                "inclusive_wall_ns": time.perf_counter_ns() - start_wall,
                "inclusive_cpu_ns": time.process_time_ns() - start_cpu}
        except Exception:
            pass
        raise


def run_actual_sparse_case(io_root):
    """Use only complete disk readbacks for producer, reader, load and queries."""
    case_directory = Path(io_root) / "two_hard_v50304"
    case_directory.mkdir(mode=0o700, parents=False, exist_ok=False)
    descriptor = os.open(io_root, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    directory = str(case_directory)
    receipts, stages, query_records = [], [], []
    try:
        originals = fixture("C")
        saved_originals = []
        for filename, raw in zip(("task.json", "dataset.json", "vocabulary.json"), originals):
            value, receipt = save_read_bytes(directory, filename, raw)
            saved_originals.append(value)
            receipts.append(receipt)
        stages.append("originals_saved_and_read_back")
        produced = produce_sparse_field_bytes(*saved_originals)
        candidate_bytes, receipt = save_read_bytes(directory, "candidate.json",
                                                    produced["candidate_bytes"])
        receipts.append(receipt)
        stages.append("produced_candidate_saved_and_read_back")
        actual = tuple(saved_originals) + (candidate_bytes,)
        reader = verify_sparse_field_bytes(*actual)
        stages.append("independent_reader_completed")
        context, load = prepare_sparse_field_bytes(*actual)
        stages.append("independent_prepare_completed")
        if reader["status"] != "accepted" or load["status"] != "accepted" or context is None:
            raise AssertionError("predeclared actual candidate must pass independent acceptance")
        for name, numerator, denominator in (("midpoint", 1, 2), ("quarter", 1, 4), ("right", 2, 1)):
            raw = query_bytes(context, numerator, denominator, kind="argmax")
            query, receipt = save_read_bytes(directory, name + ".query.json", raw)
            receipts.append(receipt)
            evaluated = query_sparse_field_bytes(context, query)
            result_bytes, receipt = save_read_bytes(directory, name + ".result.json",
                                                      evaluated["result_bytes"])
            receipts.append(receipt)
            result = json.loads(result_bytes)
            query_records.append({"name": name, "result": result, "execution": evaluated["execution"],
                                  "query_sha256": hashlib.sha256(query).hexdigest(),
                                  "result_sha256": hashlib.sha256(result_bytes).hexdigest()})
        stages.append("three_nontraining_queries_saved_and_read_back")
        return {
            "schema": "hepta.sparse-probability.saved-integration.v2",
            "case": "two_hard_v50304", "artifact_receipts": tuple(receipts),
            "completed_stages": tuple(stages),
            "producer_candidate_sha256": produced["candidate_sha256"],
            "candidate_readback_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
            "candidate": json.loads(candidate_bytes),
            "producer_neumann": produced["readout_report"],
            "producer_accounting": {key: produced[key] for key in
                                    ("codec_accounting", "vocabulary_codec_accounting", "numeric_accounting")},
            "reader_report": reader, "load_report": load, "queries": tuple(query_records),
            "separate_reader_and_prepare_checks_performed": 2,
            "one_prepared_context_reused_for_three_queries": True,
            "all_science_inputs_after_initial_fixture_are_disk_readbacks": True,
            "native_execution": False, "model_quality_experiment": False,
            "service_consumption_observed": False, "payment_observed": False, "economic_credit": 0}
    except BaseException as error:
        try:
            error.sparse_integration_progress = {
                "completed_stages": tuple(stages), "completed_artifact_receipts": tuple(receipts),
                "completed_queries": tuple(query_records), "scientific_retry_performed": False}
        except Exception:
            pass
        raise


class SparseSavedIntegrationTests(unittest.TestCase):
    def test_20_actual_saved_large_vocabulary_query(self):
        io_root = os.environ["PFT_SPARSE_INTEGRATION_OUTPUT_DIR"]
        record = run_actual_sparse_case(io_root)
        self.assertEqual(len(record["artifact_receipts"]), 10)
        self.assertTrue(all(item["full_byte_readback_equal"] for item in record["artifact_receipts"]))
        self.assertEqual(record["producer_candidate_sha256"], record["candidate_readback_sha256"])
        self.assertEqual(record["candidate"]["active_label_ids"], [2, 50000])
        self.assertEqual(record["candidate"]["vocabulary_size"], 50304)
        self.assertEqual(record["candidate"]["active_readout_numerators"],
                         [["5364031360", "417664"], ["417664", "5364031360"]])
        self.assertEqual(record["producer_neumann"]["completed_neumann_levels"], 17)
        self.assertEqual(record["producer_neumann"]["completed_dense_products"], 136)
        self.assertEqual(record["reader_report"]["status"], "accepted")
        self.assertEqual(record["load_report"]["status"], "accepted")
        midpoint, quarter, right = (item["result"] for item in record["queries"])
        self.assertEqual(midpoint["argmax"]["status"], "proved_tie")
        self.assertEqual(midpoint["argmax"]["proved_tie_token_ids"], [2, 50000])
        self.assertEqual(quarter["argmax"]["status"], "unique")
        self.assertEqual(quarter["argmax"]["unique_token_id"], 2)
        self.assertEqual(right["argmax"]["status"], "unique")
        self.assertEqual(right["argmax"]["unique_token_id"], 50000)
        self.assertTrue(all(item["result"]["scope"]["physical_time_zero_only"]
                            for item in record["queries"]))
        self.assertFalse(record["native_execution"])
        self.assertEqual(record["economic_credit"], 0)
