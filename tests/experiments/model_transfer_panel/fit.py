"""Fit the frozen V5 panel and project the signed, pre-genesis development inputs."""
import json
from pathlib import Path
import struct
import sys

import design

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.append(str(HERE.parent / "model_window_retention"))
import plan
from plan import evo, fixture as f, check, sha
from contract_wire import H, canonical
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

FAMILY = bytes.fromhex(evo.context()["family"])
REPOSITORY = "controlled-source:operator-routes-v1"
DESIGN_COMMIT = "3bfd8ce2d8a29e4a5a991872df59cf40875c4075"
SOURCE = ("design.py", "DESIGN.md", "../model_window_retention/plan.py")
ZERO = [0] * 3855


def dump(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def manifest():
    key = Ed25519PrivateKey.from_private_bytes(H("DEV-ONLY-TASK-WINDOW-OWNER", struct.pack("<Q", 0)))
    owner = key.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    panels, windows = [], []
    used = {t["source_content_sha256"] for t in evo.EMPIRICAL["tasks"]}
    for domain in range(2):
        data = []
        for i, (s, y) in enumerate(design.training(domain)):
            b = s.encode("ascii")
            check(sha(b) not in used and design.literal(s) == y, "unique source and label")
            used.add(sha(b))
            data.append(dict(source_path=f"window-{domain}/task-{i:02}.rs", label=y,
                             content_sha256=sha(b), content_utf8_hex=b.hex()))
        rev = f.source_revision(REPOSITORY, data)
        panels.append(f.rows(FAMILY, REPOSITORY, rev, data))
        root = f.root(FAMILY, REPOSITORY, rev, data)
        windows.append(dict(activate_round=domain, source_revision=rev.hex(), tasks_root=root.hex(), tasks=data))
    blob = dict(schema=f.SCHEMA, feature_profile=f.FEATURE_PROFILE, owner=owner, owner_revision=1,
                source_repository=REPOSITORY, source_class="controlled-source", windows=windows)
    msg = H("native-model-task-windows-owner-v1", FAMILY, canonical(blob))
    sig = key.sign(msg)
    key.public_key().verify(sig, msg)
    blob["signature"] = sig.hex()
    return canonical(blob) + b"\n", panels


def controls():
    return {c["role"]: struct.unpack("<3855h", bytes.fromhex(c["coefficients_le_i16_hex"]))
            for c in evo.EMPIRICAL["controls"]}


def train(rows, warm=None):
    # Use a sparse correction but compare all cold fits with the original dense solver.
    w = [v.copy() for v in warm] if warm is not None else [[0] * 257 for _ in range(3)]
    n = 0
    for i in range(design.VISITS):
        row = rows[i % len(rows)]
        vector = [(j, x) for j, x in enumerate(row["features"]) if x]
        true = row["label"]
        chosen = max(range(3), key=lambda y: sum(x * w[y][j] for j, x in vector))
        if chosen != true:
            n += 1
            for j, x in vector:
                w[chosen][j] -= x
                w[true][j] += x
    result = [[x - z for x, z in zip(v, w[0])] for v in w], n
    if warm is None:
        check(result == plan.fit(rows, design.VISITS), "independent fit")
    return result


def make():
    for path, expected in plan.PIN.items():
        check(sha((ROOT / path).read_bytes()) == expected, path)
    raw, (a, b) = manifest()
    panels = [evo.EMPIRICAL["tasks"], a, b]
    ctrl = {k: plan.compare(v, 7, panels) for k, v in controls().items()}
    models = {}

    def report(name, ops, parent, corrections, fitted, panel):
        values = evo.derive(parent, 7, 7, ops) if ops else parent
        encoded = evo.encode_model(FAMILY, values, 7)
        check(list(evo.decode_model(encoded, FAMILY)[0]) == list(values), "encoding")
        check(list(values[3 * 771:4 * 771]) == sum(initial, []), "fixed expert")
        check([x + z for x, z in zip(values[:771], values[3 * 771:4 * 771])] == sum(fitted, []),
              "effective map")
        hits = plan.compare(values, 7, panels)
        prev = plan.compare(parent, 7, panels)[panel]
        best = max(prev, *(r[panel] for r in ctrl.values()))
        points = max(0, hits[panel] - best) * 1000000 // len(panels[panel])
        costs = sum(2 + 2 * len(op["factors"]) for op in ops)
        models[name] = dict(artifact=evo.artifact(FAMILY, values, 7).hex(), correct=hits,
                            visits=design.VISITS, corrections=corrections, operations_bytes=costs,
                            model_bytes=len(encoded), model_sha256=sha(encoded), encodable=bool(ops),
                            previous=prev, strongest=best, score=points, current=hits[panel],
                            model=encoded.hex(), ops=ops)
        return values

    initial, n = train(a)
    route = [0] * 260
    route[1] = route[259] = 1
    parent_ops = [dict(target=1, rank=1, factors=route), evo.rank_two(3, initial)]
    parent = report("parent", parent_ops, ZERO, n, initial, 1)
    masked = [dict(features=f.features(s), label=y)
              for d in (0, 1) for s, y in design.training(d, masked=True)]
    for name in design.ARMS:
        data = b if name == "new" else masked if name == "masked" else a + b
        fitted, corrections = train(data, initial if name == "continue" else None)
        delta = [[x - y for x, y in zip(row, old)] for row, old in zip(fitted, initial)]
        ops = [evo.rank_two(0, delta)] if any(sum(delta, [])) else []
        report(name, ops, parent, corrections, fitted, 2)
    meta = json.loads(raw)
    eligible = [name for name in design.ARMS if all(models[k]["encodable"] and models[k]["score"] > 0
                                                    for k in ("parent", name))]
    return dict(design=DESIGN_COMMIT, sources={k: sha((HERE / k).read_bytes()) for k in SOURCE},
                sha256=sha(raw), owner=meta["owner"], roots=[w["tasks_root"] for w in meta["windows"]],
                controls=ctrl, models=models, eligible=eligible, native_observations=None,
                historical_panel_first=True, additional_rows_used=0, production_activation=False)


def project(data):
    keys = ("model", "ops")
    return {**data, "models": {k: {field: x for field, x in v.items() if field not in keys}
                               for k, v in data["models"].items()}}


if __name__ == "__main__":
    print(dump(project(make())), end="")
