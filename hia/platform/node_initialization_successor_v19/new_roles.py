"""Bounded historical physical component witnesses, not current execution/owner acceptance."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v2 import rebind as v2

PREFIX="hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/"
PREV="hia/qualification/node-init-successor-rebind-v18-20261224-dot/"

def verify(root,proof,scope,expected,review):
    reports={}
    for n,row in scope["additional_exact_source_pins"].items():
        raw=a.read_regular(root,n)[0]
        a.require(a.full_identity(raw)==row and expected[n]==a.identity(raw),"exact V19 retained witness changed "+n)
    for row in scope["new_role_reports"]:
        n=row["path"];raw=a.read_regular(root,n)[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row["identity"] and {k:j[k] for k in row["fields"]}==row["fields"],"V19 public role report differs "+n)
        reports[n]=j
    r=reports[PREFIX+"report.json"];c=reports[PREFIX+"source-continuity.json"]
    a.require(r["schema"]=="trnm.hosted.physical-arm64-tile-requeststatus-exact-archive-content-verification.v1" and r["status"]=="PASS_TWO_EXACT_GITHUB_ARCHIVE_DIGESTS_AND_COMPONENT_RECEIPTS" and r["production_activation"] is False and r["whole_chain_qualified"] is False and r["host_failure_artifacts_downloaded"] is False,"physical archive readback scope changed")
    receipts={x["component"]:x["public_synthetic_receipt"] for x in r["receipts"]}
    a.require(len(r["receipts"])==2 and set(receipts)=={"tile","request_status"},"physical component role roster differs")
    t=receipts["tile"];s=receipts["request_status"]
    a.require(t["status"]=="PASS_NATIVE_ARM64_FINITE_VALUE_REPLAY" and t["head"]=="ee302efa5fccda8679ec3a568a7c018359f234af" and {k:t["actual"][k] for k in ("original_f32_rows","original_bf16_rows","actual_guarded_batches","actual_original_refusals")}=={"original_f32_rows":4364,"original_bf16_rows":65536,"actual_guarded_batches":18,"actual_original_refusals":6},"Tile finite original physical receipt differs")
    a.require(s["status"]=="PASS_NATIVE_ARM64_FINITE_REQUEST_STATUS_SCALARS" and s["head"]=="f70efe56d682672c5aeea23a68221278679d889f" and s["historical_original_head"]=="1b25848bf5db26fa990039872fc076c0617745c1" and {k:s["actual"][k] for k in ("original_public_states","original_public_pairs","original_allowed_pairs","original_rust_tests","scalar_boundary_pairs","invalid_domain_controls_not_original_enum")}=={"original_public_states":7,"original_public_pairs":49,"original_allowed_pairs":14,"original_rust_tests":7,"scalar_boundary_pairs":69696,"invalid_domain_controls_not_original_enum":69647} and s["full_mixed_byte_f0_qualified"] is False,"RequestStatus scalar physical receipt differs")
    for x in receipts.values():
        a.require(x["hosted_physical_arm64_qualified"] is True and all(x[k] is False for k in ("production_activation","whole_chain_qualified","native_compiler_reemitted")),"bounded prior physical receipt authority differs")
    a.require(c["schema"]=="trnm.v18.physical_arm64_historical_component_source_continuity.v1" and c["current_core101"]=="1b95a08fbf10134af7358c19409734aa052885ac" and c["authority"]=="HOLD_FULL_OWNER_AND_CROSS_TARGET" and c["production_activation"] is None and all(c[k] is False for k in ("new_tests_executed","current_execution_inferred","archive_decoded_or_artifact_downloaded","security_process_or_held_raw_source_read","whole_owner_or_stock_full_cross_target_qualified")),"historical source continuity scope changed")
    rr={x["role"]:x for x in c["roles"]};a.require(len(c["roles"])==2 and set(rr)=={"tile-quantize","request-status-scalar"},"historical physical role count differs")
    for n,want in (("tile-quantize",{"SOURCE_PINS":(10,10,8)}),("request-status-scalar",{"SOURCE_PINS":(17,17,13),"ORIGINAL_PINS":(91,90,11)})):
        x=rr[n];maps=x["source_and_original_build_pin_continuity"]
        a.require(set(maps)==set(want) and x["terminal_artifact_and_approved_step_status_verified_by_independent_operator"] is True and x["terminal_artifact_content_independently_verified_by_this_receipt"] is False,"prior role proof boundaries differ")
        for k,(all_count,live_count,ordinary) in want.items():
            p=maps[k];rows=p["ordinary_public_path_rows"]
            a.require(p["count"]==all_count and p["historical_source_parent_pin_match_count"]==all_count and p["hosted_head_current_context_pin_match_count"]==live_count and p["v18_core101_context_pin_match_count"]==live_count and p["v18_current102_context_pin_match_count"]==live_count and p["new_git_drift_since_hosted_head"]==0 and p["opaque_build_metadata_no_content_read"] is True and p["opaque_build_metadata_rows_count"]==all_count-ordinary and len(rows)==ordinary,"historical role context counts differ")
            for path,row in rows.items():
                # Current physical source was already captured by V18. Compare immutable current Git identity to published metadata, do not read opaque historical fixture sources.
                a.require(path in proof["sources"] and expected[path]==proof["sources"][path] and row["physical_ordinary_matches_current102_git"] is True and tuple(proof["tree"][path])==(row["v18_current102_git"]["mode"],row["v18_current102_git"]["type"],row["v18_current102_git"]["git_blob"]),"ordinary direct current role source differs "+path)
        workflow=x["workflow_runner_test_and_archive_git_continuity"]
        a.require(len(workflow)==6,"prior component workflow role count differs")
        for path,row in workflow.items():
            a.require(row["all_equal"] is True and path in proof["sources"] and expected[path]==proof["sources"][path] and tuple(proof["tree"][path])==(row["current102_git"]["mode"],row["current102_git"]["type"],row["current102_git"]["git_blob"]),"historical workflow/test/archive Git identity differs "+path)
    h=rr["request-status-scalar"]["historical_original_source_caveat"]
    a.require(h["status"]=="RESOLVED_CONTEXT_DISTINCTION_NOT_SOURCE_MISMATCH" and h["frozen_original_source_parent"]==s["historical_original_head"] and h["frozen_original_git_pins_match"]==h["frozen_original_git_pin_count"]==91 and h["current_context_git_pins_match"]==90 and h["no_new_git_drift_since_hosted_head"] is True and h["actual_receipt_consistent_with_historical_source_role"] is True,"historical original context distinction differs")
    ci=reports[PREV+"original-ci-contract-observation.json"];f=ci["actual_intervals"]["final_r2"];q=ci["actual_intervals"]["setup_r1"]
    a.require(ci["schema"]=="trnm-hia-node-v18-original-ci-contract-observation-v1" and ci["source_commit"]==c["current_core101"] and ci["final_r2_original_ci_pass"] is True and f["tests_passed"]==f["tests_run"]==228 and f["returncode"]==0 and f["source_map_sha256"]==proof["report"]["candidate_source_map_sha256"] and f["source_modes_sha256"]==proof["report"]["candidate_source_modes_sha256"] and f["source_unchanged"] is True and q["source_map_sha256"]!=f["source_map_sha256"] and ci["live_node_execution"] is False,"prior original CI interval differs")
    m=reports[PREV+"parent100-high-level-blocker-matrix.json"];d=reports[PREV+"parent100-m09-ordinary-leaf-census.json"];l=reports[PREV+"parent100-ordinary-nonbenchmark-pure-leaf-census.json"]
    a.require(m["authority"]=="HOLD" and m["new_tests_executed"] is False and m["old_stack_can_be_removed"] is False and m["whole_chain_native"] is False and len(m["overall_gates"])==9 and len(m["package_ownership"])==26,"prior historical blocker matrix differs")
    a.require(d["authority"]=="HOLD_NO_DISTINCT_NEW_ORDINARY_LEAF" and d["new_genuine_missing_pure_numerical_leaf_identified"] is False and d["new_tests_or_compiler_execution"] is False and l["status"]=="NO_DISTINCT_SAFE_NONBENCHMARK_PURE_LEAF_IDENTIFIED" and l["source_changed"] is False and l["tests_executed"] is False,"historical ordinary read-only census differs")
    a.require(scope["v56_exact_current_graph_source_pins"]==proof["scope"]["v56_exact_current_graph_source_pins"] and len(scope["v56_exact_current_graph_source_pins"])==566,"active V56 graph source identity changed")
    for path,pin in scope["v56_exact_current_graph_source_pins"].items():
        a.require(path in expected and expected[path]==proof["sources"][path] and a.full_identity(a.read_regular(root,path)[0])==pin,"V56 current exact source differs "+path)
    return set(reports)
