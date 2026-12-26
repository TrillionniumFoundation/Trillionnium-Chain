"""Descriptor grouping on prior public layouts. No Rust, SQL, networking or timing."""
from hashlib import sha256
import json
import sys

from scope import HERE, T, require

SCALE = HERE.parent/"cell_piece_scale"


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def grouped(parts, width):
    batches, work = [], []
    for item in parts:
        work.append(item)
        if len(work) == width:
            batches.append(work)
            work = []
    if work:
        batches.append(work)
    return batches


def model():
    mapping = json.loads((HERE/"results.json").read_bytes())
    require(mapping["limits"][5][2]=="const MAX_CHUNK_COMMIT_BATCH: usize = 8;", "candidate limit")
    require(digest(SCALE/"verify.py") ==
            "e84ad3522aba3b5b17251cb5aca6fe028421baf521f1cadb97e59046e8181941", "reference")
    require(digest(SCALE/"records/receipt.json") ==
            "21be42fc6a90772c795ec91ca06648a0d9e80c42d195cf249297c1bc7c23add7", "fixture")
    for name in ("verify.py","scale.rs","records/receipt.json"):
        raw = (SCALE/name).read_bytes()
        import hashlib
        oid = hashlib.sha1(f"blob {len(raw)}\0".encode()+raw).hexdigest()
        require(oid == mapping["callers"]["files"][T+"cell_piece_scale/"+name], name)
    sys.path.insert(0,str(SCALE))
    import verify as scale
    generated = dict(scale.files())
    receipt = json.loads((SCALE/"records/receipt.json").read_bytes())
    calls = {}
    releases = 0
    for name, expected in sorted(receipt["cases"].items()):
        path = SCALE/"records"/name
        require(digest(path) == expected,name)
        case = json.loads(path.read_bytes())
        chunk_bytes, split = case["piece"], case["split"]
        parent = None
        for row in case["reads"]:
            files, logical, rule = generated[chunk_bytes,split,row["change"]]
            new = []
            scalar, batch, peak = 0, 0, 0
            for path,role,total,digest_bytes,parts in files:
                groups = grouped(parts,8)
                scalar += len(parts)+1
                batch += len(groups)+1
                peak = max(peak,max(sum(size for _,size in part) for part in groups))
                rebuilt = [entry for group in groups for entry in group]
                require(all(0<len(group)<=8 for group in groups) and rebuilt==parts and
                        sum(n for _,n in rebuilt)==total and len(groups)==(len(parts)+7)//8,
                        "preserve ordered chunk sequence and boundaries")
                new.append((path,role,total,digest_bytes,rebuilt))
            before = scale.identity(files,rule,chunk_bytes,parent)
            after = scale.identity(new,rule,chunk_bytes,parent)
            require(before==after and before[0][0].hex()==row["root"] and logical==row["logical"]
                    and before[2]==row["sizes"], "manifest and observed root")
            if not row["change"]:
                parent = before[0]
            key = f"{chunk_bytes//1024}-"+("split" if split else "dense")
            current = [scalar,batch,peak]
            require(calls.setdefault(key,current)==current, "shape across releases")
            releases += 1
    require(len(generated)==30 and releases==60 and len(calls)==10,"retained grid")
    return dict(mode="descriptor_model_only", releases=releases, calls=calls,
                candidate_executed=False, elapsed_ns=None)


if __name__ == "__main__":
    print(json.dumps(model(), indent=1, sort_keys=True))
