"""Rebuild the published window rows and compare equal-visit integer updates."""
import hashlib
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PUBLIC = ROOT / "formal/pon-nakamoto-v1"
sys.path.insert(0, str(PUBLIC))
import model_evolution_oracle as evo
import model_task_windows_oracle as fixture

PIN = {
    "config/pon/model-evidence-v3.json": "d665b9aa8f48e0ac90055868e5716ec133f2546497c6fbb4128d6934dfcb5eb0",
    "formal/pon-nakamoto-v1/model_evolution_oracle.py":
        "b0ae2c08ab1bf51b3b00879aed4929fbf8906fe8315a4e70f7344dfe37d2f5c8",
    "formal/pon-nakamoto-v1/model_task_windows_oracle.py":
        "54fd6c2e6b26d5f14d56fae25d14e394f23fe69f5252cc954c0098fd68546816",
    "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.json":
        "9fa725df386ee99dfe9292afc10502a038f665204cb8bf6d6fd137a5fe2f0194",
    "formal/pon-nakamoto-v1/vectors/model-task-windows-v1.manifest.json":
        "a96d431758900ac703c92d2035a853ac5df9269b2d91a926e2e57be7049e039a"
}
ARMS = ("new72", "both72", "all185")


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fit(rows, visits):
    """Same multiclass rule as the public fixture, with an explicit visit budget."""
    weights = [[0] * 257 for _ in range(3)]
    count = 0
    for i in range(visits):
        t = rows[i % len(rows)]
        scores = [sum(a * b for a, b in zip(row, t["features"])) for row in weights]
        winner = max(range(3), key=scores.__getitem__)
        if winner != t["label"]:
            count += 1
            for k, x in enumerate(t["features"]):
                weights[winner][k] -= x
                weights[t["label"]][k] += x
    return [[a - b for a, b in zip(row, weights[0])] for row in weights], count


def compare(values, mask, panels):
    result = []
    for panel in panels:
        pred = evo.predictions(values, mask, [t["features"] for t in panel])
        result.append(sum(y == t["label"] for y, t in zip(pred, panel)))
    return result


def make():
    for name, value in PIN.items():
        check(sha((ROOT / name).read_bytes()) == value, "source " + name)
    raw, oracle = fixture.generate()
    check(raw == (PUBLIC / "vectors/model-task-windows-v1.manifest.json").read_bytes(), "manifest")
    check(oracle == json.loads((PUBLIC / "vectors/model-task-windows-v1.json").read_text()), "oracle")
    v = evo.vector()
    check(v == json.loads((PUBLIC / "vectors/model-evolution-v5.json").read_text()), "default vector")
    family = bytes.fromhex(oracle["family"])
    panels = [evo.EMPIRICAL["tasks"]] + [entry["rows"] for entry in oracle["windows"]]
    controls = {c["role"]: compare(struct.unpack("<3855h", bytes.fromhex(c["coefficients_le_i16_hex"])),
                                   7, panels) for c in evo.EMPIRICAL["controls"]}
    for key in ("first", "second", "neutral"):
        values, mask = evo.decode_model(bytes.fromhex(v[key]["model"]), family)
        controls["historical_" + key] = compare(values, mask, panels)
    h, old, new = panels
    rows, changes = fit(old, 72)
    check(rows == oracle["windows"][0]["trained"], "first public weights")
    router = [0] * 260
    router[1] = router[259] = 1
    ops = [dict(target=1, rank=1, factors=router), evo.rank_two(3, rows)]
    initial = [0] * 3855
    parent = evo.derive(initial, 7, 7, ops)
    models = {}

    def add(name, visits, count, values, operations):
        models[name] = dict(visits=visits, corrections=count, ops=operations,
                            model=evo.encode_model(family, values, 7).hex(),
                            artifact=evo.artifact(family, values, 7).hex(),
                            correct=compare(values, 7, panels))

    add("old72", 72, changes, parent, ops)
    for name, training, visits in (("new72", new, 72), ("both72", old + new, 72),
                                   ("all72", h + old + new, 72), ("all185", h + old + new, 185)):
        fitted, changes = fit(training, visits)
        if name == "new72":
            check(fitted == oracle["windows"][1]["trained"], "second public weights")
        delta = [[a - b for a, b in zip(f, p)] for f, p in zip(fitted, rows)]
        operations = [evo.rank_two(0, delta)]
        child = evo.derive(parent, 7, 7, operations)
        add(name, visits, changes, child, operations)
    return dict(owner=oracle["owner"], sha256=oracle["sha256"], controls=controls,
                roots=[win["tasks_root"] for win in json.loads(raw)["windows"]], models=models)


if __name__ == "__main__":
    p = make()
    print(p["controls"])
    for label, value in p["models"].items():
        print(label, value["correct"], value["corrections"])
