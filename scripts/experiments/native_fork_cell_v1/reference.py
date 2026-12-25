"""Reconstruct the public ILM2 controls without the Rust artifact builder."""
from pathlib import Path
import hashlib
import json
import struct

BASE = Path(__file__).resolve().parents[3] / "config" / "pon"
INPUTS = {
    "model-evidence-v3": "d665b9aa8f48e0ac90055868e5716ec133f2546497c6fbb4128d6934dfcb5eb0",
    "model-family-integer-factor-v2": "4ab81531a4f319ee034cf18bf2f72d3a55f7bd2de27fbb04fc4d99148bf199d2",
    "model-composition-v6": "4671747c43c00fe49e223b17ab97c98c0595205a7510e0c9737fe676858d94b7",
}


def require(condition, why):
    if not condition:
        raise ValueError(why)


def load(name):
    raw = (BASE / (name + ".json")).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == INPUTS[name], name)
    return json.loads(raw)


def wire(tag, data):
    return hashlib.sha256(b"TRNM-PON1\0" + struct.pack("<H", len(tag)) + tag +
                          struct.pack("<I", len(data)) + data).digest()


def predict(weights, features):
    logits = [sum(a * b for a, b in zip(row, features, strict=True)) for row in weights]
    return logits.index(max(logits))


def train(tasks, start, visits):
    w = [[0] * 257 for _ in range(3)]
    for step in range(visits):
        task = tasks[(step + start) % len(tasks)]
        x, label = task["features"], task["label"]
        result = predict(w, x)
        for j, v in enumerate(x):
            w[result][j] -= v
            w[label][j] += v
    return [[v - zero for v, zero in zip(row, w[0], strict=True)] for row in w]


def reference():
    family = load("model-family-integer-factor-v2")
    family["native_admission_profile"] = load("model-composition-v6")["profile"]
    key = wire(b"family", json.dumps(family, separators=(",", ":"), sort_keys=True).encode())
    tasks = load("model-evidence-v3")["tasks"]
    require(len(tasks) == 25, "row count")
    result = []
    for rotation, visits in [(16, 10), (1, 25)]:
        a, b = train(tasks, 0, visits), train(tasks, rotation, visits)
        rows = [[x + y for x, y in zip(u, v, strict=True)] for u, v in zip(a, b, strict=True)]
        outputs = [predict(rows, task["features"]) for task in tasks]
        hits = sum(value == t["label"] for value, t in zip(outputs, tasks, strict=True))
        header = struct.pack("<4sH32s4H", b"ILM2", 2, key, 1024, 3, 257, 3)
        # Five 3 x 257 matrices. Base, router and experts 1 and 2 are all zero.
        zeros = bytes(2 * 2 * 3 * 257)
        artifact = header + zeros + struct.pack("<771h", *sum(rows, [])) + zeros
        require(len(artifact) == 7756, "serialized ILM2")
        result.append(dict(artifact=wire(b"integer-linear-model-artifact-v2", artifact).hex(),
                           predictions=outputs, public_row_hits=hits))
    return result


if __name__ == "__main__":
    print(json.dumps(reference()))
