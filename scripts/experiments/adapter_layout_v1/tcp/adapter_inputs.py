"""Create parent and target files for the bounded loopback replay."""
import base64
import hashlib
import json
from pathlib import Path
import sys

import numpy as np

from factor_train import base, D, R
from readback import archive, check, summarize, WIDTH


def create(dest):
    data = archive()
    summarize(data)
    dest.mkdir()
    w = base()
    frozen = w.astype("<f4").tobytes()
    empty = bytes(WIDTH)
    (dest / "parent").write_bytes(frozen + empty)
    records = []
    for i, row in enumerate(data["rows"]):
        raw = base64.b64decode(row["factors"], validate=True)
        v = np.frombuffer(raw, dtype="<f4")
        a, b = v[:D*R].reshape(D, R), v[D*R:].reshape(R, D)
        dense = (w + a @ b).astype("<f4").tobytes()
        for layout, body in (("factored", frozen + raw), ("folded", dense + empty)):
            check(len(body) == 65 * WIDTH, "layout length")
            name = f"{i}-{layout}"
            (dest / name).write_bytes(body)
            records.append(dict(name=name, sha256=hashlib.sha256(body).hexdigest(),
                                condition=row["condition"], action=row["action"], seed=row["seed"]))
    (dest / "roster.json").write_text(json.dumps(records, indent=2)+"\n")


if __name__ == "__main__":
    create(Path(sys.argv[1]))
