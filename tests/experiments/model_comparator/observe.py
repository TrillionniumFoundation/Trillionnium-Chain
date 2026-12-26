"""Compare two pinned public research decisions without any selection authority."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[3] / "evidence/hepta-real-native-adoption-20261108"
CASES = (
    ("no-update-v9", "ec2577d19a8c95a29815", (
        "cafe3018d1f66d88dc0f4584d4aa91bda6c725eafbb93d850ba177aff68cd164",
        "2117ea671bb00b3db582e4d9f7b164c547d547bce152fdcc4823d5262a0bbe89",
        "1ead3ba108eb7011720a96ee5ceb9ed6dc52ac1f62f439d0441e13e4aae3b22b",
        "777086c3d0288396ddd424bcb9de50fbae14d1dfdf78953cdf8f05f19f062517")),
    ("adopt-v1", "b91abeec4de71ebc6c14", (
        "4e702cd0a74e61863eecc35fe93268e821e2e61153576ee4e39616f25cd37fc7",
        "f7d8034515d3ca342f00c5d1870e524228d3ac7d01f22d1765880bff6fc8cc3a",
        "55420d059ad91f97803936de3c052792dca6a6bef2f01cdaa72d31591e448feb",
        "d80d6153c2d7d8a016d8418937d75582672d23a4a4b63352326e96fad8f14184")),
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(case):
    label, suffix, pins = case
    paths = ("model/frozen.json", "model/evaluate-result.json",
             "evidence/native-result.json", f"model/probe_recover-{suffix}-result.json")
    documents = []
    for path, pin in zip(paths, pins, strict=True):
        raw = (ROOT / label / path).read_bytes()
        require(hashlib.sha256(raw).hexdigest() == pin, "public input digest")
        documents.append(json.loads(raw))
    return documents


def score(row, prompt):
    m = re.fullmatch(r"Answer with only yes or no\. Is (\d+) greater than (\d+)\?", prompt)
    require(m and row["prompt_sha256"] == hashlib.sha256(prompt.encode()).hexdigest(), "prompt")
    truth = "yes" if int(m[1]) > int(m[2]) else "no"
    yes, no = row["scores_q32"]
    require(type(yes) is int and type(no) is int and yes != no, "ambiguous score")
    prediction = "yes" if yes > no else "no"
    require(row["predicted_output"] == prediction, "prediction")
    return truth, prediction


def decision(case):
    plan, comparison, record, cold = case
    require(plan["prior_tasks_and_outcomes_exposed"] is True and
            plan["independent_evaluation"] is False, "evaluation provenance")
    require(record["production_final_use"] is False and
            record["production_activation"] is False, "scope")
    require(record["frozen_plan_sha256"] == comparison["frozen_sha256"], "historical identity")
    tasks = plan["evaluation"]
    require(len(tasks) == len({r["prompt"] for r in tasks}) == 4, "task count")
    models = comparison["evaluations"]
    baseline, candidate = plan["parent"], comparison["candidate"]
    decisions = []
    for model, source in zip(models, (baseline, candidate), strict=True):
        require(model["adapter"] == source["adapter"], "adapter")
        answers = []
        for row, task in zip(model["rows"], tasks, strict=True):
            truth, pred = score(row, task["prompt"])
            require(row["expected_output"] == task["expected_output"] == truth and
                    row["correct"] is (truth == pred), "label")
            answers.append(pred)
        correct = sum(a == t["expected_output"] for a, t in zip(answers, tasks))
        require(correct == model["correct"], "count")
        decisions.append(answers)
    update = models[1]["correct"] > models[0]["correct"]
    selected = candidate if update else baseline
    require(record["real_new_candidate_adoption"] is update and
            selected["adapter"] == record["selected_adapter"] == comparison["selected_adapter"] ==
            cold["selected_adapter"] and selected["file_sha256"] == cold["selected_file_sha256"],
            "selection")
    require(cold["cold_recovery"] and cold["new_forward_calls"] == 0, "cold readback")
    truth, answer = score(cold["observation"], plan["next_prompt"])
    return decisions, answer == truth


def pairs(truth, before, after):
    wins = losses = 0
    for expected, old, new in zip(truth, before, after, strict=True):
        wins += old != expected == new
        losses += new != expected == old
    return dict(wins=wins, losses=losses, ties=len(truth) - wins - losses)


def observe(first, second):
    (g1, g2), retained = decision(first)
    (again, g3), adopted = decision(second)
    selected = first[1]["candidate"]
    next_parent = second[0]["parent"]
    require(all(selected[k] == next_parent[k] for k in ("adapter", "file_sha256")), "common model")
    require(first[0]["next_prompt"] == second[0]["next_prompt"], "next input")
    models = first[1]["evaluations"] + second[1]["evaluations"]
    for items in zip(*(m["rows"] for m in models), strict=True):
        for k in ("prompt_sha256", "model_input_id", "encoded_input_id", "expected_output"):
            require(all(item[k] == items[0][k] for item in items), "input pairing")
        for k in ("scores_q32", "logits_sha256", "output_sha256"):
            require(items[1][k] == items[2][k], "shared model output")
    require(g2 == again, "reused comparator")
    truth = [r["expected_output"] for r in first[0]["evaluation"]]
    constant = max(truth.count("yes"), truth.count("no"))
    return dict(correct=[m["correct"] for m in models], distinct_evaluation_prompts=len(truth),
                best_constant_correct=constant, adopted_constant=len(set(g3)) == 1,
                adopted_vs_reused=pairs(truth, g2, g3), adopted_vs_retained=pairs(truth, g1, g3),
                retained_next_correct=retained, adopted_next_correct=adopted,
                original_plan_matches_public=[c[2][0] == doc[1]["frozen_sha256"]
                                              for c, doc in zip(CASES, (first, second))],
                production_activation=False, independent_evaluation=False,
                forward_calls_reexecuted=0, scope="descriptive cross-operation comparison")


if __name__ == "__main__":
    print(json.dumps(observe(*map(load, CASES)), indent=2, sort_keys=True))
