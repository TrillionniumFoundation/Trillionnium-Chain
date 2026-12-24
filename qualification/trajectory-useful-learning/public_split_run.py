"""Recompute the four retained-teacher cases per task. Publish only aggregate diagnostics."""
import argparse
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
import json
from pathlib import Path
import sys

import public_cost as cost
import public_cost_run as native
import public_observed as observed
import public_split as split
from public_split import check


PLAN = "f7d75d3f88b8bba6d99a83adcb0c680cfed3bf1e"
LOCAL = {
    "public_cost.py": "e7ab473778936638e149a0b6b588f03c89f9fa6d16d363aed1b2cfb2b85a8fa6",
    "public_cost_run.py": "846020b933f5c35178669688498189bf3726dc2b64f00cf57e0cd0ccf5c2cb3e",
    "public_split_protocol.md": split.PROTOCOL,
}


def inventory(sources, data):
    owner = split.Inventory(sources, data)
    rows = {(key, slot): [] for key in sources for slot in split.SLOTS}
    for row in data:
        rows[row.source, row.teacher].append(row)
    work = Counter()

    def reject(name, fn, *args):
        try:
            fn(*args)
        except ValueError:
            work[name] += 1
            return
        raise ValueError("negative control did not reject")

    reject("missing_inventory", owner.finish)
    for (source, slot), batch in rows.items():
        reject("alias", owner.submit, source, "alias", batch)
        reject("unknown_task", owner.submit, "unregistered", slot, batch)
        check(owner.submit(source, slot, batch), "first delivery")
        check(not owner.submit(source, slot, batch[::-1]), "retry counted")
        work["idempotent_retries"] += 1
        if batch:
            reject("partial", owner.submit, source, slot, batch[:-1])
            reject("duplicate", owner.submit, source, slot, batch+batch[:1])
            reject("changed", owner.submit, source, slot,
                   [replace(batch[0], y=batch[0].y+1), *batch[1:]])
            other = "claude" if slot == "gpt" else "gpt"
            reject("wrong_teacher", owner.submit, source, other, batch)
        else:
            work["empty_slots"] += 1
    work["slots"] = owner.finish()
    by_size = [sum(bool(rows[s, t]) for t in split.SLOTS) for s in sources]
    work.update(no_teacher=by_size.count(0), one_teacher=by_size.count(1), both_teachers=by_size.count(2))
    reject("duplicate_assignment", split.Inventory, sources, data+data[:1])
    return rows, dict(work)


def verify_kept(context, source, deleted, contribution, decisions, records, spot):
    """Independently rebuild statistics for every retained row and head."""
    import moments
    import numpy as np
    from attribution import retrain as fit

    engine, _, data, stats, test, *_ = context
    kept = fit.parts([r for r in data if r.source != source or r.teacher not in deleted])
    actions = {}
    for h, head in enumerate(fit.HEADS):
        batch = kept[head]
        x, y = moments.matrix(batch, len(fit.ACTIONS[engine.domain]))
        direct = fit.matrices(x.T @ x, y.T @ x)
        check(np.array_equal(direct, stats[head]-contribution[head]), "retained count mismatch")
        weights = fit.solve(direct)
        check(np.asarray(weights, dtype=np.int64).tobytes() == records[1][h], "Q24 weights")
        if spot:
            rebuilt = engine.statistics(batch, "spot")
            check(np.array_equal(rebuilt, direct) and fit.solve(rebuilt) == weights, "Rust rebuild")
            actions[head] = engine.score(weights, test, "spot")
    if spot:
        full = fit.route(test, actions)
        check(all(np.array_equal(full[model], decisions[model]) for model in full), "replay mismatch")


def deletion_table(context, rows, plans, j):
    from attribution import retrain as fit

    engine, sources, *_ = context
    source = sources[j]
    shards = {}
    for slot in split.SLOTS:
        pieces = fit.parts(rows[source, slot])
        shards[slot] = {h: engine.statistics(pieces[h], "shard") for h in fit.HEADS[1:]}
    # None retained, GPT retained, Claude retained. F is the verified original.
    decisions = []
    for deleted in (split.SLOTS, ("claude",), ("gpt",)):
        piece = {h: sum(shards[slot][h] for slot in deleted) for h in fit.HEADS[1:]}
        piece["reference"] = piece["after_user"] + piece["after_tool"]
        pred, records = native.deletion(context, source, piece, plans)
        verify_kept(context, source, deleted, piece, pred, records,
                    j in (0, len(sources)//2, len(sources)-1))
        decisions.append(pred)
    return decisions


def effects(contexts, recorded):
    import numpy as np
    from attribution import retrain as fit, study

    scores = [{k: study.accuracy(pred[k], target, groups) for k in study.ROLES}
              for *_, pred, target, groups in contexts]
    before = {k: study.margins(scores, k) for k in study.MODELS}
    total = sum(len(c[4]) for c in contexts)
    old = {k: [] for k in study.MODELS}
    values = {k: {m: [[], []] for m in split.METRICS} for k in study.MODELS}
    work = {}
    all_samples = [row.sample for context in contexts for row in context[2]]
    check(len(set(all_samples)) == len(all_samples) == 7725 and total == 2530, "input coverage")
    for i, context in enumerate(contexts):
        engine, sources, data, _, test, original, target, groups = context
        check(sources == sorted(sources), "unexpected spot selection")
        rows, checks = inventory(sources, data)
        plans = {head: cost.replay_plan(test, head) for head in fit.HEADS}
        switches = {k: 0 for k in study.MODELS}
        checked_games = 0
        for j, source in enumerate(sources):
            omitted = deletion_table(context, rows, plans, j)
            for slot, empty, alone in (("gpt", 1, 2), ("claude", 2, 1)):
                if not rows[source, slot]:
                    check(all(np.array_equal(omitted[empty][k], omitted[0][k])
                              and np.array_equal(omitted[alone][k], original[k]) for k in study.MODELS),
                          "empty slot changed prediction")
            for k in study.MODELS:
                removed = []
                for predictions in omitted:
                    new = predictions[k]
                    macro = scores[i][k]-study.accuracy(new, target, groups)
                    hits = int((original[k] == target).sum())-int((new == target).sum())
                    row = study.effect(before[k], i, macro, F(hits, total))
                    row.update(changed_actions=int((new != original[k]).sum()),
                               abstentions=int((new == -1).sum()))
                    switches[k] += int(row["bottleneck_changed"])
                    removed.append(row)
                old[k].append(removed[0])
                for metric, full in (("joint_margin", study.joint(before[k])),
                                     ("domain_margin", scores[i][k])):
                    n, g, c = (full-r[metric] for r in removed)
                    item = split.analyze(n, g, c, full)
                    exact = observed.prior.adopted._restricted_shapley((n, g, c, full), 3)
                    check(item.signed == tuple(exact), "two-slot Shapley mismatch")
                    checked_games += 1
                    for slot, phi, delta in zip(split.SLOTS, item.signed, item.delete, strict=True):
                        check(rows[source, slot] or phi == delta == 0, "empty slot attributed")
                    values[k][metric][i].append(item)
        n = len(sources)
        for k in study.MODELS:
            check(study.summarize(old[k][-n:]) == recorded[k][engine.domain], "old domain summary")
        check(engine.work["shard_stat_rows"] == len(data) and engine.work["spot_stat_calls"] == 27
              and engine.work["retrained_replay_calls"] == 9*n, "incomplete native coverage")
        work[engine.domain] = dict(inventory=checks, native=dict(engine.work),
                                   bottleneck_changes=switches, exact_games=checked_games,
                                   direct_rebuilds=3*n, direct_heads=9*n, rust_rebuilds=9)
    for k in study.MODELS:
        check(study.summarize(old[k]) == recorded[k]["overall"]
              and study.ppm(study.joint(before[k])) == recorded[k]["full_margin_ppm"]
              and [study.ppm(min(pair)) for pair in before[k]] == recorded[k]["domain_margins_ppm"],
              "old model summary")
    return values, work


def run(source, archive, build):
    check(all(native.digest(Path(__file__).with_name(k)) == v for k, v in LOCAL.items()), "local profile")
    check(all(native.digest(source / k) == v for k, v in native.SOURCES.items()), "upstream sources")
    observed.review(source, observed.Scope())
    recorded = json.loads((source / "attribution/results.json").read_bytes())["models"]
    sys.path.insert(0, str(source.resolve()))
    from attribution import study
    check(study.HERE.parent == source.resolve(), "wrong study")
    binaries = {name: native.digest(build/name) for name in native.BINS}
    contexts = study.prepare(archive, build)
    values, work = effects(contexts, recorded)
    check(all(native.digest(build/k) == v for k, v in binaries.items()), "native binaries changed")
    out = {}
    for model, metrics in values.items():
        out[model] = {}
        for key, (a, b) in metrics.items():
            out[model][key] = dict(airline=split.summarize(a), retail=split.summarize(b),
                                   overall=split.summarize(a+b), unit_check=split.budget_check(a+b))
    result = observed.prior._scope()
    result.update(schema="trajectory-useful-learning/public-teacher-split-v1",
                  experiment_plan=PLAN, protocol_sha256=split.PROTOCOL, hepta=observed.HEPTA,
                  results_sha256=observed.FILES["attribution/results.json"], binaries=binaries,
                  panel=observed.Scope().panel, historical_decision="Aborted", known_excluded=358,
                  new_independent_groups=0, additional_alpha_ppm=0, new_trial_attempts=0,
                  costs=dict.fromkeys(observed.gate.COST_FIELDS), individual_values=None,
                  net_value=None, synthetic_budget_only=True, original_summary_reproduced=True,
                  work=work, models=out)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "build"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.archive, args.build), sort_keys=True, indent=2))
