"""Represent a protected score margin with the same rank-two operation."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PREVIOUS = HERE.parent / "model_invariant_edit"
sys.path.insert(0, str(PREVIOUS))
from learn import check, dump, evo, FAMILY, sha, manifest, plan
from measure import frozen

SCALE = 5
BIAS = 1


def correction(s, b):
    check(type(s) is int and type(b) is int and min(s, b) > 0, "shape")
    original, w = frozen()
    result = [[s * n for n in row] for row in w]
    check(all(row[-1] == 0 for row in result), "original bias")
    result[0][-1] = b
    return original, result


def build():
    base, w = correction(SCALE, BIAS)
    parent = base["models"]["parent"]
    initial, mask = evo.decode_model(bytes.fromhex(parent["model"]), FAMILY)
    relative = [[v - z for v, z in zip(row, w[0])] for row in w]
    old = [a + b for a, b in zip(initial[:771], initial[2313:3084])]
    delta = [[v - old[257 * y + j] for j, v in enumerate(row)] for y, row in enumerate(relative)]
    check(not any(delta[0]), "zero reference row")
    ops = [evo.rank_two(0, delta)]
    child = evo.derive(initial, mask, mask, ops)
    check(initial[771:] == child[771:] and mask == 7, "non-base coefficients")
    check([a + b for a, b in zip(child[:771], child[2313:3084])] == sum(relative, []), "effective rows")
    raw = evo.encode_model(FAMILY, child, mask)
    check(evo.decode_model(raw, FAMILY) == (child, mask), "round trip")
    correct = plan.compare(child, mask, [evo.EMPIRICAL["tasks"]] + manifest()[1])
    prev = parent["correct"][2]
    best = max(prev, *(v[2] for v in base["controls"].values()))
    score = max(0, correct[2] - best) * 1000000 // 18
    candidate = dict(model=raw.hex(), model_sha256=sha(raw), model_bytes=len(raw), ops=ops,
                     artifact=evo.artifact(FAMILY, child, mask).hex(), previous=prev, strongest=best,
                     correct=correct, current=correct[2], score=score,
                     operations_bytes=sum(2 + 2 * len(op["factors"]) for op in ops))
    prior = evo.decode_model(bytes.fromhex(base["models"]["coordinate"]["model"]), FAMILY)[0]
    summary = dict(schema="paired-margin-v1", scale=SCALE, bias_coefficient=BIAS,
                   prior=sha((PREVIOUS / "update.json").read_bytes()), source=sha((HERE / "repair.py").read_bytes()),
                   design=sha((HERE / "DESIGN.md").read_bytes()), manifest=base["sha256"],
                   parent=parent["artifact"], changed_from_parent=sum(a != b for a, b in zip(initial, child)),
                   changed_from_coordinate=sum(a != b for a, b in zip(prior, child)),
                   child={k: v for k, v in candidate.items() if k not in ("model", "ops")},
                   third_panel_generated=False, production_activation=False)
    data = {k: base[k] for k in ("roots", "owner", "sha256", "controls")}
    data.update(models=dict(parent=parent, margin=candidate), eligible=["margin"] if score else [])
    return summary, data, w


if __name__ == "__main__":
    print(dump(build()[0]), end="")
