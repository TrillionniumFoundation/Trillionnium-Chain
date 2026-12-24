"""Exact V16 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v16/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v16"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v16"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v16"
OLD=None
ARCHIVE=None
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v56.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,13))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=()
CALLER_IDS=('bench/profile',)
PQ_ADDITIONS=()

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'))
ALLOWED_ADDED=frozenset(('hia/platform/bench_profile_report_ln3_v2/README.md', 'hia/platform/bench_profile_report_ln3_v2/build_static.py', 'hia/platform/node_initialization_successor_v16/README.md', 'hia/platform/node_initialization_successor_v16/admission.py', 'hia/platform/node_initialization_successor_v16/baseline.py', 'hia/platform/node_initialization_successor_v16/new_roles.py', 'hia/platform/node_initialization_successor_v16/rebind.py', 'hia/platform/node_initialization_successor_v16/retained_roles.py', 'hia/platform/node_initialization_successor_v16/scope.json', 'hia/src/experimental/bench_profile_ln3_replay_v1.hepta', 'hia/tests/test_node_initialization_successor_v16.py', 'trillionnium/crates/trnm-bench/native/profile_report_ln3_v2_selfhost.hex'))
ALLOWED_ADMITTED=frozenset(('hia/qualification/capacity-observation-development-serialization-scoped-v1-20261224/observation.json', 'hia/qualification/current-cargo-graph-v57-bpro-inert-20261224/observation.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/README.md', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/benchmark_profile_ln3_replay.rs', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/derive_candidate.py', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/ln3-footprint-observation.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/ln3_footprint_witness.py', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/observation.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/profile-ln3-benchmark-build.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/profile-ln3-matched-cost.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/profile-ln3-replay-parity.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/profile-ln3-replay-refusals.json', 'hia/qualification/m17-bprof-ln3-replay-candidate-dot/test_ln3_profile_replay.py', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/README.md', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/actual-release-R3-equal-path.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/actual-release-results.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/full-report-matched-original-r3-ln3.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/full_report_matched_ln3.py', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/observation.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/ordinary-cargo-results.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/ordinary-epoch-results.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/retained-profile-current-results-target-role-r2.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/retained-profile-current-results-target-role-r3.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/retained-profile-current-results.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/source-handoff-with-git.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/standalone-four-source-handoff.json', 'hia/qualification/m17-bprof-ln3-standalone-current80-dot/standalone-static-receipt.json', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/README.md', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/benchmark_profile_stage.rs', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/matched-cost-observation.json', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/matched-cost-strata.json', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/observation.json', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/observe_profile_stage.py', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/observe_profile_stage_cost.py', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/profile_stage.rs', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/restore_fragments.py', 'hia/qualification/m17-r3-derived-profile-stage-matched-dot/source-receipt.json', 'hia/qualification/node-init-successor-rebind-v15-20261224-dot/original-ci-contract-observation.json', 'hia/tests/rust_bench_profile_reference.rs', 'hia/tests/test_bench_profile.py'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V16 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V16 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V16 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V16 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and (not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)) or n=="hia/qualification/node-init-successor-rebind-v15-20261224-dot/original-ci-contract-observation.json"),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V16 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(review["relocated"]==scope["relocation"]=={},"V16 no relocation allowed: V56 unchanged")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V16 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V16 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(review["relocated"]=={},"V16 no source relocation allowed")
    result=dict(old)
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V16 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V16 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V16 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V16 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V16 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V16 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V16 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==len(after)==100 and before==after,"V16 native foundations must remain exact")
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"]
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k!="pinned_blobs"),"V16 earlier PQ historical authority changed")
    a.require(len(before)==3878 and len(old["required_paths"])==3782 and set(before)==set(after)
      and new["required_paths"]==old["required_paths"] and additions==[],"V16 exact old/current PQ paths differ")
    changed={n for n in before if before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"])=={REGISTRY,PLAN},"V16 exact prior modified PQ pins differ")
    rec=new[TRANSITION]
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)
      and rec["previous_required_path_count"]==3782 and rec["required_path_count"]==3782
      and rec["required_path_additions"]==[] and rec["added_pinned_blobs"]=={} and rec["exact_required_path_relocation"] is None
      and set(rec["current_pinned_blob_changes"])==changed and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V16 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V16 exact prior/current PQ source identity differs")
    return len(changed),0

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual"},"V16 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V16 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V16 independently admitted source scope differs")
    return names
