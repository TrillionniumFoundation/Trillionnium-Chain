"""Reproduce the fixed-budget and sequential-demand observations."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from demand import experiment
from placement import study


def main():
    here = Path(__file__).resolve().parent
    pairs = [
        ("placement", (here/"placement.py").read_bytes(), study, 120,
         "6a590f06af53f3acce4230e2575d914b0670c0cbc22ccc80322c37961afd7c4c",
         "516198dadb0166744cc0f96088afbc874b47728b5aa6cff0a3cff3b97f9c985b"),
        ("demand", subprocess.check_output([sys.executable, str(here/"demand_job.py")]), experiment, 48,
         "fdff826c634420c02dfde74298a5dd643616ee810ab3b132f1125f08557f6259",
         "1607b9f4196fcbcc494c20bdfdcea98e4c2c23634115f9370671bbeb26c4473b"),
    ]
    for name, source, produce, count, code_pin, out_pin in pairs:
        raw = (here/"data"/(name + ".json")).read_bytes()
        if sha256(source).hexdigest() != code_pin or sha256(raw).hexdigest() != out_pin:
            raise ValueError(name + " input/output digest mismatch")
        actual = json.loads(json.dumps(produce(), allow_nan=False))
        archived = json.loads(raw)
        if name == "placement":
            print("NumPy archived/local", archived.pop("numpy"), actual.pop("numpy"))
        if (archived != actual or len(actual["rows"]) != count or actual["stored_shards"] != 474
                or actual["pn5_qualified"] is not False or actual["actual_operator_hours"] != 0):
            raise ValueError(name + " calculations differ")
        print(name, count, "rows reproduced")


if __name__ == "__main__":
    main()
