"""Verify independent Git identities, reader coverage and the historical host observation."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
HEAD = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
BASE = "660e56ddb933c9a30740599d86ea932d07dc6f5e"
MERGE = "cf7f6b3a06fd03241c783b6a2ed68f58606fcac8"
TREE = "61d589a3f3803d3a5d2cf4dde7c6987d912e8c51"
SUITES = {"host_budget_feasibility":8,"pq_provider_ci":9,"pq_authority_effect_register":21,
          "pq_chain_claim_guard":57,"authenticated_suite_count":19,"ci_source_integrity":43,
          "pq_current_source_successor_v10":21,"cpq1_parameter_observation":25,
          "growth_scale_observation":48,"required_native_test":9,"record_pq_native_command":9,
          "current_probability_joint":12}
FIRST = {"required_native_test":5,"pq_current_source_successor_v10":1,
         "current_probability_joint":1}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def read(file):
    return json.loads((HERE/file).read_bytes())


def identity(doc):
    need(all(doc[k] is False for k in ["hosted","production","private_acceptance"]), "scope")
    need((doc["entries"],doc["objects"]) == (42511,30053), "tree inventory")
    folders = doc["folders"]
    need(sum(g["paths"] for g in folders.values()) == 42511 and
         sum(g["bytes"] for g in folders.values()) == 4012499334, "tracked bytes")
    need(folders["evidence"]["paths"] == 36409 and folders["docs"]["paths"] == 490,
         "tree partitions")
    lanes = doc["lanes"]
    need(set(lanes) == {"head","prospective-merge"}, "lane set")
    for kind,lane in lanes.items():
        merge = kind == "prospective-merge"
        need(lane["before"] == lane["after"] == dict(
            kind=kind, candidate=HEAD, base=BASE if merge else None,
            prospective_merge=MERGE if merge else None, schema="trnm-ci-source-v1",
            tested_commit=MERGE if merge else HEAD, tested_tree=TREE, tracked_bytes=4012499334,
            tracked_entries=42511, tests_executed_by_identity_check=False,
            tracked_worktree_verified=True), "source receipts")
        need((lane["registry"]["passed"],lane["source"]["passed"]) == (19,43),"source controls")
    need(doc["end"] == lanes["head"]["before"], "final read")
    s = doc["structure"]
    need(s["tested_commit"] == HEAD and s["tested_tree"] == TREE and
         s["status"] == "PASS_STRUCTURAL_CURRENT_SOURCE_HOLD_NO_GO" and
         (s["committed_native_inventory_paths"],s["current_delta_entries"]) == (1687,18),"structure")
    for key in ("full_physical_worktree_verified","full_original_private_validator_executed",
                "historical_semantics_qualified","production_activation","whole_chain_pq_qualified",
                "cryptographic_acceptance","review_owner_authenticated_here"):
        need(s[key] is False,key)


def tests(index):
    need(set(index) == set(SUITES), "suite list")
    names = []
    for suite, count in SUITES.items():
        first,final = index[suite]["first"],index[suite]["final"]
        need(first["exit"] == FIRST.get(suite,0) and
             first["cases"] == (0 if suite == "required_native_test" else count), "first attempts")
        need(final["exit"] == 0 and final["passed"] == len(final["names"]) == count,
             "completed runs")
        need((final["command"] == first["command"]) == (suite != "required_native_test"),
             "selector change")
        names.extend(final["names"])
    need(len(set(names)) == len(names) == 281,"unique method identities")


def prior(h):
    need(h["source_ci_run"] == 42773664165 and h["source_commit"] ==
         "81f00ca62d9ce53483d56d2f2ec12fb871a0b3ae","historical input")
    need(h["all_original_phase_gates_met"] is False and h["production_qualified"] is False and
         len(h["rows"]) == 9 and h["original_runs"] == 3, "historical status")
    for i,r in enumerate(h["rows"]):
        need(r["run"] == 1+i//3 and r["phase"] == ("baseline","from-zero","late-product")[i%3]
             and r["original_phase_accepted"] is False and
             r["nominal_30s_quarter_core_cpu_ns"] == 7500000000, "historical phases")


def replay(source, doc, archived, rerun):
    def git(*cmd):
        return subprocess.check_output(["git",*cmd],cwd=source)
    current = git("rev-parse","HEAD").decode().strip()
    need(current in (HEAD,MERGE), "detached candidate or merge required")
    kind = "head" if current == HEAD else "prospective-merge"
    need(hashlib.sha256(git("ls-tree","-r","-l","-z","--full-tree","HEAD")).hexdigest() ==
         doc["git_tree_records_sha256"],"Git file inventory")
    def run(*cmd):
        return json.loads(subprocess.check_output([sys.executable,"-B",*cmd],cwd=source))
    args = ["scripts/ci/verify_ci_source.py","--kind",kind,"--expected-head",HEAD]
    if current == MERGE:
        args.extend(["--expected-base",BASE,"--expected-merge",MERGE])
    need(run(*args) == doc["lanes"][kind]["before"],"before")
    if current == HEAD:
        s = doc["structure"]
        out = run("scripts/ci/check_pq_current_source_successor_v10.py","--root",str(source),
                  "--expected-head",HEAD,"--expected-tree",TREE,
                  "--expected-manifest-sha256",s["manifest_sha256"],
                  "--expected-review-sha256",s["review_ledger_sha256"],
                  "--expected-current-delta-sha256",s["current_delta_sha256"],"--structure-only")
        need(out == s, "structure-only receipt")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/"historical.json"
            subprocess.run([sys.executable,"-B","scripts/ci/host_budget_feasibility.py","--source",
                    "evidence/pon-original-host-cost-20261110/host-phase-summary.json",
                    "--output",str(dest)],cwd=source,check=True,stdout=subprocess.PIPE)
            need(json.loads(dest.read_bytes()) == archived,"historical read")
    if rerun:
        index = read("test_index.json")
        selected = SUITES if current == HEAD else ["authenticated_suite_count","ci_source_integrity"]
        for suite in selected:
            wd = source/"scripts/ci" if suite == "required_native_test" else source
            selector = (["test_ci_execution.RequiredNativeTestTests"] if wd != source else
                        ["discover","-s","scripts/ci","-p","test_"+suite+".py","-v"])
            cmd = [sys.executable,"-B","-m","unittest"]
            if wd != source:
                cmd.append("-v")
            log = subprocess.check_output(cmd+selector,cwd=wd,stderr=subprocess.STDOUT,text=True)
            names = re.findall(r"^test_\w+ \(([\w.]+)\)",log,re.M)
            need(sorted(names) == index[suite]["final"]["names"] and
                 len(re.findall(r" \.\.\. ok$",log,re.M)) == SUITES[suite],suite)
    need(run(*args) == doc["lanes"][kind]["after"],"after")
    return kind


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--tests",action="store_true")
    a = p.parse_args()
    need(not a.tests or a.source is not None, "tests require source")
    doc = read("identity.json")
    h = read("historical.json")
    identity(doc)
    tests(read("test_index.json"))
    prior(h)
    mode = replay(a.source.resolve(),doc,h,a.tests) if a.source else "receipt-only"
    print(json.dumps(dict(mode=mode,indexed_methods=281,rerun_methods=(281 if mode=="head" else 62)
                          if a.tests else 0,tracked_entries=42511,hosted=False,
                          structure_only=True,qualification="HOLD_NO_GO",production=False)))
