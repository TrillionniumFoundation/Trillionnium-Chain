"""Predeclared original-byte fixtures and one real query save/readback helper."""
import hashlib
import json
import os
from fractions import Fraction as F
from pathlib import Path
from direct_probability_inference_v1.inference_load import prepare_field_bytes
from .alltime_types import QUERY_SCHEMA, PROFILE

FIXTURE_DIRECTORY = Path(__file__).parent / "testdata"


def read_fixture_bytes(name):
    raw = (FIXTURE_DIRECTORY / name).read_bytes()
    return raw, {"name": name, "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                 "actual_read": True}


def load_case(name):
    reads = tuple(read_fixture_bytes(name + "." + suffix + ".json") for suffix in ("task", "dataset", "candidate"))
    originals = tuple(raw for raw, _ in reads)
    context, report = prepare_field_bytes(*originals)
    if context is None:
        raise AssertionError("predeclared field not accepted")
    return context, report, tuple(entry for _, entry in reads)


def rat(value):
    v = F(value)
    return {"n": str(v.numerator), "d": str(v.denominator)}


def query_object(context, moment=F(0), inputs=(F(0),), coupling=None, query_id="fixed-alltime"):
    h = coupling if coupling is not None else tuple(
        tuple(F(0) for _ in range(context.vocabulary)) for _ in range(context.dimension))
    return {"schema": QUERY_SCHEMA, "numeric_profile": PROFILE, "query_id": query_id,
            "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
            "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
            "t": rat(moment), "x": [rat(v) for v in inputs],
            "coupling": [[rat(v) for v in row] for row in h],
            "precision": {"exp_bits": 32, "gate_bits": 32},
            "limits": {"input_bits": 64, "temporary_bits": 65536,
                       "work_units": 2000000, "document_bytes": 262144}}


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode("ascii")


def fraction(obj):
    return F(int(obj["n"]), int(obj["d"]))


def save_query_pair(label, query_bytes, result_bytes):
    directory = Path(os.environ["PFT_ALLTIME_ACTUAL_OUTPUT"])
    entries, actuals = [], []
    for suffix, raw in (("query", query_bytes), ("result", result_bytes)):
        name = label + "." + suffix + ".json"
        path = directory / name
        with path.open("xb") as stream:
            if stream.write(raw) != len(raw):
                raise OSError("short original query write")
            stream.flush()
            os.fsync(stream.fileno())
        actual = path.read_bytes()
        if actual != raw:
            raise AssertionError("actual saved query bytes changed")
        entries.append({"name": name, "bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest(),
                        "create_only": True, "flushed": True, "fsync": True, "actual_readback": True})
        actuals.append(actual)
    return tuple(actuals), tuple(entries)
