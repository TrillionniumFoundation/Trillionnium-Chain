"""V16 alternate BPRO static and bounded historical evidence, never active-owner admission."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v2 import rebind as v2
def verify(root,proof,scope,expected,review):
    names=set()
    def physical(n,pin):
        raw=a.read_regular(root,n)[0]
        a.require(a.identity(raw)=={k:pin[k] for k in ("bytes","sha256")} and expected[n]==a.identity(raw),"V16 exact physical role identity differs "+n)
        if "git_blob" in pin:a.require(a.git_blob(raw)==pin["git_blob"],"V16 exact role Git identity differs "+n)
        names.add(n);return raw
    for n,pin in scope["additional_exact_source_pins"].items():physical(n,pin)
    for n,pin in scope["inactive_metadata_only_paths"].items():
        a.require(tuple(v2.git(root,"ls-tree","HEAD","--",n).decode().split()[:3])==tuple(pin) and n not in expected,"V16 inactive evidence capsule/footprint cannot be current source")
    graphrows=proof["scope"]["v56_exact_current_graph_source_pins"]
    a.require(len(graphrows)==566 and graphrows==scope["v56_exact_current_graph_source_pins"],"V16 exact active V56 graph changed")
    for n,pin in graphrows.items():physical(n,pin)
    a.require("trillionnium/crates/trnm-bench/build.rs" not in review["modified"] and not any("current-cargo-graph-v57" in n for n in review["added"]),"V16 active graph replacement refused")
    p="hia/qualification/"
    report=a.json_exact(a.read_regular(root,p+"m17-bprof-ln3-standalone-current80-dot/observation.json")[0]);receipt_raw=a.read_regular(root,p+"m17-bprof-ln3-standalone-current80-dot/standalone-static-receipt.json")[0];receipt=a.json_exact(receipt_raw)
    a.require(report["schema"]=="trnm.m17.bprof-ln3-standalone-current80.v1" and report["status"]=="PASS_STANDALONE_ALTERNATE_PROFILE_EXACT_FULL_SELECTED_PERFORMANCE_HOLD" and report["standalone_candidate_only"] is True and all(report[k] is False for k in ("active_default_changed","active_registry_selection_changed","active_rust_build_rs_changed","production_activation","retirement_accepted","whole_chain_native")),"V16 standalone report authority differs")
    a.require(report["standalone_paths"]==scope["standalone_four_exact_source_pins"] and len(report["standalone_paths"])==4 and set(report["standalone_paths"])<=set(review["added"]),"V16 exact standalone source roster differs")
    for n,pin in report["standalone_paths"].items():physical(n,pin)
    a.require(report["unchanged_active_roles"]==scope["unchanged_active_exact_source_pins"] and len(report["unchanged_active_roles"])==7,"V16 active source witness differs")
    for n,pin in report["unchanged_active_roles"].items():
        a.require(n not in review["modified"] and expected[n]==proof["sources"][n],"V16 active source not retained")
        physical(n,pin)
    static=report["actual_static_producer"]
    a.require(static["receipt"]==a.identity(receipt_raw) and receipt["schema"]=="trnm.bench.profile-report-ln3.static.v2" and receipt["status"]=="emitted_not_executed" and receipt["production_activation"] is False and static["artifact_pins"]==receipt["artifacts"] and static["new_archive_selected_by_current_owner"] is False and static["old_report_member_byte_identical"] is True and static["strict_project_preflight_pass"] is True and len(static["source_map"])==10,"V16 actual standalone static producer differs")
    for n,pin in static["source_map"].items():physical(n,pin)
    archive=bytes.fromhex(a.read_regular(root,"trillionnium/crates/trnm-bench/native/profile_report_ln3_v2_selfhost.hex")[0].decode())
    a.require(list(a.identity(archive).values())==receipt["artifacts"]["libtrnm_bench_profile_report_hia.a"],"V16 actual standalone archive bytes differ")
    ordinary=report["ordinary_candidate_fixture"];whole=report["whole_selected_report"]
    a.require(ordinary["direct_tests_passed"]==ordinary["selfhost_tests_passed"]==3 and ordinary["raw_field_pairs_per_backend"]==16167 and ordinary["atomic_profile_refusals_per_backend"]==154 and ordinary["entropy_bit_differences_per_backend"]==0 and ordinary["existing_scheduler_high_water_differences_per_backend"]==20 and ordinary["source_fence_pass"] is True,"V16 prior isolated ordinary candidate parity differs")
    a.require(whole["actual_processes"]==378 and whole["triplets"]==126 and whole["actual_fixedpoints_stable_fields_exact"] is True and whole["decision"]=="HOLD_KEEP_ACTIVE_R3" and whole["full_performance_blocker_closed"] is False and whole["candidate_vs_R3"]["cpu_ns"]["candidate_over_baseline"]["p95"]>1 and whole["candidate_vs_R3"]["wall_ns"]["candidate_over_baseline"]["p99"]>1,"V16 active full-report promotion refused")
    stage=a.json_exact(a.read_regular(root,p+"m17-r3-derived-profile-stage-matched-dot/matched-cost-observation.json")[0])
    a.require(stage["matched_groups"]==699 and stage["actual_measured_calls_each_arm"]==2796 and stage["actual_complete_output_416_bytes_equal_every_call"] is True and stage["full_report_cost_blocker_closed"] is False,"V16 original R3 bounded stage receipt differs")
    for n,pin in stage["exact_public_source_and_archive"]["current_published_sources"].items():physical(n,pin)
    isolated=a.json_exact(a.read_regular(root,p+"m17-bprof-ln3-replay-candidate-dot/observation.json")[0])
    a.require(isolated["complete_ordinary_native_calls_per_backend"]==932 and isolated["complete_refusals_per_backend"]==154 and isolated["current_active_builder_changed"] is False and isolated["whole_report_cost_claim"] is False,"V16 isolated BPRO stage result differs")
    for n,pin in isolated["original_component_sources"].items():physical(n,pin)
    capacity=a.json_exact(a.read_regular(root,p+"capacity-observation-development-serialization-scoped-v1-20261224/observation.json")[0])
    c=capacity["scoped_equivalent_actual_fixture"]
    a.require(c["passed"]==1 and c["complete_original_report_byte_comparisons"]==1 and c["explicit_refusal_controls"]==3 and c["original_libtest_executed"] is False and capacity["separate_native_same_report_hold"]["native_same_report_comparisons"]==0 and capacity["authority"]["native_selected_in_node"] is False,"V16 inactive Capacity scope differs")
    for n,pin in capacity["source_binding"]["paths"].items():
        if n in scope["inactive_capacity_historical_source_drift"]:
            a.require(n in proof["sources"] and expected[n]==proof["sources"][n] and a.identity(a.read_regular(root,n)[0])==expected[n] and expected[n]!={k:pin[k] for k in ("bytes","sha256")},"V16 inactive historical capacity candidate became active")
        else:physical(n,pin)
    v57=a.json_exact(a.read_regular(root,p+"current-cargo-graph-v57-bpro-inert-20261224/observation.json")[0])
    a.require(v57["schema"]=="trnm.current-cargo-graph-observation.v57" and set(v57["target_transition"])=={"trillionnium/crates/trnm-bench/build.rs"} and not v57["native_execution_qualified"] and not v57["production_activation"] and v57["target_transition"]["trillionnium/crates/trnm-bench/build.rs"]["old"]==graphrows["trillionnium/crates/trnm-bench/build.rs"],"V16 inactive candidate V57 is not active graph")
    ci=a.json_exact(a.read_regular(root,p+"node-init-successor-rebind-v15-20261224-dot/original-ci-contract-observation.json")[0])
    a.require(ci["actual_tests"]["passed"]==228 and ci["actual_tests"]["failed"]==0 and ci["published_core_commit"]=="267a99d5958fe50fafc3c4c56b89c50ad65c06bd","V16 historical V15 CI source proof differs")
    return names
