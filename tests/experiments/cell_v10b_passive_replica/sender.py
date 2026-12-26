"""Source-side pilot and export of public synthetic bytes only."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
A = Path(os.environ.get("CELL_CATALOG", HERE.parent/"cell_v10b_catalog_handoff"))
sys.path.insert(0, str(A))
import catalog
from catalog import sha, short, require
from check_catalog import Plan, cases

SOURCE = "b22cadfb01557d7112c891796daa8591c348e0d174536f3eae6229d83babb779"


def driver():
    body = (A/"catalog.rs").read_bytes()
    require(sha(body) == SOURCE, "original source")
    text = body.decode()
    i = text.index('        "pilot" | "old" =>')
    return (text[:i]+(HERE/"emit.rs").read_text()+"\n"+text[i:]).encode()


def run(a):
    out = a.out.resolve()
    out.mkdir(mode=0o700)
    work = a.work.resolve()
    previous = catalog.support

    def inputs(root):
        data = previous(root)
        data["catalog.rs"] = driver()
        return data

    catalog.support = inputs
    a.smoke = True
    compiled = catalog.build(a, work)
    proof = dict(compiler=compiled["rustc"], libs=compiled["deps"], compiled=compiled["helpers"],
                 binary=compiled["binary"])
    with tempfile.TemporaryDirectory(dir=a.temp) as temp:
        t = Path(temp)
        catalog.fixture(t)
        (t/"exports").mkdir()
        for action in ("fund","store","emit"):
            if action == "emit":
                shutil.rmtree(t/"seeds")
            if (t/"scratch").exists():
                shutil.rmtree(t/"scratch")
            (t/"scratch").mkdir()
            step = subprocess.run([work/"observe", action], check=True, cwd=t, stdout=subprocess.PIPE, timeout=220)
            data = json.loads(step.stdout)
            if action == "fund":
                chain = data["chain"]
            if action == "emit":
                plan = Plan(7, chain, cases())
                plan.check(data["checks"][0],20,data["end"][1],"cold")
                require(data["start"] == data["end"], "cold replay at fixed tip")
                proof.update(plan=plan.plan, source_load=data["reads"][0], checkpoint=data["end"])
        rows = {}
        for name in ["parent", "packed", "plan-7.crp1"]+["s"+str(i) for i in range(6)]:
            raw = (t/"exports"/name).read_bytes()
            packed = zlib.compress(raw,9)
            b64 = base64.b64encode(packed)
            (out/(name+".txt")).write_bytes(b64)
            rows[name] = [len(raw),sha(raw),len(packed),sha(packed),len(b64),sha(b64)]
        owner = json.loads((t/"roster.json").read_text())
        slim = {x:{k:owner[x][k] for k in ("tcv2","version")} for x in ("parent","child")}
        slim.update(plan=plan.plan, lineage=owner["proof"]["commitment"],
                    root=owner["proof"]["child_slot"], retained=plan.retained.hex(), inventory=rows)
        (out/"owner.json").write_text(short(slim)+"\n")
        proof["owner"] = sha((out/"owner.json").read_bytes())
    (out/"origin.json").write_text(json.dumps(proof,sort_keys=True,indent=2)+"\n")
    print("public files", len(rows), "raw, compressed, envelope",
          *[sum(x[i] for x in rows.values()) for i in (0,2,4)])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("out","work","candidate","deps"):
        p.add_argument("--"+name, type=Path, required=True)
    p.add_argument("--temp", type=Path, default=Path("/tmp"))
    p.add_argument("--cargo", type=Path)
    run(p.parse_args())
