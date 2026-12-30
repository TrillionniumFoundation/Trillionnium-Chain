#!/usr/bin/env python3
"""Analyze 64 retained real forwards; never train, edit, deploy or claim gain."""
from fractions import Fraction as F
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re

PINS = {
    "baseline-read-observations.json": "981a4376c83e5010811a3b316b48b4b040add3fdf0c661d611135069103fb2e3",
    "candidate-read-observations.json": "dc3ce114b2184746283dbfd60f9a78c34632f7a1386be45d66408baca95d6903",
    "frozen-comparison.json": "8b603a6ff9443a917885bd948ec130b01e3ab9d69c513d85794740e8c04c582f",
    "baseline-read/worker-plan.json": "8d27598a78a046389f7e3b3b3daa998909065072d6dfb37ccf071a0a54a6fe9f",
    "research-result.json": "21fd6c9a22cb8ae075fed1ffbf6af8bca388d3aa6c2731721ab676b8c59c1592",
}
Q = 1 << 32


def require(value, reason):
    if not value:
        raise ValueError(reason)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def rational(value):
    value = F(value)
    return dict(numerator=value.numerator, denominator=value.denominator, decimal=float(value))


def constant_offset_ceiling(margins, labels):
    """Exhaust all distinct predictions of yes iff margin > any real threshold.

    This uses evaluation labels for an upper bound, not deployable calibration.
    Ties remain one group and retain the original no-on-tie decision.
    """
    require(len(margins) == len(labels) and margins, "DIAGNOSTIC_ROWS")
    require(all(type(x) is int for x in margins) and all(type(x) is bool for x in labels),
            "DIAGNOSTIC_SCORE_DOMAIN")
    ordered = sorted(set(margins))
    thresholds = [ordered[0] - 1] + ordered
    best = max(sum((m > t) == y for m, y in zip(margins, labels)) for t in thresholds)
    return dict(maximum_correct=best, total=len(labels), accuracy=rational(F(best, len(labels))),
                distinct_prediction_patterns=len(thresholds), all_offsets_exhausted=True,
                optimized_on_evaluation_labels=True, deployable_calibration=False)


def exact_auc(margins, labels):
    a = [m for m, y in zip(margins, labels) if y]
    b = [m for m, y in zip(margins, labels) if not y]
    require(a and b, "DIAGNOSTIC_BOTH_LABELS_REQUIRED")
    return F(sum(2 * (x > z) + (x == z) for x in a for z in b), 2 * len(a) * len(b))


def category(prompt):
    if re.fullmatch(r"Answer with only yes or no\. Is [0-9]+ greater than [0-9]+\?", prompt):
        return "integer-order"
    if re.fullmatch(r"Answer with only yes or no\. Does the first character of [A-Za-z]+ use uppercase\? Item [0-9]+\.", prompt):
        return "initial-uppercase"
    return "unclassified"


def summarize(rows, tasks, parent):
    require(len(rows) == len(tasks) and len({t["request_id"] for t in tasks}) == len(tasks),
            "DIAGNOSTIC_COMPLETE_TASK_SET")
    margins, labels = [], []
    for row, task in zip(rows, tasks):
        o = row["observation"]
        require(row["request"] == task, "DIAGNOSTIC_CHANGED_TASK")
        request = dict(schema="hepta-smollm-inference-input-v1", request_id=task["request_id"], prompt=task["prompt"])
        require(o["request_id"] == task["request_id"]
                and o["input_sha256"] == hashlib.sha256(canonical(request)).hexdigest(), "DIAGNOSTIC_INPUT_BINDING")
        require(o["artifact"] == parent["adapter"] and o["file_sha256"] == parent["file_sha256"]
                and o["contract"] == parent["contract"], "DIAGNOSTIC_MODEL_BINDING")
        require(o["action_ids"] == ["no", "yes"] and len(o["scores_q32"]) == 2
                and all(type(x) is int for x in o["scores_q32"]), "DIAGNOSTIC_ACTION_SCORES")
        margin = o["scores_q32"][1] - o["scores_q32"][0]
        predicted = "yes" if margin > 0 else "no"
        require(row["predicted"] == predicted and type(row["correct"]) is bool
                and row["correct"] == (predicted == task["expected_output"]), "DIAGNOSTIC_RECORDED_DECISION")
        require(task["expected_output"] in ("yes", "no") and all(v is False for v in o["authority"].values()),
                "DIAGNOSTIC_SCOPE")
        margins.append(margin)
        labels.append(task["expected_output"] == "yes")
    by_label = {}
    for label, name in ((True, "yes"), (False, "no")):
        group = [(m, r) for m, y, r in zip(margins, labels, rows) if y == label]
        by_label[name] = dict(count=len(group), correct=sum(r["correct"] for _, r in group),
                              mean_margin=rational(F(sum(m for m, _ in group), len(group) * Q)))
    return dict(total=len(rows), correct=sum(r["correct"] for r in rows),
                predictions=dict(Counter(r["predicted"] for r in rows)),
                margin_min=rational(F(min(margins), Q)), margin_max=rational(F(max(margins), Q)),
                margin_mean=rational(F(sum(margins), len(margins) * Q)), rank_auc=rational(exact_auc(margins, labels)),
                per_label=by_label, constant_action_offset_ceiling=constant_offset_ceiling(margins, labels),
                original_forward_execution_ns=sum(r["observation"]["execution_ns"] for r in rows),
                original_maximum_single_process_rss_bytes=max(r["observation"]["observed_rss_bytes"] for r in rows))


def analyze(folder):
    inputs = {}
    for name, expected in PINS.items():
        raw = (Path(folder) / name).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == expected, "DIAGNOSTIC_SOURCE_BYTES:" + name)
        inputs[name] = json.loads(raw)
    frozen = inputs["frozen-comparison.json"]
    tasks = frozen["tasks"]
    reports = {name: summarize(inputs[name + "-read-observations.json"], tasks, frozen[name])
               for name in ("baseline", "candidate")}
    original = inputs["research-result.json"]
    require(original["decision"] == "no-update" and original["baseline_correct"] == reports["baseline"]["correct"]
            and original["candidate_correct"] == reports["candidate"]["correct"]
            and original["frozen_comparison_sha256"] == PINS["frozen-comparison.json"], "DIAGNOSTIC_ORIGINAL_RESULT")
    partitions = {}
    for row in inputs["baseline-read/worker-plan.json"]["runtime"]["tasks"]:
        part = partitions.setdefault(row["partition"], {"count": 0, "source_groups": set(), "categories": set()})
        part["count"] += 1
        part["source_groups"].add(row["source_group"])
        part["categories"].add(category(row["prompt"]))
    shared = set.intersection(*(v["source_groups"] for v in partitions.values()))
    for part in partitions.values():
        part["source_groups"] = sorted(part["source_groups"])
        part["categories"] = sorted(part["categories"])
    baseline, candidate = (inputs[name + "-read-observations.json"] for name in ("baseline", "candidate"))
    changed = sum(a["predicted"] != b["predicted"] for a, b in zip(baseline, candidate))
    return dict(schema="trnm-retained-real-smollm-action-score-diagnosis-v1", input_sha256=PINS,
                original_decision=original["decision"], models=reports, changed_decisions=changed,
                evaluated_categories=dict(Counter(category(t["prompt"]) for t in tasks)),
                runtime_plan_partitions=partitions, source_groups_reused_in_every_partition=sorted(shared),
                original_model_forwards_reanalyzed=len(baseline) + len(candidate), new_model_forwards=0,
                new_training_steps=0, parameters_modified=False, model_promoted=False,
                constant_offset_result_is_retrospective_upper_bound=True,
                cross_source_category_gain_qualified=False, future_task_stability_qualified=False,
                interpretation="Both models always select no. The candidate changes score ranking and increases no bias; ranking alone did not change an action. A constant offset cannot exceed the finite empirical ceiling. Other weight edits are not bounded by that ceiling.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path(__file__).resolve().parents[1] / "evidence/smollm-cell-replica-research-v1/actual")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = json.dumps(analyze(args.input), sort_keys=True, indent=2) + "\n"
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            stream.write(result)
    else:
        print(result, end="")
