"""Retain exact V10 role proof sources; M17 prior four paths explicitly historical."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

M17_CHANGED=frozenset(("hia/src/bench/format_fixed.hepta","hia/platform/bench_profile_report_v1/build_static.py","trillionnium/crates/trnm-bench/build.rs","trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex"))

def verify(root,proof,expected,scope,review,dynamic):
    _,raw=roles.external(dynamic);actual=a.json_exact(raw)
    a.require(a.identity(raw)==proof["report"]["actual_raw_result"] and actual["status"]=="INSTALLED_NOT_EXECUTED"
      and actual["source_map"]==proof["sources"] and actual["source_modes"]==proof["source_modes"]
      and actual["publication"]==proof["report"]["publication"] and actual["machine_archives_identical"] is True
      and actual["independent_non_node_artifacts_verified"]==scope["retained_v10_actual_role_labels"],"prior V10 actual role receipt differs")
    old=proof["scope"];groups=old["retained_role_source_rosters"]
    a.require(groups==scope["retained_role_source_rosters"] and old["additional_witness_paths"]==scope["prior_additional_role_witness_paths"],"prior exact V10 role source rosters differ")
    names=set().union(*map(set,groups.values()))
    for n in names:a.require(a.identity(a.read_regular(root,n)[0])==expected[n]==proof["sources"][n],"prior V9/V10 exact retained current role source changed "+n)
    witnesses=set(old["additional_witness_paths"])
    drift={n:{"before":proof["sources"][n],"after":expected[n]} for n in witnesses if expected[n]!=proof["sources"][n]}
    a.require(set(drift)==M17_CHANGED and drift==scope["historical_v10_m17_exact_reviewed_current_drift"]
      and all(review["modified"][n]==x for n,x in drift.items()),"V11 exact historical V10 M17 source transition differs")
    for n in witnesses:a.require(a.identity(a.read_regular(root,n)[0])==expected[n],"prior V10 role witness current bytes differ "+n)
    for row in old["new_role_reports"]:
        n=row["path"];a.require(a.identity(a.read_regular(root,n)[0])==row["identity"]==proof["sources"][n]==expected[n],"prior V10 bounded evidence changed")
    a.require(scope["retained_worker_hold"]==old["retained_worker_hold"] and scope["historical_worker_additional_reviewed_current_drift"]==old["historical_worker_additional_reviewed_current_drift"],"historical Worker current HOLD erased")
    return names|witnesses|{row["path"] for row in old["new_role_reports"]}
