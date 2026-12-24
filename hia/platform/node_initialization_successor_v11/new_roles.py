"""Exact V11 R1 Bench machine/role and standalone source-bound witness admission."""
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as r9
from .retained_roles import M17_CHANGED

BENCH="hia/qualification/m17-fixed4-fast-scalar-v11-dot/observation.json"
OLD_BENCH="hia/artifacts/bench-profile-three-cost-v1/observation.json"
OLD_COST="hia/artifacts/bench-profile-three-cost-v1/cost.json"
OLD_STATIC="hia/artifacts/bench-profile-report-v1/static-emission.json"
BENCH_TEST="hia/tests/test_bench_fixed4_fast_scalar_current_v1.py"
M05="hia/qualification/m05-lane-configuration-projection-current-20261224-dot/observation.json"
M12_PRIOR="hia/qualification/m12-native-budget-payment-report-current-v1-20261224/observation.json"
M12_CURRENT="hia/qualification/m12-development-payment-report-consumer-v1-20261224/observation.json"
REQUEST="hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/observation.json"
TILE="hia/qualification/checkpoint-tile-quantize-cross-target-20261224/observation.json"
BENCH_MANIFEST="trillionnium/crates/trnm-bench/Cargo.toml"

def read(root,expected,n):
    raw=a.read_regular(root,n)[0];a.require(a.identity(raw)==expected[n],"V11 exact new role source differs "+n);return raw

def report(root,expected,n):
    return a.json_exact(read(root,expected,n))

def verify_bench(root,proof,scope,expected,review,dynamic):
    j=report(root,expected,BENCH);prior=report(root,expected,OLD_BENCH)
    a.require(j["schema"]=="trnm.m17.fixed4-exact-bounded-scalar-fast-path-observation.v1"
      and j["status"]=="PASS_BYTE_PARITY_AND_MATERIAL_COST_REDUCTION_RESIDUAL_HOLD" and j["authority"]=="HOLD"
      and j["historical_v10_observation"]==expected[OLD_BENCH]==proof["sources"][OLD_BENCH]
      and j["historical_v10_cost"]==expected[OLD_COST]==proof["sources"][OLD_COST]
      and j["historical_v10_static_report"]==expected[OLD_STATIC]==proof["sources"][OLD_STATIC]
      and all(j[k] is False for k in ("default_activation_changed","production_activation","node_integration_complete","retirement_accepted","whole_chain_native","full_report_cost_blocker_closed")),
      "V11 R1 exact bounded current performance report differs")
    a.require(set(j["current_exact_four_source_transition"])==M17_CHANGED
      and all(review["modified"][n]==x and proof["sources"][n]==x["before"] and expected[n]==x["after"] for n,x in j["current_exact_four_source_transition"].items()),"V11 exact current R1 source transition differs")
    names={BENCH,OLD_BENCH,OLD_COST,OLD_STATIC,BENCH_TEST}
    for n,row in prior["source_identities"].items():
        raw=read(root,expected,n)
        a.require(proof["sources"][n]=={k:row[k] for k in ("bytes","sha256")} and (n in M17_CHANGED or a.full_identity(raw)=={k:v for k,v in row.items() if k!="role"}),"V11 current R1 source roster differs")
        names.add(n)
    a.require(j["actual_native_fixed4_rust_differential"]["actual_status"]=="PASS" and j["actual_native_fixed4_rust_differential"]["actual_finite_case_count"]==2026
      and all(x["actual_finite_calls"]==2026 and x["actual_refusal_controls"]==5 for x in j["actual_native_fixed4_rust_differential"]["actual_backends"].values())
      and j["actual_fixedpoint_original_report_both_backends"]["exit"]==0
      and {k:v["actual_tests_passed"] for k,v in j["actual_ordinary_packages"].items()}=={"default":15,"epoch":18,"full":19}
      and all(v["failed"]==v["strict_exit"]==0 for v in j["actual_ordinary_packages"].values()),"V11 R1 actual source differential/package role differs")
    cost=j["actual_balanced_current_cost"]
    a.require(cost["actual_processes"]==378 and cost["balanced_triplets"]==126 and cost["distinct_workloads"]==42 and cost["persisted_each_exact_original_fixed_point"] is True and cost["stable_fields_match"] is True
      and cost["full_report_still_slower_than_original_cpu_median"] is True and cost["current_full_report"]["cpu_ns"]["paired_ratio"]["p50"]==1.3736264909284839,"V11 R1 actual cost scope or residual HOLD differs")
    a.require(set(dynamic)=={"producer_root","cargo","static_receipt","cost"},"V11 exact R1 current external locator roster differs")
    _,costraw=r9.external(dynamic["cost"]);a.require(a.identity(costraw)==cost["raw_identity"],"V11 actual R1 balanced cost raw identity differs")
    release=j["actual_locked_release"];rows=r9.cargo_rows(dynamic["cargo"],release["cargo_jsonl"])
    event=[x for x in rows if x.get("reason")=="build-script-executed" and "/trnm-bench#" in x["package_id"]]
    a.require(len(event)==1,"V11 actual R1 Cargo build role differs")
    out=Path(event[0]["out_dir"]);p,raw=r9.external(str(out.parent/"output"))
    ev,od=r9.cargo_build_event(rows,"trnm-bench",p)
    a.require(a.identity(raw)==release["build_output"] and ev["cfgs"]==ev["linked_libs"]==[],"V11 actual R1 Cargo output differs")
    paths=r9.normalized_paths(root,dynamic["producer_root"],"trnm-bench",raw,expected)
    a.require(paths==release["ordered_rerun_relative_paths"] and len(paths)==31 and set(paths)<=names,"V11 actual R1 ordered current source paths differ")
    sp,sr=r9.external(dynamic["static_receipt"]);a.require(a.identity(sr)==j["actual_strict_static_reemit"]["receipt"],"V11 exact R1 actual static receipt differs")
    st=a.json_exact(sr);a.require(st["status"]=="emitted_not_executed" and st["production_activation"] is False,"V11 R1 static role overclaims")
    for label,encoded in (("libtrnm_bench_profile_epoch_text_hia.a","profile_epoch_text_selfhost.hex"),("libtrnm_bench_profile_report_hia.a","profile_report_selfhost.hex")):
        n="trillionnium/crates/trnm-bench/native/"+encoded
        machine=bytes.fromhex(read(root,expected,n).decode("ascii"))
        a.require(a.identity(machine)==release["actual_archives"][label] and a.read_regular(od,label)[0]==machine,"V11 current R1 actual archive identity differs")
        if label.endswith("profile_report_hia.a"):
            a.require(a.read_regular(sp.parent,label)[0]==machine and a.identity(machine)==j["actual_strict_static_reemit"]["artifacts"][label]["current"],"V11 current R1 actual static archive identity differs")
            a.require(a.archive_members(machine)=={k:{"bytes":st["artifacts"][k][0],"sha256":st["artifacts"][k][1]} for k in ("profile_profile_native.o","profile_report_native.o")},"V11 current R1 actual member map differs")
        names.add(n)
    a.require({x for x in raw.decode().splitlines() if x.startswith("cargo:rustc-link-arg-bin=")}=={"cargo:rustc-link-arg-bin=trnm-bench="+str(od/n) for n in release["actual_archives"]},"V11 R1 exact bin-only link role differs")
    return names

def verify_standalone(root,proof,scope,expected,review):
    names=set()
    j=report(root,expected,M05);names.add(M05)
    a.require(j["schema"]=="trnm.m05.lane-configuration-projection.current-observation.v1" and j["actual_tests"]["native_positive_observations"]==5146 and j["actual_tests"]["format_or_short_output_refusals"]==14 and j["actual_tests"]["failed"]==0 and all(j[k] is False for k in ("node_integration_complete","production_activation","retirement_accepted")),"V11 M05 pure projection exact bounded role differs")
    for n,pin in j["actual_receipt"]["new_paths"].items():a.require(a.identity(read(root,expected,n))==pin,"V11 M05 exact current source pin differs");names.add(n)
    n="trillionnium/crates/trnm-mempool/src/lib.rs";a.require(a.identity(read(root,expected,n))==j["actual_receipt"]["original_source"],"V11 original M05 constructor source differs");names.add(n)
    old=report(root,expected,M12_PRIOR);cur=report(root,expected,M12_CURRENT);names.update((M12_PRIOR,M12_CURRENT))
    a.require(old["qualification"]["result"]=="PASS" and old["qualification"]["native_observations"]==100 and cur["actual"]["result"]=="PASS" and cur["actual"]["explicit_selection_refusals"]==7 and cur["actual"]["selected_native_callback_tests_passed"]==2 and cur["actual"]["original_journal_report_checkpoint_unchanged"] is True
      and all(cur["remaining"][k] is False for k in ("default_selected","node_integration_complete","outer_node_facade_selected","owner_authority","production_activation","retirement_accepted")),"V11 M12 bounded immutable development callback role differs")
    for n,sha in old["candidate_source_pins"].items():a.require(a.identity(read(root,expected,n))["sha256"]==sha,"V11 M12 pure source pin differs");names.add(n)
    for n,pin in old["reference_source_pins"].items():
        raw=read(root,expected,n)
        if n in cur["source_pins"]:a.require(proof["sources"][n]["sha256"]==pin["sha256"]==cur["source_pins"][n]["reference_sha256"],"V11 historical M12 reference source differs")
        else:a.require(a.identity(raw)["sha256"]==pin["sha256"] and a.git_blob(raw)==pin["git_blob"],"V11 retained M12 original source differs")
        names.add(n)
    for n,pin in cur["source_pins"].items():a.require(proof["sources"][n]["sha256"]==pin["reference_sha256"] and a.identity(read(root,expected,n))["sha256"]==pin["candidate_sha256"] and review["modified"][n]["before"]==proof["sources"][n],"V11 current typed callback exact source transition differs");names.add(n)
    for n,sha in cur["test_pins"].items():a.require(a.identity(read(root,expected,n))["sha256"]==sha,"V11 current M12 typed callback test differs");names.add(n)
    for n,key,wanted in ((REQUEST,"actual_original_public_source_identities",91),(TILE,"current_exact_original_public_source_identities",6)):
        j=report(root,expected,n);names.add(n)
        a.require(j["authority"]=="HOLD" and j["physical_arm64_qualified"] is False and j["production_activation"] is False and j["whole_chain_qualified"] is False and len(j[key])==wanted,"V11 finite cross-target bounded role differs")
        archive=n.rsplit("/",1)[0]+"/artifacts.tar.xz";a.require(a.identity(read(root,expected,archive))==j["public_artifact_archive"],"V11 exact published cross-target public archive differs");names.add(archive)
        drift={}
        for src,pin in j[key].items():
            raw=read(root,expected,src);cur=a.full_identity(raw)
            if cur!=pin:drift[src]={"prior":pin,"current":cur}
            names.add(src)
        expected_drift=scope["historical_request_status_context_drift"] if n==REQUEST else {}
        a.require(drift==expected_drift,"V11 cross-target exact historical context transition differs")
    return names

def verify(root,proof,scope,expected,review,dynamic):
    names=verify_bench(root,proof,scope,expected,review,dynamic)
    names.update(verify_standalone(root,proof,scope,expected,review))
    for row in scope["new_role_reports"]:
        n=row["path"];j=report(root,expected,n);a.require(a.identity(read(root,expected,n))==row["identity"] and all(j.get(k)==v for k,v in row["fields"].items()),"V11 new bounded role report differs");names.add(n)
    return names
