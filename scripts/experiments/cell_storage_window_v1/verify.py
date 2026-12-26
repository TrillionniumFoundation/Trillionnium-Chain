"""Recompute both archived runs exactly apart from the local NumPy version."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

from particles import comparison
from window import study

here = Path(__file__).resolve().parent
pairs = (
    ("paths", study, "fcaf311ba5a86695a905ae68251f641f5d42e648c43efed87073cd008be4a798",
     "512bf45922e90698e4e608dd011c5ebb06cfc5233281ba0965093c25c5d9744e"),
    ("resampled", comparison, "0dbf73f3b6dc3b06c599d1cf0ef5fa83bea68d770835845a74e39305780a6a21",
     "d817afd1b15a2c98dd59df4d5a40acfad15c040622e3e7879122afc1b7edb1dd"),
)


def main():
    for name, study_fn, source_sha, result_sha in pairs:
        source = ((here / "window.py").read_bytes() if name == "paths" else
                  subprocess.check_output([sys.executable, str(here / "standalone.py")]))
        raw = (here / "data" / (name + ".json")).read_bytes()
        if (sha256(source).hexdigest(), sha256(raw).hexdigest()) != (source_sha, result_sha):
            raise ValueError(name + " input/output bytes changed")
        archived, fresh = json.loads(raw), study_fn()
        versions = (archived.pop("numpy"), fresh.pop("numpy"))
        if (archived != fresh or len(fresh["rows"]) != 12 or fresh["pn5_qualified"] is not False
                or fresh["actual_operator_hours"] != 0):
            raise ValueError(name + " reproduction differs with NumPy " + repr(versions))
        print(name, len(fresh["rows"]), "rows reproduced with archived/local NumPy", versions)


if __name__ == "__main__":
    main()
