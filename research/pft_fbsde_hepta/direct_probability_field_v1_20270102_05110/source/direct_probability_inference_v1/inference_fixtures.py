"""Handwritten query packets; never call the producer to generate expected values."""
import copy
import json
from fractions import Fraction as F

from direct_probability_reader_v1.reader_fixtures import (
    fixture_objects, fixture_packet, encode_objects, encode_json, rat,
)
from .inference_types import QUERY_SCHEMA, PROFILE


def hand_packet(name):
    if name != "balanced":
        return fixture_packet(name)[0]
    dataset, task, candidate, unused = fixture_objects("collision")
    dataset["examples"][0]["weight"] = "1"
    dataset["examples"][1]["weight"] = "1"
    task["operation_id"] = "inference-balanced-hand"
    candidate["group_weights"] = ["2"]
    candidate["target_denominator"] = "2"
    candidate["target_numerators"] = [["1", "1"]]
    candidate["readout_numerators"] = [["128", "128"]]
    return encode_objects(dataset, task, candidate)


def query_object(context, x, query_id="hand-query", exp_bits=32, gate_bits=16):
    return {"schema": QUERY_SCHEMA, "numeric_profile": PROFILE, "query_id": query_id,
            "task_sha256": context.task_sha256, "dataset_sha256": context.dataset_sha256,
            "candidate_sha256": context.candidate_sha256, "encoder_sha256": context.encoder_sha256,
            "t": rat(F(0)), "x": [rat(value) for value in x],
            "precision": {"exp_bits": exp_bits, "gate_bits": gate_bits},
            "limits": {"input_bits": 128, "temporary_bits": 8192,
                       "work_units": 2000000, "document_bytes": 65536}}


def query_packet(context, x, **kwargs):
    return encode_json(query_object(context, x, **kwargs))


def decode_result(packet):
    return json.loads(packet["result_bytes"].decode("ascii"))


def read_rat(value):
    return F(int(value["n"]), int(value["d"]))


def probabilities(result):
    semantic = result["semantic"]
    denominator = int(semantic["probability_denominator"])
    return tuple(F(int(value), denominator) for value in semantic["probability_numerators"])


def bad_candidate_packet():
    dataset, task, candidate, unused = fixture_objects("two_states")
    candidate["encoder_sha256"] = "b" * 64
    return encode_objects(dataset, task, candidate)
