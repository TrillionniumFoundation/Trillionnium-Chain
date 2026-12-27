"""Prepare only public fixture files. Consumer gets no reference output."""
import argparse
from hashlib import sha256,sha512
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from schedule import BIND,CANON,SLOTS,TRACES,RAW,WIRE,BUDGETS,MODES,plan,policies

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"cell_v10b_recovery_io"))
from experiment import SIBLINGS,inputs,expect,sha
import base64
import zlib


def corpus(root):
    rows = inputs(root)
    raw = [b"".join(p[81:] for p in r[:4])[:int.from_bytes(r[0][40:44],"big")] for r in rows]
    for r,p in zip(rows,raw,strict=True):
        expect(sha256(p).digest()==r[0][44:76],"raw public payload")
    pub = root/"cell_v10b_passive_replica"
    owner = json.loads((pub/"owner.json").read_bytes())
    controls = {}
    for v,f,k in (("P","parent","parent"),("C","packed","child")):
        enc = (pub/"objects"/(f+".txt")).read_bytes()
        c = zlib.decompress(base64.b64decode(enc,validate=True))
        expect(sha(c)==owner["inventory"][f][1] and
               sha512(b"TRNM/Cell/CompleteVersionContent/v2\0"+c).hexdigest()==owner[k]["tcv2"],
               "original public version")
        p = 8+int.from_bytes(c[4:8],"big")
        expect(c[:4]==b"TCV2" and c[p:p+2]==b"\x00\x04","four members")
        p += 2
        tags = {}
        for _ in range(4):
            m,n = c[p:p+32],int.from_bytes(c[p+96:p+100],"big")
            p += 100
            for i in range(n):
                job, = [j for j,r in enumerate(rows) if r[0][4:40]==m+i.to_bytes(4,"big")]
                g = BIND[v].index(job)
                expect(raw[job]==raw[CANON[g]] and len(raw[job])==RAW[g],"cross-version group")
                tags[g] = c[p:p+64].hex()
                p += 64
        expect(p==len(c) and len(tags)==7,"covered")
        controls[v] = tags
    return [rows[i] for i in CANON],[raw[i] for i in CANON],controls


def prepare(folder,root):
    rows,raw,tags = corpus(root)
    for s in range(6):
        (folder/f"stream{s}").write_bytes(b"".join(r[s] for r in rows))
        for i,r in enumerate(rows):
            expect(len(r[s])==WIRE[i],"size")
            (folder/f"item{s}.{i}").write_bytes(r[s])
    info = {"versions":tags,"pieces":[[sha(v) for v in r] for r in rows]}
    (folder/"control").write_bytes(json.dumps(info,separators=(",",":"),sort_keys=True).encode())
    expected = {}
    for name,trace in TRACES.items():
        stream = b"".join(raw[i][p:p+n] for _,batch in trace for i,p,n in batch)
        expected[name] = sha(stream)
    return expected


def run(a):
    a.out.mkdir(exist_ok=False)
    work = [[name,b,k,plan(name,b,k)] for name in TRACES for b in BUDGETS for k in policies(b)]
    with TemporaryDirectory(dir=a.temp) as temp:
        d = Path(temp)
        outputs = prepare(d,a.experiments)
        for token in ("forward","reverse","memory"):
            program = [sys.executable,"-I","-B",str(HERE/"read.py")]
            results = subprocess.check_output(program,cwd=d,input=json.dumps([token,work]).encode())
            doc = json.loads(results)
            for entry in doc["records"]:
                expect(entry.pop()==outputs[entry[0]],"ordered application output")
            doc["outputs"] = outputs
            doc["code"] = {f.name:sha(f.read_bytes()) for f in
                           [HERE/"run.py",HERE/"read.py",HERE/"schedule.py",
                            HERE.parent/"cell_v10b_recovery_io"/"repair.py",
                            HERE.parent/"cell_v10b_recovery_io"/"experiment.py"]}
            raw = json.dumps(doc,separators=(",",":"))
            (a.out/f"{token}.json").write_text(raw+"\n")
            print(token,len(doc["records"]),len(raw),flush=True)


if __name__=="__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--experiments",type=Path,default=SIBLINGS)
    ap.add_argument("--out",type=Path,required=True)
    ap.add_argument("--temp",type=Path)
    run(ap.parse_args())
