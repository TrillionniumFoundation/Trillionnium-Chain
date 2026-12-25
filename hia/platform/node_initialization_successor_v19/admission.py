"""Exact V19 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v19/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v19"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v19"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261225_v19"
OLD=None
ARCHIVE=None
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v56.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,13))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=()
CALLER_IDS=('checkpoint/tile_quantize','types/request-status')
PQ_ADDITIONS=()
HISTORICAL_PUBLIC_WITNESSES=frozenset(('hia/qualification/node-init-successor-rebind-v18-20261224-dot/original-ci-contract-observation.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-high-level-blocker-matrix.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-m09-ordinary-leaf-census.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-ordinary-nonbenchmark-pure-leaf-census.json'))
PHYSICAL_WITNESSES=("hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/report.json","hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/source-continuity.json")

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md'))
ALLOWED_ADDED=frozenset(('hia/platform/node_initialization_successor_v19/README.md', 'hia/platform/node_initialization_successor_v19/admission.py', 'hia/platform/node_initialization_successor_v19/baseline.py', 'hia/platform/node_initialization_successor_v19/new_roles.py', 'hia/platform/node_initialization_successor_v19/rebind.py', 'hia/platform/node_initialization_successor_v19/retained_roles.py', 'hia/platform/node_initialization_successor_v19/scope.json', 'hia/tests/test_node_initialization_successor_v19.py'))
ALLOWED_ADMITTED=frozenset(('hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/report.json', 'hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/source-continuity.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/original-ci-contract-observation.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-high-level-blocker-matrix.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-m09-ordinary-leaf-census.json', 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-ordinary-nonbenchmark-pure-leaf-census.json'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V19 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V19 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V19 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V19 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and (not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)) or n in HISTORICAL_PUBLIC_WITNESSES),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V19 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(review["relocated"]==scope["relocation"]=={},"V19 no relocation allowed: V56 unchanged")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V19 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V19 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(review["relocated"]=={},"V19 no source relocation allowed")
    result=dict(old)
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V19 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V19 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V19 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V19 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V19 exact caller extension roles differ")
    a.require(len(x)==len(y)==72 and set(x)==set(y),"V19 exact existing extension key set changed")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and after[len(before):]==list(PHYSICAL_WITNESSES) and len(after)==len(set(after)),
                  "V19 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V19 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==len(after)==100 and before==after,"V19 native foundations must remain exact")
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"]
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k!="pinned_blobs"),"V19 earlier PQ historical authority changed")
    a.require(len(before)==3878 and len(old["required_paths"])==3782 and set(before)==set(after)
      and new["required_paths"]==old["required_paths"] and additions==[],"V19 exact old/current PQ paths differ")
    changed={n for n in before if before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"])=={REGISTRY,PLAN},"V19 exact prior modified PQ pins differ")
    rec=new[TRANSITION]
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)
      and rec["previous_required_path_count"]==3782 and rec["required_path_count"]==3782
      and rec["required_path_additions"]==[] and rec["added_pinned_blobs"]=={} and rec["exact_required_path_relocation"] is None
      and set(rec["current_pinned_blob_changes"])==changed and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V19 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V19 exact prior/current PQ source identity differs")
    return len(changed),0

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual"},"V19 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V19 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V19 independently admitted source scope differs")
    return names
