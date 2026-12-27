"""Read the fixed public output records. No producer code, no weights and no inferred goal labels."""
from hashlib import sha256
from itertools import permutations
from math import factorial
from pathlib import Path
import json

from paired_review import need

HERE = Path(__file__).resolve().parent
TEACHERS = ("s","q","m")
READOUT = ("ridge","bp")
FAMILIES = [str(i) for i in range(8)]+["full"]
PINS = "09a692c1733f096b59fbd693f8b64b2c815301eceede17464600460797aaa179"


def digest(doc):
    return sha256(json.dumps(doc,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()


def locked(root):
    manifest = (HERE/"paired_sources.json").read_bytes()
    need(sha256(manifest).hexdigest()==PINS,"manifest")
    info = json.loads(manifest)
    need(set(info["files"])=={"catalog","words","s","q","m","ledger","summary","outputs","replay"},
         "inputs")
    docs = {}
    for k,value in info["files"].items():
        f = Path(root)/("three_"+k+".json")
        raw = f.read_bytes()
        need(sha256(raw).hexdigest()==value,k)
        docs[k] = json.loads(raw)
    return docs


def letters(mask):
    return "".join(c for i,c in enumerate("ABCD") if mask>>i&1)


def examples(doc,scope):
    rows = []
    for label,template,sep,words in doc[scope]:
        for k in range(1,3 if scope=="train" else 5):
            for p in permutations(range(4),k):
                query = template.format(sep.join(words[v] for v in p))
                rows.append((label,query,sum(1<<j for j in p)))
    return rows


def measure(pred,y):
    need(len(pred)==len(y),"predictions")
    success = calls = blank = mass = paid = costs = 0
    for a,b in zip(pred,y,strict=True):
        size = a.bit_count()
        weight = 24//factorial(b.bit_count())
        success += a==b
        calls += size
        blank += a==0
        mass += weight
        paid += weight*(a==b)
        costs += weight*size
    return [len(y),success,calls,blank,paid,costs,mass]


def admission(doc,y):
    ledger = doc["ledger"]
    flags = [0]*len(y)
    held = {}
    logs = {}
    for i,k in enumerate(TEACHERS):
        row = ledger["methods"][k]
        raw = doc[k]
        v = raw["margins"]
        need(digest(raw)==row["file"] and len(v)==704 and digest(v)==raw["profile"]["scores"] and
             all(len(r)==4 and all(type(x) is int and abs(x)<2**32 for x in r) for r in v),"scores")
        offsets = [sum(r[j] for r in v[:64]) for j in range(4)]
        need(offsets==row["calibration"],"old means")
        for name in ("raw","tool","double"):
            actions = []
            for r in v[64:]:
                z = [64*x-m for x,m in zip(r,offsets,strict=True)]
                if name=="raw":
                    z = r
                if name=="double":
                    z = [4*x-sum(z) for x in z]
                actions.append(sum(1<<j for j,x in enumerate(z) if x>0))
            first = measure(actions[:128],y[:128])
            report = row["arms"][name]
            need(first==report["train"] and first[:3]==report["sdk"]["train"] and
                 digest(list(map(letters,actions[:128])))==report["first"],"teacher training")
            if name=="tool":
                last = measure(actions[128:],y[128:])
                need(last==report["held"] and last[:3]==report["sdk"]["held"] and
                     digest(list(map(letters,actions[128:])))==report["second"],"teacher test")
                held[k] = actions[128:]
                logs[k] = [letters(p) if p==g else None for p,g in zip(actions[:128],y[:128],strict=True)]
                for j,a in enumerate(actions):
                    flags[j] |= int(a==y[j])<<i
    for name,group in (("train",flags[:128]),("held",flags[128:])):
        patterns = [group.count(i) for i in range(8)]
        unions = [sum(int(bool(x&i)) for x in group) for i in range(8)]
        need(ledger[name]==dict(patterns=patterns,unions=unions),"unions")
    need(digest(logs)==doc["summary"]["training"],"student input mask")
    return flags,held


def verified(root):
    docs = locked(root)
    train,held = (examples(docs["words"],name) for name in ("train","held"))
    sequence = [[(k,q,letters(g)) for k,q,g in rows] for rows in (train,held)]
    need([digest(rows) for rows in sequence]==docs["catalog"]["streams"] and len(train)==128
         and len(held)==512 and len(set(q for k,q,g in train+held))==640,"questions")
    y = [g for k,q,g in train+held]
    flags,teachers = admission(docs,y)
    results,receipts = docs["summary"],docs["replay"]
    need(results["source"]==receipts["source"]==digest(docs["ledger"]) and
         results["requests"]==digest(sequence[0]+sequence[1]),"cohort")
    raw = docs["outputs"]
    need(set(raw)==set(FAMILIES) and set(receipts["records"])==set(FAMILIES),"members")
    recovered,models = {},{}
    for key in FAMILIES:
        control = results["methods"][key]
        trials = receipts["records"][key]
        need(set(raw[key])==set(trials)=={"early",*READOUT},"policies")
        if key!="full":
            ids = [i for i,x in enumerate(flags[:128]) if x&int(key)]
            need(len(ids)==control["n"] and digest(ids)==control["ids"],"admission")
        recovered[key],models[key] = {},{}
        for arm,enc in raw[key].items():
            need(type(enc) is str and all(c in "0123456789abcdef" for c in enc),"hex decisions")
            p = [int(c,16) for c in enc]
            target = y[:128] if arm=="early" else y[128:]
            audit = measure(p,target)
            compare = control["training"] if arm=="early" else control[arm]["overall"]
            need(audit==compare and trials[arm]==audit[:3],"counts")
            recovered[key][arm] = list(map(letters,p))
            models[key][arm] = p
            if arm!="early":
                need(digest(recovered[key][arm])==control[arm]["plan"],"actions")
                rows = [measure(p[i:i+64],target[i:i+64]) for i in range(0,512,64)]
                need(rows==control[arm]["groups"],"groups")
    need(digest(recovered)==results["plans"]==receipts["plans"],"full action bytes")
    return y[128:],models,teachers,flags
