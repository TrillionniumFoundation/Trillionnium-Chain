"""Rebuild retained public artifacts and observations in an isolated import path."""
from collections import defaultdict
from hashlib import sha512
import json
from pathlib import Path
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
X = HERE.parent
sys.path.insert(0, str(X/"model_joint_constraints"))
from maps import recover, examples, FAMILY, evo, check, sha, manifest
from panels import candidate, design, f
from measure import frozen, extra, all_names, UPDATE
from observe import pair
from verify import readback


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":")).encode("ascii")


def tasks():
    history, base = examples()
    templates = []
    for d in range(2):
        for y in range(3):
            for shift in design.SHIFTS:
                text = design.source(UPDATE, "extra", d, y, 0, shift)
                fixed = re.sub(r"item_[a-f0-9]{20}", "", text)
                terms = [f.features(t) for t in re.findall("[a-z][a-z0-9_]*", fixed)]
                raw = [sum(z[i] for z in terms) for i in range(256)]
                check((y, [max(-8, min(8, a)) for a in raw]+[8]) == base[len(templates)], "template")
                templates.append([y, raw])
    return history, templates


def generated(templates):
    for label, row in templates:
        x = [max(-8, min(8, a)) for a in row]+[8]
        for i, a in enumerate(row):
            for sign in (-1, 1):
                x[i] = max(-8, min(8, a+sign))
                yield label, x
            x[i] = max(-8, min(8, a))


def measure(weights, tasks):
    sparse = [[(i, x) for i, x in enumerate(row) if x] for row in weights]
    out, gaps, raw = [], [], bytearray()
    for y, x in tasks:
        logits = [sum(x[i]*w for i, w in row) for row in sparse]
        voted = max(range(3), key=logits.__getitem__)
        gap = logits[y]-max(v for j, v in enumerate(logits) if j != y)
        raw.extend(struct.pack("<Bq", voted, gap))
        gaps.append(gap)
        out.append(y == voted)
    return [len(out), sum(out), sum(g > 0 for g in gaps), min(gaps), sha(raw)]


def panel(model, history, templates, windows):
    raw = bytes.fromhex(model["model"])
    vals, mask = evo.decode_model(raw, FAMILY)
    check(len(raw) == 7758 and sha(raw) == model["model_sha256"] and mask == 7 and
          evo.artifact(FAMILY, vals, mask).hex() == model["artifact"], "ILM3 identity")
    check([(j, x) for j, x in enumerate(vals[771:1542]) if x] == [(513, 1)], "constant router")
    weights = [[vals[257*y+j]+vals[2313+257*y+j] for j in range(257)] for y in range(3)]
    old = measure(weights, history)
    names = measure(weights, generated(templates))
    ext = all_names(weights)
    check(names[1] == sum(t[5][t[1]] for t in ext) and names[3] == min(t[4] for t in ext), "name panel")
    rows = [evo.EMPIRICAL["tasks"]]+windows
    pred = [evo.predictions(vals, mask, [r["features"] for r in batch]) for batch in rows]
    hits = [sum(p == r["label"] for p, r in zip(ps, batch, strict=True))
            for ps, batch in zip(pred, rows, strict=True)]
    check(hits == model["correct"] and hits[0] == old[1], "task panels")
    return dict(predictions=pred, correct=hits, grade=[old, names])


def screen():
    data, controls, _ = recover()
    plans = [extra.locked(), frozen()[0], candidate()[0], data]
    raw, windows = manifest()
    check(len(raw) == 13492 and sha(raw) == data["sha256"], "signed windows")
    studies = ("transfer_panel", "invariant_edit", "margin_edit", "joint_constraints")
    payloads, models = {}, {}
    records = defaultdict(list)
    for i, plan in enumerate(plans):
        check(all(plan[k] == data[k] for k in ("roots", "owner", "sha256")), "same task owner")
        path = X/("model_"+studies[i])/"observations"
        n = (pair if i else readback)(plan, path)["trials"]
        for j in range(n):
            trace = (path/f"trial-{j}.json").read_bytes()
            d = json.loads(trace)
            name = d["strategy"]
            records[name].append([studies[i], j, d["producer"], sha(trace)])
            for k, item in zip(("parent", name), d["rounds"], strict=True):
                model = plan["models"][k]
                check(model == models.setdefault(k, model), "one model per arm")
                observed = d["genesis"], d["network"], item
                check(payloads.setdefault(k, observed) == observed, "one record per arm")
    check(sum(map(len, records.values())) == 14 and len(records) == 7 and
          all({z[2] for z in r} == {"legacy", "authenticated_v1"} for r in records.values()), "pairing")
    check(models["continue"]["model"] == models["replay"]["model"] and
          payloads["continue"] == payloads["replay"], "two recipes, one child")
    for field in ("release", "artifact", "candidate", "transaction", "end_tip"):
        check(len({v[2][field] for v in payloads.values()}) == 7, field)
    for mode in ("history", "grammar"):
        models[mode] = controls[mode]
    history, templates = tasks()
    unique, matrix, anchors, rows = {}, {}, {}, {}
    eligible = {189: [], 190: []}
    for name, model in models.items():
        digest = model["model_sha256"]
        identity = "replay" if name == "continue" else name
        check(unique.setdefault(identity, model["model"]) == model["model"], "model bytes")
        p = panel(model, history, templates, windows)
        rows[identity] = p
        g = p["grade"]
        quality = g[0][3] >= 1 and g[1][3] >= 1 and p["correct"][1:] == [18, 18]
        entry = dict(identity=identity, digest=digest, artifact=model["artifact"], quality=quality,
                     correct=p["correct"], grade=g, score=model["score"], receipts=records.get(name, []))
        matrix[name] = entry
        if name not in payloads:
            entry["role"] = "arithmetic"
            continue
        genesis, network, item = payloads[name]
        n = 1 if name == "parent" else 2
        obs = item["observations"]
        entry.update(role="child" if n == 2 else "baseline", release=item["release"], parent=item["parent"],
                     observed=obs[-1][1], candidate=item["candidate"], tx=item["transaction"])
        if n == 2:
            check(item["parent"] == payloads["parent"][2]["release"], "parent")
            for o in obs[1:]:
                if quality and o[-1] and item["closure"][-2] and item["evidence"][4] > 0:
                    eligible[o[0]].append(identity)
        anchors[name] = dict(n=n, name=name, family=FAMILY.hex(), genesis=genesis, network=network,
                            parent=item["parent"], release=item["release"], artifact=item["artifact"],
                            candidate=item["candidate"], tx=item["transaction"], observed=obs[2][1],
                            owner=data["owner"], windows=data["sha256"], roots=data["roots"],
                            observation=sha512(compact(item)).hexdigest(), grade=g,
                            evaluation=sha512(compact(item["evidence"])).hexdigest(), digest=digest)
    check(len(set(unique.values())) == len(unique) == 9, "distinct images")
    check(eligible == {189: [], 190: ["joint"]}, "observed and qualified")
    return dict(matrix=matrix, eligible=eligible, models=unique, manifest=raw.hex(), templates=templates,
                panels=rows, anchors=[anchors["parent"], anchors[eligible[190][0]]])


if __name__ == "__main__":
    kit = screen()
    print(compact(kit if sys.argv[1:] == ["--kit"] else kit["matrix"]).decode())
