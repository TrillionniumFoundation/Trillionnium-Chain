"""Offline comparison of fixed test observations. Never a model grant or receipt."""
from copy import deepcopy
from hashlib import sha256
import json


# Regression identifiers for independent repository fixtures, pinned after observing them.
# This artificial pairing cannot establish that the three artifacts describe the same model.
NATIVE = "938133d279edfbb22b5a36caa3b3e033f1ead3487350579d52d8533b30c6bba6"
HISTORY = "2a2910a376822737b8cdb5c6f73a94df6e4aed1ceebe1819b0bd4ab75d69249f"
FIXED_MAP = "175bc8c490bca4db2a4ecadec421069073a49d7dab0bb0736402a761747fc1ad"
FIXTURE = dict(
    schema="synthetic-window-correspondence-v1",
    capsule_scope="cd28ad8b91b78e5d5a42f18932a0bb89d094b2439ad3a7d1248382dc9ce76669",
    separate_tcv="515dc3d2a1bc8cfa7ab0d5aeac1658d59a6b53920ad1f076ea55f4f4419e610d",
    ordered_reports=[
        "c1fac32c3402d74bbabdb592b1c853835654cf464c71a231c5f34637ee103d77",
        "b9e5ce2450931eb24e5c5c72b4c1c623561fab8ee3a4d247b4aeb54e77ca1199",
        "291e7b8a2ed34f77a99e83aae9cff8acb6c9b8b3f39f2691801384b47f10387f"],
    compared_report=3,purpose="offline-fixture-comparison-only")
CURRENT = dict(registry_sequence=1,registry_digest="02"*32,withdrawal_head="06"*32,
               model_generation=1,authorization_scope="15"*32,withdrawn=False)


def pin(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def require(ok,reason):
    if not ok:
        raise ValueError(reason)


def compare(observation,history,mapping,current,at_ns):
    """Fixed fixture equality, not a predicate over real approved bindings or grants."""
    require(type(mapping) is dict and pin(mapping)==FIXED_MAP,"missing_or_unrecognized_correspondence")
    require(type(observation) is dict and type(history) is dict,"missing_observation")
    native,version = observation.get("native"),observation.get("separate_tcv_fixture")
    require(pin(native)==mapping["capsule_scope"],"different_native_context")
    require(pin(version)==mapping["separate_tcv"],"different_complete_version")
    reports = history.get("generations")
    require(type(reports) is list and len(reports)==3 and
            list(map(pin,reports))==mapping["ordered_reports"],"different_consumer_lineage")
    require(pin(observation)==NATIVE and pin(history)==HISTORY,"different_fixture_result")
    require(type(at_ns) is int and native["from_ns"]<=at_ns<native["until_ns"],"time")
    require(type(current) is dict and set(current)==set(CURRENT)
            and current["withdrawn"] is False,"missing_or_withdrawn")
    for k in CURRENT.keys()-{"withdrawn"}:
        require(type(current[k]) is type(native[k]) and current[k]==native[k],"changed_"+k)
    named = reports[mapping["compared_report"]-1]
    require(named["decision"]=="adopted" and named["candidate_model"]==named["adopted_model"],
            "wrong_comparison_role")
    return dict(synthetic_pairing_matched=True,model_equivalence_verified=False,
                permit_is_use=False,live_permission=False,installed=False,
                external_demand=False,consumer_benefit=False,reward=False,production=False)


def controls(native,history):
    now = 1_500_000_000
    positive = compare(native,history,FIXTURE,CURRENT,now)
    errors = {}
    def deny(label,a=native,b=history,table=FIXTURE,state=CURRENT,t=now):
        try:
            compare(a,b,table,state,t)
        except ValueError as error:
            errors[label] = str(error)
            return
        raise ValueError("unexpected match "+label)

    deny("no_mapping",table=None)
    deny("wrong_ordinal",table=dict(FIXTURE,compared_report=1))
    deny("numeric_label_only",table={"model_generation":1,"registry_sequence":1})
    deny("borrowed_budget",b={"generations":[native["durable_spent"]]*3})
    deny("no_current",state=None)
    deny("withdrawn",state=dict(CURRENT,withdrawn=True))
    deny("unauthenticated_time",t=True)
    deny("too_early",t=native["native"]["from_ns"]-1)
    deny("at_expiry",t=native["native"]["until_ns"])
    for k in sorted(CURRENT.keys()-{"withdrawn"}):
        value = CURRENT[k]
        deny("current_"+k,state={**CURRENT,k:value+1 if type(value) is int else "ef"*32})
    for field in ("native","separate_tcv_fixture"):
        for k,v in native[field].items():
            change = deepcopy(native)
            del change[field][k]
            deny("missing_"+field+"_"+k,a=change)
            change[field][k] = v+1 if type(v) is int else "00"*(len(v)//2)
            deny("changed_"+field+"_"+k,a=change)
    for i in range(3):
        revised = deepcopy(history)
        revised["generations"][i] = revised["generations"][(i+1)%3]
        deny("duplicate_row_"+str(i),b=revised)
        for k in history["generations"][i]:
            wrong = deepcopy(history)
            del wrong["generations"][i][k]
            deny("missing_"+str(i)+"_"+k,b=wrong)
            wrong["generations"][i][k] = "no_update" if k=="decision" else "00"*32
            deny("changed_"+str(i)+"_"+k,b=wrong)
    deny("reordered_rows",b=dict(history,generations=history["generations"][::-1]))
    deny("receipt_only",b={"generations":history["generations"]})
    deny("claim_as_use",a=dict(native,recorded_attempts=native["durable_spent"]))
    return dict(positive=positive,negative_count=len(errors),negative=errors)
