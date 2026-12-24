"""Exact V14 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v14/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v14"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v14"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v14"
OLD='.github/workflows/hia-current-cargo-graph-v54.yml'
ARCHIVE='hia/qualification/current-cargo-graph-v54/historical-workflow.yml'
NEW_WORKFLOW='.github/workflows/hia-current-cargo-graph-v55.yml'
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,14))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=()
CALLER_IDS=('types/request-status',)
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v55.yml','config/pon/hia-current-cargo-graph-v55.json','hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz','scripts/ci/hia_exact_ci_graph_v55.py','scripts/ci/test_hia_exact_ci_graph_v55.py')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'scripts/ci/check_pq_research_integration.py', 'trillionnium/crates/trnm-pon-node/src/store/demand_evidence.rs', 'trillionnium/crates/trnm-pon-node/tests/native_demand_evidence.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v55.yml', 'config/pon/hia-current-cargo-graph-v55.json', 'hia/platform/node_initialization_successor_v14/README.md', 'hia/platform/node_initialization_successor_v14/admission.py', 'hia/platform/node_initialization_successor_v14/baseline.py', 'hia/platform/node_initialization_successor_v14/new_roles.py', 'hia/platform/node_initialization_successor_v14/rebind.py', 'hia/platform/node_initialization_successor_v14/retained_roles.py', 'hia/platform/node_initialization_successor_v14/scope.json', 'hia/qualification/current-cargo-graph-v54/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v55/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v55/observation.json', 'hia/tests/test_node_initialization_successor_v14.py', 'scripts/ci/hia_exact_ci_graph_v55.py', 'scripts/ci/test_hia_exact_ci_graph_v55.py'))
ALLOWED_ADMITTED=frozenset(('hia/platform/model_contribution_owner/README.md', 'hia/platform/model_contribution_owner/adapter_controls.py', 'hia/platform/model_contribution_owner/authoring/controller_source.py', 'hia/platform/model_contribution_owner/authoring/emitter.py', 'hia/platform/model_contribution_owner/authoring/flat_values.py', 'hia/platform/model_contribution_owner/authoring/generate.py', 'hia/platform/model_contribution_owner/authoring/kernel_source.py', 'hia/platform/model_contribution_owner/authoring/layouts.py', 'hia/platform/model_contribution_owner/authoring/literal_values.py', 'hia/platform/model_contribution_owner/authoring/shared_sha.py', 'hia/platform/model_contribution_owner/build.py', 'hia/platform/model_contribution_owner/cases.py', 'hia/platform/model_contribution_owner/compute.hepta', 'hia/platform/model_contribution_owner/controller.hepta', 'hia/platform/model_contribution_owner/emitter.hepta', 'hia/platform/model_contribution_owner/kernel_controls.py', 'hia/platform/model_contribution_owner/literal_controls.py', 'hia/platform/model_contribution_owner/native_io.py', 'hia/platform/model_contribution_owner/owner.hepta', 'hia/platform/model_contribution_owner/qualify.py', 'hia/platform/model_contribution_owner/rust_oracle.py', 'hia/platform/model_contribution_owner/rust_reference.rs', 'hia/platform/model_contribution_owner/sha_controls.py', 'hia/platform/model_contribution_owner/test_integrity.py', 'hia/platform/model_contribution_owner/value_controls.py', 'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/README.md', 'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/artifacts.tar.xz', 'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/observation.json', 'hia/qualification/chain-v10-m06-named-model-readback-serde157-20261224/CONTRACT.md', 'hia/qualification/chain-v10-m06-named-model-readback-serde157-20261224/observation.json', 'hia/qualification/chain-v10-model-contribution-owner-serde157-20261224/CONTRACT.md', 'hia/qualification/chain-v10-model-contribution-owner-serde157-20261224/histories.json', 'hia/qualification/chain-v10-model-contribution-owner-serde157-20261224/observation.json', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/README.md', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/artifacts.tar.xz', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/observation.json', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/fixture.rs', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/generic.hepta', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/hia_program_llvm_mixed_probe.py', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/oracle.rs', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/replay.rs', 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/test_mixed_probe.py', 'hia/qualification/hia-generic-public-le64-f33d8da-20261224/future-typed-le64-capability-blocker.json', 'hia/qualification/m12-node-development-payment-report-facade-current-v1-20261224/observation.json', 'hia/tests/test_model_contribution_literals.py', 'hia/tests/test_model_contribution_owner.py', 'hia/tests/test_model_contribution_sha.py', 'hia/tests/test_model_contribution_values.py', 'scripts/ci/hia_current_execution_scope_v48.json', 'scripts/ci/hia_exact_ci_graph_v42.py', 'scripts/ci/hia_exact_ci_inputs_v42.py', 'scripts/ci/join_generation_current_consumers_v48.py', 'scripts/ci/test_hia_exact_ci_graph_v42.py', 'tests/fuzz/fuzz_targets/authenticated_state.rs', 'tests/fuzz/fuzz_targets/canonical_wire.rs', 'tests/fuzz/fuzz_targets/work_certificate.rs'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V14 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V14 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V14 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V14 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V14 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V14 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":["service-settlement/native-budget-payment-report-v1"],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V14 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V14 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V14 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V14 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V14 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V14 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V14 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V14 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V14 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V14 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==len(after)==100 and [v["id"] for v in before]==[v["id"] for v in after],
              "V14 foundation roster differs")
    changes=[(x,y) for x,y in zip(before,after) if x!=y]
    a.require(len(changes)==1 and changes[0][0]["id"]=="service-settlement/native-budget-payment-report-v1",
              "V14 only existing payment-report evidence extension allowed")
    x,y=changes[0]
    a.require(set(x)==set(y) and all(x[k]==y[k] for k in x if k not in ("tests","scope")) and a.identity(x["scope"].encode())["sha256"]=='6c2e8ea6322b05dea4e422b21ee6cd5cb4357a2aa874261bce3a2187680e4f20' and a.identity(y["scope"].encode())["sha256"]=='1dcef90f8198b6ca1a62a53a24680f5f4dccb8cac547387a6f04d053e5b20c44' and y["tests"][:len(x["tests"])]==x["tests"] and len(y["tests"])>len(x["tests"]) and len(y["tests"])==len(set(y["tests"])),
              "V14 existing payment report source/scope authority changed")
    for n in y["tests"][len(x["tests"]):]:
        a.require(n.startswith("hia/qualification/") and n in expected_names,"V14 payment-report bounded evidence outside reviewed union")
        a.read_regular(root,n);witnesses.add(n)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V14 earlier PQ historical authority changed")
    a.require(len(before)==3868 and len(old["required_paths"])==3772 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths<=set(review["added"]),
      "V14 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V14 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V14 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3772 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V14 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V14 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V14 exact newly required PQ source differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual"},"V14 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V14 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V14 independently admitted source scope differs")
    return names
