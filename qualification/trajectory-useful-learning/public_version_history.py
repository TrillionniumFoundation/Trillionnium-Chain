"""Run only repository-owned three-window decision fixtures, without external inputs."""
from copy import copy,deepcopy
from hashlib import sha256
import subprocess
from tempfile import TemporaryDirectory
import json
from pathlib import Path
import sys

# Invoked as its own process to keep the formal owner's imports isolated.
FORMAL = Path(__file__).resolve().parents[2]/"formal/pon-nakamoto-v1"
sys.path.insert(0,str(FORMAL))
import test_model_consumer_context as contexts
import test_model_window_history as fixtures
import model_generation_sequence as sequences
from test_model_generation_sequence_parent import ParentBoundGenerationSequenceTests


# External constants for these public synthetic fixtures only. Do not derive a
# starting-model or history pin from a submitted receipt or generation.
INITIAL = "fec86f4be63f5ba300cf442f21f2e5d067c44419eb5f8e3c5f018524b068175e"
ANCHOR = "b1db23821fd0f8af02bde63b1672a54f4ea03d11f7849ee66e8f57ddc132fc87"


def require(ok,message):
    if not ok:
        raise ValueError(message)


def checked(fixture,plans,*,parent=False,initial=INITIAL):
    raw,_ = fixture.owner.freeze_exposure_history(fixture.history)
    owner = (sequences.verify_parent_bound_generation_sequence if parent else
             sequences.verify_context_bound_generation_sequence)
    result = owner(raw,ANCHOR,fixture.generations,fixture.receipts,fixture.attestations,
                   plans,initial,fixture.contexts)
    require(result["context_signatures_verified"] and result["supplied_run_plans_verified"]
            and result["supplied_plan_exposure_verified"]
            and result["reported_cross_generation_chronology_verified"]
            and not any(result[key] for key in ("actual_model_installation_verified",
                         "independent_controller_verified","new_consumer_benefit_verified",
                         "hidden_windows_excluded","prospective_accepted","independent_accepted",
                         "public_reward_eligible","production_activation","physical_custody_verified",
                         "ordinary_hepta_generation_verified")),"unexpected authority")
    return result


def parent_control():
    # Separate, existing parent-bound fixture. Do not retrofit the earlier windows.
    host = ParentBoundGenerationSequenceTests()
    host.setUp()
    evidence = host.case(("adopted","no_update","adopted"))
    before = deepcopy(evidence)
    verified = host.verify(evidence)
    require(evidence==before and verified["supplied_parent_control_identities_verified"]
            and not verified["production_activation"] and not verified["public_reward_eligible"]
            and not verified["actual_model_installation_verified"],"unexpected V3 authority")
    bindings = verified["parent_control_bindings"]
    require(bindings[2]["evaluated_parent_control"]==bindings[0]["adopted_model"]==
            bindings[1]["adopted_model"]!=evidence["generations"][1]["candidate_model"],
            "retained predecessor lost")
    return dict(schema=verified["schema"],reference=verified["id"],
                path=[row["decision"] for row in bindings],
                retained_predecessor_evaluated=True,installed=False,reward=False,production=False)


RELEASE_PINS = {
    "protocol.py":"f91a5e61ce796217a7ea862cfcc8ceb0369a5512280b113b21175fd65618f961",
    "campaign_gate.py":"2231848ed5cba91845950787695819b8089b47bda6c56c4492bf8fbcdc9ed3bd",
    "control_separation.py":"27f7f5a71612d657a9eafd7fd922fbf0d4af286ff3a5c2948c475b049cf4f386",
    "test_control_separation.py":"2636bb1895996ed7769563afd888bf434479b00acbabe7e3503504d288bc5abe",
    "test_learning_control_join.py":"bea663ab6f379842566f03efd9a4b1c93e2ba2da4443caf8bc74950081116727",
}


def release_control(parent):
    # The sparse checkout can omit this release-only directory. Use git's
    # original public blobs, check each before importing, and write no receipt.
    with TemporaryDirectory(prefix="version-release-") as folder:
        location = Path(folder)
        for name,expected in RELEASE_PINS.items():
            raw = subprocess.check_output(["git","-C",FORMAL.parents[1],"show",
                                           "HEAD:formal/release-finality-v2/"+name],timeout=30)
            require(sha256(raw).hexdigest()==expected,"changed release fixture")
            (location/name).write_bytes(raw)
        sys.path.insert(0,str(location))
        import test_learning_control_join as campaign
        from test_control_separation import refresh as rebind
        statuses = {}
        for label in ("complete","missing","same_operator"):
            sample = campaign.LearningControlJoinTests()
            sample.setUp()
            if label=="missing":
                sample.manifest["separation_reviews"] = []
            if label=="same_operator":
                actors = {row["role"]:row["controller_id"] for row in sample.manifest["bindings"]}
                sample.manifest["common_control"].append(dict(
                    controllers=sorted((actors["trainer"],actors["evaluator"])),kind="same_operator"))
            sample.control = rebind(sample.manifest,sample.policy)
            packet,trusted = sample.packet()
            result = sample.review(packet,trusted)
            require(result["learning_input_review"]["original_v3_result"]["id"]==parent["reference"]
                    and result["qualification"]=="HOLD_NO_GO"
                    and not any(result[k] for k in ("independent_control_accepted",
                             "learning_actor_control_binding_verified","physical_installation_accepted",
                             "prospective_neural_gain_accepted","hepta_final_use","production_activation")),
                    "inconsistent release boundary")
            statuses[label] = result["control_material_review"]["status"]
        require(statuses==dict(complete="MATERIAL_REVIEW_COMPLETE",missing="UNRESOLVED",
                               same_operator="CONFLICT"),"unexpected material review")
        return dict(statuses=statuses,common_v3_parent_result=True,
                    qualification=result["qualification"],release_sources=RELEASE_PINS,
                    missing=result["missing_external_acceptance"],
                    operator_association=False,external_use=False,production=False)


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
    baseline = case.verify()
    sequence = checked(case,plans)
    require(sequence["verified_context"]==baseline["id"] and baseline["history"]==ANCHOR,
            "different verified context")
    errors = {}
    def failed(name,expected,example,items=plans,**options):
        try:
            checked(example,items,**options)
        except ValueError as exc:
            require(expected==str(exc),"unexpected "+str(exc))
            errors[name] = expected
            return
        raise ValueError("unexpected acceptance "+name)

    conflict = contexts.identity("another-model-fixture")
    failed("wrong_initial","GENERATION_SEQUENCE_INITIAL_MODEL",case,initial=conflict)
    failed("context_only_fixture_as_parent","GENERATION_SEQUENCE_PARENT_CONTROL_BINDING",
           case,parent=True)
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
    failed("late_first_use","GENERATION_SEQUENCE_PREDECESSOR_USE",trial)
    trial = clone(case)
    trial.receipts[2]["used_at"] = trial.history["entries"][2]["observed_at"]
    refresh(trial)
    failed("immediate_use","CONSUMER_BENEFIT_FUTURE_USE",trial)
    failed("missing_plan","GENERATION_SEQUENCE_PLAN_COUNT",case,plans[:2])
    failed("repeated_plan","GENERATION_SEQUENCE_PLAN_BINDING",case,[plans[0],plans[1],plans[1]])

    trial = clone(case)
    # A locally consistent report names a different candidate from the frozen plan.
    for row in (trial.receipts[-1],trial.generations[-1]):
        row.update(candidate_model=conflict,adopted_model=conflict)
    refresh(trial)
    coherent = trial.verify()
    require(coherent["history"]==baseline["history"] and coherent["id"]!=baseline["id"],
            "control did not share the original history")
    failed("coherent_alternate_label","GENERATION_SEQUENCE_CANDIDATE_BINDING",trial)
    other = deepcopy(plans)
    other[-1]["candidate"] = conflict
    failed("alternate_plan_and_label","GENERATION_SEQUENCE_PLAN_BINDING",trial,other)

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
    parent = parent_control()
    return dict(schema="synthetic-consumer-history-check-v2",context=baseline["id"],
                sequence=sequence["id"],sequence_schema=sequence["schema"],
                separate_parent_fixture=parent,release_control=release_control(parent),
                history=baseline["history"],generations=case.generations,
                verified_rows=3,rejected=errors,retained_previous_despite_improvement=holds,
                coherent_alternate_label_passed_without_plan=True,
                actual_installation=False,benefit=False,reward=False,production=False)


if __name__=="__main__":
    print(json.dumps(run(),sort_keys=True))
