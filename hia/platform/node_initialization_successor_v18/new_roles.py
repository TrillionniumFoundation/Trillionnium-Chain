"""V18 independent structural report and typed Value alternates; bounded historical observations."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v2 import rebind as v2
def verify(root,proof,scope,expected,review):
    names=set()
    def physical(n,pin):
        raw=a.read_regular(root,n)[0]
        a.require(a.identity(raw)=={k:pin[k] for k in ("bytes","sha256")} and expected[n]==a.identity(raw),"V18 exact physical role identity differs "+n)
        if "git_blob" in pin:a.require(a.git_blob(raw)==pin["git_blob"],"V18 exact role Git identity differs "+n)
        names.add(n);return raw
    def j(n):return a.json_exact(a.read_regular(root,n)[0])
    for n,pin in scope["additional_exact_source_pins"].items():physical(n,pin)
    for n,pin in scope["inactive_metadata_only_paths"].items():
        a.require(tuple(v2.git(root,"ls-tree","HEAD","--",n).decode().split()[:3])==tuple(pin) and n not in expected,"V18 inactive capsule or source candidate cannot be current source")
    graphrows=proof["scope"]["v56_exact_current_graph_source_pins"]
    a.require(len(graphrows)==566 and graphrows==scope["v56_exact_current_graph_source_pins"],"V18 exact active V56 graph changed")
    for n,pin in graphrows.items():physical(n,pin)
    a.require("trillionnium/crates/trnm-bench/build.rs" not in review["modified"] and not any("current-cargo-graph-v57" in n for n in review["added"]),"V18 active candidate graph promotion refused")
    p="hia/qualification/"
    for base in ("m17-btxt-digit-threshold-isolated-hold-dot","m17-btxt-radix100-pair-isolated-hold-dot"):
        r=j(p+base+"/observation.json");par=r["actual_parity"];cost=r["actual_bounded_same_work_cost"]
        a.require(r["active_source_promoted"] is False and r["authority"]=="HOLD_NO_ACTIVE_TEXT_OR_REPORT_PROMOTION" and r["full_report_cost_blocker_closed"] is False and par["original_integer_count"]==1896 and par["calendar_count"]==365 and par["refusal_count"]==15 and len(par["actual_per_arm"])==4 and cost["actual_groups"]==9044 and cost["calls_each_arm"]==144704 and cost["all_complete_output_scratch_canary_equal"] is True and cost["actual_cost"]["overall"]["cpu"]["p95"]>1,"V18 pure BTXT prior HOLD scope differs")
        for n,pin in r["exact_public_source_pins"].items():physical(n,pin)
        for n,pin in r.get("prior_exact_public_fixture_and_matched_harness_witnesses",{}).items():physical(n,pin)
    renderer=j(p+"m17-complete-renderer-one-frame-cost-dot/observation.json")
    a.require(renderer["status"]=="PASS_COMPLETE_RENDERER_SAME_OUTPUT_COST_RESIDUAL_HOLD" and renderer["actual_same_work_cost"]["pairs"]==101 and renderer["actual_same_work_cost"]["fixture_count"]==1 and renderer["actual_parity"]["no_live_clock_scheduler_BPRO_or_persistence"] is True,"V18 one historical renderer frame scope differs")
    physical("trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs",renderer["current_active_R3_bridge"]);physical("trillionnium/crates/trnm-bench/src/main.rs",renderer["current_original_main"])
    archive=bytes.fromhex(a.read_regular(root,"trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex")[0].decode());a.require(a.identity(archive)==renderer["active_R3_archive"],"V18 active R3 archive differs")
    report=j(p+"m17-report-structural-lf-standalone-current97-dot/observation.json");receipt_raw=a.read_regular(root,p+"m17-report-structural-lf-standalone-current97-dot/standalone-static-receipt.json")[0];receipt=a.json_exact(receipt_raw)
    a.require(report["schema"]=="trnm.m17.report-structural-lf-standalone-current97.v1" and report["status"]=="PASS_STANDALONE_STRUCTURAL_LF_EXACT_FULL_SELECTED_PERFORMANCE_HOLD" and report["standalone_candidate_only"] is True and report["pure_to_current_source_pin_count"]==15 and report["pure_to_current_source_pin_drift"]==0 and all(report[k] is False for k in ("active_default_changed","active_registry_selection_changed","active_rust_build_rs_changed","production_activation","retirement_accepted","whole_chain_native")),"V18 structural standalone report scope differs")
    a.require(report["standalone_paths"]==scope["structural_four_exact_source_pins"] and len(report["standalone_paths"])==4 and set(report["standalone_paths"])<=set(review["added"]),"V18 exact structural alternate source roster differs")
    for n,pin in report["standalone_paths"].items():physical(n,pin)
    a.require(report["unchanged_current_active_and_V16_V17_roles"]==scope["unchanged_active_and_V16_V17_exact_source_pins"] and len(report["unchanged_current_active_and_V16_V17_roles"])==15,"V18 prior active and standalone roles differ")
    for n,pin in report["unchanged_current_active_and_V16_V17_roles"].items():
        a.require(n not in review["modified"] and expected[n]==proof["sources"][n],"V18 old active or prior alternate not retained");physical(n,pin)
    static=report["actual_static_producer"]
    a.require(static["receipt"]==a.identity(receipt_raw) and receipt["schema"]=="trnm.bench.profile-report-structural-lf.static.v4" and receipt["status"]=="emitted_not_executed" and receipt["production_activation"] is False and static["artifact_pins"]==receipt["artifacts"] and static["new_archive_selected_by_current_owner"] is False and static["prior_R3_profile_member_byte_identical"] is True and static["strict_project_preflight_pass"] is True and static["active_old_build_rs_unchanged"] is True and static["actual_independent_standalone_matches_isolated_selected_static_bytes"] is True and len(static["source_map"])==6,"V18 actual structural alternate static emitter differs")
    for n,pin in static["source_map"].items():physical(n,pin)
    raw=bytes.fromhex(a.read_regular(root,"trillionnium/crates/trnm-bench/native/profile_report_structural_lf_v4_selfhost.hex")[0].decode());identity=a.identity(raw)
    a.require([identity["bytes"],identity["sha256"]]==receipt["artifacts"]["libtrnm_bench_profile_report_hia.a"],"V18 actual structural alternate archive differs")
    stage=report["independent_structural_renderer_stage"];whole=report["whole_report"]
    a.require(stage["complete_input_output_scratch_rows_per_backend"]==318 and stage["atomic_refusals_each_backend"]==45 and stage["same_work_pairs"]==101 and stage["retained_original_Rust_persisted_candidates"]==28 and stage["retained_original_fixedpoint_both_versions_cases"]==32 and stage["exact_historical_frame_output_parity"] is True,"V18 structural isolated prior frame scope differs")
    a.require(whole["actual_processes"]==378 and whole["actual_triplets"]==126 and whole["all_original_persisted_fixedpoints_exact"] is True and whole["decision"]=="HOLD_KEEP_ACTIVE_R3" and whole["full_report_performance_blocker_closed"] is False and whole["structural_LF_change_exercised_for_persisted_file_independent_of_attribution"] is True and whole["candidate_vs_R3"]["cpu_ns"]["candidate_over_baseline"]["p95"]>1,"V18 structural whole report HOLD differs")
    base=p+"typed-value-encode-bench-buffers-v1-20261224/"
    value=j(base+"observation.json");corpus=j(base+"typed-corpus-observation.json");build=j(base+"native-build-observation.json")
    a.require(value["schema"]=="trnm.independent-pure-typed-value-encode-bench-buffers-standalone-current.v1" and value["status"]=="ACTUAL_STANDALONE_PURE_TYPED_ENCODING_PASS" and value["actual_native_corpus_cases"]==373 and value["actual_native_positive_cases"]==286 and value["actual_native_existing_refusal_cases"]==87 and value["actual_current_rust_default_positive_cases"]==286 and value["actual_current_rust_arbitrary_precision_positive_cases"]==286 and value["actual_positive_same_original_capacity_report"]["bytes"]==736,"V18 independent pure typed Value corpus differs")
    a.require(value["source_roles"]==scope["typed_value_ten_exact_source_pins"] and len(value["source_roles"])==10 and set(value["source_roles"])<=set(review["added"]),"V18 typed Value exact new standalone source roster differs")
    for n,pin in value["source_roles"].items():physical(n,pin)
    a.require(all(value["authority"][k] is False for k in ("active_default_changed","capacity_prior_callback_source_promoted","changed_crypto_donor_read_or_reused","crypto_auth_security_tests_executed","json_wire_decode_or_admission_tests_executed","native_selected_in_node","original_codec_or_component_manifest_changed","physical_arm64_qualified","production_activation","whole_chain_native")) and value["authority"]["independent_nonsecurity_public_byte_helpers_only"] is True,"V18 typed Value independent authority differs")
    a.require(len(corpus["actual_native"])==373 and corpus["existing_typed_refusal_cases"]==87 and corpus["positive_typed_cases_including_capacity"]==286 and corpus["same_original_capacity_exact_native_bytes"] is True and corpus["historical_old_composition_hold_preserved"] is True,"V18 typed Value original pure corpus differs")
    pins=corpus["composition"]["source_inputs"];a.require(len(pins)==6,"V18 typed Value pure composition scope differs")
    for n,pin in pins.items():physical(n,pin)
    a.require(a.identity(a.read_regular(root,base+"typed-corpus-observation.json")[0])["sha256"]==value["actual_full_corpus_report_sha256"] and a.identity(a.read_regular(root,base+"native-build-observation.json")[0])["sha256"]==value["actual_native_build_report_sha256"] and a.identity(a.read_regular(root,base+"native-build-replay.json")[0])["sha256"]==value["actual_native_build_replay_sha256"],"V18 typed Value actual receipt identity differs")
    image=bytes.fromhex(a.read_regular(root,"hia/platform/typed_value_encode_bench_buffers_v1/value_encode_selfhost.hex")[0].decode())
    a.require(a.identity(image)=={"bytes":build["native_elf_bytes"],"sha256":build["native_elf_sha256"]} and build["native_elf_sha256"]==value["actual_native_elf_sha256"] and build["no_crypto_donor_read_or_selected"] is True,"V18 typed Value actual machine image differs")
    ci=j(p+"node-init-successor-rebind-v17-20261224-dot/original-ci-contract-observation.json")
    a.require(ci["actual_tests"]["passed"]==228 and ci["actual_tests"]["failed"]==0 and ci["published_core_commit"]=="000a346ec0326a68185313ccfe2a594f5d1f2a9a","V18 prior V17 original CI scope differs")
    neg=j(p+"node-v9-current-complementary-selected-full-terminal-dot/report.json")
    a.require(neg["status"]=="FAIL_ACTUAL_COMPLEMENTARY_SELECTED_FULL_ORIGINAL_FOUR_HOUR_GUARD" and neg["actual_original_selected_full_command"]["returncode"]==-15 and neg["whole_node_qualified"] is False and neg["production_activation"] is False,"V18 historical V9 negative terminal scope differs")
    return names
