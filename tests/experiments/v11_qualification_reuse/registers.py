"""Static correspondence of the public source registers. No qualification reader runs here."""
import argparse
from collections import Counter
from itertools import combinations
from pathlib import Path
from git_inputs import HERE, OLD, NEW, TREES, Repository, Source, digest, need, packed, parse, same, tsv, unique


P = "config/pon/"
C = "scripts/ci/"
F = "formal/pon-nakamoto-v1/"
J = P+"joint-consensus-qualification-v1.json"
NOW = P+"current-fixed-probability-joint-source-continuation-20261226.json"
SUP = P+"current-fixed-probability-joint-support-continuation-v2-20261226.json"
BASE = F+"fixed_probability_contract_v1.json"
DEV = P+"devnet-v1.json"
AUTH = P+"pq-authority-effects-v1.json"
TRANSITION = P+"post-quantum-transition-v1.json"
CORPUS = P+"pq-cross-branch-corpus-v1.json"
LIFE = P+"pq128-source-correspondence-current-v2.json"
LOCK = P+"pq128-source-lock-v1.json"
BUDGET = P+"pq128-lifetime-budget-v1.json"
R = C+"pq_authority_effect_register.py"
G = C+"pq_chain_claim_guard.py"
L = C+"pq_lifetime_current_v2.py"
H = C+"pq_lifetime_budget.py"
Q = F+"joint_consensus_qualification.py"
A = C+"check_current_probability_joint.py"
MAIN = "config/consensus-mainline.json"
M10 = P+"pq-current-source-successor-v10.json"
M11 = P+"pq-current-source-successor-v11.json"
D10 = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V10.json"
D11 = "docs/security/PQ_CURRENT_SOURCE_SUCCESSOR_REVIEW_V11.json"
NODE = "trillionnium/crates/trnm-pon-node/"
REQ = NODE+"src/ingress/public_v3/request_observation.rs"
SNAP = NODE+"src/ingress/public_v3/request_observation_snapshot_tests.rs"
EXAMPLE = NODE+"examples/support/distributed_source_inventory.rs"
AUX = {R, G, L, H, AUTH, TRANSITION, CORPUS, LOCK, LIFE, BUDGET, C+"pq_source_reader.py",
       C+"test_pq_chain_claim_guard.py", C+"test_pq_authority_effect_register.py", J, NOW,
       SUP, Q, A, BASE, DEV, MAIN, C+"test_current_probability_joint.py", C+"bounded_process_current.py",
       "PROJECT_BOUNDARY.json", "docs/protocol/pon-nakamoto-v1/details/JOINT_CONSENSUS_QUALIFICATION_V1.md"}
PRIOR = {"pins.json": "35050564d5219d0dd00ccd0063a53e1d95fea3c05ecbd35883214f2b3ebacc89",
         "scope.json": "0141993f4e0bd84c9ff52c789bf388b901749b01c32839f5e32a170adf112a7a"}


def original():
    rows = {}
    for name, sha in PRIOR.items():
        data = (HERE.parent/"v10b_pq_contracts"/name).read_bytes()
        need(digest(data) == sha, name)
        rows[name] = parse(data)
    pins = rows["pins.json"]
    need(pins["revision"] == OLD and pins["status"] == "HOLD" and
         pins["lifetime_bound"] is None, "previous decision")
    need(all(pins[k] is False for k in ("whole_chain_pq_qualified", "coverage_complete",
                                       "production_activation")), "previous status")
    return pins, rows["scope.json"]


def categories(repo, pins, prior_scope, sets):
    auth = repo.document(AUTH)
    effect = Source(repo.old(R))
    guard = Source(repo.old(G), {"LIFETIME_BUDGET": Source(repo.old(H)).read("DEFAULT_MANIFEST"),
                                 "LIFETIME_SOURCE_LOCK": Source(repo.old(H)).read("DEFAULT_SOURCE_LOCK"),
                                 "LIFETIME_CURRENT_MAP": Source(repo.old(L)).read("DEFAULT_MAP")})
    for name in (R, G):
        need(digest(repo.old(name)) == pins["readers"][Path(name).name], "same reader")
    common = ["status", "whole_chain_pq_qualified", "production_activation"]
    declarations = effect.result_fields(common+["source_consistency", "coverage_complete", "call_graph_proved",
                                      "runtime_reachability_proved", "provenance_authenticated",
                                      "native_tests_executed"])
    claim = guard.result_fields(common+["pq_128_qualified"])
    need(declarations["source_consistency"] == "PASS", "declared consistency on successful return")
    for item in [declarations, claim]:
        need(item["status"] == "HOLD" and all(v is False for k, v in item.items()
                                             if k not in ("source_consistency", "status")), "declaration")
    for key in ["coverage_complete", "production_activation", "whole_chain_pq_qualified"]:
        need(auth[key] is False, key)
    fields = effect.read("SOURCE_FIELDS")
    routes = effect.read("ROUTES")
    same(sorted(auth["routes"], key=lambda x: x["id"]), pins["routes"], "exact recorded routes")
    route_paths = {}
    for entry in pins["routes"]:
        name = entry["id"]
        declared = dict(routes[name], id=name)
        for key in fields:
            need(sorted(entry[key]) == sorted(set(declared[key])) and
                 len(entry[key]) == len(set(entry[key])), "route paths "+name)
            declared[key] = entry[key]
        same(entry, declared, "route descriptors")
        route_paths[name] = set().union(*(entry[k] for k in fields))
    gate_paths = guard.read("GATES")
    same({k: dict(source_paths=v, status="UNQUALIFIED") for k, v in gate_paths.items()},
         pins["gates"], "declared gate membership")
    sets["routes"] = set().union(*route_paths.values())
    sets["gates"] = set().union(*gate_paths.values())
    common_paths = sets["routes"] & sets["gates"]
    intersections = {name: {k: sorted(s.intersection(v)) for k, v in gate_paths.items()
                            if s.intersection(v)} for name, s in route_paths.items()}
    same(prior_scope, dict(routes=len(routes), gates=len(gate_paths), intersections=intersections,
                          paths=len(sets["routes"] | sets["gates"]), shared=sorted(common_paths),
                          qualified=0, production=False, status="HOLD"), "original projection")
    need(sets["routes"] == set(auth["source_files_sha256"]) and
         set(pins["files"]) == sets["routes"] | sets["gates"], "prior coverage")
    lock = dict(source_revision=auth["source_revision"], files=auth["source_files_sha256"])
    need(auth["source_revision"] == effect.read("SOURCE_REVISION") and
         digest(packed(lock)) == effect.read("REVIEWED_SOURCE_LOCK_SHA256"), "effect identity")
    return dict(route_success_fields=declarations, guard_success_fields=claim, status="HOLD",
                authority_anchor=auth["source_revision"], source_fields=fields,
                routes={k: len(v) for k, v in route_paths.items()},
                gates={k: [len(v), pins["gates"][k]["status"]] for k, v in gate_paths.items()},
                gate_route_shared=sorted(common_paths), recorded_v10b_outputs=pins["outputs"])


def lifetime(repo, sets):
    life, lock = repo.document(LIFE), repo.document(LOCK)
    reader = Source(repo.old(L))
    frozen = life["frozen_model"]
    need(life["status"] == "HOLD" and digest(repo.old(LIFE)) == reader.read("EXPECTED_MAP_SHA256")
         and lock["source_revision"] == frozen["source_revision"] == reader.read("FROZEN_REVISION"),
         "correspondence identity")
    for k, p in [("manifest", BUDGET), ("source_lock", LOCK)]:
        need(frozen[k+"_path"] == p and frozen[k+"_sha256"] == digest(repo.old(p)), k)
    current = life["current_source_files_sha256"]
    sets["lifetime"] = set(current)
    need(set(lock["files"]) == set(current) == set(reader.read("EXPECTED_PATHS")) and
         digest(packed(current)) == life["current_source_snapshot_sha256"] ==
         reader.read("EXPECTED_CURRENT_FILES_SHA256"), "current correspondence")
    same(life["qualification"], reader.read("QUALIFICATION"), "correspondence status")
    need(life["qualification"]["actual_lifetime_failure_bound"] is None and
         all(v is False for k,v in life["qualification"].items() if k != "actual_lifetime_failure_bound"),
         "unset bound")
    return dict(status=life["status"], frozen_revision=frozen["source_revision"],
                current_vs_frozen_changed=sorted(k for k,v in current.items() if v != lock["files"][k]),
                qualification=life["qualification"])


def joint(repo, sets):
    spec, now, support = map(repo.document, (J, NOW, SUP))
    reader, continuation = Source(repo.old(Q)), Source(repo.old(A))
    for src, label in [(NOW, "CONTINUATION_SHA256"), (SUP, "SUPPORT_CONTINUATION_SHA256")]:
        need(continuation.read(label) == digest(repo.old(src)), label)
    for d in (now, support):
        need(d["qualification"] == "HOLD_NO_GO" and d["current_native_execution_performed"] is False
             and d["current_security_probability_calibrated"] is False and
             d["production_activation"] is False, "continuation boundary")
    need(spec["qualification"] == "HOLD_NO_GO" and spec["production_activation"] is False and
         spec["security_probability_calibrated"] is False and spec["actual_lifetime_failure_bound"] is None,
         "historical boundary")
    need(spec["reviewed_native_source_commit"] == reader.read("REVIEWED_NATIVE_COMMIT") and
         digest(repo.old(J)) == now["prior_joint_manifest_sha256"] and
         digest(repo.old(BASE)) == now["prior_fixed_contract_sha256"] and
         digest(repo.old(NOW)) == support["prior_continuation_sha256"], "linked registers")
    old = spec["source_sha256"]
    current = now["current_joint_source_sha256"]
    need(set(old) == set(current) == set(reader.read("SOURCE_PATHS")) and
         digest(packed(old)) == now["historical_joint_map_sha256"] ==
         reader.read("REVIEWED_SOURCE_MAP_SHA256"), "joint source roster")
    sets["joint"] = set(current)
    fixed = repo.document(BASE)["source_sha256"]
    sets["fixed"] = set(fixed)
    same(fixed, {k: old[k] for k in fixed}, "historical subset")
    same(now["current_fixed_source_sha256"], {k: current[k] for k in fixed}, "current subset")
    advances = now["source_advancements"]
    need(set(advances) == {k for k in current if current[k] != old[k]}, "old-to-current transition")
    for name, record in advances.items():
        need(digest(repo.blob(record["historical_blob"])) == old[name] == record["historical_sha256"]
             and current[name] == record["current_sha256"], "historical object "+name)
    sets["support"] = set(now["historical_support_sha256"])
    additions = support["historical_support_advancements"]
    need(set(additions) == {F+"bounded_process.py"}, "support continuation")
    for path, entry in additions.items():
        for path2, role in ((path, "historical"), (entry["current_path"], "current")):
            need(digest(repo.old(path2)) == entry[role+"_sha256"] and
                 repo.seen[OLD+":"+path2][0] == entry[role+"_blob"], role)
    dev = repo.document(DEV)
    same({k: dev[k] for k in reader.read("PARAMETERS")}, spec["parameters"], "installed dev values")
    for category in ["parameters", "native_semantics", "properties"]:
        same(spec[category], reader.read(category.upper()), category)
    unknown = {group: {k: None for k in names} for group, names in reader.read("UNKNOWN_PARAMETERS").items()}
    same(spec["unknown_parameters"], unknown, "joint environment")
    obligations = reader.read("OBLIGATIONS")
    same(spec["obligations"], {k: {"status":"open", "contract":path, "required":text}
                               for k, (path, text) in obligations.items()}, "joint declarations")
    sets["contracts"] = {path for path,text in obligations.values()}
    need(sets["contracts"] <= sets["support"], "contract coverage")
    need(sum(map(len,unknown.values())) == 18 and len(obligations) == 13, "joint counts")
    params = {k:v for k,v in spec["parameters"].items() if not k.endswith("_hex")}
    need(dev["not_mainnet"] is True and dev["max_transactions"] == 256, "development setting")
    return dict(qualification=spec["qualification"], source_binding_scope=spec["source_binding_scope"],
                reviewed_native_source_commit=spec["reviewed_native_source_commit"],
                security_probability_calibrated=spec["security_probability_calibrated"],
                current_native_execution_performed=now["current_native_execution_performed"],
                production_activation=spec["production_activation"],
                actual_lifetime_failure_bound=spec["actual_lifetime_failure_bound"],
                unknown_parameters=unknown, properties=spec["properties"], settings_subset=params,
                obligations={k: {name: row[name] for name in ("status","contract")}
                             for k,row in spec["obligations"].items()},
                current_map=digest(packed(current)), historical_map=digest(packed(old)),
                historical_to_current=advances, support_continuation=additions)

def references(repo):
    transition, corpus, main = map(repo.document, (TRANSITION, CORPUS, MAIN))
    need(transition["status"] == "research-only-no-activation" and
         transition["changes_existing_consensus"] is False and transition["production_activation"] is False
         and transition["allow_classical_fallback"] is False, "transition status")
    labels = [x.split()[0] for x in transition["mandatory_unclosed_gates"]]
    need(labels == ["M%02d"%i for i in range(18)], "transition roster")
    profile = {k: {i:v for i,v in transition[k].items() if i in ("standard","algorithm") or type(v) is bool}
               for k in ("reference_signature", "reference_key_exchange", "existing_devnet_limits",
                         "candidate_limits_for_analysis_only", "conformance")}
    status = corpus["assertions"]
    need(sorted(status) == Source(repo.old(G)).read("REQUIRED_ASSERTIONS")
         and all(v is False for v in status.values()), "corpus assertions")
    release = {k:v for k,v in main.items() if type(v) is bool or v is None}
    need(release["active_consensus_implementation"] is None and
         all(v is False for k,v in release.items() if k != "active_consensus_implementation"),
         "mainline status")
    return dict(transition=transition["status"], declaration=profile, transition_unclosed=labels,
                corpus=corpus["status"], assertions=status, consensus_mainline=release)


def unchanged(repo, pins, groups):
    groups["context"] = AUX
    names = sorted(set.union(*groups.values()))
    inventory = repo.inventory(OLD, names)
    need(repo.inventory(NEW, names) == inventory, "different selected path, mode or blob")
    repo.fetch(oid for mode,oid in inventory.values())
    hashes = {k: digest(repo.blob(oid)) for k,(mode,oid) in inventory.items()}
    for k,(oid,sha) in pins["files"].items():
        need(inventory[k][1] == oid and hashes[k] == sha, "V10b source "+k)
    for file, key in [(AUTH, "source_files_sha256"), (NOW, "current_joint_source_sha256"),
                      (NOW, "historical_support_sha256"), (LIFE, "current_source_files_sha256")]:
        for k,sha in repo.document(file)[key].items():
            need(hashes[k] == sha, "listed bytes "+k)
    return inventory, hashes


def observers(repo):
    # Boundaries identify the changed source region. They are not a Rust parser.
    marker = b"#[cfg(test)]\nmod tests {\n"
    suffix = b'#[cfg(test)]\n#[path = "request_observation_snapshot_tests.rs"]\nmod snapshot_lock_tests;\n'
    starts = []
    bodies = []
    for rev in (OLD, NEW):
        content = repo.blob(rev+":"+REQ)
        need(content.count(marker) == 1 and content.endswith(suffix), "test markers")
        prefix, rest = content.split(marker)
        starts.append(prefix)
        bodies.append(rest.removesuffix(suffix))
    need(starts[0] == starts[1] and bodies[0] != bodies[1], "only bracketed portion changed")
    return dict(same_prefix_lines=starts[0].count(b"\n"), prefix_sha256=digest(starts[0]),
                snapshot_test_parent=REQ, separate_test_file=SNAP, example_inventory=EXAMPLE)


def successor(repo, inventory):
    previous = repo.document(M10)
    new = repo.document(M11, NEW)
    transition = new["previous_v10"]
    need(transition["commit"] == OLD and transition["tree"] == TREES[OLD], "predecessor")
    for k,p in [("manifest", M10), ("review", D10)]:
        need(digest(repo.old(p)) == transition[k+"_sha256"] and
             repo.seen[OLD+":"+p][0] == transition[k+"_blob"], "prior identity")
    same(previous["provider_contract"], new["provider_contract"], "provider identity")
    same(previous["qualification"], new["qualification"], "successor qualification")
    need(all(v is False for v in new["qualification"].values()) and
         previous["status"] == new["status"] == "research-only-hold-no-go", "successor status")
    def indexed(spec):
        return unique([(name, (kind, row)) for kind in ("source_advancements", "new_coverage_paths")
                       for name, row in spec[kind].items()])
    left, right = indexed(previous), indexed(new)
    added = right.keys() - left.keys()
    updated = {k for k in left.keys() & right.keys() if left[k] != right[k]}
    need(set(left) <= set(right) and len(left) == transition["exact_entry_count"], "delta context")
    for k in inventory.keys() & right.keys():
        need(k in left and left[k] == right[k] and right[k][1]["new_blob"] == inventory[k][1],
             "selected successor identity "+k)
    diff = repo.diff()
    actual = {row[0] for row in diff}
    need(actual == added | updated | {M11, D11} and not actual.intersection(inventory),
         "candidate delta split")
    for row in diff:
        k, action, _, before, _, after = row
        if k in left:
            need(left[k][1]["new_blob"] == before, "old endpoint")
        if k in right:
            need(right[k][1]["new_blob"] == after, "new endpoint")
        row.extend([left[k][0] if k in left else "-", right[k][0] if k in right else "-",
                    "added-row" if k in added else "updated-row" if k in updated else "register"])
    info = dict(v10_entries=len(left), v11_entries=len(right), preserved=len(left)-len(updated),
                updated=len(updated), added=len(added), physical=dict(Counter(row[1] for row in diff)),
                new_status=new["status"], flags=new["qualification"],
                previous_reviewed_source=previous["reviewed_source_commit"],
                candidate_reviewed_source=new["reviewed_source_commit"],
                candidate_reviewed_tree=new["reviewed_source_tree"],
                unchanged_provider_fields={k:new["provider_contract"][k] for k in
                    ("current_provider","current_version","historical_provider",
                     "historical_provider_evidence_requalified","qualification_scope")})
    return info, diff, right


def assemble(repo):
    pins, prior_scope = original()
    groups = {}
    pq = categories(repo, pins, prior_scope, groups)
    link = lifetime(repo, groups)
    spec = joint(repo, groups)
    credits = references(repo)
    inventory, hashes = unchanged(repo, pins, groups)
    declarations, diff, broad = successor(repo, inventory)
    selected = sorted(inventory)
    labels = sorted(groups)
    files = []
    for path in selected:
        mode, oid = inventory[path]
        roles = ",".join(k for k in labels if path in groups[k])
        files.append([path, mode, oid, hashes[path], roles, broad[path][0] if path in broad else "-"])
    counts = {k:len(v) for k,v in groups.items()}
    counts["unique"] = len(files)
    counts["overlap"] = {k+"+"+v:len(groups[k] & groups[v]) for k,v in combinations(labels,2)}
    counts["in_successor"] = {k:len(v.intersection(broad)) for k,v in groups.items()}
    result = dict(trees=TREES, original_outputs=PRIOR, groups=counts, registers=pq,
                  joint=spec, lifetime=link, reference=credits, successor=declarations,
                  observation_region=observers(repo), native_trials_run_here=0, official_readers_run_here=0)
    return {"index.json": packed(result)+b"\n",
            "identical.tsv": tsv(["path","mode","both_blob","sha256","roles","successor_role"], files),
            "changed.tsv": tsv(["path","status","old_mode","v10b_blob","new_mode","v11_blob",
                                "old_role","new_role","row_change"], diff)}


if __name__ == "__main__":
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--repo", type=Path, required=True)
    cmd.add_argument("--out", type=Path)
    args = cmd.parse_args()
    data = assemble(Repository(args.repo))
    if args.out:
        args.out.mkdir()
    for name, body in data.items():
        if args.out:
            (args.out/name).write_bytes(body)
        else:
            need((HERE/"records"/name).read_bytes() == body, "reviewed record "+name)
    print("matched static declarations, continuation identities and both pinned Git trees")
