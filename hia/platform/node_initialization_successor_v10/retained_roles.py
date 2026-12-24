"""Retain exact V9 source-bound actual roles, without reexecuting or relabeling prior Cargo/runtime receipts."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6
from hia.platform.node_initialization_successor_v7 import package_admission as p7
from hia.platform.node_initialization_successor_v8 import m00_admission as p8,worker_admission as w8
from hia.platform.node_initialization_successor_v9 import current_role_admission as r9,historical_worker_admission as w9

def retained_source_names(history,proof):
    s=proof["scope"];oldmap=proof["sources"];roles={}
    def report(x):
        n=x["path"];raw=a.read_regular(history,n)[0]
        a.require(a.identity(raw)==x["identity"]==oldmap[n],"retained exact report differs")
        return n,a.json_exact(raw)
    n,j=report(s["m04"]["m04_report"]);paths={n}
    for name,spec in m6.M04_PROFILES.items():
        art=s["m04"]["transport"][name]
        paths.update(m6.static_manifest(history,art,spec,oldmap))
        paths.update(j["producers"][name]["expected_ordered_rerun_paths"])
    for x in j["actual_cargo_roles"].values():paths.update(x["ordered_rerun_sources"])
    a.require(set(j["source_identities"])<=paths,"retained M04 source roster differs")
    roles["transport"]=paths
    n,j=report(s["da"]["da_report"]);paths={n}
    for x in j["actual_selected_cargo_roles"].values():
        for cap in x["captures"]:
            paths.update(y["path"] for y in cap["ordered_rerun_sources"])
            paths.add("trillionnium/crates/"+cap["package"]+"/build.rs")
    paths.update(x[0] for x in r9.DA_ARCHIVES.values());roles["da"]=paths
    n,j=report(s["schedule"]["report"]);paths={n}
    for name,row in j["roles"].items():
        paths.add(row["manifest_path"]);paths.update(row["current_source_map"]);paths.update(row["unchanged_machine_or_binding"])
    roles["schedule_auth"]=paths
    n,j=report(s["reserve"]["report"]);paths={n}
    paths.update(m6.static_manifest(history,s["reserve"]["artifact"],m6.M15_SPEC,oldmap))
    paths.update(s["reserve"]["dynamic"]["paths"])
    roles["reserve"]=paths
    n,j=report(s["package"]["report"]);paths={n}
    for name,spec in (("market",p8.SPECS["market"]),("request",p8.SPECS["request"]),("m05",p7.SPECS["m05"])):
        paths.update(m6.static_manifest(history,s["package"]["artifacts"][name],spec,oldmap))
    for x in s["package"]["dynamic_roles"].values():paths.update(x["ordered_rerun_sources"])
    roles["package"]=paths
    roles["worker_pure"]=w9.verify_pure(history,oldmap)
    old8=a.json_exact(proof["records"]["v8"]["hia/platform/node_initialization_successor_v8/scope.json"][0])
    paths=set()
    for label,record in old8["worker"].items():
        a.verify_artifact(history,record)
        paths.update((record["path"],record["receipt"]["path"],record["binding"]["path"]))
    paths.update(w8.LINKERS.values())
    for label in ("lock","binding","report"):paths.add(old8["worker_cli"][label]["path"])
    lock=a.json_exact(a.read_regular(history,old8["worker_cli"]["lock"]["path"])[0])
    a.require(w9.exact_drift(lock["sources"],{n:oldmap[n] for n in lock["sources"]},{"modified":{w9.LOCK:{"before":w9.OLD_LOCK,"after":w9.CURRENT_LOCK}}})==s["worker_hold"]["historical_source_reviewed_current_drift"],"retained historical Worker lock drift differs")
    paths.update(lock["sources"]);roles["worker_historical_hold"]=paths
    paths=set()
    for row in s["evidence"]:
        n,j=report(row);a.require(all(j.get(k)==v for k,v in row["fields"].items()),"retained bounded evidence differs");paths.add(n)
    roles["bounded_evidence"]=paths
    for group,paths in roles.items():a.require(paths<=set(oldmap),"retained role source escaped exact V9 source map "+group)
    return {k:tuple(sorted(v)) for k,v in roles.items()}

BENCH_MANIFEST="trillionnium/crates/trnm-bench/Cargo.toml"

def verify(root,history,proof,expected,scope,review):
    groups=retained_source_names(history,proof);a.require({k:list(v) for k,v in groups.items()}==scope["retained_role_source_rosters"],"exact retained V9 role roster differs")
    names=set().union(*map(set,groups.values()))
    changed={n for n in names if expected[n]!=proof["sources"][n]}
    a.require(changed=={BENCH_MANIFEST} and BENCH_MANIFEST in groups["worker_historical_hold"]
              and all(BENCH_MANIFEST not in paths for k,paths in groups.items() if k!="worker_historical_hold")
              and review["modified"][BENCH_MANIFEST]=={"before":proof["sources"][BENCH_MANIFEST],"after":expected[BENCH_MANIFEST]}
              and scope["historical_worker_additional_reviewed_current_drift"]=={BENCH_MANIFEST:review["modified"][BENCH_MANIFEST]},
              "retained historical Worker additional exact Bench drift differs")
    for n in sorted(names):
        raw=a.read_regular(root,n)[0]
        a.require(a.identity(raw)==expected[n],"retained V9 role current bytes differ "+n)
        if n!=BENCH_MANIFEST:a.require(expected[n]==proof["sources"][n],"retained V9 role source changed "+n)
    a.require(scope["retained_worker_hold"]==proof["scope"]["worker_hold"],"historical Worker HOLD erased")
    return names
