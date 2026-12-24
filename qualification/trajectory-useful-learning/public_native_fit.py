"""Frozen public snippet model and owner-fixture preparation, with no deployment authority."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FORMAL = ROOT/"formal/pon-nakamoto-v1"
sys.path.insert(0,str(FORMAL))
from contract_wire import H,canonical,u64,unique
from model_contract import CLASSES,DIM,load_model_bytes,infer


SOURCE = "8089632b9307882fdade69e20d951bcdcf6d3d15"
FIXTURE = "trillionnium/crates/trnm-pon-node/tests/data/cell_native_v1_oracle.json"
FIXTURE_SHA = "adbae626bb6d7ca0581ce31ea4438e2abe8c2dd711a2d6cc8da140cdd87ca438"
PROFILE = "pon-cell-stateful-native-int257-v1"
FEATURE = "signed-token-hash-256-clipped8-plus-bias-v1"


def require(condition,message):
    if not condition:
        raise ValueError(message)


def git(path,source=SOURCE):
    return subprocess.check_output(["git","-C",ROOT,"show",source+":"+path],timeout=30)


def limited(path,maximum):
    with path.open("rb") as src:
        raw = src.read(maximum+1)
    require(0<len(raw)<=maximum,"size")
    return raw


def identity(raw):
    return sha256(raw).hexdigest()


def fixture():
    raw = git(FIXTURE)
    require(identity(raw)==FIXTURE_SHA and git(FIXTURE,"HEAD")==raw,"changed reference fixture")
    [case] = [x for x in json.loads(raw,object_pairs_hook=unique)["cases"]
              if x["name"]=="masked_sampling_training"]
    return case["admission"]


def native_id(model):
    return H(PROFILE+"/model",canonical(model)).hex()


def represent(raw,expected):
    model = load_model_bytes(raw,expected)
    require(model["source"]==SOURCE and model["feature"]==FEATURE and
            model["classes"]==["M00","M04","M10"] and model["scale"]==1024,
            "unrecognized public training profile")
    selected = {k:deepcopy(model[k]) for k in ("base","router","deltas")}
    native = dict(schema=PROFILE+"/model",**selected)
    require(canonical({**model,**selected})==raw,"lossy handoff")
    return model,native


def recover(path):
    """The original loop retained hashed features. Recover just its selected public input."""
    require(path.startswith("trillionnium/crates/trnm-") and "/src/" in path and
            path.endswith(".rs") and ".." not in path,"invalid public source path")
    text = git(path).decode("utf8").replace("\r\n","\n").replace("\r","\n")
    text = re.sub(r"(?m)^\s*//.*$","",text)
    starts = [m.start() for m in re.finditer(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?(?:async\s+)?fn\s+[A-Za-z_]\w*",text)]
    starts = starts or [0]
    records = {}
    for i,start in enumerate(starts):
        snippet = text[start:starts[i+1] if i+1<len(starts) else len(text)][:4096]
        if len(snippet)<80:
            continue
        value = re.sub(r"\s+"," ",snippet).strip().encode()
        task = H("source-task",SOURCE.encode(),path.encode(),u64(start)).hex()
        records[task] = value
    return records


def choose(rows):
    from experiments.model_loop import features
    files = {}
    picked = []
    counts = []
    inventory = json.loads(git("config/portability-inventory-v1.json"))
    owners = {x["path"]+"/src/":x["module"] for x in inventory["packages"]}
    for label in range(3):
        copies = 0
        candidates = sorted((row for row in rows if row["label"]==label),key=lambda r:r["id"])
        for row in candidates:
            path = row["file"]
            require([owner for prefix,owner in owners.items() if path.startswith(prefix)]==[CLASSES[label]]
                    and row["split"]=="consumer","different source owner or partition")
            if path not in files:
                files[path] = recover(path)
            content = files[path][row["id"]]
            require(identity(content)==row["source_content_sha256"],"snippet hash")
            if not content.isascii():
                continue
            require(0<len(content)<=4096 and features(content.decode())==row["x"],"feature discrepancy")
            picked.append((row,content))
            copies+=1
            if copies==4:
                break
        counts.append(copies)
    require(picked and len({r["id"] for r,b in picked})==len(picked),"missing or repeated task")
    return picked,counts


def admission(base,model,items):
    request = deepcopy(base)
    require(native_id(request["model"])==request["before"]["model_artifact"]
            and request["schema"]==PROFILE+"/owner-admission"
            and request["allowed_use"]=="bounded-replay","wrong development input")
    count = len(items)
    require(1<=count<=request["before"]["remaining_steps"],"outside fixture step budget")
    request["inputs"] = [dict(id=r["id"],origin=r["file"],content_hex=data.hex(),label=r["label"])
                         for r,data in items]
    request["model"] = deepcopy(model)
    request["before"].update(model_artifact=native_id(model),memory=[0,0,0],optimizer=None)
    request["policy"].update(feature_mask=[True]*DIM,expert_mask=[[True]*3 for _ in items],
                             allowed_actions=["emit"],sampler="argmax-lowest",abstain_margin=0,
                             tool_names=[None]*3,training=None)
    request["request_id"] = H("public-development-replay-v1",canonical(request)).hex()
    return request


def expected(model,items):
    """Integer reference. Memory changes only after computing that row's logits."""
    memory = [0]*3
    rows = []
    for item,_ in items:
        features = item["x"]
        def dot(v):
            return sum(x*y for x,y in zip(v,features,strict=True))
        route = max(range(3),key=lambda k:dot(model["router"][k]))
        logits = [dot(model["base"][c])+dot(model["deltas"][route][c])+memory[c] for c in range(3)]
        decision = max(range(3),key=logits.__getitem__)
        rows.append((route,logits,decision))
        memory = [(3*m+8192*((v>0)-(v<0)))//4 for m,v in zip(memory,logits,strict=True)]
    if len(items)==1:
        require([rows[0][2]]==infer(model,[items[0][0]["x"]]),"stateless public reference")
    return rows,memory
