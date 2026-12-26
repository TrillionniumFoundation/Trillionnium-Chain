"""Public synthetic audit. Each authority load or compare starts a fresh Rust process."""
from contextlib import closing, contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from capacity_v3_owner_experiment import Probe, NativeRefusal, refused
from checkpoint_transport import ImmutableObjects, identity
from public_step import Consumer, Trial, require

FIXED = Trial(*(identity(["local trial", i]) for i in range(4)))


def proposal(i, salt=0):
    return FIXED.request(i, identity(["logical", i, salt]), identity(["result", i]))


@contextmanager
def connect(binary, base, phase="normal", rank=None, trial=FIXED):
    with closing(ImmutableObjects(base/"objects")) as objects:
        yield Consumer(trial, Probe(binary, base, phase, rank), objects)


def worker(binary, base, phase, rank, salt, i):
    with connect(binary, base, phase, None if rank=="-" else rank) as app:
        result = app.apply(proposal(i, salt))
        if phase=="unacknowledged":
            os._exit(74)
        print(json.dumps(result))


def spawn(binary, base, phase, i, rank="-", salt=0):
    return subprocess.Popen([sys.executable, "-B", __file__, "worker", str(binary), str(base),
                             phase, rank, str(salt), str(i)],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def wait(child, expected=0):
    try:
        out, error = child.communicate(timeout=40)
    except subprocess.TimeoutExpired:
        child.kill()
        child.communicate()
        raise
    if child.returncode != expected:
        raise RuntimeError(error[-500:])
    if expected:
        require(not out, "no reply expected")
        return
    return json.loads(out)


@contextmanager
def start(binary, prefix):
    with TemporaryDirectory(prefix="step-test-") as directory:
        base = Path(directory)
        Probe(binary, base).register()
        if prefix:
            with connect(binary, base) as app:
                require(app.apply(proposal(0))==("applied", 1), "initial transition")
        yield base


def races(binary):
    counts = {}
    for i in (0, 1):
        for same in (True, False):
            with start(binary, i) as base:
                procs = [spawn(binary, base, "normal", i, str(j), 0 if same else j)
                         for j in (0, 1)]
                replies = sorted(wait(p) for p in procs)
                expected = [["applied", i+1], ["duplicate", i+1] if same else ["stale", None]]
                require(replies==expected, "two contenders")
                with connect(binary, base) as app:
                    require(app.status()["steps"]==app.client.count()==i+1, "race readback")
                counts[str(i)+("-same" if same else "-different")] = replies
    return counts


def crashes(binary):
    results = {}
    for i in (0, 1):
        for stage, code in (("before-cas", 80), ("unacknowledged", 74)):
            with start(binary, i) as base:
                wait(spawn(binary, base, stage, i), code)
                with connect(binary, base) as app:
                    n = app.status()["steps"]
                    require(n==i+int(code==74), "pre-retry version")
                    result = app.apply(proposal(i))
                    require(result==("duplicate" if code==74 else "applied", i+1), "resume")
                    require(app.status()["steps"]==app.client.count()==i+1, "resume version")
                results[str(i)+"-"+stage] = dict(initial=n, response=result[0], final=i+1)
    return results


def validate(binary):
    with start(binary, 0) as base, connect(binary, base) as app:
        require(app.status()["steps"]==0, "initial")
        require(app.apply(proposal(1))==("stale", None), "out of order")
        for patch in (dict(terminal=False), dict(terminal=1), dict(index=False),
                      dict(extra=1), dict(before=FIXED.candidate), dict(episode=FIXED.scope)):
            with refused(ValueError):
                app.apply(dict(proposal(0), **patch))
        require(app.client.count()==0, "no effect")
        require(app.apply(proposal(0))==("applied", 1), "forward")
        with refused(ValueError, "conflicting"):
            app.apply(dict(proposal(0), evidence=identity("other receipt")))
        with refused(ValueError, "reused"):
            app.apply(dict(proposal(1), evidence=proposal(0)["evidence"]))
        changed = Trial(FIXED.scope, identity("other episode"), FIXED.parent, FIXED.candidate)
        with connect(binary, base, trial=changed) as wrong, refused(ValueError):
            wrong.history()
        require(app.apply(proposal(1))==("applied", 2), "inverse")
        require(app.apply(proposal(0))==("duplicate", 1), "original result")
        require(app.apply(proposal(0, 1))==("stale", None), "restored does not mean fresh")
        final = app.status()
        require(final["model"]==FIXED.parent and final["steps"]==app.client.count()==2,
                "current version and model")
        with refused(NativeRefusal):
            app.client._call("load", (base/"custody"/"1.pin",), bytes.fromhex(FIXED.scope))
        require(final==app.status(), "continued access with actual pin")
        return dict(terminal=final, stale_pin_refused=True, invalid_unchanged=True)


def run(binary):
    return dict(synthetic=True, status=validate(binary), races=races(binary), exits=crashes(binary))


if __name__=="__main__":
    if sys.argv[1]=="worker":
        _, _, tool, folder, where, index, variation, step = sys.argv
        worker(tool, Path(folder), where, index, int(variation), int(step))
    else:
        print(json.dumps(run(Path(sys.argv[1]).resolve()), sort_keys=True, indent=2))
