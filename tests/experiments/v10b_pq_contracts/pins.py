"""Reproduce the two original HOLD records against the pinned V10b source."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REV = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
GUARDS = ("pq_authority_effect_register.py","pq_chain_claim_guard.py")
PATHS = ("authentication_sources","entry_sources","negative_test_sources",
         "profile_sources","state_or_effect_sources")


def need(condition, label):
    if not condition:
        raise ValueError(label)


def read(root):
    def git(*cmd):
        return subprocess.check_output(["git",*cmd], text=True, cwd=root).strip()
    need(git("rev-parse","HEAD") == REV and not git("status","--porcelain"), "revision")
    subprocess.run(["bash","scripts/project-preflight.sh","--audit"],cwd=root,
                   check=True,stdout=sys.stderr)
    rows = []
    for file in GUARDS:
        check = root / "scripts/ci" / file
        record = json.loads(subprocess.check_output([sys.executable,"-B",str(check)],cwd=root))
        for key in ("status","whole_chain_pq_qualified","production_activation"):
            need(record[key] == "HOLD" if key == "status" else record[key] is False, key)
        rows.append(record)
    routes, claims = rows
    need(routes["source_consistency"] == "PASS" and routes["coverage_complete"] is False and
         routes["curated_routes_checked"] == 7 and routes["native_tests_executed"] is False, "routes")
    for key in ("call_graph_proved","runtime_reachability_proved","provenance_authenticated"):
        need(routes[key] is False, key)
    gates = claims["gates"]
    need(len(gates) == 7 and all(v["status"] == "UNQUALIFIED" for v in gates.values()), "gates")
    need(claims["lifetime_budget"]["actual_lifetime_failure_bound"] is None and
         claims["pq_128_qualified"] is False, "no lifetime assertion")
    paths = set(routes["source_files_sha256"])
    paths.update(s for gate in gates.values() for s in gate["source_paths"])
    need(len(paths) == 95, "denominator")
    index = {}
    for line in git("ls-tree","-r","HEAD","--",*sorted(paths)).splitlines():
        fields, name = line.split("\t",1)
        mode,kind,oid = fields.split()
        need(mode in ("100644","100755") and kind == "blob", "kind")
        data = (root / name).read_bytes()
        need(git("hash-object","--no-filters",name) == oid, "Git identity")
        index[name] = [oid,sha256(data).hexdigest()]
    need(set(index) == paths and not git("status","--porcelain"), "coverage")
    for name, digest in routes["source_files_sha256"].items():
        need(index[name][1] == digest, "effect lock")
    return dict(revision=REV, files=index, routes=routes["routes"], gates=gates,
                readers={s:sha256((root/"scripts/ci"/s).read_bytes()).hexdigest() for s in GUARDS},
                outputs=[sha256(json.dumps(v,sort_keys=True,separators=(",",":")).encode()).hexdigest()
                         for v in rows], lifetime_bound=None, production_activation=False,
                status="HOLD", coverage_complete=False, whole_chain_pq_qualified=False)


if __name__ == "__main__":
    print(json.dumps(read(Path(sys.argv[1]).resolve()),sort_keys=True,indent=2))
