"""Exact V15 bounded historical evidence and current V56 graph source roles."""
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
def verify(root,proof,scope,expected,review):
    names=set()
    def row(n,pin):
        raw=a.read_regular(root,n)[0]
        a.require(a.full_identity(raw)=={k:pin[k] for k in ("bytes","sha256","git_blob")} and expected[n]==a.identity(raw),"V15 exact role source differs "+n)
        names.add(n)
        return raw
    for role in scope["bounded_v15_evidence_groups"]:
        for n,p in role["introduced_paths"].items():
            if n in role["metadata_only_paths"]:
                a.require(tuple(v2.git(root,"ls-tree","HEAD","--",n).decode().split()[:3])==(p["mode"],"blob",p["git_blob"]),"V15 historical archive metadata identity differs")
                a.require(n not in expected,"V15 metadata-only archive entered current source")
            else:row(n,p)
        report=a.json_exact(a.read_regular(root,role["report"])[0])
        for k,v in role["report_fields"].items():
            if k in report:a.require(report[k]==v,"V15 bounded report field differs "+k)
        for n,p in role["referenced_chain_source_identities"].items():
            if n.startswith(prior.NATIVE) and n in a.GENERATED:
                a.require(p["pre_final_generated_identity_preserved"] is True and p["equal_evidence_role_current"] is False and proof["report"]["publication"][n.removeprefix(prior.NATIVE)]==p["exact_final_static_publication_identity"] and n not in expected,"V15 M12 generated identity must remain historical")
            else:
                pin=p["current_published"]
                row(n,pin)
    for n,p in scope["additional_exact_source_pins"].items():row(n,p)
    graph=a.json_exact(a.read_regular(root,"hia/qualification/current-cargo-graph-v56/observation.json")[0])
    a.require(graph["schema"]=="trnm.current-cargo-graph-observation.v56" and len(graph["graphs"])==8 and sum(graph["target_files_bound"].values())==3580 and len(graph["registry_archives"]["union"])==165 and not graph["native_execution_qualified"] and not graph["physical_arm64_qualified"],"V56 graph exact bounded status differs")
    previous=proof["scope"]["v55_exact_current_graph_source_pins"]
    rows=dict(previous);rows["hia/qualification/current-cargo-graph-v55/historical-workflow.yml"]=rows.pop(".github/workflows/hia-current-cargo-graph-v55.yml")
    a.require(set(graph["target_transition"])=={"trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs"},"V56 exact sole direct target change differs")
    for n,p in graph["target_transition"].items():
        a.require(rows[n]==p["old"],"V56 prior target differs");rows[n]=p["current"]
    for n,p in graph["source_binding"]["current"].items():a.require(rows[n]==p,"V56 current source document differs")
    for n,p in graph["source_binding"]["runners"].items():
        a.require(n not in rows,"V56 replacement runner overlaps");rows[n]=p
    a.require(len(rows)==566 and rows==scope["v56_exact_current_graph_source_pins"],"V56 exact graph source union differs")
    for n,p in rows.items():row(n,p)
    growth=a.json_exact(a.read_regular(root,"hia/qualification/growth-mandatory-capacity-development-status-current-v1-20261224/observation.json")[0]);e=growth["execution"]
    a.require(e["fixture_tests_passed"]==1 and e["complete_original_status_byte_comparisons"]==2 and e["explicit_refusal_controls"]==10 and e["native_artifact_executed_in_this_fixture"] is False and growth["authority"]["production_activation"] is False,"V15 bounded Growth fixture differs")
    for n,p in growth["source_binding"]["source_paths"].items():row(n,p)
    for n,oid in growth["source_binding"]["prior_qualified_native_leaf"].items():
        a.require(a.git_blob(a.read_regular(root,n)[0])==oid and a.identity(a.read_regular(root,n)[0])==expected[n],"Growth prior native leaf identity differs");names.add(n)
    census=a.json_exact(a.read_regular(root,"hia/qualification/m05-lane-qos-current-identity-census-20261224/observation.json")[0])
    a.require(census["authority"]=="HOLD_FULL_LANE_QUOTA" and census["new_runtime_evidence"] is False and census["new_source_or_test_execution"] is False and len(census["current_exact_source_identities"])==6,"V15 M05 census bounded scope differs")
    for n,p in census["current_exact_source_identities"].items():row(n,p)
    r5=a.json_exact(a.read_regular(root,"hia/qualification/m17-report-balanced-dispatch-r5-diagnostic-hold-dot/observation.json")[0]);matched=r5["actual_direct_matched_comparison"]
    a.require(r5["source_candidate_promoted"] is False and r5["authority"]=="HOLD" and matched["actual_groups"]==126 and matched["actual_processes"]==378 and matched["all_stable_fields_equal"] is True,"V15 R5 negative promotion gate differs")
    for n,p in scope["retained_active_r3_exact_source_pins"].items():row(n,p)
    return names
