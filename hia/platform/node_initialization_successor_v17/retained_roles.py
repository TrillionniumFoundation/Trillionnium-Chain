"""Preserve exact V16 actual current role sources, without replaying prior runtime."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles
CENTRAL={"config/hia-migration-additions-v2.json","docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md","config/pon/pq-cross-branch-corpus-v1.json"}
def verify(root,proof,expected,scope,review,dynamic):
    _,raw=roles.external(dynamic);actual=a.json_exact(raw)
    a.require(a.identity(raw)==proof["report"]["actual_raw_result"] and actual["status"]=="INSTALLED_NOT_EXECUTED"
      and actual["source_map"]==proof["sources"] and actual["source_modes"]==proof["source_modes"]
      and actual["publication"]==proof["report"]["publication"] and actual["machine_archives_identical"] is True
      and actual["independent_non_node_artifacts_verified"]==scope["retained_v16_actual_role_labels"],"prior V16 exact actual receipt differs")
    old=proof["scope"]
    for k in ("retained_worker_hold","historical_worker_additional_reviewed_current_drift","historical_v10_m17_exact_reviewed_current_drift","historical_v11_m17_exact_reviewed_current_drift","historical_request_status_context_drift"):
        a.require(scope[k]==old[k],"prior exact historical HOLD/source drift record changed "+k)
    a.require(set(review["modified"])==CENTRAL,"V17 only exact central source transitions expected")
    for n,pin in proof["sources"].items():
        if n in CENTRAL:a.require(review["modified"][n]["before"]==pin and expected[n]==review["modified"][n]["after"],"V17 reviewed central source transition differs")
        else:a.require(expected[n]==pin and a.identity(a.read_regular(root,n)[0])==pin,"prior V16 source role changed "+n)
    return set(proof["sources"])-CENTRAL
