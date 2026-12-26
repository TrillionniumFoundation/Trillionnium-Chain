"""Deterministic signed-coordinate update from two development training windows."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PANEL = HERE.parent / "model_transfer_panel"
sys.path.insert(0, str(PANEL))
import fit
from extra import locked
from fit import FAMILY, check, controls, dump, evo, f, manifest, plan, sha


def drop_comment(s):
    leading, rest = s.split("\n", 1)
    check(leading.startswith("// ") and not rest.startswith("//"), "one leading comment")
    return rest


def inputs():
    raw, panels = manifest()
    windows = fit.json.loads(raw)["windows"]
    rows = []
    for d in range(2):
        for original, task in zip(panels[d], windows[d]["tasks"], strict=True):
            value = bytes.fromhex(task["content_utf8_hex"]).decode("ascii")
            check(original["features"] == f.features(value) and original["label"] == task["label"],
                  "source features")
            rows.append((d, original["label"], original["features"], f.features(drop_comment(value))))
    return rows


def estimate(rows):
    # Remove features that change with the comment in any training pair.
    # Among remaining coordinates retain only large, class-specific, stable signs.
    excluded = {j for _, _, x, z in rows for j in range(256) if x[j] != z[j]}
    vote = {j: set() for j in range(256) if j not in excluded}
    for d in (0, 1):
        for y in range(3):
            group = [z for domain, k, _, z in rows if (domain, k) == (d, y)]
            check(len(group) == 6, "balanced development groups")
            for j in vote:
                for sign in (-1, 1):
                    if all(sign * v[j] >= 2 for v in group):
                        vote[j].add((y, sign))
    w = [[0] * 257 for _ in range(3)]
    for j, values in vote.items():
        if len(values) == 1:
            (y, sign), = values
            w[y][j] = sign
    return w, sorted(excluded)


def build():
    frozen = locked()
    parent = frozen["models"]["parent"]
    previous, mask = evo.decode_model(bytes.fromhex(parent["model"]), FAMILY)
    check(mask == 7, "mask")
    base = list(previous[:771])
    expert = list(previous[2313:3084])
    check(not any(base) and not any(expert[:257]), "initial map")
    rows = inputs()
    w, omitted = estimate(rows)
    relative = [[w[y][i] - w[0][i] for i in range(257)] for y in range(3)]
    diff = [[relative[y][i] - expert[257 * y + i] for i in range(257)] for y in range(3)]
    check(not any(diff[0]), "rank-two representation")
    ops = [evo.rank_two(0, diff)]
    values = evo.derive(previous, mask, mask, ops)
    check(previous[771:] == values[771:], "router and experts")
    check([v + z for v, z in zip(values, expert)] == sum(relative, []), "effective logits")
    raw = evo.encode_model(FAMILY, values, mask)
    panels = [evo.EMPIRICAL["tasks"]] + manifest()[1]
    correct = plan.compare(values, mask, panels)
    prev = parent["correct"][-1]
    best = max(prev, *(r[-1] for r in frozen["controls"].values()))
    score = max(0, correct[-1] - best) * 1000000 // 18
    candidate = dict(model=raw.hex(), model_sha256=sha(raw), model_bytes=len(raw), ops=ops,
                     artifact=evo.artifact(FAMILY, values, mask).hex(), previous=prev, strongest=best,
                     correct=correct, current=correct[-1], score=score,
                     operations_bytes=sum(2 + len(op["factors"]) * 2 for op in ops))
    summary = dict(schema="paired-coordinate-v1", training=sha((PANEL / "training.json").read_bytes()),
                   source=sha((HERE / "learn.py").read_bytes()), manifest=frozen["sha256"],
                   design=sha((HERE / "DESIGN.md").read_bytes()), labeled_rows=len(rows),
                   feature_rows=2 * len(rows), removed=omitted, fit_weights=[
                       [[i, x] for i, x in enumerate(v) if x] for v in w],
                   parent=parent["artifact"], delta_words=sum(x != 0 for r in diff for x in r),
                   child={k: v for k, v in candidate.items() if k not in ("model", "ops")},
                   primary="coordinate", second_panel_generated=False, production_activation=False)
    data = {k: frozen[k] for k in ("roots", "owner", "sha256", "controls")}
    data.update(models=dict(parent=parent, coordinate=candidate), eligible=["coordinate"] if score else [])
    return summary, data, w


if __name__ == "__main__":
    print(dump(build()[0]), end="")
