"""Bounded comparison with the retained original NumPy producer; no model calls.

Usage: python replay_numeric.py --producer-scripts /exact/hepta/scripts
The imported producer package files must match the original SOURCE.json pins.
The script does not fetch code, fit routers, load models, or schedule work.
"""
import argparse
from copy import deepcopy
import hashlib
import importlib.metadata
import json
from pathlib import Path
import sys
import time


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--producer-scripts", required=True, type=Path)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[2]
    capture = root / "evidence/cell-circuit-funded-evaluation-20261123"
    sources = {row["path"]: row["sha256"] for row in json.loads((capture / "SOURCE.json").read_bytes())}
    names = ("__init__.py", "online_v4/__init__.py", "online_v4/circuit_contract.py",
             "online_v4/circuit_router.py", "online_v4/circuit_runtime.py",
             "online_v4/onpolicy_feedback.py", "circuit_receipts_v3.py", "data.py",
             "protocol_v3.py", "chat_protocol.py", "repo_execution.py")
    actual = {}
    for name in names:
        path = args.producer_scripts / "cell_experiments" / name
        actual[name] = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual[name] != sources[name]:
            raise ValueError("original producer source differs: " + name)
    sys.path.insert(0, str(root / "scripts"))
    import dev_circuit_evaluation as reader
    sys.path.insert(0, str(args.producer_scripts.resolve()))
    from cell_experiments.online_v4.circuit_router import FrozenRouter
    import numpy as np

    request = reader.read(capture / "evaluation/REQUEST.json")
    started, cpu = time.perf_counter(), time.process_time()
    observations = []
    prompts = ("later", "choose route 123: preserve_i while waiting!", "用户新消息 αβ １２３", " ")
    for dimensions in (8, 16, 32, 64):
        for scale in (1.0, 1e100, 1e-300, 1e-310):
            for seed in (0, 1, 2, 3):
                rng = np.random.default_rng(seed)
                router = deepcopy(request["parent"]["router"])
                router["plan"]["feature_dimensions"] = dimensions
                router["graphs"] = [dict(graph_id=f"g{i}", path=["source", "reader"], edges=[])
                                    for i in range(6)]
                router["weights"] = (rng.normal(size=(6, dimensions + 1)) * scale).tolist()
                frozen = FrozenRouter(router, reader.digest(router))
                for prompt in prompts:
                    graph, retained = frozen.route(dict(record_id="visible", task=dict(input=prompt)))
                    reader.circuit_router_from_rows(retained, router, prompt)
                    observations.append(dict(dimensions=dimensions, scale=scale, seed=seed,
                                             prompt_sha256=reader.sha(prompt.encode()),
                                             graph_id=graph.graph_id, scores=retained["scores"],
                                             features_digest=retained["features_digest"]))
    report = dict(schema="trnm-circuit-router-numeric-compatibility-v1", producer_revision=
                  "e088eb8cded407557b7b22abbe4f7fabe72ef4a4", producer_files=actual,
                  reader_sha256=hashlib.sha256((root / "scripts/dev_circuit_evaluation.py").read_bytes()).hexdigest(),
                  numpy=importlib.metadata.version("numpy"), python=sys.version.split()[0],
                  synthetic_numeric_cases=len(observations), accepted=len(observations),
                  wall_seconds=time.perf_counter()-started, cpu_seconds=time.process_time()-cpu,
                  observations=observations, model_calls=0, teacher_calls=0, training_steps=0,
                  scope="finite binary64 compatibility, not execution authenticity or model benefit",
                  scientific_qualification=False, production_activation=False)
    print(json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False))


if __name__ == "__main__":
    main()
