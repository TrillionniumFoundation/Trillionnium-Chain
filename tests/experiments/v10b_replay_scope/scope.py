"""An offline, immutable two-tree source comparison for ordinary development replay."""
from collections import Counter
from functools import lru_cache
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import tomllib

MAIN = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
CANDIDATE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
CALLERS = "833581a2587cfe68cb418fd1cd5ae4d35623fc95"
SNAPSHOT = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORK = "trillionnium/"
CRATES = WORK+"crates/"
N = CRATES+"trnm-pon-node/"
M = CRATES+"trnm-mvcc-fee/"
D = CRATES+"trnm-data-availability/"
CELL = D+"src/cell/"
P = N+"src/store"
T = "tests/experiments/"
CFG = "config/pon/"
DEV = CFG+"devnet-v1.json"
LOCK = WORK+"Cargo.lock"
CARGO = WORK+"Cargo.toml"
FORMAL = "formal/pon-nakamoto-v1/"
VECTOR = FORMAL+"vectors/model-evolution-v5.json"
REPLAY = ("formal/throughput-v1/run_component_observations.py",
          "formal/throughput-v1/whole_block_cost_metrics.py", VECTOR,
          FORMAL+"contract_wire.py", FORMAL+"model_evolution_oracle.py",
          "evidence/pon-native-fullpath-20261108-a1a69c624/processes/candidate.pnp2")
SNAP_ROOTS = (CRATES,CARGO,LOCK,CFG,*REPLAY[2:5],T+"cell_dht_pinned_retrieval/fixture.py")
CALLER_FILES = (
    "two_node_replay/run.py", "two_node_replay/replay.rs", "m06_paired/paired_m06.py",
    "confirmation_native_schedule/run.py", "confirmation_work_windows/native.py",
    "confirmation_work_cost/native.py", "model_chain_replay/run.py",
    "cell_budget_recovery/build.py", "cell_service_payment/settle.py",
    "cell_renewal_native/renewal.py", "cell_v5_materialization/run.py",
    "cell_piece_scale/verify.py", "cell_piece_scale/scale.rs", "cell_piece_scale/records/receipt.json",
    "cell_bep52_window/run_window.py", "cell_bep52_processes/launcher.py",
    "paired_reader_recovery/owner.rs", "paired_receiver_barrier/observer.rs")
PARAMETERS = (DEV, CFG+"ledger-v1.json", "config/pon-nakamoto-v1.json",
              CFG+"model-evolution-v5.json", CFG+"grouped-security-work-metering-v1.json",
              CFG+"work-profile-v1.json", CFG+"performance-six-axis-v1.json",
              CFG+"local-resource-owner-v1.json", CFG+"continuity-v1.json",
              CFG+"qualified-task-lifecycle-v4.json", "rust-toolchain.toml", *REPLAY)
FILES = (P+".rs", P+"/native_authenticated.rs", P+"/native_authenticated/post_write_readback.rs",
         P+"/funding.rs", P+"/funding/tests.rs", P+"/storage_service/version.rs",
         P+"/storage_service/version_tests.rs", P+"/storage_service/tests.rs", P+"/mempool.rs",
         N+"src/consensus.rs", N+"src/mining.rs", N+"src/cell_native_v1.rs",
         M+"src/model_evolution_v5.rs", M+"tests/model_evolution_v5.rs", M+"src/pon_commitment.rs",
         M+"src/checkpoint_tile_material_v1.rs", M+"src/pon_executor.rs",
         M+"src/deterministic_parallel_v1.rs", M+"src/repeated_sender_tests.rs",
         N+"tests/native_demand_evidence.rs", N+"tests/release_finality_v2.rs",
         CELL+"store.rs", CELL+"bep52_peer/release.rs", CELL+"bep52_storage/peer.rs",
         CELL+"version_content.rs", CELL+"release_snapshot.rs", CELL+"pq/content.rs",
         N+"Cargo.toml", M+"Cargo.toml", D+"Cargo.toml", CARGO, LOCK)

# Named definitions only. The selector excludes unrelated local test functions
# of the same name and fails on ambiguous matches in the selected source.
FUNCTIONS = {
    P+".rs": "pub:open pub:open_with_authenticated_state pub:admit pub:active pub:read_active "
             "read_active_with_readback persist_admission_execution pub:packet pub:make "
             "pub:activate_observed pub:recover pub:confirmation pub:confirmations "
             "pub:confirmations_with_progress legacy_persisted_root_arithmetic",
    P+"/growth/confirmation.rs": "pub:growth_confirmations_with_progress",
    P+"/native_authenticated.rs": "publish_with_readback",
    P+"/native_authenticated/post_write_readback.rs": "save_publication_record",
    P+"/mempool.rs": "pub:pool_mining_batch pub:pool_validate_batch",
    P+"/storage_service/version.rs": "pub:retain_native_cell_version "
                                      "pub:repair_native_cell_version_member "
                                      "pub:retire_native_cell_version_member",
    P+"/funding.rs": "pub:native_funding_observation",
    N+"src/cell_native_v1.rs": "pub:cell_expected_from_owner pub:verify_cell_live "
                              "pub:prove_reference pub:verify_historical",
    P+"/task_operation_v2/reconciliation/cell_task_computation.rs":
        "pub:native_cell_task_expected_dev_v1 pub:observe_native_cell_task_computation_dev_v1",
    M+"src/pon_executor.rs": "execute_with_state_inputs account_conflict_hints",
    M+"src/deterministic_parallel_v1.rs": "pub:execute_parallel_block_v1",
    CELL+"store.rs": "pub:pack_file pub:pack_file_batched_16k_until put_chunk_batch_with_deadline "
                     "pub:verify_complete write_with_deadline",
    CELL+"pack_file_batch.rs": "pub:pack_file_batched_with_deadline",
    CELL+"adoption/store.rs": "pub:with_selected_commitment_guard pub:with_selected_manifest_guard",
    CELL+"release_snapshot.rs": "pub:verify_for_loader",
    CELL+"pq/content.rs": "pub:verify_cached_at_with_pins",
    CELL+"bep52_peer/release.rs": "pub:fetch_member pub:serve_member pub:verify_complete",
    CELL+"bep52_peer/release/parallel.rs": "pub:fetch_member_parallel",
    CELL+"bep52_peer/release/members.rs": "pub:fetch_members_scheduled",
    CELL+"bep52_storage/peer.rs": "pub:fetch_cell_bep52_storage_v2 "
                                "pub:fetch_cell_bep52_storage_windowed_v2",
    CELL+"bep52_storage/peer/parallel.rs":
        "pub:fetch_cell_bep52_storage_parallel_v1 pub:fetch_cell_bep52_storage_parallel_with_content_v2 "
        "pub:fetch_cell_bep52_storage_parallel_ready_batch_v1 "
        "pub:fetch_cell_bep52_storage_parallel_ready_quantum_v1 "
        "pub:fetch_cell_bep52_storage_parallel_ready_scheduled_v1 "
        "pub:fetch_cell_bep52_storage_parallel_ready_wait_v1",
}
TESTS = {
    "parser": [M+"src/checkpoint_tile_material_v1.rs"],
    "execution": [M+"src/repeated_sender_tests.rs",M+"src/pon_executor/account_conflict_tests.rs"],
    "confirmation": [P+"/confirmation_chainwork_tests.rs", P+"/growth/tests/confirmation.rs",
                     N+"tests/native_demand_evidence.rs", N+"tests/release_finality_v2.rs"],
    "persistence": [N+"src/native_account_query_tests.rs", N+"src/native_authenticated_tests.rs",
                    N+"tests/public_v3_from_zero/phase_cost.rs", P+"/native_authenticated/post_write_readback/tests.rs",
                    N+"src/ingress/history_admission_attribution_tests.rs",
                    N+"src/ingress/history_import/attribution/admission/tests.rs"],
    "model": [N+"tests/model_source_composition_v6.rs",
              N+"tests/model_source_composition_v6/two_generations.rs"],
    "task": [N+"tests/cell_native_v1.rs", N+"tests/native_task_operation_v2.rs",
             P+"/task_operation_v2/reconciliation/cell_task_computation/tests.rs",
             N+"tests/native_task_operation_v2/learning_contract.rs",
             N+"tests/hepta_cell_head_fresh_current.rs"],
    "funding": [P+"/storage_service/version_tests.rs",P+"/funding/tests.rs"],
    "packing": [D+"tests/store_pack_batched_16k_fresh.rs", CELL+"pack_file_batch_tests.rs",
                CELL+"pack_file_batch_owner_tests.rs"],
    "loader": [CELL+"version_content/tests.rs", CELL+"adoption/tests/selected_manifest.rs"],
    "delivery": [CELL+"bep52_storage/peer/tests/window.rs",
                 D+"examples/parallel_throughput_observer/fresh_current_tests.rs",
                 CELL+"bep52_peer/release/tests/parallel.rs",
                 CELL+"bep52_peer/release/tests/member_schedule_positive.rs",
                 CELL+"bep52_storage/peer/tests/ready_batch_positive.rs",
                 CELL+"bep52_storage/peer/tests/window/scheduled_positive.rs",
                 CELL+"bep52_storage/peer/tests/window/service_quantum_positive.rs"],
}


def require(ok, why):
    if not ok:
        raise ValueError(why)


def git(root, *args):
    env = {**os.environ, "GIT_NO_LAZY_FETCH":"1", "GIT_OPTIONAL_LOCKS":"0",
           "GIT_ALLOW_PROTOCOL":"", "GIT_TERMINAL_PROMPT":"0"}
    return subprocess.check_output(["git","--no-replace-objects","-C",str(root),*args],env=env)


class Tree:
    def __init__(self, repo, rev, roots):
        self.repo = repo
        data = git(repo,"ls-tree","-r","-z",rev,"--",*roots)
        self.digest = sha256(data).hexdigest()
        self.files = {}
        for record in data.split(b"\0"):
            if not record:
                continue
            head, p = record.decode().split("\t",1)
            mode,kind,obj = head.split()
            require(kind == "blob" and mode in ("100644","100755"), p)
            self.files[p] = (mode,obj)

    @lru_cache(maxsize=None)
    def read(self, p):
        return git(self.repo,"cat-file","blob",self.files[p][1]).decode()


def status(a,b):
    if a is None:
        require(b is not None, "neither tree")
        return "added"
    return "removed" if b is None else "same" if a == b else "edited"


def counts(a,b):
    result = Counter(status(a.get(p), b.get(p)) for p in set(a)|set(b))
    return [result[k] for k in ("same","edited","added","removed")]


def section(lines, i):
    indent = lines[i][:len(lines[i])-len(lines[i].lstrip())]
    for j in range(i+1,len(lines)):
        if lines[j] == indent+"}":
            block = "\n".join(lines[i:j+1])
            require("{" in block and not lines[i].endswith("}"), "unsupported function form")
            return block, [i+1,j+1]
    raise ValueError(lines[i])


def definition(tree,p,label):
    if p not in tree.files:
        return None,None
    prefix = "pub " if label.startswith("pub:") else r"(?:pub(?:\([^)]*\))? )?"
    match = re.compile(r"^ *"+prefix+r"fn "+re.escape(label.split(":")[-1])+r"(?=[<(])")
    lines = tree.read(p).splitlines()
    places = [i for i,s in enumerate(lines) if match.match(s)]
    require(len(places)<=1, "ambiguous "+p+" "+label)
    return section(lines,places[0]) if places else (None,None)


def functions(a,b):
    out = {}
    for p,defs in FUNCTIONS.items():
        group = {}
        for label in defs.split():
            x, left = definition(a,p,label)
            y, right = definition(b,p,label)
            result = status(x,y)
            require(y is not None, p+" "+label)
            if result == "edited":
                result = ("body" if x.split("{",1)[0] == y.split("{",1)[0] else "header")
            group[label.split(":")[-1]] = [result,left,right]
        out[p] = group
    return out


def declarations(tree,p):
    if p not in tree.files:
        return {}
    lines = tree.read(p).splitlines()
    result = {}
    for i,line in enumerate(lines):
        if line.strip() != "#[test]":
            continue
        j = i+1
        while lines[j].strip().startswith(("#[","//")) or not lines[j].strip():
            j += 1
        hit = re.match(r"^\s*fn (\w+)\(",lines[j])
        require(hit and hit[1] not in result,p+" marker at "+str(i+1))
        body,_ = section(lines,j)
        result[hit[1]] = "\n".join(lines[i:j])+"\n"+body
    return result


def tests(a,b):
    groups = {}
    for key,paths in TESTS.items():
        detail = {}
        edits = {}
        for p in paths:
            left, right = declarations(a,p), declarations(b,p)
            require(left or right,p)
            detail[p] = counts(left,right)
            changed = sorted(k for k in left.keys()&right.keys() if left[k]!=right[k])
            if changed:
                edits[p] = changed
        groups[key] = dict(total=list(map(sum,zip(*detail.values()))),files=detail,edited=edits)
    return groups


def roots_by_crate(a,b):
    def group(p):
        return p.split("/")[2] if p.startswith(CRATES) else p.split("/")[0]
    def sub(t,k):
        return {p:v for p,v in t.files.items() if group(p) == k}
    return {k:counts(sub(a,k),sub(b,k)) for k in sorted({group(p) for p in a.files|b.files})}


def build_delta(a,b):
    def versions(tree):
        packages = tomllib.loads(tree.read(LOCK))["package"]
        return {p["name"]+"@"+p["version"]:p for p in packages}
    left, right = versions(a), versions(b)
    x,y = set(left),set(right)
    profiles = [tomllib.loads(t.read(CARGO))["profile"]["test"]["package"] for t in (a,b)]
    features = {}
    for p in (N,M,D):
        first,last = [tomllib.loads(t.read(p+"Cargo.toml"))["features"] for t in (a,b)]
        features[p.split("/")[-2]] = dict(same_defaults=first["default"]==last["default"],
                                           defaults=last["default"],added=sorted(last.keys()-first.keys()))
    return dict(packages=[len(x),len(y)],departed=sorted(x-y),entered=sorted(y-x),
                metadata_edits=sorted(k for k in x&y if left[k]!=right[k]),
                test_profiles={k:v for k,v in profiles[1].items() if v!=profiles[0].get(k)},
                features=features)


def snapshot(root, candidate):
    src = Tree(root,SNAPSHOT,SNAP_ROOTS)
    covered = {p:v for p,v in src.files.items() if not p.startswith(T)}
    target = {p:candidate.files[p] for p in covered if p in candidate.files}
    return dict(id=SNAPSHOT, files=len(src.files), original=src.digest,
                experiment_helpers=len(src.files)-len(covered), project_inputs=counts(covered,target))


def caller_scope(root, a,b):
    harness = Tree(root,CALLERS,tuple(T+x for x in CALLER_FILES))
    require(len(harness.files)==len(CALLER_FILES), "caller manifest")
    groups = {
        "confirmation_native_schedule/run.py":[CARGO,LOCK,DEV,P+".rs",N+"src/consensus.rs"],
        "model_chain_replay/run.py":[CARGO,LOCK,DEV,P+".rs",N+"src/consensus.rs",VECTOR,
                                     M+"src/model_evolution_v5.rs",M+"tests/model_evolution_v5.rs"],
        "cell_budget_recovery/build.py":[LOCK,P+"/storage_service/version.rs",
                                        P+"/storage_service/version_tests.rs",P+"/storage_service/tests.rs"],
        "cell_service_payment/settle.py":[P+"/funding/tests.rs"]}
    mismatches = {}
    for script,keys in groups.items():
        code = harness.read(T+script)
        for key in keys:
            if key==VECTOR:
                # Avoid materializing a potentially absent historical vector blob.
                require(a.files[key] == b.files[key] and key in code, key)
            else:
                require(sha256(a.read(key).encode()).hexdigest() in code, "pin absent "+key)
        mismatches[script]=[p for p in keys if a.files[p] != b.files[p]]
    return dict(id=CALLERS, files={p:v[1] for p,v in harness.files.items()},
                selected_pin_changes=mismatches,cell_snapshot=snapshot(root,b))


def observed_limits(b):
    def unique(p, needle):
        found = [i for i,s in enumerate(b.read(p).splitlines(),1) if needle in s]
        require(len(found)==1,p+" "+needle)
        return [p,found[0],needle]
    pack = CELL+"pack_file_batch.rs"
    m06 = M+"src/pon_executor.rs"
    main = P+".rs"
    t = CELL+"bep52_storage/peer/"
    return [
        unique(main,'ensure((1..=256).contains(&queries.len()), "CONFIRMATION_LIMIT")'),
        unique(main,'let threshold = consensus::required_work(*target)?.mul_small(multiplier)?'),
        unique(m06,'require([1, 2, 4, 8].contains(&workers), "WORKERS")'),
        unique(m06,'metrics.workers_spawned = count'),
        unique(m06,'for (index, result) in predicted.into_iter().enumerate()'),
        unique(CELL+"store.rs","const MAX_CHUNK_COMMIT_BATCH: usize = 8;"),
        unique(CELL+"manifest.rs","const MAX_CHUNK_BYTES: u32 = 4 * 1024 * 1024;"),
        unique(pack,"while batch.len() < MAX_CHUNK_COMMIT_BATCH && total < metadata.len()"),
        unique(pack,"self.put_chunk_batch_with_deadline(&received, Some(deadline))?"),
        unique(pack,"self.put_manifest_with_deadline(manifest.id(), &manifest.encode(), Some(deadline))?"),
        unique(t+"parallel.rs","const MAX_CELL_BEP52_PARALLEL_PEERS_V1: usize = 8;"),
        unique(t+"window.rs","const MAX_CELL_BEP52_REQUEST_WINDOW_V1: usize = 64;"),
        unique(P+"/task_operation_v2/reconciliation/cell_task_computation.rs",
               '"final_use_granted":false,"atomic_external_final_use":false,'),
        unique(main,"let (executed, rejection_scope) = self.execute_derived_core_with_rejection("),
        unique(main,"let result = bound.execute_with_control(request()"),
        unique(M+"src/pon_commitment.rs","let output = pon_executor::execute_with_commitment_and_control(")]


def source_map(root, other):
    roots = (WORK, "config","rust-toolchain.toml",*REPLAY)
    a,b = Tree(root,MAIN,roots),Tree(other,CANDIDATE,roots)
    require(not Tree(other,CANDIDATE,(T,)).files,"candidate carries callers")
    require(all(a.files[p]==b.files[p] for p in PARAMETERS), "parameter or reference changed")
    dev = json.loads(b.read(DEV))
    keys = ("schema","max_transactions","max_block_bytes","target_spacing_seconds",
            "retarget_interval","retarget_factor","confirmation_depth","confirmation_work_multiplier")
    api = functions(a,b)
    groups = roots_by_crate(a,b)
    return dict(source=[MAIN,CANDIDATE], manifest_sha256=[a.digest,b.digest],
                paths=counts(a.files,b.files),by_area=groups,build=build_delta(a,b),
                parameters={k:dev[k] for k in keys},identical={p:b.files[p][1] for p in PARAMETERS},
                blobs={p:[a.files[p][1],b.files[p][1]] for p in FILES},
                function_counts=dict(Counter(v[0] for group in api.values() for v in group.values())),
                functions=api,tests=tests(a,b),callers=caller_scope(root,a,b),limits=observed_limits(b))


def render(obj):
    return (json.dumps(obj,indent=1,sort_keys=True)+"\n").encode()


if __name__ == "__main__":
    import argparse
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--base",type=Path,default=ROOT)
    cli.add_argument("--candidate",type=Path,required=True)
    cli.add_argument("--print",action="store_true",dest="show")
    args=cli.parse_args()
    raw=render(source_map(args.base,args.candidate))
    if args.show:
        print(raw.decode(),end="")
    else:
        require(raw==(HERE/"results.json").read_bytes(),"recount differs")
        print("MATCH", MAIN, CANDIDATE, sha256(raw).hexdigest())
