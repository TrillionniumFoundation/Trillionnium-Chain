"""Rebuild in a clean staging directory. Verify both charges and standalone exports."""
from hashlib import sha256
import json
from pathlib import Path
from subprocess import check_output,run
import sys
from tempfile import TemporaryDirectory

HERE=Path(__file__).resolve().parent


def command(*args):
    run([sys.executable,"-B",*args],cwd=HERE,check=True)


def amounts(path):
    r=json.loads(path.read_bytes())
    if "cards" in r:
        del r["ns"]
        return r
    for item in ("fresh","save","bench","resume"):
        job=r[item]
        del job["time"]
        for key,rows in job.items():
            if key in ("read","write"):
                continue
            for row in rows:
                del row[-2:]
    return r


def main(tmp):
    cal,receipts=tmp/"calibration",tmp/"records"
    command("calibrate_local.py",cal)
    command("run.py",receipts,"--cal",cal)
    command("check.py","--cal",cal,"--records",receipts)
    for folder in (cal,receipts):
        for old in (HERE/folder.name).glob("*.json"):
            if amounts(old)!=amounts(folder/old.name):
                raise ValueError(old.name)
    stage=tmp/"sites"
    command("choose_local.py",cal/"normal32.json","--stage",stage)
    goals=json.loads((receipts/"normal32-TTPPBB.json").read_bytes())["outputs"]
    for n,part in ((5,"mixed"),(7,"all"),(5,"matrix"),(5,"one")):
        out=tmp/part
        line=check_output([sys.executable,"-I","-B",HERE/"client.py",stage,"get",
                           "--version",str(n),"--part",part,"--out",out],cwd=tmp)
        row=json.loads(line)["jobs"][0]
        payload=out.read_bytes()
        if sha256(payload).hexdigest()!=goals[f"{n}-{part}"] or row[17]!=goals[f"{n}-{part}"]:
            raise ValueError(part)
        print(n,part,len(payload),"output bytes from",sum(row[2:7]),"site bytes")
    print("PASS replay, identical nonclock fields and four standalone exports")


if __name__=="__main__":
    with TemporaryDirectory(dir="/dev/shm") as tmp:
        main(Path(tmp))
