"""Matched unmodified and dual-review readers on the same native history."""
from pathlib import Path
import json
import os
import resource
import sqlite3
import subprocess
import sys
import tempfile
from time import perf_counter_ns as clock

from checkpoint import BASE, reference
from coordinator import load_index

HERE = Path(__file__).resolve().parent
MAIN = tuple(f"sink{h}" for h in range(7, 17))
EXTRA = ("rows1", "pending2", "sink3", "rows7", "pending8", "sink9",
         "journal10", "L11", "R12", "both13", "sink14", "journal15", "sink16")


def emit(o):
    print(json.dumps(o, separators=(",", ":")), flush=True)


def cpu():
    u = resource.getrusage(resource.RUSAGE_CHILDREN)
    return round((u.ru_utime+u.ru_stime)*1e9)


def trial(exe, archive, cuts, pair, checkpoint):
    setup = 0
    episodes = []
    with tempfile.TemporaryDirectory(prefix="pair-") as work:
        if checkpoint:
            prior = Path.cwd()
            try:
                os.chdir(work)
                start = clock()
                reference(archive, load_index(archive))
                setup = clock()-start
            finally:
                os.chdir(prior)
        for i, stop in enumerate((*cuts, "finish", "inspect")):
            script = HERE/"reader.py" if checkpoint else BASE/"coordinator.py"
            args = [sys.executable, "-B", script, exe, archive, stop]
            if checkpoint:
                args.append("first" if ((pair in (1,4)) ^ bool(i%2)) else "last")
            c = cpu()
            start = clock()
            body = subprocess.check_output(args, cwd=work)
            elapsed = clock()-start
            used = cpu()-c
            result = json.loads(body)
            result.update(wall_ns=elapsed, child_ns=used)
            episodes.append(result)
    return dict(setup_ns=setup, episodes=episodes)


def run(exe):
    with tempfile.TemporaryDirectory(prefix="archive-") as work:
        archive = Path(work)/"data"
        index = json.loads(subprocess.check_output([exe, "prepare", archive]))
        emit(dict(index=index, python=sys.version.split()[0], sqlite=sqlite3.sqlite_version))
        for i in range(1, 5):
            order = (False, True) if i%2 else (True, False)
            emit(dict(pair=i, trials=[trial(exe, archive, MAIN, i, cp) for cp in order]))
        emit(trial(exe, archive, EXTRA, 0, True))


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())
