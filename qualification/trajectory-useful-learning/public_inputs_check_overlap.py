"""Cross-check task identities against the original deny sets. No new tasks."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import capacity_v3 as old
import public_inputs_v1 as v1
import public_inputs_v3 as v3
import useful_learning_gate as gate


def check(repository):
    v3.extension()
    guard = v1.load()
    catalog = json.loads((old.HERE/"public_inputs_v3.json").read_bytes())
    counts = {}
    for domain,digest in catalog["assets"].items():
        name = f"gpt-4.1-mini-2025-04-14_{domain}_base_gpt-4.1-2025-04-14_4trials.json"
        raw = subprocess.check_output(["git","--no-lazy-fetch","-C",str(repository),"cat-file",
                                       "blob",catalog["revision"]+":data/tau2/results/final/"+name])
        gate.require(hashlib.sha256(raw).hexdigest()==digest,"archive digest")
        episodes = json.loads(raw)["simulations"]
        rows = Counter(hashlib.sha256(f"cell-v1/{domain}/{r['task_id']}".encode()).hexdigest()
                       for r in episodes)
        panel = catalog["panels"][domain]
        gate.require(len(rows)==panel["tasks"] and set(rows.values())=={4}
                     and hashlib.sha256(json.dumps(sorted(rows),separators=(",",":")).encode()).hexdigest()==panel["roster"],"unexpected panel")
        gate.require(len({(r["task_id"],r["trial"]) for r in episodes})==len(episodes),
                     "duplicate trial")
        for x in rows:
            gate.require(gate.digest(["capacity-v3/prior-identity",x]) in guard,"missing prior")
        counts[domain] = len(rows)
    return counts


if __name__=="__main__":
    print(json.dumps(check(Path(sys.argv[1])),sort_keys=True))
