"""Exact integer checks on exposed rows and a finite family of linear scores."""
from pathlib import Path
import json

import sys

HERE = Path(__file__).resolve().parent
MARGIN = HERE.parent / "model_margin_edit"
sys.path.insert(0, str(MARGIN))
from repair import check, dump, evo, FAMILY, manifest, plan, sha
from panels import candidate as earlier, design, f, margin, logits

PAIRS = [(0, 1), (0, 2), (1, 2)]
MODES = ("history", "grammar", "joint")
SCALES = tuple(2 ** i for i in range(11))
DESIGN = "df2f684216c4a3d2b2d05c65b80fb453d034b7cd"


def examples():
    history = [(row["label"], row["features"]) for row in evo.EMPIRICAL["tasks"]]
    grammar = []
    for d in range(2):
        for y in range(3):
            for comment in design.SHIFTS:
                # A name never enters the vector. The task grammar is held fixed.
                cue = design.REGIONS[(y + d + design.SHIFTS.index(comment)) % 3]
                line = "" if comment == "absent" else "// " + " ".join([cue] * 6) + "\n"
                text = line + "fn () { " + " ".join([design.ACTIONS[d][y] + "();"] * 3) + " }\n"
                grammar.append((y, f.features(text)))
    check(len(history) == 25 and len(grammar) == 24, "panel sizes")
    return history, grammar


def bound(w):
    history, grammar = examples()
    norms = {pair: max(abs(x - z) for x, z in zip(w[pair[0]][:-1], w[pair[1]][:-1]))
             for pair in PAIRS}
    h = [margin(logits(w, x), y) for y, x in history]
    g = []
    for y, x in grammar:
        v = logits(w, x)
        g.append(min(v[y] - v[z] - norms[tuple(sorted((y, z)))] for z in range(3) if z != y))
    return dict(contrast_limits=list(norms.values()), history=min(h), grammar=min(g))


def fits(mode, bounds):
    check(mode in MODES, "study arm")
    return all(bounds[k] >= 1 for k in ("history", "grammar") if mode in (k, "joint"))


def signed_inputs(w, data):
    check(len(w) == 3 and all(len(r) == 257 for r in w) and not any(w[0]) and
          all(type(x) is int and abs(x) <= 32767 for r in w for x in r), "raw map")
    parent = data["models"]["parent"]
    old, mask = evo.decode_model(bytes.fromhex(parent["model"]), FAMILY)
    old_scores = [a + b for a, b in zip(old[:771], old[2313:3084])]
    diff = [[x - old_scores[257*y+j] for j, x in enumerate(r)] for y, r in enumerate(w)]
    check(not any(diff[0]), "update rank")
    ops = [evo.rank_two(0, diff)]
    values = evo.derive(old, mask, mask, ops)
    check(mask == 7 and old[771:] == values[771:], "frozen expert and router")
    check([a+b for a, b in zip(values[:771], values[2313:3084])] == sum(w, []), "map reconstruction")
    raw = evo.encode_model(FAMILY, values, mask)
    panels = [evo.EMPIRICAL["tasks"]] + manifest()[1]
    hits = plan.compare(values, mask, panels)
    prev = parent["correct"][2]
    best = max(prev, *(r[2] for r in data["controls"].values()))
    score = max(0, hits[2] - best) * 1000000 // 18
    return dict(model=raw.hex(), model_sha256=sha(raw), model_bytes=len(raw), ops=ops,
                artifact=evo.artifact(FAMILY, values, mask).hex(), previous=prev, strongest=best,
                correct=hits, current=hits[2], score=score, operations_bytes=1042,
                changed=sum(a != b for a, b in zip(old, values)))


def sparse(w):
    return [[[j, x] for j, x in enumerate(row) if x] for row in w]


def dense(weights):
    w = [[0] * 257 for _ in range(3)]
    for y, row in enumerate(weights):
        for j, x in row:
            check(type(j) is int and 0 <= j <= 256, "position")
            w[y][j] = x
    check(sparse(w) == weights, "sparse encoding")
    return w


def recover():
    r = json.loads((HERE / "solutions.json").read_bytes())
    check(r["source"] == sha((HERE / "search.py").read_bytes()) and
          r["maps"] == sha((HERE / "maps.py").read_bytes()) and
          r["design"] == sha((HERE / "DESIGN.md").read_bytes()), "input pins")
    old, _ = earlier()
    weights, models = {}, {}
    for mode in MODES:
        capture = r["arms"][mode]
        check(capture["status"] == "found", "no witness")
        w = dense(capture["rows"])
        b = bound(w)
        check(capture["checks"][-1] == [capture["selected_scale"], b] and fits(mode, b),
              "integer certificate")
        for i, (scale, result) in enumerate(capture["checks"]):
            check(scale == SCALES[i] and fits(mode, result) == (scale == capture["selected_scale"]),
                  "scaling schedule")
        models[mode] = signed_inputs(w, old)
        weights[mode] = w
    data = {k: old[k] for k in ("roots", "owner", "sha256", "controls")}
    data.update(models=dict(parent=old["models"]["parent"], joint=models["joint"]),
                eligible=["joint"] if models["joint"]["score"] else [])
    return data, models, weights
