"""Five-panel independent score and statistical audit. Never creates an admission or new source."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import subprocess

import public_transfer_data as data
import public_transfer_math as stats
import public_readback as previous
from public_transfer_math import Q, require


HERE = Path(__file__).resolve().parent
PLAN = "66b1372bff0406b0d5b7ff6dba5133827f469c9e"
PROTOCOL = "8004cd4b19fd8849c2b5f0b7de8079655f322ff799ba75d5717decb164d6c60f"
MODELS = ("source", "soft", "span")


def moments(rows):
    import numpy as np
    x = np.array([r for r, _ in rows], dtype=np.int64)
    labels = np.array([y for _, y in rows], dtype=np.int64)
    require(0 < len(rows) < 65536 and x.shape == (len(rows), 65) and np.isin(x, [0,1]).all()
            and np.isin(labels, [0,1]).all() and (x[:,64] == 1).all(), "binary task")
    return x.T@x, x.T@np.column_stack((1-labels, labels))


def fit(original, transfer, freeze):
    import numpy as np
    old, target = moments(original)
    new, labels = moments(transfer)
    eye = np.eye(65, dtype=np.int64)
    parent = stats.solve((old+4*eye).tolist(), (target*Q).tolist())
    require([data.commit(parent)] == freeze["head_commitments"]["pooled"], "source digest")
    protected = old+64*eye
    system = protected+16*new
    # The two integer products here are bounded by 65*65599*8Q + 16*65535*Q.
    rhs = protected@np.asarray(parent, dtype=np.int64).T + (16*Q)*labels
    soft = stats.solve(system.tolist(), rhs.tolist())
    floating = np.rint(np.linalg.solve(system.astype(float), rhs.astype(float))).T.astype(int).tolist()
    require(soft == floating, "rounding disagreement")
    pivots = stats.basis(old.tolist())
    require(all(not any(stats.reduce_row(x, pivots)) for x in {r for r,_ in original}),
            "nonzero original residual")
    return parent, soft, pivots


def native(binary, head, features):
    answer = []
    for i in range(0, len(features), 2048):
        packet = dict(encoder=data.commit(["binary-visible-actions", 1]), rows=head,
                      features=[[v*Q for v in x[:-1]] for x in features[i:i+2048]])
        child = subprocess.run([binary], input=data.canonical(packet), capture_output=True, timeout=90)
        require(child.returncode == 0 and not child.stderr, "Rust score failure")
        answer.extend(json.loads(child.stdout)["logits"])
    return answer


def decision(logits):
    return -1 if logits[0] == logits[1] else int(logits[1] > logits[0])


def metrics(scores, y):
    count = len(scores)
    require(count > 0 and all(t in (0, 1) for t in y), "binary outcomes required")
    residuals = [min(Q, max(0, s[1]))-Q*t for s,t in zip(scores, y, strict=True)]
    predicted = [decision(s) for s in scores]
    return (F(sum(e*e for e in residuals), count*Q*Q),
            F(sum(a == b for a,b in zip(predicted, y, strict=True)), count), F(predicted.count(-1), count))


def reconstruct(panels, parent, soft, basis, binary):
    vectors = [x for tasks in panels.values() for steps in tasks.values() for x, _ in steps]
    route = {x: any(stats.reduce_row(x, basis)) for x in set(vectors)}
    for head in (parent, soft):
        actual = native(binary, head, vectors)
        require(len(actual) == len(vectors), "score coverage")
        for x, scores in zip(vectors, actual, strict=True):
            require(scores == [sum(a*b for a, b in zip(x, w, strict=True)) for w in head], "Q24 drift")
    result, details = {}, {}
    for name, tasks in panels.items():
        record = {m: [] for m in MODELS}
        count = {m: dict(changed_actions=0, changed_scores=0) for m in MODELS}
        rows = outside = 0
        for steps in tasks.values():
            vec, target = zip(*steps, strict=True)
            rows += len(vec)
            outside += sum(route[x] for x in vec)
            predictions = {m: [tuple(sum(v for bit,v in zip(x, a, strict=True) if bit)
                                 for a in head) for x in vec] for m,head in (("source", parent), ("soft", soft))}
            predictions["span"] = [predictions["soft" if route[x] else "source"][j] for j,x in enumerate(vec)]
            for model, trial in predictions.items():
                for a, b in zip(trial, predictions["source"], strict=True):
                    count[model]["changed_actions"] += int(decision(a) != decision(b))
                    count[model]["changed_scores"] += int(a != b)
                record[model].append(metrics(trial, target))
        count["span"]["soft_routes"] = outside
        result[name] = record
        details[name] = dict(counts=count, rows=rows, tasks=len(tasks))
    return result, details, dict(rank=len(basis), original_parent_verified=True,
        soft_integer_matches_float=True, native_q24_matches=4*len(vectors), decision_rows=len(vectors),
        whole_design_preserved_by_span=True)


def means(rows):
    return tuple(sum(col)/len(rows) for col in zip(*rows, strict=True))


def close(actual, expected):
    require(abs(float(actual)-expected) <= 2e-12, "historical metric disagreement")


def reproduce(records, details, upstream, capacity):
    import numpy as np
    rng = np.random.default_rng(24122673)
    draws, result = {}, {}
    for name, models in records.items():
        items = details[name]
        n = items["tasks"]
        expected = upstream["summary"][name]
        require(n == expected["tasks"] and items["rows"] == expected["rows"], "panel size")
        # Reproduce the old code's accidental shared index matrix for equal-sized panels.
        draw = draws.setdefault(n, rng.integers(0, n, (4000, n)))
        prior = models["source"]
        current = dict(tasks=n, rows=items["rows"], models={})
        for model in MODELS:
            rows, known = models[model], expected["scores"][model]
            shifts = [(a[0]-b[0], b[1]-a[1]) for a,b in zip(prior, rows, strict=True)]
            scores = dict(zip(("brier", "hit", "tie"), map(float, means(rows)), strict=True))
            for key, value in scores.items():
                close(value, known[key])
            require(all(value == known[key] for key, value in items["counts"][model].items()),
                    "changed branch or action")
            evidence = dict(**scores, **items["counts"][model])
            if model != "source":
                old = name in data.SOURCE
                for j, metric in enumerate(("brier", "hit")):
                    gains = [row[j] for row in shifts]
                    fields = stats.diagnostic(gains, -5000 if old else 0, capacity)
                    delta = np.asarray([float(g) for g in gains])*(-1 if j == 0 else 1)
                    ci = np.quantile(delta[draw].mean(axis=1), [.025,.975]).tolist()
                    close(delta.mean(), known[metric+"_delta"]["mean"])
                    for a,b in zip(ci, known[metric+"_delta"]["ci"], strict=True):
                        close(a,b)
                    evidence[metric+"_gain"] = dict(fields, upstream_delta_ci=ci)
                upper = evidence["brier_gain"]["upstream_delta_ci"][1]
                hit_gain = sum(x[1] for x in shifts)/n
                passed = upper <= .005 and hit_gain >= -F(1,200) if old else upper < 0 and hit_gain >= 0
                require(passed == known["passed"], "descriptive rule drift")
                evidence["upstream_passed"] = passed
            current["models"][model] = evidence
        result[name] = current
    return result


def pooled(records, model):
    original = [x for name in data.SOURCE for x in records[name][model]]
    repeated = [records[name][model] for name in data.AGENTS]
    # Telecom arrays share checked identical sorted task keys. Average each triple once.
    telecom = [means(triple) for triple in zip(*repeated, strict=True)]
    return {name: dict(weight_count=len(items), brier=float(means(items)[0]), hit=float(means(items)[1]))
            for name, items in (("old", original), ("telecom", telecom), ("equal_task", original+telecom),
                                ("wrong_repeated_weight", original+sum(repeated, [])))}


def joint(panels, model, capacity):
    by_name = {name: panel["models"][model] for name, panel in panels.items()}
    checks = [value[metric+"_gain"] for value in by_name.values() for metric in ("brier", "hit")]
    summary = dict(upstream_passes=sum(int(v["upstream_passed"]) for v in by_name.values()),
                   diagnostic_crossings=sum(int(c["exceeds_400"]) for c in checks),
                   diagnostic_worst_case_crossings=sum(int(c["exceeds_400_one_worst_replacement"]) for c in checks),
                   scenarios={})
    for k in stats.FAMILIES:
        groups = {}
        for domain in data.EXPECTED:
            names = data.AGENTS if domain == "telecom" else [domain]
            blocks = [by_name[n][m+"_gain"]["blocks_within_single_cap"][str(k)]
                      for n in names for m in ("brier","hit")]
            groups[domain] = None if None in blocks else max(blocks)*panels[names[0]]["tasks"]
        total = None if None in groups.values() else sum(groups.values())
        summary["scenarios"][str(k)] = dict(groups=groups, total=total,
                                            within_capacity=total is not None and total <= capacity)
    return summary


def run(source_repo, source, target, replay):
    require(sha256((HERE/"public_transfer_protocol.md").read_bytes()).hexdigest() == PROTOCOL, "plan")
    require(sha256(replay.read_bytes()).hexdigest() == previous.BINS["replay"], "wrong replay binary")
    manifest, links = data.manifests(source_repo)
    a, x, panels, exposed = data.collect(source, target, manifest)
    parent, soft, pivots = fit(a, x, manifest["freeze.json"])
    records, details, match = reconstruct(panels, parent, soft, pivots, replay)
    capacity = stats.prior.group_capacity(exposed["denied"])
    panels = reproduce(records, details, manifest["integer_results.json"], capacity)
    report = previous.scope("exposed_tasks_postselection_and_wrong_endpoint")
    report.update(schema="trajectory-useful-learning/public-transfer-audit-v1", plan=PLAN,
        protocol_sha256=PROTOCOL, upstream=data.UPSTREAM, tree=data.TREE, hepta_files=links,
        replay=previous.BINS["replay"], exposed=exposed, match=match, panels=panels,
        pooled={m: pooled(records, m) for m in MODELS}, paired_task_capacity_upper_bound=capacity,
        policies={m: joint(panels, m, capacity) for m in MODELS[1:]},
        best_case={str(t): {str(k):stats.best_case(t,k) for k in stats.FAMILIES} for t in (-5000,0)},
        additional_alpha_ppm=0, new_attempts=0, fresh_groups=0, receipt_issued=False,
        real_users=0, historical_decision="Aborted", reviewed_after_exposure=True,
        source_pins={name: sha256((HERE/name).read_bytes()).hexdigest() for name in (
            "capacity_v3_math.py", "panel_scenarios.py", "public_inputs_v1.py", "public_inputs_v2.py",
            "public_inputs_v3.py",
            "public_transfer_data.py", "public_transfer_math.py", "public_transfer_run.py")})
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source_repo", "source", "target", "replay"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, allow_nan=False, indent=2))
