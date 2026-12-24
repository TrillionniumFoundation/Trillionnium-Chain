"""Exact V12 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v12/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v12"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v12"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v12"
OLD=".github/workflows/hia-current-cargo-graph-v53.yml"
ARCHIVE="hia/qualification/current-cargo-graph-v53/historical-workflow.yml"
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v54.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,12))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=('types/task-metadata-compatibility-report-v1', 'consensus/growth-mandatory-capacity-report-v1', 'data-availability/cell-tensor-stream-readback-batched-v1')
CALLER_IDS=('bench/report',)
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v54.yml', 'config/pon/hia-current-cargo-graph-v54.json', 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz', 'scripts/ci/hia_exact_ci_graph_v54.py', 'scripts/ci/test_hia_exact_ci_graph_v54.py', 'scripts/fixtures/llm_runtime_pilot_13e4c11d.py.txt', 'scripts/llm_runtime_registered_preflight.py', 'scripts/test_llm_runtime_pilot_source_history.py')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/platform/bench_profile_report_v1/build_static.py', 'hia/src/bench/report.hepta', 'scripts/ci/check_pq_research_integration.py', 'scripts/llm_runtime_pilot.py', 'scripts/test_llm_runtime_exit_binding_pending.py', 'scripts/test_llm_runtime_exit_initial_pending.py', 'scripts/test_llm_runtime_trial_ledger.py', 'scripts/test_llm_runtime_trial_replay.py', 'trillionnium/crates/trnm-bench/build.rs', 'trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex', 'trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v54.yml', 'config/pon/hia-current-cargo-graph-v54.json', 'hia/platform/node_initialization_successor_v12/README.md', 'hia/platform/node_initialization_successor_v12/admission.py', 'hia/platform/node_initialization_successor_v12/baseline.py', 'hia/platform/node_initialization_successor_v12/new_roles.py', 'hia/platform/node_initialization_successor_v12/rebind.py', 'hia/platform/node_initialization_successor_v12/retained_roles.py', 'hia/platform/node_initialization_successor_v12/scope.json', 'hia/qualification/chain-v10-registered-pilot-preflight-source-20261224/CONTRACT.md', 'hia/qualification/chain-v10-registered-pilot-preflight-source-20261224/observation.json', 'hia/qualification/current-cargo-graph-v53/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v54/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v54/observation.json', 'hia/qualification/m17-report-bridge-copy-elision-r2-dot/observation.json', 'hia/qualification/m17-report-copy-loop-r3-direct-matched-dot/observation.json', 'hia/tests/test_node_initialization_successor_v12.py', 'scripts/ci/hia_exact_ci_graph_v54.py', 'scripts/ci/test_hia_exact_ci_graph_v54.py', 'scripts/fixtures/llm_runtime_pilot_13e4c11d.py.txt', 'scripts/llm_runtime_registered_preflight.py', 'scripts/test_llm_runtime_pilot_source_history.py'))
ALLOWED_ADMITTED=frozenset(('.github/workflows/hia-checkpoint-tile-quantize-native-arm-replay.yml', '.github/workflows/hia-request-status-scalar-native-arm-replay.yml', 'formal/pon-nakamoto-v1/contract_wire.py', 'formal/pon-nakamoto-v1/llm_adapter_contract.py', 'hia/qualification/chain-m09-tensor-stream-batched-v1-484ebf/observation.json', 'hia/qualification/growth-mandatory-capacity-report-current-v1-20261224/observation.json', 'hia/qualification/m00-task-metadata-compatibility-report-current-v1-20261224/observation.json', 'hia/src/consensus/growth_mandatory_capacity_report_v1.hepta', 'hia/src/data_availability/cell_tensor_stream_readback_batched_v1.hepta', 'hia/src/types/task_metadata_compatibility_report_v1.hepta', 'hia/tests/benchmark_da_cell_tensor_stream_batched_v1.py', 'hia/tests/fixtures/cell_tensor_stream_readback_batched_v1_tail.hepta.txt', 'hia/tests/rust_growth_mandatory_capacity_report_v1_reference.rs', 'hia/tests/rust_task_metadata_compatibility_report_v1_reference.rs', 'hia/tests/tensor_stream_readback_batched_v1.py', 'hia/tests/test_da_cell_tensor_stream_readback_batched_v1.py', 'hia/tests/test_growth_mandatory_capacity_report_v1.py', 'hia/tests/test_task_metadata_compatibility_report_v1.py', 'scripts/ci/hia_request_status_scalar_native_arm_replay.py', 'scripts/ci/hia_tile_quantize_native_arm_replay.py', 'scripts/ci/test_hia_request_status_scalar_native_arm_replay.py', 'scripts/ci/test_hia_tile_quantize_native_arm_replay.py', 'scripts/llm_base_material.py', 'scripts/llm_parent_material.py', 'scripts/llm_runtime_assessment.py', 'scripts/llm_runtime_exit_observation.py', 'scripts/llm_runtime_exit_subset_observation.py', 'scripts/llm_runtime_exit_worker_observation.py', 'scripts/llm_runtime_parent_step.py', 'scripts/llm_runtime_rss_diagnostics.py', 'scripts/llm_runtime_trial_ledger.py'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V12 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V12 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V12 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V12 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V12 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V12 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V12 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V12 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V12 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V12 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V12 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V12 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V12 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V12 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V12 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V12 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==96 and len(after)==99 and after[:96]==before and tuple(row["id"] for row in after[96:])==NEW_FOUNDATION_IDS,
              "V12 existing foundations changed or new exact foundation IDs differ")
    sources={n for x in before for n in x["sources"]}
    for row in after[96:]:
        a.require(set(row)==set(before[-1]) and row["node_integration_complete"] is False and row["retirement_accepted"] is False and row["scope"] and row["tests"] and len(row["tests"])==len(set(row["tests"])),"V12 new standalone bounded foundation differs")
        for name in row["sources"]:
            a.require(name not in sources and name.endswith(".hepta") and name.startswith("hia/") and name in expected_names,"V12 foundation source duplicate/outside reviewed union")
            sources.add(name);a.read_regular(root,name);witnesses.add(name)
        for name in row["tests"]:
            a.require(name.startswith("hia/") and name in expected_names,"V12 foundation witness outside reviewed union")
            a.read_regular(root,name);witnesses.add(name)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V12 earlier PQ historical authority changed")
    a.require(len(before)==3860 and len(old["required_paths"])==3764 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths<=set(review["added"]),
      "V12 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V12 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V12 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3764 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V12 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V12 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V12 exact newly required PQ source differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual","m17_r3"},"V12 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review,dynamic["m17_r3"]))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V12 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V12 independently admitted source scope differs")
    return names
