"""Distinguish reviewed source, named interfaces and production eligibility."""
import json
from pathlib import Path
import pins

D = Path(__file__).resolve().parent
need = pins.need
NAMES = {"authorization":23, "capacity_and_invalid_input":2, "independent_end_to_end":3,
         "lifetime_budget":8, "migration_and_rollback":14, "proof_pq128":2,
         "quantum_mining_fork_choice":5}


def index(doc):
    need(doc["revision"] == pins.REV and doc["status"] == "HOLD", "scope")
    for k in ("coverage_complete","production_activation","whole_chain_pq_qualified"):
        need(doc[k] is False, k)
    need(doc["lifetime_bound"] is None, "no probability claim")
    gate = {k:set(v["source_paths"]) for k,v in doc["gates"].items()}
    need({k:len(v) for k,v in gate.items()} == NAMES, "gate files")
    for g in doc["gates"].values():
        need(g["status"] == "UNQUALIFIED" and len(set(g["source_paths"])) == len(g["source_paths"]),
             "gate")
    routes = {}
    for entry in doc["routes"]:
        paths = {p for key in pins.PATHS for p in entry[key]}
        need(entry["id"] not in routes and paths, "route")
        routes[entry["id"]] = paths
    left, right = set.union(*routes.values()), set.union(*gate.values())
    need((len(routes),len(left),len(right),len(left & right)) == (7,44,57,6), "path counts")
    need(left | right == set(doc["files"]), "source coverage")
    cells = {r:{g:sorted(paths & selected) for g,selected in gate.items() if paths & selected}
             for r,paths in routes.items()}
    return dict(routes=len(routes), gates=len(gate), paths=len(left | right), shared=sorted(left & right),
                intersections=cells, qualified=0, production=False, status="HOLD")


if __name__ == "__main__":
    print(json.dumps(index(json.loads((D/"pins.json").read_bytes())), sort_keys=True,indent=2))
