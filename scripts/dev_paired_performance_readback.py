"""Fresh development-only paired semantic readback; no settlement or execution."""
import hashlib
import math
import re
import sys
from fractions import Fraction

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


def _finite_nonnegative_seconds(value):
    # Bound integers before math.isfinite so malformed JSON integers fail closed
    # instead of raising OverflowError while converting them to binary64.
    return (type(value) in (int, float) and 0 <= value <= sys.float_info.max
            and math.isfinite(value))


def circuit_generation_from_rows(output, model):
    """Replay the original native-chat generation limit and termination rule.

    EOS identity is retained metadata, not independently loaded tokenizer state.
    This checks its exact type and the discrete relation to retained output IDs;
    it does not prove decoding, model execution or successful task completion.
    """
    maximum = model["runtime"]["max_new_tokens"]
    require(type(maximum) is int and 0 < maximum < 2**64
            and type(output.get("max_new_tokens")) is int
            and output["max_new_tokens"] == maximum
            and len(output["output_ids"]) <= maximum,
            "retained Circuit generation limit differs")
    eos = output.get("eos_token_id")
    require("eos_token_id" in output and (eos is None or type(eos) is int and eos >= 0),
            "retained Circuit EOS identity differs")
    seen = eos is not None and eos in output["output_ids"]
    capped = len(output["output_ids"]) >= maximum and not seen
    expected = dict(eos_seen=seen, hit_output_limit=capped,
                    finish_reason="eos_token" if seen else "max_new_tokens" if capped else "other")
    observed = {key: output.get(key) for key in expected}
    require(canonical(observed) == canonical(expected),
            "retained Circuit generation termination differs")


def circuit_router_from_rows(route, router, prompt):
    """Check the lexical ridge route without loading models or archived code.

    Binary64 dot products can differ across BLAS reduction orders. Exact rational
    references and a declared roundoff envelope admit those score differences;
    a distinct-row winner must remain separated across the complete envelope.
    Ambiguous near ties are refused, not labelled successful router replay.
    This does not authenticate execution, training provenance or measured time.
    """
    graphs, weights = router.get("graphs"), router.get("weights")
    plan = router.get("plan")
    require(type(plan) is dict and type(plan.get("feature_dimensions")) is int,
            "retained Circuit router numeric contract differs")
    dimensions = plan["feature_dimensions"]
    require(router.get("schema") == "hepta.prompt-graph-router.v4"
            and router.get("feature_spec") == "signed SHA256 lexical hashes of original prompt; L2 normalize; bias=1"
            and dimensions in (8, 16, 32, 64)
            and type(graphs) is list and 1 <= len(graphs) <= 32
            and all(type(row) is dict and type(row.get("graph_id")) is str
                    and row["graph_id"] for row in graphs)
            and len({row["graph_id"] for row in graphs}) == len(graphs)
            and type(weights) is list and len(weights) == len(graphs)
            and all(type(row) is list and len(row) == dimensions + 1 for row in weights)
            and sys.float_info.radix == 2 and sys.float_info.mant_dig == 53
            and sys.float_info.min_exp == -1021 and sys.float_info.max_exp == 1024,
            "retained Circuit router numeric contract differs")
    finite = lambda value: (type(value) in (int, float) and abs(value) <= sys.float_info.max
                            and math.isfinite(value))
    require(all(finite(value) for row in weights for value in row),
            "retained Circuit router numeric contract differs")
    require(type(prompt) is str and 0 < len(prompt.encode()) <= 65536,
            "retained Circuit router numeric contract differs")
    tokens = re.findall(r"[a-z_]+|\d+|[^\s]", prompt.lower())
    counts = [0] * dimensions
    for token in tokens:
        hashed = hashlib.sha256(token.encode()).digest()
        counts[int.from_bytes(hashed[:4], "big") % dimensions] += 1 if hashed[4] & 1 else -1
    squared = sum(value * value for value in counts)
    # The bounded integer norm reduction is exact in binary64; only sqrt and
    # normalization round, as in the original NumPy feature implementation.
    require(squared <= 2**53, "retained Circuit router numeric contract differs")
    norm = math.sqrt(squared)
    features = [value / norm if norm else 0.0 for value in counts] + [1.0]
    require(route.get("features_digest") == digest(features), "retained Circuit router features differ")
    require(route.get("reads") == "original visible task input only; no final outcome or reference",
            "retained Circuit router input scope differs")
    scores = route.get("scores")
    require(type(scores) is list and len(scores) == len(graphs)
            and all(type(value) is float and math.isfinite(value) for value in scores),
            "retained Circuit router score differs")
    intervals, products = [], []
    unit = Fraction(1, 2**53)
    subnormal = Fraction(1, 2**1074)
    for row, observed in zip(weights, scores):
        terms = [Fraction.from_float(float(weight)) * Fraction.from_float(feature)
                 for weight, feature in zip(row, features)]
        total, magnitude = sum(terms), sum(map(abs, terms))
        require(magnitude <= Fraction.from_float(sys.float_info.max) / 2,
                "retained Circuit router numeric contract differs")
        if sum(term != 0 for term in terms) <= 1:
            # Zero terms and addition of zero introduce no dot-reduction error.
            rounded = Fraction.from_float(float(total))
            lower = upper = rounded
        else:
            operations = 2 * len(terms)
            denominator = 1 - operations * unit
            error = (operations * unit * magnitude + operations * subnormal) / denominator
            lower, upper = total - error, total + error
        require(lower <= Fraction.from_float(observed) <= upper,
                "retained Circuit router score differs")
        intervals.append((lower, upper))
        products.append(terms)
    chosen = min(range(len(scores)), key=lambda index: (-scores[index], graphs[index]["graph_id"]))
    require(route.get("graph_id") == graphs[chosen]["graph_id"],
            "retained Circuit router selection differs")
    low, high = intervals[chosen]
    for index, (other_low, other_high) in enumerate(intervals):
        if index == chosen:
            continue
        exact_tie = (scores[index] == scores[chosen]
                     and (products[index] == products[chosen] or low == high == other_low == other_high))
        require(exact_tie or low > other_high,
                "retained Circuit router winner is numerically ambiguous")
    expected_cost = dict(prompt_bytes=len(prompt.encode()), lexical_hashes=len(tokens),
                         score_dot_mac=len(graphs) * len(features))
    cost = route.get("cost")
    require(type(cost) is dict and all(type(cost.get(key)) is int and cost[key] == value
            for key, value in expected_cost.items()) and cost.get("full_operation_count_known") is False,
            "retained Circuit router cost differs")
    require(all(finite(cost.get(key)) and cost[key] >= 0 for key in ("wall_seconds", "cpu_seconds")),
            "retained Circuit router timing differs")


def circuit_dataflow_from_rows(prediction, bundle, graph, nodes):
    """Replay the frozen two-slot input/relay/final-output relation only.

    This is the retained local_last_answer_v1 contract. It neither executes
    archived evaluator code nor authenticates the recorded model generations.
    Tokenizer execution remains outside this structural readback. The frozen
    prompt router is independently checked after the dataflow relation.
    """
    require(len(nodes) == 2 and len(set(graph["path"])) == 2
            and graph.get("edges") in ([], ["answer"]),
            "retained Circuit dataflow profile differs")
    initial = nodes[0].get("request")
    require(type(initial) is dict and set(initial) == {"input", "messages"}
            and type(initial["input"]) is str and type(initial["messages"]) is list
            and 1 <= len(initial["messages"]) <= 129,
            "retained Circuit initial request differs")
    messages = initial["messages"]
    require(all(type(message) is dict and set(message) == {"role", "content"}
            and message["role"] in ("user", "assistant", "tool")
            and type(message["content"]) is str and len(message["content"].encode()) <= 65536
            for message in messages)
            and messages[0] == {"role": "user", "content": initial["input"]}
            and messages[-1]["role"] != "assistant",
            "retained Circuit initial messages differ")
    for node in nodes:
        output = node["output"]
        require(type(output.get("answer")) is str
                and type(output.get("rendered_input")) is str
                and output.get("message_protocol") == "native_chat_v2"
                and output.get("input_sha256") == sha(initial["input"].encode())
                and output.get("rendered_input_sha256") == sha(output["rendered_input"].encode()),
                "retained Circuit node input identity differs")
    expected_messages = list(messages)
    if graph["edges"]:
        answer = nodes[0]["output"]["answer"]
        limit = bundle["budget"]["max_relay_bytes"]
        require(type(limit) is int and 0 < limit < 2**64 and len(answer.encode()) <= limit,
                "retained Circuit relay byte budget differs")
        expected_messages.append({"role": "tool", "content": answer})
    require(nodes[1].get("request") == {"input": initial["input"], "messages": expected_messages},
            "retained Circuit answer relay differs")
    first, last = nodes[0]["output"], nodes[-1]["output"]
    expected = {**last, **{key: first[key] for key in (
        "input_sha256", "rendered_input_sha256", "input_tokens", "input_ids",
        "input_ids_sha256", "rendered_input")},
        "loaded_model_digest": digest(bundle), "elapsed_seconds": prediction.get("elapsed_seconds"),
        "time_scope": "route and both local generations; excludes model load",
        "circuit_trace": prediction["circuit_trace"]}
    require(canonical(expected) == canonical(prediction), "retained Circuit final prediction differs")
    route = prediction["circuit_trace"].get("route")
    require(type(route) is dict and route.get("router_digest") == bundle["router_sha256"]
            == digest(bundle["router"]) and route.get("graph_id") == graph["graph_id"],
            "retained Circuit route identity differs")
    circuit_router_from_rows(route, bundle["router"], initial["input"])


def circuit_work_from_rows(prediction, bundle):
    """Recount retained node/token records; this does not authenticate execution.

    The outer prediction exposes only the original input and final answer.
    Circuit work must include every local generation, including relay tokens.
    """
    trace = prediction.get("circuit_trace")
    require(type(trace) is dict and trace.get("profile") == "local_last_answer_v1",
            "unsupported retained Circuit work profile")
    graph, nodes, cost = (trace.get(name) for name in ("graph", "nodes", "cost"))
    require(type(graph) is dict and type(nodes) is list and nodes
            and graph in bundle["router"]["graphs"]
            and len(nodes) == len(graph["path"]), "retained Circuit node inventory differs")
    totals = dict(model_calls=len(nodes), input_tokens=0, output_tokens=0)
    provider_times = []
    budget = bundle["budget"]
    require(type(budget["model_calls"]) is int and len(nodes) <= budget["model_calls"],
            "retained Circuit call budget differs")
    for slot, (node, cell_id) in enumerate(zip(nodes, graph["path"])):
        require(type(node) is dict and type(node.get("slot")) is int
                and node["slot"] == slot and node.get("cell_id") == cell_id
                and cell_id in bundle["models"], "retained Circuit node identity differs")
        output = node.get("output")
        require(type(output) is dict and output.get("pid") == prediction["pid"]
                and output.get("loaded_model_digest") == digest(bundle["models"][cell_id])
                and output.get("external_effect_executed") is False,
                "retained Circuit model identity differs")
        for kind in ("input", "output"):
            tokens, count = output.get(kind + "_ids"), output.get(kind + "_tokens")
            require(type(tokens) is list and type(count) is int and 0 <= count < 2**64
                    and count == len(tokens)
                    and all(type(token) is int and token >= 0 for token in tokens),
                    "retained Circuit token count differs")
            limit = budget["max_" + kind + "_tokens_per_call"]
            require(type(limit) is int and 0 < limit < 2**64 and count <= limit,
                    "retained Circuit token budget differs")
            totals[kind + "_tokens"] += len(tokens)
        require(digest(output["input_ids"]) == output.get("input_ids_sha256"),
                "retained Circuit token identity differs")
        circuit_generation_from_rows(output, bundle["models"][cell_id])
        elapsed = output.get("elapsed_seconds")
        require(_finite_nonnegative_seconds(elapsed), "retained Circuit node timing differs")
        provider_times.append(elapsed)
    require(type(cost) is dict and all(type(cost.get(key)) is int
            and cost[key] == value and value < 2**64 for key, value in totals.items()),
            "retained Circuit row cost differs from node records")
    # The frozen local_last_answer_v1 producer sums these serial generate/decode
    # clocks in node order. They are nested observations, not independent CPU
    # charges or authenticated physical cost, and must not be added to total time.
    provider_seconds = sum(provider_times)
    require(_finite_nonnegative_seconds(provider_seconds)
            and _finite_nonnegative_seconds(cost.get("provider_seconds"))
            and cost["provider_seconds"] == provider_seconds,
            "retained Circuit provider timing differs")
    require(type(cost.get("verifier_calls")) is int and cost["verifier_calls"] == 0,
            "retained Circuit verifier count differs")
    require(_finite_nonnegative_seconds(prediction.get("elapsed_seconds"))
            and prediction["elapsed_seconds"] >= provider_seconds,
            "retained Circuit elapsed timing differs")
    circuit_dataflow_from_rows(prediction, bundle, graph, nodes)
    return totals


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
    work = {arm: dict(model_calls=0, input_tokens=0, output_tokens=0) for arm in arms}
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
        inputs, scores, replayed, node_inputs = [], [], [], []
        for arm, receipt in zip(arms, receipts):
            row = read(output / arm / f"{index:04d}.json")
            prediction = row["prediction"]
            require(row["panel"] == panel and row["task_id"] == task["task_id"] and row["task_sha256"] == task_hash
                    and prediction["pid"] == receipt["pid"] and prediction["loaded_model_digest"] == models[arm]
                    and digest(row) == receipt["row_hashes"][index], "cold row differs from model, task, or receipt")
            inputs.append((row["input_ids_sha256"], prediction["rendered_input_sha256"], prediction["input_tokens"]))
            if result["circuit_loaded"]:
                measured = circuit_work_from_rows(prediction, request[arm])
                original_messages = task["task"].get("messages")
                if original_messages is None:
                    original_messages = [{"role": "user", "content": task["task"]["input"]}]
                require(prediction["circuit_trace"]["nodes"][0]["request"] == {
                    "input": task["task"]["input"], "messages": original_messages},
                    "retained Circuit task input differs")
                node_inputs.append(prediction["input_ids_sha256"])
                for key, value in measured.items():
                    work[arm][key] += value
                    require(work[arm][key] < 2**64, "retained Circuit total exceeds counter range")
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
        require(all(value == token_hash for value in node_inputs),
                "retained Circuit task token identity differs")
        category = categories[tuple(scores)]
        counts[panel][category] += 1
        rows.append(dict(panel=panel, task_sha256=task_hash, outcome=category, answers_regraded=all(replayed)))
    delta = counts["future"]["candidate_only"] - counts["future"]["parent_only"]
    retained = counts["retention"]["both"] > 0 and counts["retention"]["parent_only"] == 0
    require(canonical(counts) == canonical(result["counts"]) and type(result["future_success_count_delta"]) is int
            and delta == result["future_success_count_delta"] and retained is result["old_parent_successes_preserved"],
            "paired aggregate differs from cold rows")
    if result["circuit_loaded"]:
        require(canonical(work) == canonical(result.get("measured_circuit_work")),
                "paired Circuit work differs from cold node records")
    return dict(parent_sha256=models["parent"], candidate_sha256=models["candidate"],
                request_sha256=result["request_sha256"], rows=rows, counts=counts,
                future_success_count_delta=delta, old_parent_successes_preserved=retained,
                prospective_arrival_authenticated=False, actual_consumer_use_verified=False,
                production_adoption=False, learning_improvement_bonus=False)
