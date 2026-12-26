"""Exact paired classification counts on later controlled names."""
from collections import Counter
import hashlib
import re
import struct

from fit import HERE, FAMILY, check, controls, design, dump, evo, f, make, project, sha

TRAINING_COMMIT = "58e4b1a6fe8882129a95f7d69c60c78a81c387b3"
PINS = {
    "training.json": "4cb248d1b46824aaebd9a74610759971b2e712a6facd6632c7e88c5cf6ac315d",
    "fit.py": "6211c0f387acdecccc87f103ac1cb19ed7ff716612a37d19a65ffde9bbf2a7c0",
    "DESIGN.md": "c41558e392a3f5424d292470f78cb133eb1280d404b1b3b6f80c93fa75ffdf7d",
    "design.py": "eea1bda73aad1aede5657c8a908075add6129cce61ff0782cc5c3e3d068c1560",
}


def locked():
    for k, v in PINS.items():
        check(sha((HERE / k).read_bytes()) == v, "frozen input " + k)
    data = make()
    check(dump(project(data)).encode() == (HERE / "training.json").read_bytes(), "training")
    return data


def vector(text):
    # On this exact grammar, every token begins with a letter and fits the cap.
    tokens = re.findall("[a-z][a-z0-9_]*", text)
    check(4 <= len(tokens) <= 12, "controlled grammar")
    x = [0] * 256
    for t in tokens:
        raw = hashlib.sha256(t.encode()).digest()
        x[raw[0]] += 1 if raw[2] % 2 else -1
    x = [min(8, max(-8, n)) for n in x] + [8]
    check(x == f.features(text), "features")
    return tuple(x)


def classify(raw, xs):
    check(len(raw) == 7758 and raw[:6] == b"ILM3\x03\0" and raw[6:38] == FAMILY and
          struct.unpack("<4HBB", raw[38:48]) == (1024, 3, 257, 3, 7, 0), "V5 bytes")
    values = struct.unpack("<3855h", raw[48:])
    result = []
    for x in xs:
        nonzero = [(i, v) for i, v in enumerate(x) if v]

        def at(k, row):
            return sum(values[771 * k + 257 * row + i] * v for i, v in nonzero)

        expert = 2 + max(range(3), key=lambda y: at(1, y))
        result.append(max(range(3), key=lambda y: at(0, y) + at(expert, y)))
    check(evo.predictions(values, 7, xs) == result, "reference logits")
    return result


def later_data():
    train = [s for d in (0, 1) for m in (False, True) for s, _ in design.training(d, m)]
    rows = list(design.later(TRAINING_COMMIT))
    texts = [r[-1] for r in rows]

    def names(samples):
        return {re.search(r"fn (item_[a-f0-9]{20})\(", s).group(1) for s in samples}

    check(len(set(texts)) == len(rows) == 2304 and len(names(texts)) == 576, "extra counts")
    check(len(names(train)) == 36 and names(texts).isdisjoint(names(train)) and
          set(train).isdisjoint(texts), "split isolation")
    xs = [vector(s) for s in texts]
    seen = {vector(s) for s in train}
    count = Counter(xs)
    labels = [y for _, y, _, _, _ in rows]
    check([design.literal(t) for t in texts] == labels, "dictionary")
    return rows, xs, labels, dict(
        rows=len(rows), base_names=len(names(texts)), sha256=sha(dump(rows).encode()),
        unique_features=len(count), extra_repetitions=len(xs) - len(count),
        equal_feature_pairs=sum(n * (n - 1) // 2 for n in count.values()),
        fit_unique_features=len(seen), also_fit=sum(v in seen for v in xs),
        also_fit_distinct=len(seen & count.keys()), name_overlap=0, source_overlap=0)


def compare(predicted, parent, truth, indices):
    got = sum(predicted[i] == truth[i] for i in indices)
    win = sum(predicted[i] == truth[i] != parent[i] for i in indices)
    loss = sum(predicted[i] != truth[i] == parent[i] for i in indices)
    check(got - sum(parent[i] == truth[i] for i in indices) == win - loss, "paired identity")
    return [got, win, loss]


def outcome(predicted, parent, truth, rows):
    groups = {}
    for d, label in enumerate(("A", "B")):
        at = [i for i, row in enumerate(rows) if row[0] == d]
        shifts = {}
        for shift in design.SHIFTS:
            ix = [i for i in at if rows[i][3] == shift]
            check(len(ix) == 288, "domain / comment")
            by_class = []
            for y in range(3):
                iy = [i for i in ix if truth[i] == y]
                check(len(iy) == 96, "class")
                by_class.append(compare(predicted, parent, truth, iy))
            shifts[shift] = dict(all=compare(predicted, parent, truth, ix), by_class=by_class)
        changed = 0
        for i in at[::4]:
            check([r[3] for r in rows[i:i + 4]] == list(design.SHIFTS) and
                  len({r[:3] for r in rows[i:i + 4]}) == 1, "paired interventions")
            changed += len(set(predicted[i:i + 4])) > 1
        groups[label] = dict(all=compare(predicted, parent, truth, at), shifts=shifts,
                             any_comment_change=changed)
    return groups


def metrics(all_results, arm):
    target = all_results[arm]
    regressions = []
    for domain in ("A", "B"):
        for shift in design.SHIFTS:
            cell = target[domain]["shifts"][shift]
            for y, (_, win, loss) in enumerate(cell["by_class"]):
                if loss > win:
                    regressions.append([domain, shift, y, loss - win])
    gap = target["B"]["all"][0] - all_results["parent"]["B"]["all"][0]
    control_keys = [*controls(), "constant"]
    control_gap = {s: g["all"][0] - max(all_results[k]["B"]["shifts"][s]["all"][0]
                                       for k in control_keys)
                   for s, g in target["B"]["shifts"].items()}
    rule_gap = sum(target[d]["all"][0] - all_results["literal"][d]["all"][0] for d in ("A", "B"))
    return dict(regressions=regressions, B_net=gap, B_beats_control_by=control_gap,
                accuracy_conditions=not regressions and gap * 10 >= 1152 and min(control_gap.values()) > 0,
                difference_vs_rule=rule_gap, beats_rule=rule_gap > 0)


def compute(data):
    rows, xs, truth, split = later_data()
    pred = {k: classify(bytes.fromhex(v["model"]), xs) for k, v in data["models"].items()}
    for k, v in controls().items():
        pred[k] = classify(evo.encode_model(FAMILY, v, 7), xs)
    pred["constant"] = [0] * len(rows)
    pred["literal"] = [design.literal(r[-1]) for r in rows]
    results = {k: outcome(seq, pred["parent"], truth, rows) for k, seq in pred.items()}
    return dict(training_commit=TRAINING_COMMIT, panel=split, primary="masked",
                columns=["correct", "wins_vs_parent", "losses_vs_parent"],
                counts=results, candidate_metrics={k: metrics(results, k) for k in design.ARMS},
                predictions={k: sha(bytes(seq)) for k, seq in pred.items()},
                native_confirmations_checked=False, production_activation=False)


if __name__ == "__main__":
    print(dump(compute(locked())), end="")
