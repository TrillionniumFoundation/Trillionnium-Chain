"""Build a self-contained cloud job from two reviewed synthetic modules."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "manifest_fanout_v1"
GEN = "9bb758cc9c194db4f0cb8aab6e81adfb0d3915a5b47d3049a899528d0665e11b"
FIT = "71ba152ac618361311aa81702c0c6bfff00263d6bff12b9e0ab9027cc70c09a9"


def pinned(path, pin):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != pin:
        raise ValueError("changed dependency")
    return raw


def standalone():
    events = pinned(BASE / "demand.py", GEN).split(b"def gpu_run():")[0]
    return events + (HERE/"episodes.py").read_bytes()


if __name__ == "__main__":
    sys.stdout.buffer.write(standalone())
