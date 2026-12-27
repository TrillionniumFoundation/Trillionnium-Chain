"""Replay the named local utility observations, including non-adopted work."""
from fractions import Fraction
import json
import sys

from pinned import Inputs, check, compact, digest, repository, FORMAL, PINS

ATTEMPTS = ("evaluation_a","evaluation_b","evaluation_b_repeated_A_content","stale_retry_A","reexecuted_A")
STAGES = ("intake","normalization","plan_verification","quality")


def total(costs):
    out = {k:sum(row[k] for row in costs)
           for k in ("bytes_read","bytes_written","cpu_ns","wall_ns","operations")}
    out["memory_peak_bytes"] = max((c["memory_peak_bytes"] for c in costs),default=0)
    out["gpu_ns"] = None if any(c["gpu_ns"] is None for c in costs) else sum(c["gpu_ns"] for c in costs)
    return out


def case(inputs, tr, event):
    import evaluation_bundle as e
    import model_attribution as a
    from contract_wire import H, canonical
    from experiments.model_attribution_campaign import identity, content_roots
    name = event["partition"]
    panel = "evaluation_b" if name=="evaluation_b" else "evaluation_a"
    raw = inputs.archive(panel+"-plan")
    claim = inputs.read(name+"-result")
    rows = json.loads(inputs.data(panel))
    parent = json.loads(inputs.data("evaluation-bundle"))["parent_artifact"]
    plan = a.verify_attribution_plan(raw,claim["plan"], expected_parent=parent,expected_bundle=tr["bundle"])
    check(plan["partition"]==panel,"actual partition")
    actual = a.verify_attribution_result(raw,claim["plan"],rows,claim,expected_parent=parent,
                                         expected_bundle=tr["bundle"])
    check(canonical(actual)==inputs.archive(name+"-result"),"archived result bytes")
    check(not any(actual[k] for k in ("ordinary_hepta_entry","independent_accepted","public_reward_eligible")),
          "attribution scope")
    best = actual["bounded_optimum"]
    values = {p["mask"]:Fraction(*map(int,p["value"])) for p in best["table"]}
    winner = max(values,key=lambda m:(values[m],-m.bit_count(),-m))
    check(winner==best["winner_mask"] and len(values)==8 and
          values[0]==Fraction(*map(int,actual["baseline_value"])),"subset objective")
    model = a._subset_model(plan,winner)
    pred = e.predict_rows(model,rows)
    task,output = content_roots(rows,pred)
    slot = plan["contract"]["slot"]
    context = a.contract_id(plan["contract"])
    function = H("declared-composed-linear-update-v1",canonical(dict(contract=context,
                 delta=model["deltas"][slot]))).hex()
    check([event[k] for k in ("attempt","task_content","output_content","function_fingerprint","source")]==
          [identity(name),task,output,function,identity("one-controlled-development-operator")],
          "actual normalized content and owner")
    consumed = name!="stale_retry_A"
    if consumed:
        answer = inputs.read(name+"-consumer-observation")
        check(canonical(model)==inputs.archive(name+"-consumer-model") and
              canonical(rows)==inputs.archive(name+"-consumer-tasks") and pred==answer["predictions"] and
              answer["model_artifact"]==e.artifact_id(model) and
              answer["task_commitment"]==H("tasks",canonical(rows)).hex() and
              answer["training_consent"] is False and answer["schema"]=="controlled-source-inference-v2",
              "exact local consumer replay")
    width = 3*257*sum(len(s["adapter"]["A"]) for s in plan["submissions"])
    pass_rows = len(rows)*9*257
    cost = actual["verification_cost"]
    check(cost["adapter_product_multiplications"]==width and
          cost["inference_multiplications"]==len(values)*pass_rows,
          "declared dimensions")
    operations = dict(intake=0,normalization=width,plan_verification=width,
                      quality=pass_rows*len(values)+2*width,
                      output_normalization=pass_rows,other_verifier_overhead=0)
    if consumed:
        operations["consumer_inference"] = pass_rows
    return dict(name=name,panel=panel,mask=winner,output_key=event["output_key"],
                artifact=e.artifact_id(model),predictions=digest(compact(pred)),rows=len(rows),
                context=context, operations=operations, levels={k:[v.numerator,v.denominator]
                for k,v in values.items()}, gain=values[winner]-values[0],adoption=consumed)


def observe(inputs):
    from contract_wire import canonical
    from experiments.model_attribution_campaign import identity
    from work_utility import UniqueUsefulOutputAccounting
    source = inputs.read("report")
    for key,stamp in source["source_files_sha256"].items():
        if key.startswith(FORMAL+"/"):
            name = key.removeprefix(FORMAL+"/").removesuffix(".py")
            check((PINS[name]==stamp)==(name!="experiments/model_loop"),"actual source comparison")
    for k,h in source["input_files_sha256"].items():
        check(digest(inputs.data(k.removesuffix(".json")))==h,"input "+k)
    check(not any(source[k] for k in ("independent_accepted","prospective_accepted","ordinary_hepta_entry",
                                      "llm_runtime_executed","public_reward_eligible")),"campaign scope")
    log = inputs.read("useful-output-events")
    snapshot = inputs.read("useful-output-accounting")
    check(source["useful_output_observation"]==snapshot and len(log)==49,"public observation")
    reader = UniqueUsefulOutputAccounting(context=snapshot["context"],current_branch=log[0]["branch"],
                                          required_stages=STAGES)
    cases = {}
    stages = {}
    ledger = {}
    timeline = []
    active = {log[0]["branch"]}
    adopted = []
    all_costs = []
    for index, event in enumerate(log,1):
        kind = event["kind"]
        key = event.get("attempt")
        if kind=="attempt":
            item = case(inputs,source,event)
            check(item["context"]==snapshot["context"],"shared contract")
            cases[key] = item
            stages[key] = {}
            ledger[key] = event
            returned = reader.begin_attempt(**{k:event[k] for k in ("attempt","branch","task_content",
                "output_content","function_fingerprint","source","partition")})
            check(returned==item["output_key"],"same identity")
        elif kind=="cost":
            what = event["stage"]
            observed = event["cost"]
            check(what not in stages[key] and observed["operations"]==cases[key]["operations"][what],
                  "reported operation count")
            stages[key][what] = observed
            reader.record_cost(key,what,observer=event["observer"],cost=observed)
            all_costs.append(observed)
        elif kind=="verification":
            value = Fraction(*map(int,event["quality_gain"]))
            check(event["accepted"] is True and value==cases[key]["gain"]>0,"actual finite gain")
            reader.finish_verification(key,accepted=True,quality_gain=value,outcome=event["outcome"])
        elif kind=="adoption":
            item = cases[key]
            check(item["adoption"] and event["consumer_operation"]==identity("consumer-operation-"+item["name"])
                  and event["consumer"]==identity("controlled-separate-inference-process") and
                  event["observed_output"]==ledger[key]["output_content"] and
                  "consumer_inference" in stages[key] and set(STAGES)<=stages[key].keys(),"same use")
            reader.adopt_output(key,consumer_operation=event["consumer_operation"],consumer=event["consumer"],
                                observed_output=event["observed_output"])
            adopted.append(key)
        elif kind=="reorganization":
            reader.reorganize(new_branch=event["new_branch"],active_branches=event["active_branches"])
            active = set(event["active_branches"])
        else:
            raise ValueError("unknown event")
        current = reader.snapshot()
        # Count by canonical input/output content, independently of the observer's hashed keys.
        def content(items):
            return {(ledger[k]["task_content"],ledger[k]["output_content"]) for k in items}
        retained = len(content(adopted))
        present = len(content(k for k in adopted if ledger[k]["branch"] in active))
        check(current["cost_totals"]==total(all_costs) and
              current["unique_useful_outputs_actually_adopted"]==retained and
              current["currently_valid_unique_useful_outputs"]==present and
              current["downstream_adoption_events"]==len(adopted) and reader.events[-1]==event,
              "every intermediate snapshot")
        if kind in ("adoption","reorganization"):
            timeline.append([index,len(adopted),retained,present,len(all_costs)])
    check(canonical(reader.events)==inputs.archive("useful-output-events") and
          canonical(reader.snapshot())==inputs.archive("useful-output-accounting"), "exact historical observation")
    check(tuple(v["name"] for v in cases.values())==ATTEMPTS and
          set(adopted)=={k for k,item in cases.items() if item["adoption"]},"all five attempts")
    for key, item in cases.items():
        check(set(stages[key])==set(item["operations"]),"all recorded stages")
        item["cost"] = total(stages[key].values())
        gain = item["gain"]
        item["gain"] = [gain.numerator,gain.denominator]
    train = json.loads(inputs.data("train"))
    examples = 0
    for k, row in enumerate(source["producer_costs"]):
        shard = [z for z in train if z["label"]==k or int(z["id"][:8],16)%3==k]
        check(k==row["shard"] and len(shard)==row["rows"] and row["steps"]==120,"shard counts")
        examples += row["rows"]*row["steps"]
    return dict(historical_source=source["source_commit"],bundle=source["bundle"],
                cases=list(cases.values()),timeline=timeline,
                summary=snapshot,producer_example_steps=examples,
                producer=total([row["cost"] for row in source["producer_costs"]]),
                per_stage={k:total([row[k] for row in stages.values() if k in row])
                           for k in snapshot["cost_stages"]})


if __name__ == "__main__":
    src = Inputs(repository())
    sys.stdout.buffer.write(compact(observe(src)))
