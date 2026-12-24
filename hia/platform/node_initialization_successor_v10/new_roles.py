"""Bound independent V10 Bench opt-in candidate and exact standalone role witnesses."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as r9
BENCH="hia/artifacts/bench-profile-three-cost-v1/observation.json"
COST="hia/artifacts/bench-profile-three-cost-v1/cost.json"
STATIC={
 "epoch":("hia/artifacts/bench-profile-epoch-text-v1/static-emission.json","trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex","libtrnm_bench_profile_epoch_text_hia.a",("profile_epoch_text.o",)),
 "full":("hia/artifacts/bench-profile-report-v1/static-emission.json","trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex","libtrnm_bench_profile_report_hia.a",("profile_profile_native.o","profile_report_native.o")),
}
def read(root,expected,n):
    raw=a.read_regular(root,n)[0];a.require(a.identity(raw)==expected[n],"new exact role source differs "+n);return raw

def verify(root,scope,expected,dynamic):
    j=a.json_exact(read(root,expected,BENCH));raw=read(root,expected,COST);cost=a.json_exact(raw)
    a.require(j["schema"]=="TRNM-M17-CURRENT-SERDE157-THREE-PROFILE-COST-OBSERVATION-v1"
      and j["status"]=="PASS_BOUNDED_BYTE_PARITY_FULL_REPORT_COST_REGRESSION_REMAINS"
      and j["authority"]=="HOLD" and j["all31_build_source_pin_rows_verified"] is True
      and j["workspace_lock"]==expected["trillionnium/Cargo.lock"]
      and j["cost_raw"]==a.identity(raw) and cost["actual_processes"]==378 and cost["distinct_workloads"]==42
      and j["full_report_cost_blocker_closed"] is False and j["production_activation"] is False and j["whole_chain_qualified"] is False,
      "V10 M17 actual bounded cost/source role differs")
    a.require(len(j["source_identities"])==41 and {k:v["tests"] for k,v in j["package_default_epoch_full"].items()}=={"default":15,"epoch":18,"full":19}
      and all(v["failed"]==v["strict_exit"]==0 for v in j["package_default_epoch_full"].values()),
      "V10 M17 actual source/ordinary profile evidence differs")
    names={BENCH,COST}
    for n,row in j["source_identities"].items():
        a.require(a.full_identity(read(root,expected,n))=={k:v for k,v in row.items() if k!="role"},"M17 tested exact source identity differs")
        names.add(n)
    for role,(report,encoded,arc,members) in STATIC.items():
        st=a.json_exact(read(root,expected,report));machine=bytes.fromhex(read(root,expected,encoded).decode("ascii"))
        a.require(st["status"]=="emitted_not_executed" and st["production_activation"] is False,
                  "M17 actual original emission scope differs")
        def pin(row):return {"bytes":row[0],"sha256":row[1]}
        a.require(a.identity(machine)==pin(st["artifacts"][arc]),"M17 exact static archive differs")
        a.require(a.archive_members(machine)=={n:pin(st["artifacts"][n]) for n in members},"M17 exact static archive members differ")
        names.update((report,encoded))
    a.require(set(dynamic)=={"producer_root","cargo","build_output","static_receipts"} and set(dynamic["static_receipts"])==set(STATIC),"M17 actual exact dynamic locator role differs")
    release=j["release_build"]
    rows=r9.cargo_rows(dynamic["cargo"],release["actual_cargo_jsonl"])
    out_path,output=r9.external(dynamic["build_output"])
    event,out=r9.cargo_build_event(rows,"trnm-bench",out_path)
    a.require(a.identity(output)==release["actual_build_script_output"] and event["cfgs"]==event["linked_libs"]==[],"M17 actual release build role differs")
    paths=r9.normalized_paths(root,dynamic["producer_root"],"trnm-bench",output,expected)
    a.require(paths==scope["m17_ordered_current_rerun_paths"] and len(paths)==31 and set(paths)<=names,
              "M17 actual ordered rerun source roster differs")
    a.require({x for x in output.decode().splitlines() if x.startswith("cargo:rustc-link-arg-bin=")}==
      {"cargo:rustc-link-arg-bin=trnm-bench="+str(out/x[2]) for x in STATIC.values()},"M17 actual bin-only archive role differs")
    for role,(report,encoded,arc,members) in STATIC.items():
        sr,raw=r9.external(dynamic["static_receipts"][role]);a.require(raw==read(root,expected,report),"M17 actual static emitter receipt differs")
        machine=bytes.fromhex(read(root,expected,encoded).decode("ascii"));pin=release["archive_roles"][arc]
        a.require(a.identity(raw)==pin["actual_static_emitter_receipt"] and a.identity(machine)=={k:pin[k] for k in ("bytes","sha256")}
                  and a.read_regular(out,arc)[0]==machine and a.read_regular(sr.parent,arc)[0]==machine,
                  "M17 actual physical static and Cargo archive bytes differ")
    for row in scope["new_role_reports"]:
        n=row["path"];j=a.json_exact(read(root,expected,n));a.require(a.identity(read(root,expected,n))==row["identity"]
          and all(j.get(k)==v for k,v in row["fields"].items()),"V10 new independent bounded report differs");names.add(n)
    return names
