"""Exact V11 source review, registry, and research-only PQ current authority."""
from hia.platform.node_initialization_successor_v3 import admission as a
from . import baseline as b, retained_roles, new_roles
from hia.platform.node_initialization_successor_v9 import current_role_admission as roles

PREFIX="hia/platform/node_initialization_successor_v11/"
SCOPE=PREFIX+"scope.json"
SCOPE_SCHEMA="trnm.node-initialization.machine-consumer-scope.v11"
REVIEW_SCHEMA="trnm.node-initialization.successor-review.v11"
PQ="config/pon/pq-cross-branch-corpus-v1.json"
REGISTRY="config/hia-migration-additions-v2.json"
PLAN="docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md"
TRANSITION="current_source_transition_20261224_v11"
OLD=".github/workflows/hia-current-cargo-graph-v52.yml"
ARCHIVE="hia/qualification/current-cargo-graph-v52/historical-workflow.yml"
NEW_WORKFLOW=".github/workflows/hia-current-cargo-graph-v53.yml"
PQ_EXISTING_NEW="trillionnium/crates/trnm-data-availability/build.rs"
HISTORICAL_PREFIXES=tuple("hia/platform/node_initialization_successor_v%d/"%i for i in range(1,11))
HELD_W1_REPORT="evidence/pon-w1-qrom-semantics-20261107/report.json"
NEW_FOUNDATION_IDS=('mempool/lane-configuration-projection-v1', 'service-settlement/native-budget-payment-report-v1')
CALLER_IDS=('bench/report', 'checkpoint/tile_quantize', 'types/request-status')
PQ_ADDITIONS=('.github/workflows/hia-current-cargo-graph-v53.yml', 'config/pon/hia-current-cargo-graph-v53.json', 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz', 'scripts/ci/hia_exact_ci_graph_v53.py', 'scripts/ci/test_hia_exact_ci_graph_v53.py')

# These three exact literal rosters are populated once the final reviewed
# current source and evidence freeze is approved. No wildcard admission.
ALLOWED_MODIFIED=frozenset(('config/hia-migration-additions-v2.json', 'config/pon/pq-cross-branch-corpus-v1.json', 'docs/development/TRNM_AI_NATIVE_BLOCKCHAIN_DEVELOPMENT_PLAN.md', 'hia/platform/bench_profile_report_v1/build_static.py', 'hia/src/bench/format_fixed.hepta', 'scripts/ci/check_pq_research_integration.py', 'trillionnium/crates/trnm-bench/build.rs', 'trillionnium/crates/trnm-bench/native/profile_report_selfhost.hex', 'trillionnium/crates/trnm-service-settlement/src/native_budget/evidence.rs', 'trillionnium/crates/trnm-service-settlement/src/native_budget/tests.rs'))
ALLOWED_ADDED=frozenset(('.github/workflows/hia-current-cargo-graph-v53.yml', 'config/pon/hia-current-cargo-graph-v53.json', 'hia/platform/node_initialization_successor_v11/README.md', 'hia/platform/node_initialization_successor_v11/admission.py', 'hia/platform/node_initialization_successor_v11/baseline.py', 'hia/platform/node_initialization_successor_v11/new_roles.py', 'hia/platform/node_initialization_successor_v11/rebind.py', 'hia/platform/node_initialization_successor_v11/retained_roles.py', 'hia/platform/node_initialization_successor_v11/scope.json', 'hia/qualification/current-cargo-graph-v52/historical-workflow.yml', 'hia/qualification/current-cargo-graph-v53/normalized-graphs.json.gz', 'hia/qualification/current-cargo-graph-v53/observation.json', 'hia/qualification/m12-development-payment-report-consumer-v1-20261224/observation.json', 'hia/qualification/m17-fixed4-fast-scalar-v11-dot/observation.json', 'hia/tests/rust_m12_development_payment_projection_v1_reference.rs', 'hia/tests/test_bench_fixed4_fast_scalar_current_v1.py', 'hia/tests/test_m12_development_payment_projection_v1.py', 'hia/tests/test_node_initialization_successor_v11.py', 'scripts/ci/hia_exact_ci_graph_v53.py', 'scripts/ci/test_hia_exact_ci_graph_v53.py'))
ALLOWED_ADMITTED=frozenset(('hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/README.md', 'hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/artifacts.tar.xz', 'hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/observation.json', 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/README.md', 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/artifacts.tar.xz', 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/observation.json', 'hia/qualification/m05-lane-configuration-projection-current-20261224-dot/observation.json', 'hia/qualification/m12-native-budget-payment-report-current-v1-20261224/observation.json', 'hia/src/checkpoint/tile_quantize.hepta', 'hia/src/mempool/lane_configuration_projection.hepta', 'hia/src/mempool/lane_configuration_projection.md', 'hia/src/service_settlement/payment_report_v1.hepta', 'hia/tests/rust_checkpoint_tile_quantize_reference.rs', 'hia/tests/rust_native_budget_payment_report_v1_reference.rs', 'hia/tests/test_checkpoint_tile_quantize.py', 'hia/tests/test_mempool_lane_configuration_projection.py', 'hia/tests/test_native_budget_payment_report_v1.py'))

def validate_review(scope_raw,scope_sha,review_raw,review_sha):
    a.require(a.identity(scope_raw)["sha256"]==scope_sha and a.identity(review_raw)["sha256"]==review_sha,
              "V11 exact review or scope identity differs")
    scope=a.json_exact(scope_raw);review=a.json_exact(review_raw)
    a.require(scope["schema"]==SCOPE_SCHEMA and scope["parent"]==b.PARENT and scope["tree"]==b.TREE
         and review["schema"]==REVIEW_SCHEMA and review["base_commit"]==b.PARENT and review["scope_sha256"]==scope_sha,
         "V11 exact actual predecessor differs")
    a.require(set(review)=={"schema","base_commit","scope_sha256","modified","added","admitted","relocated"},"unknown V11 review field")
    for mode,allowed in (("modified",ALLOWED_MODIFIED),("added",ALLOWED_ADDED),("admitted",ALLOWED_ADMITTED)):
        a.require(type(review[mode]) is dict and list(review[mode])==scope["paths"][mode]
                  and set(review[mode])==allowed,"V11 exact reviewed source roster differs "+mode)
        for n,row in review[mode].items():
            a.safe_path(n)
            a.require(n not in a.GENERATED and n not in (OLD,HELD_W1_REPORT)
                      and not n.startswith(HISTORICAL_PREFIXES+("hia/qualification/node-init-successor-rebind-",)),
                      "historical/generated/held source path not reviewable")
            if mode=="modified":
                a.require(set(row)=={"before","after"} and row["before"]!=row["after"],"V11 exact before/current identities required")
                a.pin(row["before"]);a.pin(row["after"])
            else:a.pin(row)
    a.require(not (set(review["modified"])&set(review["added"]) or set(review["admitted"])&(set(review["modified"])|set(review["added"]))),
              "reviewed role overlap")
    a.require(set(review["relocated"])=={OLD} and review["relocated"][OLD]["destination"]==ARCHIVE
       and set(review["relocated"][OLD])=={"destination","identity","git_mode","git_blob"}
       and review["relocated"][OLD]["git_mode"]=="100644"
       and review["relocated"][OLD]["identity"]==review["added"][ARCHIVE]
       and scope["relocation"]==review["relocated"],"V11 exact V50 workflow relocation differs")
    a.require(scope["registry_transition"]=={"append_existing_ids":[],"new_foundation_ids":list(NEW_FOUNDATION_IDS),"caller_extension_ids":list(CALLER_IDS)}
            and scope["pq_required_additions"]==list(PQ_ADDITIONS),
              "V11 exact registry/PQ reviewed source roles differ")
    a.require(scope["current_role_holds"]==["WORKER_SELECTED_OWNER_AND_CLI_SERDE157","PQ_FULL_PHYSICAL_CORPUS_SPARSE_AND_ARCHIVAL_INPUTS","ORDINARY_NODE_CURRENT_FULL_RUNTIME"],
              "V11 unresolved current qualification scope was erased")
    return scope,review

def expected_map(old,review):
    a.require(old[OLD]==review["relocated"][OLD]["identity"],"V11 exact old workflow source differs")
    result=dict(old);del result[OLD]
    for n,row in review["modified"].items():
        if n in result:a.require(result[n]==row["before"],"V11 reviewed old source identity differs "+n)
        result[n]=row["after"]
    for mode in ("added","admitted"):
        for n,row in review[mode].items():
            a.require(n not in result,"V11 new source already in predecessor "+n)
            result[n]=row
    a.require(not set(result)&a.GENERATED and HELD_W1_REPORT not in result,"V11 generated cycle or held report entered current Node source")
    return result

def validate_registry(root,old_raw,new_raw,expected_names,reg):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw)
    a.require(set(old)==set(new) and all(old[k]==new[k] for k in old if k not in ("native_foundations","caller_extensions")),
              "V11 unrelated registry authority changed")
    x,y=old["caller_extensions"],new["caller_extensions"]
    a.require(set(x)<=set(y) and {n for n in y if n not in x or x[n]!=y[n]}==set(CALLER_IDS),
              "V11 exact caller extension roles differ")
    witnesses=set()
    for n in CALLER_IDS:
        before=x.get(n,[]);after=y[n]
        a.require(type(after) is list and after[:len(before)]==before and len(after)>len(before) and len(after)==len(set(after)),
                  "V11 caller witnesses not append-only")
        for name in after[len(before):]:
            a.require(name.startswith("hia/") and name in expected_names,"V11 new caller witness outside reviewed source union")
            a.read_regular(root,name);witnesses.add(name)
    before,after=old["native_foundations"],new["native_foundations"]
    a.require(len(before)==94 and len(after)==96 and after[:94]==before and tuple(row["id"] for row in after[94:])==NEW_FOUNDATION_IDS,
              "V11 existing foundations changed or new exact foundation IDs differ")
    sources={n for x in before for n in x["sources"]}
    for row in after[94:]:
        a.require(set(row)==set(before[-1]) and row["node_integration_complete"] is False and row["retirement_accepted"] is False and row["scope"] and row["tests"] and len(row["tests"])==len(set(row["tests"])),"V11 new standalone bounded foundation differs")
        for name in row["sources"]:
            a.require(name not in sources and name.endswith(".hepta") and name.startswith("hia/") and name in expected_names,"V11 foundation source duplicate/outside reviewed union")
            sources.add(name);a.read_regular(root,name);witnesses.add(name)
        for name in row["tests"]:
            a.require(name.startswith("hia/") and name in expected_names,"V11 foundation witness outside reviewed union")
            a.read_regular(root,name);witnesses.add(name)
    return witnesses

def validate_pq(old_raw,new_raw,review,capture,additions):
    old=a.json_exact(old_raw);new=a.json_exact(new_raw);before=old["pinned_blobs"];after=new["pinned_blobs"];newpaths=set(additions)
    a.require(TRANSITION not in old and set(new)==set(old)|{TRANSITION}
              and all(old[k]==new[k] for k in old if k not in ("pinned_blobs","required_paths")),
              "V11 earlier PQ historical authority changed")
    a.require(len(before)==3855 and len(old["required_paths"])==3759 and not set(before)&newpaths
      and OLD in before and ARCHIVE not in before and set(after)==(set(before)-{OLD})|{ARCHIVE}|newpaths
      and new["required_paths"]==[ARCHIVE if n==OLD else n for n in old["required_paths"]]+additions
      and newpaths<=set(review["added"]),
      "V11 exact old/current PQ path relocation/additions differ")
    changed={n for n in before if n!=OLD and before[n]!=after[n]}
    a.require(changed==set(before)&set(review["modified"]) and changed,"V11 exact prior modified PQ pins differ")
    rec=new[TRANSITION];row=review["relocated"][OLD]
    a.require(rec["exact_required_path_relocation"]=={"source":OLD,"destination":ARCHIVE,
      "previous":{**row["identity"],"git_blob":before[OLD]},"current":a.full_identity(capture[ARCHIVE][0]),
      "old_active_route_removed":True,"new_active_route":NEW_WORKFLOW,"previous_required_position":old["required_paths"].index(OLD)}
      and after[ARCHIVE]==before[OLD] and rec["exact_required_path_relocation"]["previous"]==rec["exact_required_path_relocation"]["current"],
      "V11 exact historical workflow relocation differs")
    a.require(rec["schema"]=="trnm-pq-reviewed-current-source-transition-v3" and rec["previous_source_commit"]==b.PARENT
      and rec["previous_corpus"]==a.full_identity(old_raw) and rec["unchanged_pinned_blob_count"]==len(before)-len(changed)-1
      and rec["previous_required_path_count"]==3759 and rec["required_path_count"]==len(new["required_paths"])
      and rec["required_path_additions"]==additions and set(rec["current_pinned_blob_changes"])==changed
      and set(rec["added_pinned_blobs"])==newpaths and all(rec[k] is False for k in
         ("prior_source_records_are_current_acceptance","cryptographic_acceptance","production_activation","whole_chain_native_qualification")),
      "V11 exact research-only transition record differs")
    for n in changed:
        row=rec["current_pinned_blob_changes"][n]
        a.require(row["previous"]=={**review["modified"][n]["before"],"git_blob":before[n]}
           and row["current"]==a.full_identity(capture[n][0]) and row["current"]["git_blob"]==after[n],
           "V11 exact prior/current PQ source identity differs")
    for n in newpaths:
        raw=capture[n][0];current=a.full_identity(raw)
        pin=review["added"][n]
        a.require(pin==a.identity(raw) and rec["added_pinned_blobs"][n]==current and current["git_blob"]==after[n],
                  "V11 exact newly required PQ source differs")
    return len(changed),len(newpaths)

def verify_machine_sources(root,history,scope,proof,expected,review,dynamic):
    a.require(set(dynamic)=={"prior_actual","m17_r1"},"V11 exact independent role locator roster differs")
    names=retained_roles.verify(root,proof,expected,scope,review,dynamic["prior_actual"])
    names.update(new_roles.verify(root,proof,scope,expected,review,dynamic["m17_r1"]))
    for n in scope["additional_witness_paths"]:
        a.require(n in expected and a.identity(a.read_regular(root,n)[0])==expected[n],"V11 exact reviewed new witness identity differs")
        names.add(n)
    a.require(names<=set(expected),"V11 independently admitted source scope differs")
    return names
