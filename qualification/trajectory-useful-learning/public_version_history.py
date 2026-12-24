"""Run only repository-owned three-window decision fixtures, without external inputs."""
from copy import copy,deepcopy
import json
from pathlib import Path
import sys

# Invoked as its own process to keep the formal owner's imports isolated.
FORMAL = Path(__file__).resolve().parents[2]/"formal/pon-nakamoto-v1"
sys.path.insert(0,str(FORMAL))
import test_model_consumer_context as contexts
import test_model_window_history as fixtures
from llm_adapter_contract import freeze,validate_run_plan


def require(ok,message):
    if not ok:
        raise ValueError(message)


def checked(fixture,plans):
    result = fixture.verify()
    require(result["context_signatures_verified"] and result["declared_causal_use_order_verified"]
            and not any(result[key] for key in ("actual_model_installation_verified",
                         "independent_controller_verified","new_consumer_benefit_verified",
                         "hidden_windows_excluded","prospective_accepted","independent_accepted",
                         "public_reward_eligible","production_activation")),"unexpected authority")
    require(type(plans) is list and len(plans)==3,"plan_count")
    for item,generation in zip(plans,fixture.generations,strict=True):
        _,pid = freeze(item,validate_run_plan,"target-decoder-evaluation-run-plan-v1")
        require(pid==generation["run_plan"],"plan_identity")
        require(item["candidate"]==generation["candidate_model"],"candidate_binding")
    return result


def assemble():
    example = contexts.ConsumerContextIntegrationTests()
    example.setUp()
    plans = []
    for i in range(1,4):
        item = fixtures.model_fixture(i)
        item["plan"]["candidate"] = fixtures.identity("prospective-candidate:"+str(i))
        fixtures.rebuild(item)
        plans.append(item["plan"])
    return example,plans


def clone(original):
    trial = copy(original)
    for key in ("history","generations","receipts","attestations","contexts"):
        setattr(trial,key,deepcopy(getattr(original,key)))
    return trial


def refresh(example):
    # Existing development fixture helpers only. No key or signature is returned.
    example.resign_receipt(2)
    example.contexts = contexts.sign_contexts(example.history["entries"][-3:],
                                              example.generations,example.attestations)


def run():
    case,plans = assemble()
    baseline = checked(case,plans)
    errors = {}
    def failed(name,expected,example,items=plans):
        try:
            checked(example,items)
        except ValueError as exc:
            require(expected==str(exc),"unexpected "+str(exc))
            errors[name] = expected
            return
        raise ValueError("unexpected acceptance "+name)

    conflict = contexts.identity("another-model-fixture")
    # Each control starts at the same known-good three windows.
    for role in ("candidate_model","adopted_model","predecessor_model"):
        trial = clone(case)
        trial.receipts[-1][role] = conflict
        failed(role,"CONSUMER_BENEFIT_MODEL_BINDING",trial)
    trial = clone(case)
    trial.generations[-1]["predecessor_model"] = conflict
    failed("predecessor_chain","PROSPECTIVE_PREDECESSOR",trial)
    trial = clone(case)
    trial.contexts[0],trial.contexts[1] = trial.contexts[1],trial.contexts[0]
    failed("reordered_context","CONSUMER_CONTEXT_BINDING",trial)
    trial = clone(case)
    trial.contexts[-1]["statement"]["assessment"] = conflict
    failed("other_assessment","CONSUMER_CONTEXT_BINDING",trial)
    trial = clone(case)
    trial.receipts[0]["used_at"] = trial.history["entries"][1]["registered_at"]
    trial.resign_receipt(0)
    refresh(trial)
    failed("late_first_use","CONSUMER_CONTEXT_CAUSAL_ORDER",trial)
    trial = clone(case)
    trial.receipts[2]["used_at"] = trial.history["entries"][2]["observed_at"]
    refresh(trial)
    failed("immediate_use","CONSUMER_BENEFIT_FUTURE_USE",trial)
    failed("missing_plan","plan_count",case,plans[:2])
    failed("repeated_plan","plan_identity",case,[plans[0],plans[1],plans[1]])

    trial = clone(case)
    # A locally consistent report names a different candidate from the frozen plan.
    for row in (trial.receipts[-1],trial.generations[-1]):
        row.update(candidate_model=conflict,adopted_model=conflict)
    refresh(trial)
    coherent = trial.verify()
    require(coherent["history"]==baseline["history"] and coherent["id"]!=baseline["id"],
            "control did not share the original history")
    failed("coherent_alternate_label","candidate_binding",trial)
    other = deepcopy(plans)
    other[-1]["candidate"] = conflict
    failed("alternate_plan_and_label","plan_identity",trial,other)

    holds = []
    for reason in ("safety_hold","consent_withdrawn"):
        trial = clone(case)
        previous = trial.generations[-1]["predecessor_model"]
        trial.generations[-1].update(decision="no_update",adopted_model=previous)
        trial.receipts[-1].update(decision_reason=reason,adopted_model=previous)
        refresh(trial)
        checked(trial,plans)
        require(trial.receipts[-1]["baseline_score"]>trial.receipts[-1]["candidate_score"]
                and previous!=trial.receipts[-1]["candidate_model"],"invalid hold control")
        holds.append(reason)
    return dict(schema="synthetic-consumer-history-check-v1",context=baseline["id"],
                history=baseline["history"],generations=case.generations,
                verified_rows=3,rejected=errors,retained_previous_despite_improvement=holds,
                coherent_alternate_label_passed_without_plan=True,
                actual_installation=False,benefit=False,reward=False,production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
