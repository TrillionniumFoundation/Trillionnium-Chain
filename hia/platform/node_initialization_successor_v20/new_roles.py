"""Bounded historical Market physical component witness; no current replay or owner."""
from hia.platform.node_initialization_successor_v3 import admission as a
PREFIX="hia/qualification/hosted-m00-market-reputation-archived-object-physical-arm64-exact-archive-content-dot/"
PREV="hia/qualification/node-init-successor-rebind-v19-20261224-dot/"
ADMISSION="hia/qualification/market-reputation-archived-object-physical-arm64-push-dot/source-admission.json"
METADATA_ONLY_OLD_ROLE="scripts/ci/hia_nds1_m04_native_replay.py"
TESTED="a9f79a3d2f605984684eb171ef43d33b1ccef7ae"
CURRENT="93c9570cd3ec5405994ddd2ee00f3a8f613c31ab"
HISTORIC="3c6d6da586a1bad0d72612fc9495b2b8ea934548"
def verify(root,proof,scope,expected,review):
    reports={}
    for n,row in scope["additional_exact_source_pins"].items():
        raw=a.read_regular(root,n)[0]
        a.require(a.full_identity(raw)==row and expected[n]==a.identity(raw),"exact V20 witness source changed "+n)
    for row in scope["new_role_reports"]:
        n=row["path"];raw=a.read_regular(root,n)[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row["identity"] and {k:j[k] for k in row["fields"]}==row["fields"],"exact V20 report differs "+n)
        reports[n]=j
    r=reports[PREFIX+"report.json"];c=reports[PREFIX+"source-continuity.json"];p=reports[ADMISSION]
    a.require(r["schema"]=="trnm.hia.experimental.m00-market-reputation-archived-object-native-arm64-public-archive-readback.v1" and r["status"]=="PASS_EXACT_PUBLIC_ARCHIVE_READBACK_BOUNDED_REPLAY_ONLY","prior Market archive receipt differs")
    ar=r["archive_readback"];a.require(ar["archive_digest_matches_github_metadata"] is True and ar["content_parsed_without_execution"] is True and ar["member_count"]==1 and ar["regular_member_only"] is True and ar["uncompressed_bounded"] is True,"prior bounded archived report readback differs")
    q=r["archived_public_report"];g=r["github"];actual=q["actual"];corpus=actual["corpus"];binding=q["push_binding"]
    a.require(q["archived_object_native_arm64_qualified"] is True and all(q[k] is False for k in ("fresh_native_recompile","original_hosted_pr_gate_qualified","physical_bare_metal_asserted","production_activation","selected_ordinary_consumer_qualified","stock_cross_target_gate_qualified","whole_chain_qualified","whole_m00_qualified")),"prior Market physical evidence authority differs")
    a.require(binding["head"]==TESTED and binding["runner_architecture"]=="ARM64" and binding["runner_os"]=="Linux" and binding["runner_environment"]=="github-hosted" and binding["event"]=="push" and g["head_sha"]==TESTED and g["job_conclusion"]=="success","prior exact hosted source/run binding differs")
    a.require(corpus=={"cartesian_score_rows":3584,"explicit_score_rows":10,"rows":71178,"score_rows":5642,"seeded_score_rows":2048,"tier_counts":[2001,3000,60535],"tier_rows":65536} and len(actual["original_inline_rust_tests"])==5 and actual["native_artifact"]["machine"]==183 and all(x["machine"]==183 for x in actual["original_artifacts"].values()) and set(actual["original_artifacts"])=={"original","original-tests"},"prior Market original numerical row/ELF evidence differs")
    a.require(c["schema"]=="trnm.hia.experimental.m00-market-reputation-archived-object-source-continuity.v1" and c["status"]=="PASS_EXACT_GIT_TREE_SOURCE_CONTINUITY_ONLY" and c["tested_commit"]==TESTED and c["current_commit"]==CURRENT and c["historical_commit"]==HISTORIC and c["direct_child"] is True and c["post_test_delta"]==["A\t"+ADMISSION] and c["historical_ordinary_source_roles_exact"]==7 and c["reviewed_old_roles_exact"]==13 and c["new_experiment_roles_exact"]==3,"exact separate Market source-continuity role differs")
    a.require(all(c[k] is False for k in ("current_reexecution","hosted_result_independently_verified_here","original_hosted_pr_gate_qualified","physical_bare_metal_asserted","production_activation","selected_ordinary_consumer_qualified","stock_cross_target_gate_qualified","whole_chain_qualified","whole_m00_qualified")),"Market continuity must not relabel original execution")
    for role,count in (("historical_ordinary_sources",7),("reviewed_old_roles",13),("new_experiment_roles",3)):
        rows=c[role];a.require(len(rows)==count and len({x["path"] for x in rows})==count,"Market exact source-role row count differs")
        for row in rows:
            name=row["path"];gitrow=row["exact_tree_items"][CURRENT]
            a.require(all(x==gitrow for x in row["exact_tree_items"].values()) and gitrow["git_blob"]==row["expected_git_blob"] and tuple(proof["tree"][name])==(gitrow["mode"],"blob",gitrow["git_blob"]),"Market exact current and prior Git role differs "+name)
            if name==METADATA_ONLY_OLD_ROLE:
                a.require(role=="reviewed_old_roles" and name not in expected and name not in scope["additional_exact_source_pins"],"unrelated metadata-only old role entered current source")
            elif role=="new_experiment_roles":
                a.require(name in expected and name in review["admitted"] and a.full_identity(a.read_regular(root,name)[0])["git_blob"]==gitrow["git_blob"],"new ordinary experiment role differs "+name)
            else:a.require(name in proof["sources"] and expected[name]==proof["sources"][name],"prior ordinary Market role source differs "+name)
    a.require(p["schema"]=="trnm.hia.experimental.m00-market-archived-object-arm64-push-source-admission.v1" and p["source_commit"]==TESTED and p["existing_pure_source_role_pins_verified"]==13 and p["new_metadata_refusal_tests_passed"]==6 and p["strict_three_additive_roles_verified"] is True and p["original_reference_historical_source_tree_verified"] is True and p["new_metadata_tests_execute_physical_replay"] is False and p["archived_object_native_arm64_qualified"] is False,"historical pre-run Market admission scope differs")
    a.require(all(p[k] is False for k in ("existing_original_hosted_pr_gate_changed","fresh_native_recompile","original_hosted_pr_gate_qualified","physical_bare_metal_asserted","production_activation","selected_ordinary_consumer_qualified","stock_cross_target_gate_qualified","whole_chain_qualified","whole_m00_qualified")),"prior Market pre-run flags differ")
    ci=reports[PREV+"original-ci-contract-observation.json"];f=ci["actual_original_ci"]
    a.require(ci["schema"]=="trnm-hia-node-v19-original-ci-contract-observation-v1" and ci["source_commit"]=="f28425fea66cf8a5c1ea1b0b58c134ebebdeb0c9" and f["tests_passed"]==f["tests_run"]==228 and f["returncode"]==0 and f["source_map_sha256"]==proof["report"]["candidate_source_map_sha256"] and f["source_modes_sha256"]==proof["report"]["candidate_source_modes_sha256"] and f["source_unchanged"] is True and ci["live_node_execution"] is False,"prior original V19 CI interval differs")
    f2=p["original_ci_contract"]
    a.require(f2["tests_passed"]==f2["tests_run"]==228 and f2["returncode"]==0 and f2["prior_v19_source_map_sha256"]==f["source_map_sha256"] and f2["prior_v19_source_modes_sha256"]==f["source_modes_sha256"] and f2["source_unchanged"] is True,"prior three-role Market CI interval differs")
    m=reports[PREV+"independent-source-freeze-observation.json"]
    a.require(m["schema"]=="trnm.v19.central_physical_witness_source_freeze_independent.v1" and m["authority"]=="HOLD_OTHER_OWNER_AND_GATE_REQUIREMENTS" and m["overall_open_gates"]==9 and m["legacy_retired"]==0 and m["registry_extension_key_count"]==72 and m["registry_foundation_count"]==100 and m["global_registry_and_status_flags_unchanged"] is True and m["new_metadata_or_tests_executed"] is False and m["whole_chain_native"] is False,"prior V19 central evidence freeze differs")
    a.require(scope["v56_exact_current_graph_source_pins"]==proof["scope"]["v56_exact_current_graph_source_pins"] and len(scope["v56_exact_current_graph_source_pins"])==566,"active V56 graph source identity changed")
    for path,pin in scope["v56_exact_current_graph_source_pins"].items():
        a.require(path in expected and expected[path]==proof["sources"][path] and a.full_identity(a.read_regular(root,path)[0])==pin,"V56 current exact source differs "+path)
    return set(reports)|{row["path"] for row in c["new_experiment_roles"]}
