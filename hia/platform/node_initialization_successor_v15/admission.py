"""Exact V15 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v15/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v15"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v15"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v15"
OLD='.github/workflows/hia-current-cargo-graph-v55.yml'
ARCHIVE='hia/qualification/current-cargo-graph-v55/historical-workflow.yml'
NEW_WORKFLOW='.github/workflows/hia-current-cargo-graph-v56.yml'
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,14))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=()
CALLER_IDS=()
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v56.yml','config/pon/hia-current-cargo-graph-v56.json','hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz','scripts/ci/hia_exact_ci_graph_v56.py','scripts/ci/test_hia_exact_ci_graph_v56.py')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'scripts/ci/check_pq_research_integration.py', 'trillionnium/crates/trnm-pon-node/src/store/growth.rs', 'trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v56.yml', 'config/pon/hia-current-cargo-graph-v56.json', 'hia/platform/node_initialization_successor_v15/README.md', 'hia/platform/node_initialization_successor_v15/admission.py', 'hia/platform/node_initialization_successor_v15/baseline.py', 'hia/platform/node_initialization_successor_v15/new_roles.py', 'hia/platform/node_initialization_successor_v15/rebind.py', 'hia/platform/node_initialization_successor_v15/retained_roles.py', 'hia/platform/node_initialization_successor_v15/scope.json', 'hia/qualification/current-cargo-graph-v55/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v56/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v56/observation.json', 'hia/tests/test_node_initialization_successor_v15.py', 'scripts/ci/hia_exact_ci_graph_v56.py', 'scripts/ci/test_hia_exact_ci_graph_v56.py', 'trillionnium/crates/trnm-pon-node/src/store/growth/capacity_report.rs'))
ALLOWED_ADMITTED=frozenset(('hia/qualification/experimental-typed-le64-llvm-v1/README.md', 'hia/qualification/experimental-typed-le64-llvm-v1/native_fixture.c', 'hia/qualification/experimental-typed-le64-llvm-v1/native_llvm.py', 'hia/qualification/experimental-typed-le64-llvm-v1/observation.json', 'hia/qualification/experimental-typed-le64-llvm-v1/test_native_llvm.py', 'hia/qualification/experimental-typed-le64-matched-x64-v1/README.md', 'hia/qualification/experimental-typed-le64-matched-x64-v1/benchmark_matched.py', 'hia/qualification/experimental-typed-le64-matched-x64-v1/matched_fixture.c', 'hia/qualification/experimental-typed-le64-matched-x64-v1/matched_rust.rs', 'hia/qualification/experimental-typed-le64-matched-x64-v1/observation.json', 'hia/qualification/experimental-typed-le64-matched-x64-v1/paired-ratio-clarification.json', 'hia/qualification/experimental-typed-le64-reference-v1/README.md', 'hia/qualification/experimental-typed-le64-reference-v1/observation.json', 'hia/qualification/experimental-typed-le64-reference-v1/reference.py', 'hia/qualification/experimental-typed-le64-reference-v1/rust_reference.rs', 'hia/qualification/experimental-typed-le64-reference-v1/schema.json', 'hia/qualification/experimental-typed-le64-reference-v1/test_reference.py', 'hia/qualification/growth-mandatory-capacity-development-status-current-v1-20261224/observation.json', 'hia/qualification/m05-lane-qos-current-identity-census-20261224/observation.json', 'hia/qualification/m12-node-development-payment-report-facade-current-v14-20261224/observation.json', 'hia/qualification/m17-report-balanced-dispatch-r5-diagnostic-hold-dot/observation.json', 'hia/qualification/m17-report-balanced-dispatch-r5-diagnostic-hold-dot/source-candidate.patch', 'hia/qualification/node-init-successor-rebind-v14-20261224-dot/original-ci-contract-observation.json', 'hia/qualification/public-multi-result-abi-hold-private-tuple-contrast-20261224/README.md', 'hia/qualification/public-multi-result-abi-hold-private-tuple-contrast-20261224/observation.json'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V15 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V15 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V15 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V15 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and (not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)) or n=="hia/qualification/node-init-successor-rebind-v14-20261224-dot/original-ci-contract-observation.json"),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V15 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V15 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":["consensus/growth-mandatory-capacity-report-v1"],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V15 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V15 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V15 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V15 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V15 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V15 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V15 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V15 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V15 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V15 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==len(after)==100 and [v["id"] for v in before]==[v["id"] for v in after],
              "V15 foundation roster differs")
    changes=[(x,y) for x,y in zip(before,after) if x!=y]
    a.require(len(changes)==1 and changes[0][0]["id"]=="consensus/growth-mandatory-capacity-report-v1",
              "V15 only existing growth-report evidence extension allowed")
    x,y=changes[0]
    a.require(set(x)==set(y) and all(x[k]==y[k] for k in x if k not in ("tests","scope")) and a.identity(x["scope"].encode())["sha256"]=='189de85d169e103eccad76034c3123cc77ab470221d693d84744abc49e0f4c97' and a.identity(y["scope"].encode())["sha256"]=='fad941d6aaa51f965abd4c1f96a56e4586b11da05415107a81a9d5610cd9603b' and y["tests"][:len(x["tests"])]==x["tests"] and len(y["tests"])>len(x["tests"]) and len(y["tests"])==len(set(y["tests"])),
              "V15 existing growth report source/scope authority changed")
    for n in y["tests"][len(x["tests"]):]:
        a.require(n.startswith("hia/qualification/") and n in expected_names,"V15 growth-report bounded evidence outside reviewed union")
        a.read_regular(root,n);witnesses.add(n)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V15 earlier PQ historical authority changed")
    a.require(len(before)==3873 and len(old["required_paths"])==3777 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths<=set(review["added"]),
      "V15 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V15 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V15 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3777 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V15 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V15 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V15 exact newly required PQ source differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual"},"V15 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V15 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V15 independently admitted source scope differs")
    return names
