"""Local public inputs and disjoint fitting and evaluation interfaces."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
CANDIDATE = "7f00287d4b0a1a6af9bc55d33b002afc1de5556c"
ORIGIN = "9fedf7ecbbe07177069c030592b4e03dcffebb81"
DESIGN = "70406e0e71383c4fc231eaeb8256c994a1d62072990fe2cd54156c4bcb658179"
FORMAL = "formal/pon-nakamoto-v1"
EVIDENCE = "evidence/pon-native-node-v1/model-current"
TREES = {"model":"fe98174a05dd807088942ae626eb149a3a504e84",
         "cycles":"73256b0d2bdf438a25cb396031302d438f320b55"}
NAMES = ("model","cycle-1","cycle-2","cycle-3")
PINS = {
    "evaluation":"64abdc175b20a446421371380e244f401f658662a55e925f4bfb76c956f87842",
    "evaluation_bundle":"69468989c22369f812a866fde48ed4c8dd16f15306620a222527d4e645f5699f",
    "model_contract":"e09bc14470c4115803fbb831700078f9b050d5c36d3b19693565e5047d5531bd",
    "experiments/model_loop":"aba522de7344ca3440f94ff5c2a06f28586e74516abb17b3a24addfecb1e4dcb",
    "experiments/learning_cycles":"29c9d4412e70329e00bffe76b76c01dce78cb280f719a185d46d2f360847124a",
    "ledger":"129e64be6e26a97f0bfbbc698fee573c6d5b8fea2ef361e9e7ab2fe0ddd0333e",
    "strict_signature":"73bc57699d1104d568130d565a090a555bfb13e9c70748cc77a84f3594e2a49e",
    "contract_wire":"cbe45d72ad20ed5683d50dceaa97b93bc74cdafced7d0896386edf9cbe9f98f6",
}


def check(ok,reason):
    if not ok:
        raise ValueError(reason)


def compact(x):
    return (json.dumps(x,sort_keys=True,separators=(",",":"),allow_nan=False)+"\n").encode()


def digest(raw):
    return sha256(raw).hexdigest()


def default_repo():
    if (HERE.parents[2]/FORMAL).is_dir():
        return HERE.parents[2]
    return HERE.parents[1]/"Chain"


class Corpus:
    """Only train, calibration and parent are accessible through the fitting reader."""
    def __init__(self, repo):
        self.repo = repo
        self.cache = {}
        check(digest((HERE/"DESIGN.md").read_bytes())==DESIGN,"fixed design")
        for name,stamp in PINS.items():
            check(digest((repo/FORMAL/(name+".py")).read_bytes())==stamp,"source "+name)
        for part,stamp in TREES.items():
            check(self.git("rev-parse","HEAD:"+EVIDENCE+"/"+part).decode().strip()==stamp,
                  "archive "+part)
        sys.path.insert(0,str(repo/FORMAL))

    def git(self,*arguments):
        env = dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="", GIT_OPTIONAL_LOCKS="0")
        return subprocess.check_output(["git","-C",str(self.repo),*arguments],env=env)

    def _read(self,part,name):
        key = part+"/"+name+".json"
        if key not in self.cache:
            self.cache[key] = self.git("cat-file","blob",TREES[part]+":"+name+".json")
        return self.cache[key]

    def rows(self,trial,tag):
        check(trial in NAMES and tag in ("train","calibration"),"fit partitions only")
        raw = self._read("model",tag) if trial=="model" else self._read("cycles",trial+"/"+tag)
        return json.loads(raw)

    def parent(self,trial):
        import evaluation_bundle as e
        from model_contract import load_model_bytes
        check(trial in NAMES,"fixed trial")
        if trial=="model":
            from ledger import FAMILY
            zeros = [[0]*257 for _ in range(3)]
            model = dict(schema="hepta-source-owner-linear-256-v1",family=FAMILY.hex(),
                         feature="signed-token-hash-256-clipped8-plus-bias-v1",classes=["M00","M04","M10"],
                         source=ORIGIN,scale=1024,base=json.loads(self._read("model","base")),
                         router=zeros,deltas=[zeros,zeros,zeros])
        else:
            model = json.loads(self._read("cycles","bootstrap"))
        check(model["source"]==ORIGIN and not any(x for r in model["router"] for x in r)
              and not any(x for d in model["deltas"] for r in d for x in r),"base only")
        return load_model_bytes(e.canonical(model))

    def inventory(self):
        return {name:digest(value) for name,value in self.cache.items()}
