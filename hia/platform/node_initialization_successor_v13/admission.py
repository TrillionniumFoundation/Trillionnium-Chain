"""Exact V13 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v13/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v13"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v13"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v13"
OLD=None
ARCHIVE=None
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v54.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,13))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=('data-availability/cell-tensor-stream-readback-bulk-v2',)
CALLER_IDS=('checkpoint/tile_assemble','state/integer-training-backward')
PQ_ADDITIONS=()

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'))
ALLOWED_ADDED=frozenset(('hia/platform/node_initialization_successor_v13/README.md', 'hia/platform/node_initialization_successor_v13/admission.py', 'hia/platform/node_initialization_successor_v13/baseline.py', 'hia/platform/node_initialization_successor_v13/new_roles.py', 'hia/platform/node_initialization_successor_v13/rebind.py', 'hia/platform/node_initialization_successor_v13/retained_roles.py', 'hia/platform/node_initialization_successor_v13/scope.json', 'hia/tests/test_node_initialization_successor_v13.py'))
ALLOWED_ADMITTED=frozenset(('hia/platform/execution_state/README.md', 'hia/platform/execution_state/abi.json', 'hia/platform/execution_state/build.py', 'hia/platform/execution_state/cases.py', 'hia/platform/execution_state/includes.json', 'hia/platform/execution_state/linux_emitter.hepta', 'hia/platform/execution_state/map.hepta', 'hia/platform/execution_state/native_io.py', 'hia/platform/execution_state/owner.hepta', 'hia/platform/execution_state/physical.py', 'hia/platform/execution_state/qualify.py', 'hia/platform/execution_state/rust_reference.rs', 'hia/platform/execution_state/test_integrity.py', 'hia/platform/execution_state/value.hepta', 'hia/platform/model_candidate_owner/README.md', 'hia/platform/model_candidate_owner/authoring/controller_source.py', 'hia/platform/model_candidate_owner/authoring/emitter.py', 'hia/platform/model_candidate_owner/authoring/generate.py', 'hia/platform/model_candidate_owner/build.py', 'hia/platform/model_candidate_owner/cases.py', 'hia/platform/model_candidate_owner/controller.hepta', 'hia/platform/model_candidate_owner/emitter.hepta', 'hia/platform/model_candidate_owner/kernel.hepta', 'hia/platform/model_candidate_owner/kernel_controls.py', 'hia/platform/model_candidate_owner/native_io.py', 'hia/platform/model_candidate_owner/qualify.py', 'hia/platform/model_candidate_owner/rust_oracle.py', 'hia/platform/model_candidate_owner/rust_reference.rs', 'hia/platform/model_candidate_owner/test_integrity.py', 'hia/platform/model_evidence_admission_owner/README.md', 'hia/platform/model_evidence_admission_owner/authoring/compress_fallback.py', 'hia/platform/model_evidence_admission_owner/authoring/controller_source.py', 'hia/platform/model_evidence_admission_owner/authoring/emitter.py', 'hia/platform/model_evidence_admission_owner/authoring/generate.py', 'hia/platform/model_evidence_admission_owner/authoring/kernel_source.py', 'hia/platform/model_evidence_admission_owner/authoring/layouts.py', 'hia/platform/model_evidence_admission_owner/authoring/static_policy.py', 'hia/platform/model_evidence_admission_owner/build.py', 'hia/platform/model_evidence_admission_owner/cases.py', 'hia/platform/model_evidence_admission_owner/compressor_controls.py', 'hia/platform/model_evidence_admission_owner/controller.hepta', 'hia/platform/model_evidence_admission_owner/emitter.hepta', 'hia/platform/model_evidence_admission_owner/kernel.hepta', 'hia/platform/model_evidence_admission_owner/kernel_controls.py', 'hia/platform/model_evidence_admission_owner/native_io.py', 'hia/platform/model_evidence_admission_owner/owner.hepta', 'hia/platform/model_evidence_admission_owner/qualify.py', 'hia/platform/model_evidence_admission_owner/root.hepta', 'hia/platform/model_evidence_admission_owner/rust_oracle.py', 'hia/platform/model_evidence_admission_owner/rust_reference.rs', 'hia/platform/model_evidence_admission_owner/test_integrity.py', 'hia/platform/model_evidence_owner/README.md', 'hia/platform/model_evidence_owner/authoring/block_liveness.py', 'hia/platform/model_evidence_owner/authoring/test_block_liveness.py', 'hia/platform/model_evidence_owner/projection_build.py', 'hia/platform/model_evidence_owner/projection_controls.py', 'hia/platform/model_evidence_owner/qualify_projection.py', 'hia/platform/model_state_owner/README.md', 'hia/platform/model_state_owner/admission_cases.py', 'hia/platform/model_state_owner/authoring/admission_templates.py', 'hia/platform/model_state_owner/authoring/controller_source.py', 'hia/platform/model_state_owner/authoring/generate_controller.py', 'hia/platform/model_state_owner/authoring/generate_emitter.py', 'hia/platform/model_state_owner/authoring/read_adapter.py', 'hia/platform/model_state_owner/authoring/structured_ssa.py', 'hia/platform/model_state_owner/build.py', 'hia/platform/model_state_owner/cases.py', 'hia/platform/model_state_owner/controller.hepta', 'hia/platform/model_state_owner/derive_observer.rs', 'hia/platform/model_state_owner/emitter.hepta', 'hia/platform/model_state_owner/includes.json', 'hia/platform/model_state_owner/native_io.py', 'hia/platform/model_state_owner/qualify.py', 'hia/platform/model_state_owner/rust_oracle.py', 'hia/platform/model_state_owner/rust_reference.rs', 'hia/platform/model_state_owner/test_integrity.py', 'hia/platform/pq_auth/qualification/supervision.py', 'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/README.md', 'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/artifacts.tar.xz', 'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/observation.json', 'hia/qualification/chain-m09-tensor-stream-bulk-v2-484ebf/observation.json', 'hia/qualification/chain-v10-model-candidate-owner-serde157-20261224/CONTRACT.md', 'hia/qualification/chain-v10-model-candidate-owner-serde157-20261224/observation.json', 'hia/qualification/chain-v10-model-evidence-admission-owner-serde157-20261224/CONTRACT.md', 'hia/qualification/chain-v10-model-evidence-admission-owner-serde157-20261224/observation.json', 'hia/qualification/checkpoint-tile-assemble-cross-target-20261224/README.md', 'hia/qualification/checkpoint-tile-assemble-cross-target-20261224/artifacts.tar.xz', 'hia/qualification/checkpoint-tile-assemble-cross-target-20261224/observation.json', 'hia/qualification/hia-generic-public-buffer-bulk-f33d8da-20261224/observation.json', 'hia/qualification/hia-generic-public-le64-f33d8da-20261224/observation.json', 'hia/qualification/hia-reviewed-mixed-export-cross-target-hold-20261224/observation.json', 'hia/qualification/m17-r3-stateless-fixedpoint-component-cost-dot/observation.json', 'hia/src/checkpoint/tile_assemble.hepta', 'hia/src/consensus/work.hepta', 'hia/src/crypto/sha256_arena.hepta', 'hia/src/data_availability/cell_tensor_stream_readback_bulk_v2.hepta', 'hia/src/protocol/ilf3.hepta', 'hia/src/protocol/state_root_compact.hepta', 'hia/src/release_bundle/artifact_header.hepta', 'hia/src/release_bundle/bundle_binding.hepta', 'hia/src/release_bundle/exact_source.hepta', 'hia/src/release_bundle/sbom_digest.hepta', 'hia/src/service_settlement/codec.hepta', 'hia/src/state/integer_evolution_binding.hepta', 'hia/src/state/integer_evolution_derive.hepta', 'hia/src/state/integer_model_codec.hepta', 'hia/src/state/integer_model_load.hepta', 'hia/src/state/integer_model_material.hepta', 'hia/src/state/integer_training_backward.hepta', 'hia/src/verification/integer_linear_context.hepta', 'hia/tests/benchmark_da_cell_tensor_stream_bulk_v2.py', 'hia/tests/fixtures/cell_tensor_stream_readback_bulk_v2_copy.hepta.txt', 'hia/tests/rust_checkpoint_tile_assemble_reference.rs', 'hia/tests/tensor_stream_readback_bulk_v2.py', 'hia/tests/test_checkpoint_tile_assemble.py', 'hia/tests/test_da_cell_tensor_stream_readback_bulk_v2.py', 'hia/tests/test_model_candidate_owner.py', 'hia/tests/test_model_evidence_admission_owner.py', 'hia/tests/test_sha256_schedule.py', 'hia/tests/test_sha256_words.py'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V13 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V13 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V13 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V13 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V13 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(review["relocated"]==scope["relocation"]=={},"V13 no relocation allowed: V54 unchanged")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V13 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V13 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(review["relocated"]=={},"V13 no source relocation allowed")
    result=dict(old)
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V13 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V13 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V13 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V13 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V13 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V13 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V13 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==99 and len(after)==100 and after[:99]==before and tuple(row["id"] for row in after[99:])==NEW_FOUNDATION_IDS,
              "V13 existing foundations changed or new exact foundation IDs differ")
    sources={n for x in before for n in x["sources"]}
    for row in after[99:]:
        a.require(set(row)==set(before[-1]) and row["node_integration_complete"] is False and row["retirement_accepted"] is False and row["scope"] and row["tests"] and len(row["tests"])==len(set(row["tests"])),"V13 new standalone bounded foundation differs")
        for name in row["sources"]:
            a.require(name not in sources and name.endswith(".hepta") and name.startswith("hia/") and name in expected_names,"V13 foundation source duplicate/outside reviewed union")
            sources.add(name);a.read_regular(root,name);witnesses.add(name)
        for name in row["tests"]:
            a.require(name.startswith("hia/") and name in expected_names,"V13 foundation witness outside reviewed union")
            a.read_regular(root,name);witnesses.add(name)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"]
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k!="pinned_blobs"),"V13 earlier PQ historical authority changed")
    a.require(len(before)==3868 and len(old["required_paths"])==3772 and set(before)==set(after)
      and new["required_paths"]==old["required_paths"] and additions==[],"V13 exact old/current PQ paths differ")
    changed={n for n in before if before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"])=={REGISTRY,PLAN},"V13 exact prior modified PQ pins differ")
    rec=new[TRANSITION]
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)
      and rec["previous_required_path_count"]==3772 and rec["required_path_count"]==3772
      and rec["required_path_additions"]==[] and rec["added_pinned_blobs"]=={} and rec["exact_required_path_relocation"] is None
      and set(rec["current_pinned_blob_changes"])==changed and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V13 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V13 exact prior/current PQ source identity differs")
    return len(changed),0

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual"},"V13 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V13 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V13 independently admitted source scope differs")
    return names
