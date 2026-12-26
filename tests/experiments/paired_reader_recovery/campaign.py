"""Alternate matched fresh histories. No private keys, endpoints or live data required."""
import json
from pathlib import Path
import resource
import sqlite3
import subprocess
import sys
import tempfile
from time import perf_counter_ns as clock

READER = Path(__file__).resolve().with_name("coordinator.py")
CUTS = ("L7", "R8", "both10", "journal13", "sink16")


def cpu():
    r = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((r.ru_utime+r.ru_stime)*1e9)


def emit(obj):
    print(json.dumps(obj, separators=(",", ":")), flush=True)


def sample(exe, archive, cuts):
    episodes = []
    stops = cuts + ("finish", "inspect")
    with tempfile.TemporaryDirectory(prefix="trial-") as tmp:
        for stop in stops:
            c = cpu()
            t = clock()
            output = subprocess.check_output([sys.executable, "-B", READER, exe, archive, stop],
                                             cwd=tmp)
            wall_ns = clock()-t
            child_ns = cpu()-c
            episode = json.loads(output)
            episode.update(wall_ns=wall_ns, child_ns=child_ns)
            episodes.append(episode)
    return dict(episodes=episodes)


def run(exe):
    with tempfile.TemporaryDirectory(prefix="packets-") as tmp:
        archive = Path(tmp)/"archive"
        index = json.loads(subprocess.check_output([exe, "prepare", archive]))
        emit(dict(index=index, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version))
        for pair in range(1, 5):
            choices = (False, True) if pair % 2 else (True, False)
            emit(dict(pair=pair, trials=[sample(exe, archive, CUTS if x else ()) for x in choices]))
        for pattern in ("L", "R", "both", "journal", "sink"):
            cuts = tuple(f"{pattern}{h}" for h in range(1, 17))
            emit(dict(pattern=pattern, trial=sample(exe, archive, cuts)))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
