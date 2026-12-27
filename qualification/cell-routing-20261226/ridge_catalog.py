"""Offline reconstruction from pinned public literals. No producer module is imported."""
import ast
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations,permutations,product
import json
from math import lcm
from pathlib import Path
import re
import sys

PINS = {
    "open_tasks.py": "607414041694dac287769c3829adbdc7348b3e68cac14e979ddc64ec33d4ec90",
    "open_tasks.json": "043d92127977fa86fdf8e220a74d85fc168282c55bc3940d6ec75d4d2dda3e02",
    "circuit_inputs.json": "0a8d4a410d69bb57dd7b80c4de55084be07e47a2a5a742e2e132e408e655928c",
    "ridge_script.json": "86f526f59e60351a4d7de5345fea53d8003fb5105b56e063edb20981e191fdd3",
    "ridge_refine_script.json": "de40b4c2afdbb3c0df31aa29add7369ca215197a96b8380de131e04420886878",
    "ridge_sdk_script.json": "a57f39b0441fccda6d94dcd83cd0e78892a08610f0930cb5f11a21e34e7d4d2c",
    "ridge_sdk_resolved.json": "9c0ef64694a5551f29dc7e63a0d590e144b89f24d79478ac330c78aad618011c"
}
PANELS = ("original","earlier","fresh")
ACTIONS = "ABCD"


def check(condition,message):
    if not condition:
        raise ValueError(message)


def encode(x):
    return json.dumps(x,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False).encode()


def digest(x):
    return sha256(encode(x)).hexdigest()


def sources(root):
    out = {}
    for name,expected in PINS.items():
        p = root/name
        check(p.is_file() and not p.is_symlink(),"source")
        b = p.read_bytes()
        check(sha256(b).hexdigest()==expected,"pin "+name)
        if name=="open_tasks.py":
            tree = ast.parse(b)
            for node in tree.body:
                if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Name):
                    key = node.targets[0].id
                    if key in ("TRAIN","TEST"):
                        check(key not in out,"literal")
                        out[key] = ast.literal_eval(node.value)
        else:
            out[name] = json.loads(b)
    check(len(out["TRAIN"])==4 and len(out["TEST"])==3,"fixed designs")
    return out


def goal(ids):
    return "".join(sorted(ACTIONS[i] for i in ids))


def catalogs(spec):
    seed = []
    training = spec["TRAIN"]
    for name,pattern,phrases in [("train",p,v) for p,v in training]+list(spec["TEST"]):
        join = "、" if name=="zh" else " and "
        for size in range(1,3 if name=="train" else 5):
            for cols in combinations(range(4),size):
                for sequence in dict.fromkeys((cols,cols[::-1])):
                    seed.append((name,pattern.format(join.join(map(phrases.__getitem__,sequence))),goal(cols)))
    check(len(seed)==142 and digest(seed)==spec["open_tasks.json"]["cases"],"tasks")
    older = [(name,template.format(join.join(terms[i] for i in ids)),goal(ids))
             for name,template,join,terms in spec["circuit_inputs.json"]
             for count in range(1,5) for ids in permutations(range(4),count)]
    new = []
    for j,(pattern,_) in enumerate(training):
        for count in (3,4):
            for ids in combinations(range(4),count):
                options = [tuple(row[1][i] for row in training) for i in ids]
                new.extend((j,pattern.format(" and ".join(choices)),goal(ids)) for choices in product(*options))
    check(len(older)==512 and len(new)==2048 and len({t for _,t,g in seed+older+new})==2702,"coverage")
    tables = dict(zip(PANELS,[seed[64:],older,new],strict=True))
    check(digest(tables)==spec["ridge_sdk_resolved.json"]["catalog"]==
          spec["ridge_sdk_script.json"]["catalog"],"all evaluation text")
    return seed[:64],tables


def code(target):
    check(target and target=="".join(sorted(set(target))),"ordered label")
    return sum(1<<ACTIONS.index(a) for a in target)


def active(text):
    v = " ".join(text.lower().split())
    tokens = {"w/"+part for part in re.findall(r"[^\W_]+",v)}
    return tokens.union("t/"+s for s in map("".join,zip(v,v[1:],v[2:])))


def features(spec,train,tests):
    vocab = sorted({t for _,x,y in train for t in active(x)})
    check(len(vocab)==245 and digest(vocab)==spec["open_tasks.json"]["vocab"],"profile")
    index = {word:1<<j for j,word in enumerate(vocab)}
    def row(text):
        return sum(index.get(t,0) for t in active(text))
    x = [row(text) for _,text,_ in train]
    queries = {name:[row(text) for _,text,_ in items] for name,items in tests.items()}
    views = [sum(1<<j for j in range(i,len(vocab),4)) for i in range(4)]
    check(sum(views)==(1<<245)-1 and sum(v.bit_count() for v in views)==245,"partition")
    return x,queries,views


def load(root):
    spec = sources(root)
    train,tests = catalogs(spec)
    x,query,views = features(spec,train,tests)
    labels = [code(v) for k,t,v in train]
    goals = {name:[code(v) for k,t,v in tests[name]] for name in PANELS}
    return spec,x,query,views,labels,goals
