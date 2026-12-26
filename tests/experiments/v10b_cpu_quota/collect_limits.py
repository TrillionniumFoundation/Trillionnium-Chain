"""Pack non-sensitive logs from the five workspace and eight default-feature services."""
from pathlib import Path
import json
import sys

D = Path(__file__).resolve().parent
sys.path.insert(0,str(D.parent/"v10b_workspace_cpu"))
import capture

ORDER = {"workspace":[25,100,25,25,100],"test":[100,25,25,100],"release":[25,100,100,25]}
need = capture.need


def collect(ws, original):
    for k,order in ORDER.items():
        root = ws if k=="workspace" else original/k
        exe = Path((root/"binary.txt").read_text().strip())
        digest = capture.digest(exe)
        need(digest == capture.read(root/"binary.json")["sha256"],"exact image")
        labels = (["a","b0","b1","b2","b3"] if k=="workspace" else ["c0","c1","c2","c3"])
        arms = []
        for tag,percent in zip(labels,order):
            base = root/("local-quarter-elf-"+tag)
            data = capture.read(base/"checked.json")
            need(data["exe"] == digest and data["settings"]["CPUQuota"] == str(percent)+"%","source")
            for i,row in enumerate(data["rows"]):
                log = capture.seal(base/(str(i)+".log"))
                need(log["sha256"] == row["sha256"],"trace")
                row["log"] = log
            arms.append(data)
        yield k,arms


if __name__ == "__main__":
    for name,observations in collect(Path(sys.argv[1]),Path(sys.argv[2])):
        with (D/(name+".json")).open("x") as f:
            print(json.dumps(observations,sort_keys=True,separators=(",",":")),file=f)
