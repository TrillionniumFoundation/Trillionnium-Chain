"""Read pinned public Git objects and the installed development evaluators."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
FORMAL = "formal/pon-nakamoto-v1"
CANDIDATE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
BASE = "9e6ebea434ac58536067595ba0f315bf81e81d09"
CAMPAIGN = "evidence/pon-public-readiness-v1/attribution"
MODEL = "evidence/pon-native-node-v1/model-current/model"
TREES = {CAMPAIGN:"5dd9c215e356cc2f731f67ea0226580ae06cd24a",
         MODEL:"fe98174a05dd807088942ae626eb149a3a504e84"}
MANIFEST = "config/pon/joint-consensus-qualification-v1.json"
LOCK = "trillionnium/Cargo.lock"
LOCK_RESULTS = {
    "b07f0cb957b5a3264755ced33783bb615d0ec8f5db4f7680c33cd2ddecfd52dc": (CANDIDATE,2),
    "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e": (BASE,0),
}
PINS = {
    "work_utility":"59b25dc38d5a7a2d68eae2a5752f3005c31ab654a1662233b6df9fef1b0e3613",
    "model_attribution":"7a8674186337a135d0f47d19349868a85fd827754469ee345379f063e36bb41e",
    "evaluation":"64abdc175b20a446421371380e244f401f658662a55e925f4bfb76c956f87842",
    "evaluation_bundle":"69468989c22369f812a866fde48ed4c8dd16f15306620a222527d4e645f5699f",
    "model_contract":"e09bc14470c4115803fbb831700078f9b050d5c36d3b19693565e5047d5531bd",
    "experiments/model_attribution_campaign":"f702bcb35ff015a06e584b67c499eb64452b4e3996b64caeb19da2cf4feb0e48",
    "experiments/settle_model":"f2d19f53db4545e2cf841fcac2d85a30e4ead38ca0b64b15f01b172028af9621",
    "experiments/model_loop":"aba522de7344ca3440f94ff5c2a06f28586e74516abb17b3a24addfecb1e4dcb",
    "joint_consensus_qualification":"14c6a9eef9da884bed2d24d4b07980b5ce8146760c162ec1b9827287b735f4ec",
    "inference_receipt":"25eb9504d99f3e555c7d7adad8e7f6d5b2ad160b19b8576035d18b521c64bd76",
    "ledger":"129e64be6e26a97f0bfbbc698fee573c6d5b8fea2ef361e9e7ab2fe0ddd0333e",
    "strict_signature":"73bc57699d1104d568130d565a090a555bfb13e9c70748cc77a84f3594e2a49e",
    "contract_wire":"cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6",
}


def check(cond, msg):
    if not cond:
        raise ValueError(msg)


def compact(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def repository():
    parser = argparse.ArgumentParser()
    default = HERE.parents[2]
    if not (default / FORMAL).is_dir():
        default = HERE.parents[1] / "Chain"
    parser.add_argument("--repo", type=Path, default=default)
    return parser.parse_args().repo.resolve()


class Inputs:
    def __init__(self, repo):
        self.repo = repo
        for stem, pin in PINS.items():
            check(digest((repo/FORMAL/(stem+".py")).read_bytes()) == pin, "source " + stem)
        for folder, tree in TREES.items():
            check(self.git("rev-parse", "HEAD:"+folder).decode().strip()==tree, "archive "+folder)
        sys.path.insert(0,str(repo/FORMAL))
        self.files = {}

    def git(self,*command):
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
        return subprocess.check_output(["git","-C",str(self.repo), *command],env=env)

    def raw(self, folder, name):
        loc = folder+"/"+name+".json"
        if loc not in self.files:
            self.files[loc] = self.git("cat-file", "blob", TREES[folder]+":"+name+".json")
        return self.files[loc]

    def archive(self,name):
        return self.raw(CAMPAIGN,name)

    def data(self,name):
        return self.raw(MODEL,name)

    def read(self,name):
        return json.loads(self.archive(name))

    def catalog(self):
        return {k:digest(v) for k,v in sorted(self.files.items())}

    def scope(self):
        root = self.repo
        manifest = (root/MANIFEST).read_bytes()
        check(digest(manifest)=="433d1eae36ce71eb114cb92b4c7328581e78355fc5e7418aea481c30d815f146",
              "original qualification roster")
        registry = json.loads(manifest)
        unknowns = registry["unknown_parameters"]
        check(sum(map(len,unknowns.values()))==18 and all(v is None for group in unknowns.values()
              for v in group.values()),"open parameters")
        obligations = registry["obligations"]
        check(len(obligations)==13 and all(v["status"]=="open" for v in obligations.values()),
              "open obligations")
        check(registry["properties"]["business_liveness"]["derived_from_chain_growth"] is False and
              registry["qualification"]=="HOLD_NO_GO", "business scope")
        stamp = digest((root/LOCK).read_bytes())
        origin,code = LOCK_RESULTS[stamp]
        actual = subprocess.run([sys.executable,"-B",str(root/FORMAL/"joint_consensus_qualification.py"),
                                 "--check"], cwd=root, capture_output=True)
        check(actual.returncode==code and not actual.stderr, "original checker exit")
        report = json.loads(actual.stdout)
        check(report["qualification"]=="HOLD_NO_GO" and report["production_activation"] is False,
              "no qualification")
        if code == 2:
            check(report["contract_validation"]=="FAIL" and report["error"]==
                  "SOURCE_DIGEST_MISMATCH:"+LOCK, "original candidate refusal")
        else:
            check(report["contract_validation"]=="PASS" and report["source_files_checked"]==23 and
                  report["open_obligations"]==sorted(obligations) and report["unknown_parameters"]==unknowns,
                  "original baseline consistency")
        return dict(reference=origin, lock=stamp, result=report["contract_validation"], exit_code=code,
                    qualification=report["qualification"], error=report.get("error"),
                    parameters_in_manifest=18, obligations_in_manifest=13)


if __name__ == "__main__":
    sys.stdout.buffer.write(compact(Inputs(repository()).scope()))
