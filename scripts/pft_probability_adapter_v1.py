"""Pinned real probability producer adapter. Receipts observe API calls, not execution authority."""
import builtins
from pathlib import Path
import platform
import sys
import threading
import time
import types

from pft_probability_types_v1 import (
    PROFILE, BASE_SCHEMA, BASE_FAMILY, BASE_PROFILE, PRODUCER_SCHEMA,
    ContractError, digest, read_bounded, require, sha,
)

_LOCK = threading.RLock()


class ExecutionError(ContractError):
    def __init__(self, error, receipt):
        super().__init__("PRODUCER_EXECUTION_FAILED",
                         {"exception_type": type(error).__name__, "message": str(error)[:2048]})
        self.receipt = receipt


class OperationLedger:
    def __init__(self):
        self.events = []
        self.started_wall, self.started_cpu = time.perf_counter_ns(), time.process_time_ns()
        self.runtime = {"python": platform.python_version(), "implementation": platform.python_implementation(),
                        "numpy": "not-loaded-by-this-adapter", "scipy": "not-loaded-by-this-adapter"}

    def call(self, operation, function, *args, metadata=None):
        event = {"sequence": len(self.events) + 1, "operation": operation,
                 "status": "entered", "metadata": metadata or {}}
        self.events.append(event)
        wall, cpu = time.perf_counter_ns(), time.process_time_ns()
        try:
            value = function(*args)
        except BaseException as error:
            event.update(status="raised", exception_type=type(error).__name__, message=str(error)[:2048])
            raise
        else:
            event["status"] = "returned"
            return value
        finally:
            event["inclusive_wall_ns"] = time.perf_counter_ns() - wall
            event["inclusive_cpu_ns"] = time.process_time_ns() - cpu

    def receipt(self):
        return {"scope": "in-process-top-level-API-observations-including-nested-cost",
                "events": list(self.events), "attempted_calls": len(self.events),
                "returned_calls": sum(x["status"] == "returned" for x in self.events),
                "raised_calls": sum(x["status"] == "raised" for x in self.events),
                "elapsed_wall_ns_before_final_serialization": time.perf_counter_ns() - self.started_wall,
                "elapsed_cpu_ns_before_final_serialization": time.process_time_ns() - self.started_cpu,
                "runtime": dict(self.runtime),
                "physical_execution_authenticated": False, "billable_work_claim": False}


def load_source(path, expected, base=None):
    require(path is not None, "EXPLICIT_PRODUCER_MODULE_REQUIRED")
    source = read_bounded(path)
    require(sha(source) == digest(expected), "PRODUCER_CODE_PIN")
    name = "_pft_probability_pinned_" + expected
    module = types.ModuleType(name)
    module.__file__ = str(Path(path).resolve())
    if base is not None:
        original_import = builtins.__import__

        def pinned_import(target, globals=None, locals=None, fromlist=(), level=0):
            if target == "gaussian_decoupling_field" and level == 0:
                return base
            return original_import(target, globals, locals, fromlist, level)
        module.__dict__["__builtins__"] = dict(vars(builtins), __import__=pinned_import)
    with _LOCK:
        require(name not in sys.modules, "PRELOADED_PRODUCER_MODULE")
        sys.modules[name] = module
        previous = sys.dont_write_bytecode
        try:
            sys.dont_write_bytecode = True
            exec(compile(source, module.__file__, "exec"), module.__dict__)
        except ImportError as error:
            raise ContractError("PRODUCER_DEPENDENCY_MISSING",
                                {"exception_type": type(error).__name__, "message": str(error)[:2048]}) from error
        finally:
            sys.dont_write_bytecode = previous
            sys.modules.pop(name, None)
    return module


def load_producers(base_path, probability_path, ledger):
    base = ledger.call("load_base_source", load_source, base_path, PROFILE["base_code_sha256"])
    require((getattr(base, "SCHEMA", None), getattr(base, "FAMILY", None),
             getattr(base, "NUMERIC_PROFILE", None)) == (BASE_SCHEMA, BASE_FAMILY, BASE_PROFILE),
            "BASE_PRODUCER_PROFILE")
    require(callable(getattr(base, "GaussianField", None)), "BASE_PRODUCER_API")
    ledger.runtime["numpy"] = str(getattr(base.np, "__version__", "version-unavailable"))
    ledger.runtime["scipy"] = str(getattr(sys.modules.get("scipy"), "__version__", "version-unavailable"))
    producer = ledger.call("load_probability_source", load_source, probability_path,
                           PROFILE["probability_code_sha256"], base)
    require((getattr(producer, "SCHEMA", None), getattr(producer, "NUMERIC_PROFILE", None)) ==
            (PRODUCER_SCHEMA, PROFILE["producer_profile"]), "PROBABILITY_PRODUCER_PROFILE")
    for name in ("ProbabilityCounts", "responsibility_counts", "merge_counts", "update_from_counts",
                 "probability_outputs", "exact_coefficient_retention_bound"):
        require(callable(getattr(producer, name, None)), "PROBABILITY_PRODUCER_API", {"missing": name})
    return base, producer


def packet_record(packet, manifest):
    return {"parent_internal_sha256": packet.parent_sha256,
            "dataset_sha256": manifest["bindings"]["dataset"],
            "partition_sha256": manifest["bindings"]["partition"],
            "sample_rows": packet.sample_rows, "total_weight": packet.total_weight,
            "values": packet.values.tolist()}


def produce(manifest, ctx, base_path, probability_path):
    ledger = OperationLedger()
    try:
        base, producer = load_producers(base_path, probability_path, ledger)
        field = ledger.call("GaussianField.from_dict", base.GaussianField.from_dict, ctx["base"])
        require(sha(field.to_json().encode()) == ctx["parent_internal_sha256"], "INTERNAL_PARENT_NORMALIZATION")
        shard_records, merge_report, global_record, update_report = [], None, None, None
        if manifest["task_kind"] == "FieldUpdate":
            packets = []
            for shard in ctx["shards"]:
                rows = [ctx["row_by_id"][sample] for sample in shard["ordered_sample_ids"]]
                packet, report = ledger.call("responsibility_counts", producer.responsibility_counts,
                    field, [row["x"] for row in rows], [row["label"] for row in rows],
                    [row["weight"] for row in rows],
                    metadata={"shard_id": shard["shard_id"], "rows": len(rows), "fit_time": 0.0})
                packets.append(packet)
                record = packet_record(packet, manifest)
                record.update(shard_id=shard["shard_id"],
                    ordered_row_contents_sha256=shard["ordered_row_contents_sha256"], report=report)
                shard_records.append(record)
            merged, merge_report = ledger.call("merge_counts", producer.merge_counts, packets,
                                               metadata={"shards": len(packets), "local_normalization": False})
            global_record = packet_record(merged, manifest)
            field, update_report = ledger.call("update_from_counts", producer.update_from_counts,
                field, merged, manifest["retention"], metadata={"updates": 1, "uses_global_raw_counts": True})
        raw = ledger.call("probability_outputs", producer.probability_outputs, field,
                          ctx["query"]["t"], ctx["query"]["x"],
                          metadata={"query_rows": len(ctx["query"]["x"]), "computes_z": True})
        values = {"probabilities": raw["probabilities"].tolist()}
        if manifest["output_semantics"] == "raw_probability_u_and_z_at_t_x":
            values["probability_z"] = raw["probability_z"].tolist()
        result = {"field": dict(ctx["wrapper"], base_field=field.to_dict()),
                  "per_shard_counts": shard_records, "global_counts": global_record,
                  "merge_report": merge_report, "update_report": update_report,
                  "point_values": values, "point_diagnostics": raw["diagnostics"],
                  "producer_operation_receipt": ledger.receipt()}
        return result
    except BaseException as error:
        raise ExecutionError(error, ledger.receipt()) from error
