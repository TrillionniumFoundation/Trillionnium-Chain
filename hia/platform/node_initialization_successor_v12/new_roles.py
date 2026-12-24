"""Exact V12 R3 actual matched Bench role, independent bounded research witnesses."""
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v9 import current_role_admission as r9
from .retained_roles import M17_CHANGED

R1="hia/qualification/m17-fixed4-fast-scalar-v11-dot/observation.json"
R2="hia/qualification/m17-report-bridge-copy-elision-r2-dot/observation.json"
R3="hia/qualification/m17-report-copy-loop-r3-direct-matched-dot/observation.json"
OLD_BENCH="hia/artifacts/bench-profile-three-cost-v1/observation.json"
GROWTH="hia/qualification/growth-mandatory-capacity-report-current-v1-20261224/observation.json"
M09="hia/qualification/chain-m09-tensor-stream-batched-v1-484ebf/observation.json"
M00="hia/qualification/m00-task-metadata-compatibility-report-current-v1-20261224/observation.json"

def read(root,expected,n):
    raw=a.read_regular(root,n)[0];a.require(a.identity(raw)==expected[n],"V12 exact new current role source differs "+n);return raw

def report(root,expected,n):
    return a.json_exact(read(root,expected,n))

def verify_bench(root,proof,scope,expected,review,dynamic):
    r1=report(root,expected,R1);r2=report(root,expected,R2);r3=report(root,expected,R3);old=report(root,expected,OLD_BENCH)
    a.require(r3["schema"]=="trnm.m17.pure-report-sequential-copy-r3-direct-matched-observation.v1"
      and r3["status"]=="PASS_BYTE_PARITY_DIRECT_MATCHED_MEDIAN_GAIN_RESIDUAL_HOLD" and r3["authority"]=="HOLD"
      and r3["prior_r1_observation"]==expected[R1]==proof["sources"][R1] and r3["prior_r2_observation"]==expected[R2]
      and r2["prior_r1_observation"]==expected[R1] and r2["machine_archives_byte_identical_to_r1"] is True
      and all(r3[k] is False for k in ("default_activation_changed","production_activation","node_integration_complete","retirement_accepted","whole_chain_native","full_report_cost_blocker_closed")),"V12 R3 current exact bounded report differs")
    delta=r3["current_exact_source_transition"]["relative_r1_combined"]
    a.require(set(delta)==M17_CHANGED and all(review["modified"][n]==x and proof["sources"][n]==x["before"] and expected[n]==x["after"] for n,x in delta.items()),"V12 exact current R1->R3 combined source transition differs")
    # R2 intermediate build pin stays historical, not silently reclassified current.
    mid=r2["current_exact_two_source_transition"];r3delta=r3["current_exact_source_transition"]["relative_r2"]
    a.require(set(mid)=={"trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs","trillionnium/crates/trnm-bench/build.rs"}
      and all(proof["sources"][n]==x["before"] for n,x in mid.items())
      and r3delta["trillionnium/crates/trnm-bench/build.rs"]["before"]==mid["trillionnium/crates/trnm-bench/build.rs"]["after"]
      and expected["trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs"]==mid["trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs"]["after"],
      "V12 exact R2 intermediate source identity differs")
    names={R1,R2,R3,OLD_BENCH}
    for n,row in old["source_identities"].items():
        raw=read(root,expected,n);a.require(n in proof["sources"] and (n in M17_CHANGED or proof["sources"][n]==expected[n]),"V12 exact current R3 source context differs")
        names.add(n)
    a.require(r3["actual_original_fixedpoint_both_backends"]["exit"]==0
      and {k:v["actual_tests_passed"] for k,v in r3["actual_ordinary_packages"].items()}=={"default":15,"epoch":18,"full":19}
      and all(v["failed"]==v["strict_exit"]==0 for v in r3["actual_ordinary_packages"].values()),"V12 R3 actual original fixedpoint/package role differs")
    matched=r3["actual_direct_matched_comparison"]
    a.require(matched["actual_groups"]==126 and matched["actual_processes"]==504 and matched["distinct_workloads"]==42
      and matched["original_baseline_position_counts"]=={"first":63,"last":63} and set(matched["selected_order_counts"].values())=={21}
      and matched["same_existing_process_timing_and_persisted_fixedpoint_readback"] is True and matched["all_stable_fields_equal"] is True
      and matched["paired_comparison"]["R3_vs_R1"]["cpu_ns"]["paired_ratio"]["p50"]==0.9114380813945817
      and matched["paired_comparison"]["R3_vs_R2"]["cpu_ns"]["paired_ratio"]["p50"]==0.9363056706459727
      and matched["paired_comparison"]["R3_vs_original"]["cpu_ns"]["paired_ratio"]["p50"]==1.3047011011437846,
      "V12 R3 actual direct matched cost scope/residual HOLD differs")
    a.require(set(dynamic)=={"producer_root","cargo","static_receipt","matched_cost","independent_cost"},"V12 exact R3 current external locator roster differs")
    _,raw=r9.external(dynamic["matched_cost"]);actual=a.json_exact(raw)
    a.require(a.identity(raw)==matched["raw_identity"] and {k:v for k,v in actual.items() if k!="rows"}=={k:v for k,v in matched.items() if k!="raw_identity"},"V12 actual matched R3 raw report differs")
    _,raw=r9.external(dynamic["independent_cost"]);a.require(a.identity(raw)==r3["actual_independent_r3_balanced_cost"]["raw_identity"],"V12 current R3 independent cost raw differs")
    release=r3["actual_locked_release"];rows=r9.cargo_rows(dynamic["cargo"],release["cargo_jsonl"])
    event=[x for x in rows if x.get("reason")=="build-script-executed" and "/trnm-bench#" in x["package_id"]];a.require(len(event)==1,"V12 R3 actual Cargo package role differs")
    out=Path(event[0]["out_dir"]);p,output=r9.external(str(out.parent/"output"));ev,od=r9.cargo_build_event(rows,"trnm-bench",p)
    a.require(a.identity(output)==release["actual_build_output"] and ev["cfgs"]==ev["linked_libs"]==[],"V12 R3 actual raw Cargo build role differs")
    paths=r9.normalized_paths(root,dynamic["producer_root"],"trnm-bench",output,expected)
    a.require(paths==release["ordered_rerun_paths"] and len(paths)==31 and set(paths)<=names,"V12 R3 exact ordered current Cargo source paths differ")
    sp,sr=r9.external(dynamic["static_receipt"]);a.require(a.identity(sr)==r3["actual_strict_static_reemit"]["receipt"],"V12 R3 actual strict static receipt differs")
    st=a.json_exact(sr);a.require(st["status"]=="emitted_not_executed" and st["production_activation"] is False,"V12 R3 actual static scope differs")
    for label,encoded in (("libtrnm_bench_profile_epoch_text_hia.a","profile_epoch_text_selfhost.hex"),("libtrnm_bench_profile_report_hia.a","profile_report_selfhost.hex")):
        n="trillionnium/crates/trnm-bench/native/"+encoded;machine=bytes.fromhex(read(root,expected,n).decode("ascii"))
        a.require(a.identity(machine)==release["actual_archives"][label] and a.read_regular(od,label)[0]==machine,"V12 R3 actual current Cargo archive differs")
        if label.endswith("profile_report_hia.a"):
            a.require(a.read_regular(sp.parent,label)[0]==machine and a.identity(machine)==r3["actual_strict_static_reemit"]["artifacts"][label]["current_r3"],"V12 R3 actual current static archive differs")
            a.require(a.archive_members(machine)=={k:{"bytes":st["artifacts"][k][0],"sha256":st["artifacts"][k][1]} for k in ("profile_profile_native.o","profile_report_native.o")},"V12 R3 actual current member identity differs")
        names.add(n)
    a.require({x for x in output.decode().splitlines() if x.startswith("cargo:rustc-link-arg-bin=")}=={"cargo:rustc-link-arg-bin=trnm-bench="+str(od/n) for n in release["actual_archives"]},"V12 R3 exact bin-only archive link role differs")
    return names

def verify_standalone(root,expected):
    names={GROWTH,M09,M00}
    j=report(root,expected,M00)
    a.require(j["schema"]=="trnm.hia.task-metadata-compatibility-report-current-v1" and j["actual"]["result"]=="PASS" and j["actual"]["native_observations"]==2054 and all(j["remaining"][k] is False for k in ("default_selected","global_components_changed","governance_authority","native_selected","node_integration_complete","production_activation","retirement_accepted")),"V12 M00 pure task metadata report bounded role differs")
    for n,sha in j["candidate_source_pins"].items():a.require(a.identity(read(root,expected,n))["sha256"]==sha,"V12 M00 exact candidate source differs");names.add(n)
    for n,pin in j["reference_source_pins"].items():raw=read(root,expected,n);a.require(a.identity(raw)["sha256"]==pin["sha256"] and a.git_blob(raw)==pin["git_blob"],"V12 M00 exact original source differs");names.add(n)
    j=report(root,expected,GROWTH)
    a.require(j["schema"]=="trnm.hia.growth-mandatory-capacity-report-current-v1" and j["actual"]["result"]=="PASS" and j["actual"]["native_observations"]==418 and all(j["remaining"][k] is False for k in ("actual_node_cli_qualification","admission_authority","default_selected","native_selected","node_integration_complete","production_activation","retirement_accepted")),"V12 Growth pure typed report scope differs")
    for n,sha in j["candidate_source_pins"].items():a.require(a.identity(read(root,expected,n))["sha256"]==sha,"V12 Growth exact current candidate source differs");names.add(n)
    for n,pin in j["reference_source_pins"].items():raw=read(root,expected,n);a.require(a.identity(raw)["sha256"]==pin["sha256"] and a.git_blob(raw)==pin["git_blob"],"V12 Growth exact original source differs");names.add(n)
    j=report(root,expected,M09)
    a.require(j["schema"]=="trnm.hia.m09.tensor-stream-batched-staging-qualification.v1" and j["status"]=="STANDALONE_FUNCTIONAL_PASS_PERFORMANCE_HOLD" and all(j[k] is False for k in ("full64GiB_read_qualified","native_tensor_owner_qualified","ordinary_caller_added","performance_acceptance","production_activation","retirement_accepted","selected_default_activation","whole_chain_native"))
      and j["functional"]["old_vs_candidate_complete_private_state"]["old_candidate_byte_exact_comparisons"]==208
      and j["functional"]["unchanged_original_private_layout"]["actual_native_calls"]==160 and j["paired_cost"]["actual_full_digest_match"] is True,
      "V12 M09 bounded functional/performance HOLD differs")
    for n,pin in j["source_scope"]["candidate_new_files"].items():a.require(a.identity(read(root,expected,n))==pin,"V12 M09 exact current candidate source differs");names.add(n)
    for n,key in (("hia/components.json","base_components_unchanged"),("hia/src/data_availability/cell_tensor_stream_readback.hepta","retained_original_source"),("hia/src/crypto/sha256_stream.hepta","shared_sha_source_unchanged"),("trillionnium/Cargo.lock","workspace_lock")):
        a.require(a.identity(read(root,expected,n))==j["source_scope"][key],"V12 M09 exact retained original source differs");names.add(n)
    # The recorded original staging tail is an exact suffix of the retained
    # original composed Core, not the whole entry fixture. Preserve the
    # original named marker and unique final source boundary.
    original=read(root,expected,"hia/src/data_availability/cell_tensor_stream_readback.hepta")
    marker=b"block b16(v111:readbuf,v112:u64,v113:u64,v114:mutbuf,b16_limit:u64)\n"
    at=original.rfind(marker)
    a.require(at>=0 and a.identity(original[at:])==j["source_scope"]["retained_original_staging_tail"],"V12 M09 exact retained original staging suffix differs")
    return names

MODEL="hia/qualification/chain-v10-registered-pilot-preflight-source-20261224/observation.json"
def verify_model(root,proof,expected,review):
    j=report(root,expected,MODEL);names={MODEL}
    a.require(j["schema"]=="trnm.registered-public-model-pilot-preflight-source-candidate.v1" and j["status"]=="PASS"
      and j["actual_original_baseline"]["tests"]==520 and j["actual_original_baseline"]["passes"]==390 and j["actual_original_baseline"]["skips"]==130
      and j["actual_candidate"]["tests"]==527 and j["actual_candidate"]["passes"]==397 and j["actual_candidate"]["skips"]==130 and j["actual_candidate"]["failures"]==0
      and j["actual_candidate"]["exact_original_skip_rows_preserved"] is True and j["actual_candidate"]["all_original_unique_pass_rows_preserved"] is True
      and all(j["scope"][k] is False for k in ("adoption_or_independent_custody","new_real_registration","original_model_forward_executed","production_qualification","real_spent_trial_reset","training_executed")),"V12 exact model preventive source-only role differs")
    a.require(len(j["source_delta"])==8,"V12 exact model source transition roster differs")
    for n,row in j["source_delta"].items():
        a.require(a.identity(read(root,expected,n))==row["candidate"],"V12 current model source differs "+n)
        if row["original"] is None:a.require(review["added"][n]==row["candidate"],"V12 exact new model source admission differs")
        else:a.require(review["modified"][n]=={"before":row["original"],"after":row["candidate"]},"V12 exact historical/current model source transition differs")
        names.add(n)
    a.require(expected["scripts/fixtures/llm_runtime_pilot_13e4c11d.py.txt"]["sha256"]==j["unchanged_original_historical_bytes_sha256"]==j["source_delta"]["scripts/llm_runtime_pilot.py"]["original"]["sha256"],"V12 exact frozen historical public model source fixture differs")
    current=j["actual_public_unreserved_preflight"]["source_material_and_shape_binding"]
    a.require(current["schema"]=="llm-runtime-registered-source-preflight-v1" and current["architecture_shape_count"]==272
      and j["actual_public_unreserved_preflight"]["readback_equal"] is True,"V12 current model public unreserved source preflight differs")
    for n,pin in current["sources"].items():a.require(a.identity(read(root,expected,n))==pin,"V12 model public source material pin differs "+n);names.add(n)
    return names

def verify(root,proof,scope,expected,review,dynamic):
    names=verify_bench(root,proof,scope,expected,review,dynamic)
    names.update(verify_standalone(root,expected))
    names.update(verify_model(root,proof,expected,review))
    for row in scope["new_role_reports"]:
        n=row["path"];j=report(root,expected,n);a.require(a.identity(read(root,expected,n))==row["identity"] and all(j.get(k)==v for k,v in row["fields"].items()),"V12 new bounded role report differs");names.add(n)
    for n,row in scope["additional_exact_source_pins"].items():
        a.require(a.full_identity(read(root,expected,n))==row,"V12 reviewed independent source exact identity differs");names.add(n)
    return names
