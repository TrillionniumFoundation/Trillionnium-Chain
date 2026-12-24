"""V17 combined alternate BPRO static and scoped logarithm/zero-hit evidence only."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v2 import rebind as v2
def verify(root,proof,scope,expected,review):
    names=set()
    def physical(n,pin):
        raw=a.read_regular(root,n)[0]
        a.require(a.identity(raw)=={k:pin[k] for k in ("bytes","sha256")} and expected[n]==a.identity(raw),"V17 exact physical role identity differs "+n)
        if "git_blob" in pin:a.require(a.git_blob(raw)==pin["git_blob"],"V17 exact role Git identity differs "+n)
        names.add(n);return raw
    def j(n):return a.json_exact(a.read_regular(root,n)[0])
    for n,pin in scope["additional_exact_source_pins"].items():physical(n,pin)
    for n,pin in scope["inactive_metadata_only_paths"].items():
        a.require(tuple(v2.git(root,"ls-tree","HEAD","--",n).decode().split()[:3])==tuple(pin) and n not in expected,"V17 inactive archive or capsule cannot be current source")
    graphrows=proof["scope"]["v56_exact_current_graph_source_pins"]
    a.require(len(graphrows)==566 and graphrows==scope["v56_exact_current_graph_source_pins"],"V17 exact active V56 graph changed")
    for n,pin in graphrows.items():physical(n,pin)
    a.require("trillionnium/crates/trnm-bench/build.rs" not in review["modified"] and not any("current-cargo-graph-v57" in n for n in review["added"]),"V17 active candidate graph promotion refused")
    p="hia/qualification/"
    for stem in ("experimental-bench-ln2-exact-recurrence-v1","experimental-bench-radix256-exact-fraction-v1","experimental-bench-ln2-radix256-combined-v1"):
        base=p+stem+"/";r=j(base+"observation.json");par=j(base+"parity-observation.json");pins=j(base+"source-pins.json")
        a.require(r["authority"]=="HOLD_M17_FULL_REPORT_COST" and r["active_source_changed"] is False and r["ordinary_default_changed"] is False and r["whole_chain_native"] is False and pins==scope["generic_logarithm_exact_11_source_pins"] and len(pins)==11,"V17 pure generic logarithm scope differs")
        for n,pin in pins.items():physical(n,pin)
        a.require(a.identity(a.read_regular(root,base+"candidate-logarithm.hepta")[0])["sha256"]==r["candidate_source_sha256"] and a.identity(a.read_regular(root,base+"parity-observation.json")[0])["sha256"]==r["actual_parity_report_sha256"],"V17 experimental candidate source or actual parity report differs")
        a.require(par["production_activation"] is False and par["whole_report_cost_closed"] is False,"V17 generic math cannot qualify whole report")
        if stem.endswith("combined-v1"):
            a.require(all(par["results"][b]["complete_backing_pairs"]==6681 and par["results"][b]["atomic_refusals"]==26 for b in ("direct","selfhost")),"V17 generic combined actual both backend parity differs")
            cost=j(base+"matched-three-arm-observation.json")
            a.require(cost["matched_three_arm_groups"]==1572 and cost["calls_each_arm"]==6288 and cost["all_calls_complete_backing_equal"] is True and cost["all_six_order_permutations_each_case"] is True and cost["whole_report_cost_closed"] is False,"V17 combined pure cost scope differs")
    adjacent=j(p+"m17-bprof-adjacent-equal-isolated-hold-dot/observation.json")
    a.require(adjacent["active_source_changed"] is False and adjacent["full_three_role_complete_rows_per_backend"]==1216 and adjacent["atomic_refusals_per_backend"]==154 and adjacent["decision"].startswith("HOLD_ISOLATED_CANDIDATE") and adjacent["whole_report_benchmarked"] is False,"V17 prior adjacent-equal candidate HOLD differs")
    isolated=j(p+"m17-bprof-combined-blog-isolated-dot/observation.json")
    a.require(isolated["complete_three_role_buffer_rows_each_backend"]==1216 and isolated["atomic_refusals_each_backend"]==154 and isolated["retained_profile_fields_per_backend"]==16167 and isolated["full_selected_performance_accepted"] is False,"V17 combined isolated stage scope differs")
    report=j(p+"m17-bprof-combined-blog-standalone-current88-dot/observation.json");receipt_raw=a.read_regular(root,p+"m17-bprof-combined-blog-standalone-current88-dot/standalone-static-receipt.json")[0];receipt=a.json_exact(receipt_raw)
    a.require(report["schema"]=="trnm.m17.bprof-combined-blog-standalone-current88.v1" and report["status"]=="PASS_STANDALONE_COMBINED_PROFILE_EXACT_FULL_SELECTED_ZERO_HIT_PERFORMANCE_HOLD" and report["standalone_candidate_only"] is True and all(report[k] is False for k in ("active_default_changed","active_registry_selection_changed","active_rust_build_rs_changed","production_activation","retirement_accepted","whole_chain_native")),"V17 alternate standalone report scope differs")
    a.require(report["standalone_paths"]==scope["standalone_four_exact_source_pins"] and len(report["standalone_paths"])==4 and set(report["standalone_paths"])<=set(review["added"]),"V17 exact standalone four source roster differs")
    for n,pin in report["standalone_paths"].items():physical(n,pin)
    a.require(report["unchanged_current_active_and_V16_roles"]==scope["unchanged_active_and_V16_exact_source_pins"] and len(report["unchanged_current_active_and_V16_roles"])==11,"V17 prior active and standalone roles differ")
    for n,pin in report["unchanged_current_active_and_V16_roles"].items():
        a.require(n not in review["modified"] and expected[n]==proof["sources"][n],"V17 old active or V16 alternate not retained")
        physical(n,pin)
    static=report["actual_static_producer"]
    a.require(static["receipt"]==a.identity(receipt_raw) and receipt["schema"]=="trnm.bench.profile-report-combined-blog.static.v3" and receipt["status"]=="emitted_not_executed" and receipt["production_activation"] is False and static["artifact_pins"]==receipt["artifacts"] and static["new_archive_selected_by_current_owner"] is False and static["prior_R3_report_member_byte_identical"] is True and static["strict_project_preflight_pass"] is True and static["active_old_build_rs_unchanged"] is True and static["actual_independent_standalone_matches_isolated_selected_static_bytes"] is True and len(static["source_map"])==10,"V17 actual alternate standalone producer differs")
    for n,pin in static["source_map"].items():physical(n,pin)
    raw=bytes.fromhex(a.read_regular(root,"trillionnium/crates/trnm-bench/native/profile_report_combined_blog_v3_selfhost.hex")[0].decode());identity=a.identity(raw)
    a.require([identity["bytes"],identity["sha256"]]==receipt["artifacts"]["libtrnm_bench_profile_report_hia.a"],"V17 actual alternate archive differs")
    stage=report["independent_profile_stage"];whole=report["whole_report"]
    a.require(stage["same_work_pairs"]==699 and stage["actual_full_three_role_rows_per_backend"]==1216 and stage["atomic_refusals_per_backend"]==154 and stage["retained_original_fixture_tests_per_backend"]==3 and stage["retained_profile_fields_per_backend"]==16167 and stage["stage_cpu_paired_median_ratio"]<0.5,"V17 prior isolated profile stage performance scope differs")
    a.require(whole["actual_processes"]==378 and whole["actual_triplets"]==126 and whole["all_126_attributed_retry_hits_zero"] is True and whole["all_126_triplets_actual_stage_weights_zero"] is True and whole["all_original_persisted_fixedpoints_exact"] is True and whole["decision"]=="HOLD_KEEP_ACTIVE_R3" and whole["full_report_performance_blocker_closed"] is False and whole["generic_positive_logarithm_workload_observed"] is False and whole["candidate_vs_R3"]["cpu_ns"]["candidate_over_baseline"]["p95"]>1,"V17 selected whole-report zero-hit performance HOLD differs")
    ci=j(p+"node-init-successor-rebind-v16-20261224-dot/original-ci-contract-observation.json")
    a.require(ci["actual_tests"]["passed"]==228 and ci["actual_tests"]["failed"]==0 and ci["published_core_commit"]=="18022d5d3eb738f5e34dbc870664b41a75691207","V17 prior original CI scope differs")
    return names
