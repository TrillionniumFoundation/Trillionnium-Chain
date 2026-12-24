"""Exact V9 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, historical_worker_admission as w, current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v9/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v9"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v9"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v9"
OLD=".github/workflows/hia-current-cargo-graph-v50.yml"
ARCHIVE="hia/qualification/current-cargo-graph-v50/historical-workflow.yml"
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v51.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,9))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION="platform/worker-journal-value-serde157-current-v2"
NEW_FOUNDATION_SOURCES=("hia/src/worker_agent/journal_value_validate_current_v2.hepta","hia/platform/worker_journal_value_validate_current_v2/composed.hepta")
CALLER_IDS=('consensus/work-schedule-profile', 'data-availability/cell-tensor-header-json', 'data-availability/cell-tensor-header-json-wide', 'data-availability/cell-tensor-header-metadata', 'data-availability/cell-tensor-header-spans', 'mempool/local-pool-policy', 'model/cell-training-coordinate', 'node/native-delta-row', 'node/resource-snapshot-projection', 'oracle/serde-json', 'oracle/values', 'platform/continuity-store', 'platform/execution-batch', 'platform/execution-prepare', 'platform/execution-state', 'platform/genesis-store', 'platform/integer-model-handoff', 'platform/mempool-node', 'platform/node-authenticated-ingress', 'platform/pq-public-authentication', 'platform/transport-request-caller', 'platform/typed-store', 'release-bundle/m15-protected-owner-binding', 'state/cell-held-rows', 'state/integer-model-load', 'state/integer-model-material', 'state/integer-model-project', 'state/integer-model-sealed-descriptor', 'state/integer-model-select', 'state/integer-training-backward', 'state/integer-training-batch-update', 'worker-agent/journal-stream-validate')
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v51.yml', 'config/pon/da-public-crypto-lock-transition-v2.json', 'config/pon/hia-current-cargo-graph-v51.json', 'config/pon/pq-root-source-correspondence-current-v7.json', 'config/pon/pq128-lifetime-composition-current-v8.json', 'config/pon/w1-lifetime-current-lock-transition-v6.json', 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz', 'scripts/ci/hia_exact_ci_graph_v51.py', 'scripts/ci/pq_root_dependency_register_current_v7.py', 'scripts/ci/test_da_public_crypto_lock_transition_v2.py', 'scripts/ci/test_hia_exact_ci_graph_v51.py', 'scripts/ci/test_pq_root_dependency_register_current_v7.py', 'scripts/ci/test_w1_lifetime_current_observation_v6.py', 'scripts/w1_lifetime_current_observation_v6.py', 'trillionnium/crates/trnm-data-availability/build.rs')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('.github/workflows/hia-native-migration.yml', '.github/workflows/pon-w1-qrom-closure.yml', 'config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/platform/continuity_store/rust_oracle.py', 'hia/platform/execution_prepare/rust_oracle.py', 'hia/platform/execution_state/rust_oracle.py', 'hia/platform/genesis_store/rust_oracle.py', 'hia/platform/genesis_store/test_integrity.py', 'hia/platform/transport_request/rust_oracle.py', 'hia/platform/typed_store/rust_oracle.py', 'hia/tests/cell_held_rows_original.py', 'hia/tests/cell_training_coordinate_original.py', 'hia/tests/test_cell_held_rows.py', 'hia/tests/test_component_partition.py', 'hia/tests/test_da_cell_tensor_header_json.py', 'hia/tests/test_execution_ci.py', 'hia/tests/test_integer_training_backward.py', 'hia/tests/test_integer_training_batch_update.py', 'hia/tools/component_partition.py', 'hia/tools/qualify.py', 'hia/tools/qualify_batch_ci.py', 'hia/tools/qualify_execution_ci.py', 'hia/tools/qualify_genesis_ci.py', 'hia/tools/qualify_node_pool_ci.py', 'hia/tools/test_batch_ci.py', 'scripts/ci/build_original_rust_component_policies.sh', 'scripts/ci/build_original_rust_core_policies.sh', 'scripts/ci/build_original_rust_state_policies.sh', 'scripts/ci/check_ci_contract.py', 'scripts/ci/check_pq_research_integration.py', 'scripts/ci/ci_job.sh', 'scripts/ci/pq_lifetime_composition.py', 'scripts/ci/prepare_original_m06_m09_oracles.py', 'scripts/ci/test_ci_contract.py', 'scripts/ci/test_node_authenticated_ingress_ci.py', 'scripts/ci/test_pq_lifetime_composition.py', 'scripts/ci/test_pq_root_dependency_register_current_v6.py', 'scripts/ci/test_prepare_original_m06_m09_oracles.py', 'scripts/ci/test_w1_lifetime_current_observation_v5.py', 'scripts/ci/test_w1_qrom_closure_current_controls.py', 'tests/fuzz/Cargo.lock', 'tests/fuzz/Cargo.toml', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-data-availability/build.rs', 'trillionnium/crates/trnm-mempool/native/mempool_qos_selfhost.manifest', 'trillionnium/crates/trnm-mvcc-fee/src/pon_commitment.rs', 'trillionnium/crates/trnm-pon-node/src/ingress/native/entry_ready_v1_manifest.json', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native/manifest.json', 'trillionnium/crates/trnm-pon-node/src/research_work_schedule_native_composed/manifest.json', 'trillionnium/crates/trnm-pq-public-verify-bridge/build.rs', 'trillionnium/crates/trnm-sqlite-io-boundary/native/reserve_growth_selfhost.manifest', 'trillionnium/crates/trnm-transport/native/socket_nodelay_selfhost.manifest', 'trillionnium/crates/trnm-transport/native/socket_nonblocking_selfhost.manifest', 'trillionnium/crates/trnm-transport/native/socket_peer_addr_selfhost.manifest', 'trillionnium/crates/trnm-transport/native/socket_timeout_selfhost.manifest', 'trillionnium/crates/trnm-transport/native/tcp_frame_selfhost.manifest', 'trillionnium/crates/trnm-types/native/market_reputation_selfhost.manifest', 'trillionnium/crates/trnm-types/native/request_status_selfhost.manifest'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v51.yml', 'config/pon/da-public-crypto-lock-transition-v2.json', 'config/pon/hia-current-cargo-graph-v51.json', 'config/pon/node-history-binding-current-scope-v2.json', 'config/pon/pq-root-source-correspondence-current-v7.json', 'config/pon/pq128-lifetime-composition-current-v8.json', 'config/pon/w1-lifetime-current-lock-transition-v6.json', 'hia/artifacts/m09-current-sha2-serde157-v1/current-sha2-projection.json', 'hia/artifacts/m09-current-sha2-serde157-v1/observation.json', 'hia/artifacts/m09-current-sha2-serde157-v1/streaming-current-native.json', 'hia/artifacts/m09-tensor-header-serde157-v1/native-current-parity.json', 'hia/artifacts/m09-tensor-header-serde157-v1/observation.json', 'hia/artifacts/m09-tensor-header-serde157-v1/ordinary-registry-oracle.json', 'hia/platform/node_authenticated_ingress/ready_current_dependency_v2.py', 'hia/platform/node_authenticated_ingress/ready_v2.py', 'hia/platform/node_initialization_successor_v9/README.md', 'hia/platform/node_initialization_successor_v9/admission.py', 'hia/platform/node_initialization_successor_v9/baseline.py', 'hia/platform/node_initialization_successor_v9/current_role_admission.py', 'hia/platform/node_initialization_successor_v9/historical_worker_admission.py', 'hia/platform/node_initialization_successor_v9/rebind.py', 'hia/platform/node_initialization_successor_v9/scope.json', 'hia/platform/worker_journal_value_validate_current_v2/compose.py', 'hia/platform/worker_journal_value_validate_current_v2/composed.hepta', 'hia/qualification/auth-parent-adjacent-encoding-serde157-candidate-dot/report.json', 'hia/qualification/cell-historical-current-context-v9-dot/observation.json', 'hia/qualification/chain-v3-original-selected-complete-runtime-terminal-20261224/observation.json', 'hia/qualification/chain-v3-original-selected-three-alternate-volume-actual-20261224/observation.json', 'hia/qualification/chain-v3-original-selected-three-focused-failure-replay-actual-20261224/observation.json', 'hia/qualification/chain-v9-auth-adjacent-parent-encoding-narrow-production-candidate-actual-20261224/observation.json', 'hia/qualification/chain-v9-auth-adjacent-parent-encoding-test-only-probe-actual-20261224/observation.json', 'hia/qualification/chain-v9-auth-adjacent-parent-encoding-test-only-probe-actual-20261224/probe_append.rs', 'hia/qualification/current-cargo-graph-v50/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v51/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v51/observation.json', 'hia/qualification/current-rust-policy-serde157-v9-dot/observation.json', 'hia/qualification/current-serde-profile-original-node-ordinary-20261224/observation.json', 'hia/qualification/da-public-crypto-current-serde157-v9-dot/observation.json', 'hia/qualification/da-tensor-header-serde157-current-20261224/observation.json', 'hia/qualification/execution-batch-node-pool-serde-lock-routing-20261224/observation.json', 'hia/qualification/genesis-typed-continuity-transport-serde-lock-routing-20261224/observation.json', 'hia/qualification/m00-m05-current-serde157-v9-dot/observation.json', 'hia/qualification/m04-current-serde157-v9-dot/observation.json', 'hia/qualification/m04-current-serde157-v9-dot/runtime-observation.json', 'hia/qualification/m05-local-policy-current-serde157-v9-dot/observation.json', 'hia/qualification/m06-m09-current-oracle-provisioning-v9-dot/observation.json', 'hia/qualification/m06-model-current-serde157-v9-dot/observation.json', 'hia/qualification/m15-public-binding-current-serde157-dot/observation.json', 'hia/qualification/node-resource-snapshot-live-pair-current-v9-dot/historical-projection-observation.json', 'hia/qualification/node-resource-snapshot-live-pair-current-v9-dot/observation.json', 'hia/qualification/oracle-current-serde157-v9-dot/observation.json', 'hia/qualification/schedule-auth-current-serde157-v9-dot/observation.json', 'hia/qualification/sqlite-reserve-growth-v9-serde157-current-dot/original-tests.json', 'hia/qualification/sqlite-reserve-growth-v9-serde157-current-dot/report.json', 'hia/qualification/w1-qrom-current-independent-digest-v9-dot/observation.json', 'hia/qualification/worker-journal-stream-current-serde157-v9-dot/observation.json', 'hia/qualification/worker-journal-value-serde157-current-v2/observation.json', 'hia/src/worker_agent/journal_value_validate_current_v2.hepta', 'hia/tests/cell_original_source_v2.py', 'hia/tests/fixtures/node_resource_snapshot_fold_v2_historical_public_sources.tar.xz', 'hia/tests/fixtures/tensor_header_json_original_serde157_v1.json', 'hia/tests/m05_local_pool_policy_current_v2.py', 'hia/tests/node_history_binding_current_scope_v2.py', 'hia/tests/node_resource_snapshot_fold_historical_current_v2.py', 'hia/tests/node_resource_snapshot_live_pair_current_v2.py', 'hia/tests/oracle_native_current_v2.py', 'hia/tests/oracles/m05-local-pool-policy-lock-current-v2.json', 'hia/tests/tensor_header_json_original_serde157.py', 'hia/tests/test_cell_original_source_v2.py', 'hia/tests/test_current_rust_policy_dependency_v2.py', 'hia/tests/test_da_cell_tensor_header_json_serde157_current.py', 'hia/tests/test_execution_serde_lock_profiles.py', 'hia/tests/test_genesis_node_serde_lock_profiles.py', 'hia/tests/test_m15_protected_owner_binding_current_v2.py', 'hia/tests/test_node_history_binding_current_scope_v2.py', 'hia/tests/test_node_history_native_delta_row_current_v2.py', 'hia/tests/test_node_initialization_successor_v9.py', 'hia/tests/test_node_resource_snapshot_fold_live_pair_current_v2.py', 'hia/tests/test_node_resource_snapshot_historical_source_v2.py', 'hia/tests/test_oracle_current_scope_v2.py', 'hia/tests/test_oracle_current_v2.py', 'hia/tests/test_worker_journal_value_validate_current_v2.py', 'hia/tools/node_history_binding_current_route_v2.py', 'hia/tools/oracle_current_scope_v2.py', 'scripts/ci/current_rust_policy_dependency_v2.py', 'scripts/ci/hia_exact_ci_graph_v51.py', 'scripts/ci/pq_root_dependency_register_current_v7.py', 'scripts/ci/test_da_public_crypto_lock_transition_v2.py', 'scripts/ci/test_hia_exact_ci_graph_v51.py', 'scripts/ci/test_node_authenticated_ingress_ready_v2.py', 'scripts/ci/test_node_history_binding_current_route_v2.py', 'scripts/ci/test_pq_root_dependency_register_current_v7.py', 'scripts/ci/test_w1_lifetime_current_observation_v6.py', 'scripts/w1_lifetime_current_observation_v6.py'))
ALLOWED_ADMITTED=frozenset(())

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V9 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V9 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V9 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V9 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V9 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V9 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":[NEW_FOUNDATION],"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V9 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V9 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V9 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V9 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V9 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V9 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V9 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V9 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V9 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V9 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==91 and len(after)==92 and after[:91]==before
              and after[-1]["id"]==NEW_FOUNDATION and tuple(after[-1]["sources"])==NEW_FOUNDATION_SOURCES,
              "V9 existing foundations changed or new exact pure worker source differs")
    row=after[-1]
    a.require(set(row)==set(before[-1]) and row["node_integration_complete"] is False and row["retirement_accepted"] is False
      and row["scope"] and row["tests"] and len(row["tests"])==len(set(row["tests"])),
      "V9 pure worker foundation false closure or witness roster differs")
    sources={n for x in before for n in x["sources"]}
    for name in row["sources"]:
        a.require(name not in sources and name.endswith(".hepta") and name.startswith("hia/") and name in expected_names,
                  "V9 pure worker foundation source duplicate/outside reviewed union")
        a.read_regular(root,name);witnesses.add(name)
    for name in row["tests"]:
        a.require(name.startswith("hia/") and name in expected_names,"V9 pure worker witness outside reviewed source")
        a.read_regular(root,name);witnesses.add(name)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V9 earlier PQ historical authority changed")
    a.require(len(before)==3835 and len(old["required_paths"])==3739 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths-{PQ_EXISTING_NEW}<=set(review["added"]) and PQ_EXISTING_NEW in review["modified"],
      "V9 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V9 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V9 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3739 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V9 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V9 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["modified"][n]["after"] if n==PQ_EXISTING_NEW else review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V9 exact newly required PQ source differs")
    extra=rec["new_required_existing_path_admission"]
    a.require(set(extra)=={PQ_EXISTING_NEW} and {k:v for k,v in extra[PQ_EXISTING_NEW]["previous"].items() if k!="git_blob"}==review["modified"][PQ_EXISTING_NEW]["before"]
              and extra[PQ_EXISTING_NEW]["previous"]["git_blob"]=="b2ae2b0c07c33da62499fca9a429d86bdb9c12f0"
              and extra[PQ_EXISTING_NEW]["current"]==rec["added_pinned_blobs"][PQ_EXISTING_NEW],
              "V9 exact existing DA build script required-source admission differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    from hia.platform.node_initialization_successor_v7 import baseline as b7
    old=a.json_exact(proof["records"]["v7"]["hia/platform/node_initialization_successor_v7/scope.json"][0])
    a.require(set(dynamic)=={"m04","da","schedule","reserve","package"},"V9 exact current independent raw role roster differs")
    names,hold=w.verify(root,history,proof,expected,review)
    a.require(hold==scope["worker_hold"],"V9 historical Worker HOLD record differs")
    names.update(roles.verify_m04(root,scope["m04"],old,expected,dynamic["m04"]))
    names.update(roles.verify_da(root,scope["da"],expected,dynamic["da"]))
    names.update(roles.verify_schedule_current(root,history,proof,scope["schedule"],expected,review,dynamic["schedule"]))
    names.update(roles.verify_reserve(root,proof,scope["reserve"],old,expected,dynamic["reserve"]))
    names.update(roles.verify_package(root,scope["package"],old,proof["scope"],expected,dynamic["package"]))
    for row in scope["evidence"]:
        raw=a.read_regular(root,row["path"])[0];j=a.json_exact(raw)
        a.require(a.identity(raw)==row["identity"]==expected[row["path"]]
              and all(j.get(k)==v for k,v in row["fields"].items()),"V9 exact current bounded role observation differs")
        names.add(row["path"])
    a.require(names<=set(expected),"V9 independently admitted source scope differs")
    return names
