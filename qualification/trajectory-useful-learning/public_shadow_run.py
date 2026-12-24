"""Recheck all selected Q24 scores with a separate offline process. Write aggregates only."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import public_attribution as old
import public_consumer as previous
import public_shadow_controls as controls
import public_shadow_wire as wire
from public_shadow_wire import DOMAINS, HEADS, HERE, ROLES, require


PLAN = "e75739089d75ef0b8539477c06484c84a6461c86"
PROTOCOL = "d91a05792a27708ebf6a57511ad940fa21234ffac91d7b3b8757c5d5030564c1"
HEAD = "1c1f81c3dcf8e9839b1f45223272304816dc4e3625e46e68ba491f01f959a4e7"
FREEZE = "ec5b241dd7014e63ede94402e15501a33eb94ef732fc3599317bbd9d1891785d"
ROUNDS = 5
REF = previous.read
digest = previous.audit.cpu.digest


def load(source, trial, build):
    require(digest(HERE/"public_shadow_protocol.md") == PROTOCOL, "protocol drift")
    previous.validate(source, build, previous.FIXED_TREE)
    head_src = "codex-rs/hepta-neuron/src/cell_head.rs"
    raw = previous.git_bytes(source.resolve().parents[1], previous.FIXED_TREE, head_src)
    require(sha256(raw).hexdigest() == HEAD, "head definition changed")
    sys.path.insert(0, str(source.resolve()))
    import prefix
    require(Path(prefix.__file__).resolve().parent == source.resolve() and prefix.DOMAINS == DOMAINS,
            "wrong projection")
    # The upstream fit summary includes a floating-point diagnostic residual.
    # Only its already pinned original representation is accepted.
    frozen = json.loads((source/"freeze.json").read_bytes(), object_pairs_hook=REF.panel_io._unique,
                        parse_constant=REF.panel_io._refuse)
    weights = REF.panel_io.load_json(trial/"weights.json")
    panel = REF.panel_io.load_json(trial/"panel.json")
    require(prefix.root(frozen) == FREEZE and prefix.root(weights) == frozen["weights"]
            and panel["models"] == frozen["models"], "changed historical model")
    old.historical_panel(panel)
    return frozen, weights, panel


def native(domain, build, temp, steps, weights, frozen):
    """Get raw head logits and model digests independently of the shadow protocol."""
    import moments
    import prefix
    from route_study import packet

    contract = moments.contract(domain)
    logits = {}
    for key, matrix in weights.items():
        request = dict(encoder=contract["encoder_digest"], rows=matrix,
                       features=[[x * prefix.Q for x in step.x] for step in steps])
        result = moments.native(build/"replay", request)
        require(result["head"] == frozen["audit"][domain]["heads"][key]["head"], "wrong head")
        require(len(result["logits"]) == len(steps), "incomplete native scores")
        logits[key] = result["logits"]
    routes = {}
    for role, keys in zip(ROLES, HEADS, strict=True):
        model = dict(gates=[[0, 0]] if len(keys) == 2 else [], weights=[weights[key] for key in keys])
        request = packet(domain, model, steps)
        path = temp/(role+".journal")
        result = subprocess.run([build/"native_route", path], input=prefix.encoded(request),
                                capture_output=True, timeout=120)
        require(result.returncode == 0 and not result.stderr, "upstream route rejected")
        routes[role] = json.loads(result.stdout)["results"]
        require(path.stat().st_size == 32*len(steps) and len(routes[role]) == len(steps), "route count")
    return logits, routes


def compare(domain, role, rows, native_scores, decisions, steps, labels):
    keys = HEADS[ROLES.index(role)]
    counts = dict(rows=0, logits=0, edge_disagreements=0, score_disagreements=0, abstentions=0,
                  action_disagreements=0, panel_disagreements=0)
    pos = defaultdict(int)
    edges = [0]*len(keys)
    for (edge, winner, scores), (selected, target), step in zip(rows, decisions, steps, strict=True):
        expected = step.x[0] if len(keys) == 2 else 0
        edges[expected] += 1
        actual = native_scores[keys[expected]][counts["rows"]]
        require(len(scores) == len(actual) == 15+DOMAINS.index(domain), "width")
        counts["rows"] += 1
        counts["logits"] += len(scores)
        counts["edge_disagreements"] += int(edge != expected or selected != "edge-"+str(expected))
        counts["score_disagreements"] += sum(a != b for a, b in zip(scores, actual, strict=True))
        counts["abstentions"] += int(winner == 255)
        counts["action_disagreements"] += int(winner != target)
        source, i = step.source, pos[step.source]
        require(labels[source]["target"][i] == step.y, "panel order")
        counts["panel_disagreements"] += int(winner != labels[source][role][i])
        pos[source] += 1
    require(dict(pos) == {k: len(v[role]) for k, v in labels.items()}, "group coverage")
    return dict(**counts, tasks=len(pos), selected_head_rows=edges)


def domain_run(domain, archive, build, exe, frozen, weights, panel):
    import prefix
    from moments import contract
    d = DOMAINS.index(domain)
    tasks, steps = prefix.rows(archive, domain, "o4", False)
    labels = {g["source"]: g for g in panel["groups"] if g["stratum"] == ("gain", "retain")[d]}
    require(len(steps) == (649, 1881)[d] and len(labels) == (17, 38)[d]
            and set(prefix.split(tasks)[1]) == set(labels), "coverage")
    features = [step.x for step in steps]

    def make(role, revision, **flags):
        return wire.package(domain, role, revision, frozen["models"], weights,
                            prefix.ACTIONS[domain], contract(domain), **flags)

    results = {}
    with TemporaryDirectory() as td:
        temp = Path(td)
        logits, routes = native(domain, build, temp, steps, weights, frozen)
        for role in ROLES:
            state = make(role, 1)
            root = temp/role
            wire.initialize(root, state)
            query = wire.request(state, features)
            elapsed = []
            first = None
            for _ in range(ROUNDS):
                body, ns = wire.process(exe, root, query)
                elapsed.append(ns)
                if first is None:
                    first = body
                require(first == body, "unstable cold startup")
            rows = wire.decode(first, domain, len(steps))
            result = compare(domain, role, rows, logits, routes[role], steps, labels)
            results[role] = dict(**result, elapsed_ns=elapsed, snapshot_bytes=len(state),
                                 request_bytes=len(query), response_bytes=len(first)+len(wire.READY),
                                 all_five_outputs_identical=True)
    return dict(roles=results, controls=controls.exercise(exe, domain, make, features[0]))


def run(source, archive, trial, build, exe):
    frozen, weights, panel = load(source, trial, build)
    report = REF.scope("offline_shadow_only")
    report.update(schema="trajectory-useful-learning/q24-shadow-v1", plan=PLAN, protocol_sha256=PROTOCOL,
                  upstream=previous.FIXED, tree=previous.FIXED_TREE, head_source=HEAD, freeze=FREEZE,
                  old_pins=REF.PINS, native_bins=REF.BINS, executable=digest(exe),
                  sources={name: digest(HERE/name) for name in (
                      "public_shadow_score.rs", "public_shadow_wire.py",
                      "public_shadow_controls.py", "public_shadow_run.py")},
                  historical_decision="Aborted", fresh_groups=0, new_attempts=0, additional_alpha_ppm=0,
                  production_node_compatible=False, tool_calls=0, real_users=0, deployment=False,
                  scores_only=True, independent_controller=False, timed_cold_processes=6*ROUNDS)
    report["domains"] = {d: domain_run(d, archive, build, exe, frozen, weights[d], panel) for d in DOMAINS}
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "trial", "build", "exe"):
        parser.add_argument(name, type=Path)
    print(json.dumps(run(**vars(parser.parse_args())), sort_keys=True, indent=2))
