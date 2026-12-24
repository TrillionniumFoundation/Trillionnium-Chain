"""Exact V10 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v10/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v10"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v10"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v10"
OLD=".github/workflows/hia-current-cargo-graph-v51.yml"
ARCHIVE="hia/qualification/current-cargo-graph-v51/historical-workflow.yml"
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v52.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,10))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=('data-availability/cell-tensor-stream-readback-v1', 'peer-payload-recovery/status-projection-encoder-v2')
CALLER_IDS=('bench/profile', 'bench/report', 'platform/checkpoint-store', 'worker-agent/journal-value-validate')
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v52.yml', 'config/pon/hia-current-cargo-graph-v52.json', 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz', 'scripts/ci/hia_exact_ci_graph_v52.py', 'scripts/ci/test_hia_exact_ci_graph_v52.py')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/tests/test_bench_report_fixed_point.py', 'scripts/ci/check_pq_research_integration.py', 'trillionnium/crates/trnm-bench/Cargo.toml', 'trillionnium/crates/trnm-bench/src/main.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v52.yml', 'config/pon/hia-current-cargo-graph-v52.json', 'hia/platform/bench_profile_epoch_text_v1/README.md', 'hia/platform/bench_profile_epoch_text_v1/build_static.py', 'hia/platform/bench_profile_report_v1/README.md', 'hia/platform/bench_profile_report_v1/build_static.py', 'hia/platform/node_initialization_successor_v10/README.md', 'hia/platform/node_initialization_successor_v10/admission.py', 'hia/platform/node_initialization_successor_v10/baseline.py', 'hia/platform/node_initialization_successor_v10/new_roles.py', 'hia/platform/node_initialization_successor_v10/rebind.py', 'hia/platform/node_initialization_successor_v10/retained_roles.py', 'hia/platform/node_initialization_successor_v10/scope.json', 'hia/platform/node_initialization_successor_v10/source_census.py', 'hia/qualification/current-cargo-graph-v51/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v52/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v52/observation.json', 'hia/qualification/m04-peer-lease-recovery-projection-encoder-current-selfcontained-v2-20261224/observation.json', 'hia/src/peer_lease/recovery_projection_encoder_selfcontained_v2.hepta', 'hia/tests/fixtures/bench_report_fixed_point_successor_epoch_text_v1.json', 'hia/tests/fixtures/bench_report_fixed_point_successor_full_report_v1.json', 'hia/tests/fixtures/bench_report_fixed_point_successor_serde157_v2.json', 'hia/tests/fixtures/bench_report_original_main_b15def.rs.txt', 'hia/tests/measure_bench_profile_report_cli.py', 'hia/tests/measure_bench_profile_report_three_profiles_v2.py', 'hia/tests/rust_bench_profile_epoch_basename_reference.rs', 'hia/tests/rust_peer_lease_recovery_projection_encoder_current_v2_reference.rs', 'hia/tests/test_bench_profile_epoch_basename_differential.py', 'hia/tests/test_node_initialization_successor_v10.py', 'hia/tests/test_peer_lease_recovery_projection_encoder_current_v2.py', 'scripts/ci/hia_exact_ci_graph_v52.py', 'scripts/ci/test_hia_exact_ci_graph_v52.py', 'trillionnium/crates/trnm-bench/build.rs', 'trillionnium/crates/trnm-bench/native/profile_epoch_text_selfhost.hex', 'trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex', 'trillionnium/crates/trnm-bench/src/profile_epoch_text_native/mod.rs', 'trillionnium/crates/trnm-bench/src/profile_report_native/mod.rs', 'trillionnium/crates/trnm-bench/tests/profile_epoch_text_cli.rs', 'trillionnium/crates/trnm-bench/tests/profile_report_cli.rs'))
ALLOWED_ADMITTED=frozenset(('hia/artifacts/bench-profile-epoch-text-v1/static-emission.json', 'hia/artifacts/bench-profile-report-v1/static-emission.json', 'hia/artifacts/bench-profile-three-cost-v1/cost.json', 'hia/artifacts/bench-profile-three-cost-v1/observation.json', 'hia/platform/worker_journal_owner_value_admission_current_v1/admission.py', 'hia/platform/worker_journal_owner_value_admission_current_v1/qualify.py', 'hia/platform/worker_journal_owner_value_admission_current_v1/scope.json', 'hia/qualification/chain-v10-m09-tensor-stream-selfcontained-serde157-20261224/CONTRACT.md', 'hia/qualification/chain-v10-m09-tensor-stream-selfcontained-serde157-20261224/current-cost.json', 'hia/qualification/chain-v10-m09-tensor-stream-selfcontained-serde157-20261224/current-reference.json', 'hia/qualification/chain-v10-m09-tensor-stream-selfcontained-serde157-20261224/observation.json', 'hia/qualification/chain-v10-m09-tensor-stream-selfcontained-serde157-20261224/original-copy-scope-roster.json', 'hia/qualification/chain-v8-m09-tensor-stream-readback-20261224/CONTRACT.md', 'hia/qualification/chain-v8-m09-tensor-stream-readback-20261224/observation.json', 'hia/qualification/m03-checkpoint-cli-explicit-development-selector-v10-20261224/observation.json', 'hia/qualification/m03-checkpoint-store-current-serde157-v10-20261224/observation.json', 'hia/qualification/worker-owner-value-current-pure-role-v10-dot/observation.json', 'hia/src/bench/decimal.hepta', 'hia/src/bench/format_fixed.hepta', 'hia/src/bench/format_value.hepta', 'hia/src/bench/logarithm.hepta', 'hia/src/bench/profile.hepta', 'hia/src/bench/report.hepta', 'hia/src/data_availability/cell_tensor_stream_readback.hepta', 'hia/tests/benchmark_da_cell_tensor_stream.py', 'hia/tests/fixtures/bench_report_fixed_point_v1.json', 'hia/tests/fixtures/cell_tensor_stream_readback_v1_entry.hepta.txt', 'hia/tests/rust_da_cell_tensor_reader_layout_fixture.rs', 'hia/tests/rust_da_cell_tensor_stream_perf.rs', 'hia/tests/tensor_layout_original.py', 'hia/tests/tensor_stream_readback_composed_v2.py', 'hia/tests/test_bench_report.py', 'hia/tests/test_checkpoint_cli_candidate_selection.py', 'hia/tests/test_da_cell_tensor_reader_framing.py', 'hia/tests/test_da_cell_tensor_stream_readback.py', 'hia/tests/test_da_chunk_inclusion_path.py', 'hia/tests/test_da_protocol_context.py', 'hia/tools/run_checkpoint_cli_candidate.py', 'scripts/ci/test_worker_owner_value_current_admission_v1.py'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V10 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V10 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V10 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V10 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V10 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V10 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V10 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V10 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V10 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V10 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V10 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V10 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V10 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V10 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V10 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V10 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==92 and len(after)==94 and after[:92]==before and tuple(row["id"] for row in after[92:])==NEW_FOUNDATION_IDS,
              "V10 existing foundations changed or new exact foundation IDs differ")
    sources={n for x in before for n in x["sources"]}
    for row in after[92:]:
        a.require(set(row)==set(before[-1]) and row["node_integration_complete"] is False and row["retirement_accepted"] is False and row["scope"] and row["tests"] and len(row["tests"])==len(set(row["tests"])),"V10 new standalone bounded foundation differs")
        for name in row["sources"]:
            a.require(name not in sources and name.endswith(".hepta") and name.startswith("hia/") and name in expected_names,"V10 foundation source duplicate/outside reviewed union")
            sources.add(name);a.read_regular(root,name);witnesses.add(name)
        for name in row["tests"]:
            a.require(name.startswith("hia/") and name in expected_names,"V10 foundation witness outside reviewed union")
            a.read_regular(root,name);witnesses.add(name)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V10 earlier PQ historical authority changed")
    a.require(len(before)==3850 and len(old["required_paths"])==3754 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths<=set(review["added"]),
      "V10 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V10 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V10 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3754 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V10 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V10 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V10 exact newly required PQ source differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual","m17"},"V10 exact external retained/current role locator roster differs")
    _,raw=roles.external(dynamic["prior_actual"]);actual=a.json_exact(raw)
    a.require(a.identity(raw)==proof["report"]["actual_raw_result"] and actual["status"]=="INSTALLED_NOT_EXECUTED"
              and actual["source_map"]==proof["sources"] and actual["source_modes"]==proof["source_modes"]
              and actual["publication"]==proof["report"]["publication"] and actual["machine_archives_identical"] is True
              and actual["independent_non_node_artifacts_verified"]==scope["retained_v9_actual_role_labels"],
              "V10 exact retained prior actual machine/role receipt differs")
    names=retained_roles.verify(root,history,proof,expected,scope,review)
    names.update(new_roles.verify(root,scope,expected,dynamic["m17"]))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected,"V10 independently reviewed witness outside source union")
        a.require(a.identity(a.read_regular(root,n)[0])==expected[n],"V10 independently reviewed witness bytes differ")
        names.add(n)
    a.require(names<=set(expected),"V10 independently admitted source scope differs")
    return names
