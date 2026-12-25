"""Fresh development-only paired semantic readback; no settlement or execution."""
from dev_circuit_evaluation import canonical, sha, digest, read, require

def semantic_sources(listing):
    """Keep source paths when binding a registered verifier implementation.

    Membership in an unordered set of package hashes cannot distinguish the
    registered verifier from a runner or test module in the same package.
    """
    require(type(listing) in (list, dict) and
            (type(listing) is list or "package" in listing), "semantic source listing differs")
    entries = listing if type(listing) is list else listing["package"]
    require(type(entries) is list and entries, "semantic source listing differs")
    sources = {}
    for entry in entries:
        require(type(entry) is dict and set(entry) == {"path", "sha256"}
                and type(entry["path"]) is str and entry["path"] not in sources
                and type(entry["sha256"]) is str and len(entry["sha256"]) == 64
                and all(c in "0123456789abcdef" for c in entry["sha256"]),
                "semantic source entry differs")
        sources[entry["path"]] = entry["sha256"]
    return sources


def score_receipt(task, prediction, outcome, sources):
    from cell_adoption_readback import decode

    fields = {"schema", "record_id", "input_sha256", "answer_sha256", "verifier",
              "verifier_source_sha256", "parameters_sha256", "result",
              "student_execution_claimed", "production_eligible", "receipt_sha256", "success"}
    require(type(outcome) is dict and set(outcome) == fields
            and outcome["student_execution_claimed"] is False
            and outcome["production_eligible"] is False,
            "semantic receipt fields or scope differ")
    require(type(sources) is dict and sources, "semantic source mapping required")
    spec = task["task"]["verifier"]
    name = [spec["name"], spec["version"]]
    answer = prediction["answer"].encode()
    success = outcome["result"]["success"]
    receipt = {key: value for key, value in outcome.items() if key not in ("success", "receipt_sha256")}
    require(outcome["schema"] == "hepta.cell-experiments.semantic-receipt.v1"
            and outcome["record_id"] == task["record_id"] and outcome["verifier"] == name
            and outcome["verifier_source_sha256"] in sources.values()
            and outcome["parameters_sha256"] == digest(spec["parameters"])
            and outcome["input_sha256"] == prediction["input_sha256"] == sha(task["task"]["input"].encode())
            and outcome["answer_sha256"] == sha(answer) and outcome["receipt_sha256"] == digest(receipt)
            and type(success) is bool and outcome["success"] is success, "semantic receipt differs from original task")
    if name != ["json_artifact", "1"]:
        return success, False
    # data.register_verifier hashes the callback's source file. The built-in
    # json_artifact/1 callback belongs to data.py, not an arbitrary package file.
    require(sources.get("data.py") == outcome["verifier_source_sha256"],
            "JSON verifier source differs from registered implementation")
    require(set(spec["parameters"]) == {"expected"} and len(answer) <= 65536, "invalid JSON task or answer")
    try:
        matched = canonical(decode(answer, 65536)) == canonical(spec["parameters"]["expected"])
        reason = "structure_equal" if matched else "structure_mismatch"
    except (ValueError, TypeError):
        matched, reason = False, "invalid_json"
    require(outcome["result"] == {"success": matched, "reason": reason}, "semantic answer replay differs")
    return success, True


def paired_performance(job, admission, request, result):
    panels = ("future", "retention")
    arms = ("parent", "candidate")
    models = dict(parent=admission["parent"], candidate=admission["pins"]["candidate"])
    output = job / "evaluation"
    listing = read(job / "SOURCE.json")
    sources = semantic_sources(listing)
    tasks = [(panel, task) for panel in panels for task in request[panel]]
    receipts = [read(output / arm / "END.json") for arm in arms]
    require(result["schema"] == "hepta.paired-cold.result.v1" and result["evaluation_order"] == list(panels)
            and result["circuit_loaded"] is (request["parent"]["schema"] == "hepta.frozen-circuit-bundle.v1")
            and result["external_teacher_calls_by_runner"] == 0
            and all(result[field] is False for field in ("authenticated_users_established",
                    "prospective_arrival_authenticated", "production_adoption", "settlement"))
            and result["request_sha256"] == admission["pins"]["request"]
            and receipts == result["cold_receipts"] and receipts[0]["pid"] != receipts[1]["pid"]
            and 2 * len(tasks) == admission["evaluated_examples"], "paired evaluation scope or cold processes differ")
    for arm, receipt in zip(arms, receipts):
        require(receipt["arm"] == arm and receipt["model_digest"] == models[arm]
                and receipt["request_sha256"] == result["request_sha256"]
                and len(receipt["row_hashes"]) == len(tasks), "cold arm or row count differs")

    categories = {(False, False): "neither", (True, False): "parent_only",
                  (False, True): "candidate_only", (True, True): "both"}
    counts = {panel: dict.fromkeys(categories.values(), 0) for panel in panels}
    rows = []
    seen_tasks, seen_inputs = set(), set()
    for index, (panel, task) in enumerate(tasks):
        # The original paired runner checks both panels together. Rehashing a
        # copied archived row must not turn one task into additional evidence.
        task_id = task["task_id"]
        require(type(task_id) is str and task_id and task_id not in seen_tasks,
                "paired repeated task identity")
        seen_tasks.add(task_id)
        task_hash = digest(task)
        inputs, scores, replayed = [], [], []
        for arm, receipt in zip(arms, receipts):
            row = read(output / arm / f"{index:04d}.json")
            prediction = row["prediction"]
            require(row["panel"] == panel and row["task_id"] == task["task_id"] and row["task_sha256"] == task_hash
                    and prediction["pid"] == receipt["pid"] and prediction["loaded_model_digest"] == models[arm]
                    and digest(row) == receipt["row_hashes"][index], "cold row differs from model, task, or receipt")
            inputs.append((row["input_ids_sha256"], prediction["rendered_input_sha256"], prediction["input_tokens"]))
            score, independent = score_receipt(task, prediction, row["outcome"], sources)
            scores.append(score)
            replayed.append(independent)
        require(inputs[0] == inputs[1], "paired effective inputs differ")
        token_hash = inputs[0][0]
        require(type(token_hash) is str and len(token_hash) == 64
                and all(char in "0123456789abcdef" for char in token_hash),
                "paired model input token digest differs")
        require(token_hash not in seen_inputs, "paired repeated model input token IDs")
        seen_inputs.add(token_hash)
        category = categories[tuple(scores)]
        counts[panel][category] += 1
        rows.append(dict(panel=panel, task_sha256=task_hash, outcome=category, answers_regraded=all(replayed)))
    delta = counts["future"]["candidate_only"] - counts["future"]["parent_only"]
    retained = counts["retention"]["both"] > 0 and counts["retention"]["parent_only"] == 0
    require(canonical(counts) == canonical(result["counts"]) and type(result["future_success_count_delta"]) is int
            and delta == result["future_success_count_delta"] and retained is result["old_parent_successes_preserved"],
            "paired aggregate differs from cold rows")
    return dict(parent_sha256=models["parent"], candidate_sha256=models["candidate"],
                request_sha256=result["request_sha256"], rows=rows, counts=counts,
                future_success_count_delta=delta, old_parent_successes_preserved=retained,
                prospective_arrival_authenticated=False, actual_consumer_use_verified=False,
                production_adoption=False, learning_improvement_bonus=False)
