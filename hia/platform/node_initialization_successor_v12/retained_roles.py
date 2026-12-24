"""Retain actual V11 prior current role sources and explicit historical R1->R3 current transition."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

M17_CHANGED=frozenset(("hia/src/bench/report.hepta","hia/platform/bench_profile_report_v1/build_static.py","trillionnium/crates/trnm-bench/build.rs","trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex","trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs"))
def verify(root,proof,expected,scope,review,dynamic):
    _,raw=roles.external(dynamic);actual=a.json_exact(raw)
    a.require(a.identity(raw)==proof["report"]["actual_raw_result"] and actual["status"]=="INSTALLED_NOT_EXECUTED"
      and actual["source_map"]==proof["sources"] and actual["source_modes"]==proof["source_modes"]
      and actual["publication"]==proof["report"]["publication"] and actual["machine_archives_identical"] is True
      and actual["independent_non_node_artifacts_verified"]==scope["retained_v11_actual_role_labels"],"prior V11 actual role receipt differs")
    old=proof["scope"];groups=old["retained_role_source_rosters"]
    a.require(groups==scope["retained_role_source_rosters"] and old["prior_additional_role_witness_paths"]==scope["prior_v10_additional_role_witness_paths"]
      and old["additional_witness_paths"]==scope["prior_v11_additional_role_witness_paths"],"prior V11 exact retained role source rosters differ")
    names=set().union(*map(set,groups.values()))
    for n in names:a.require(a.identity(a.read_regular(root,n)[0])==expected[n]==proof["sources"][n],"prior V9/V10/V11 exact retained current role source changed "+n)
    witnesses=set(old["prior_additional_role_witness_paths"])
    drift={n:{"before":proof["sources"][n],"after":expected[n]} for n in witnesses if expected[n]!=proof["sources"][n]}
    a.require(set(drift)==M17_CHANGED and drift==scope["historical_v11_m17_exact_reviewed_current_drift"]
      and all(review["modified"][n]==x for n,x in drift.items()),"V12 exact historical V11 M17 source transition differs")
    for n in witnesses:a.require(a.identity(a.read_regular(root,n)[0])==expected[n],"prior V10 role witness current bytes differ "+n)
    v11w=set(old["additional_witness_paths"])
    for n in v11w:a.require(a.identity(a.read_regular(root,n)[0])==expected[n]==proof["sources"][n],"prior V11 standalone/witness changed "+n)
    for row in old["new_role_reports"]:
        n=row["path"];a.require(a.identity(a.read_regular(root,n)[0])==row["identity"]==proof["sources"][n]==expected[n],"prior V11 bounded evidence changed")
    for k in ("retained_worker_hold","historical_worker_additional_reviewed_current_drift","historical_v10_m17_exact_reviewed_current_drift","historical_request_status_context_drift"):
        a.require(scope[k]==old[k],"prior exact historical HOLD/source drift record changed "+k)
    return names|witnesses|v11w|{row["path"] for row in old["new_role_reports"]}
