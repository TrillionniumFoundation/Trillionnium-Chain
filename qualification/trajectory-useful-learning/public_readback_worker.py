"""Trusted Linux observer of the pinned meter. Writes aggregate measurements only."""
import argparse
import json
import os
from pathlib import Path
import resource
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch


class Usage:
    """Record precisely the snapshots read by meter.cpu() and Meter.costs()."""
    RUSAGE_SELF = resource.RUSAGE_SELF
    RUSAGE_CHILDREN = resource.RUSAGE_CHILDREN

    def __init__(self):
        self.samples = []

    def getrusage(self, who):
        expected = (self.RUSAGE_SELF, self.RUSAGE_CHILDREN)[len(self.samples) % 2]
        if who != expected:
            raise ValueError("unexpected resource order")
        r = resource.getrusage(who)
        self.samples.append((round(1e9*(r.ru_utime+r.ru_stime)), r.ru_maxrss))
        return r

    def details(self):
        if len(self.samples) != 8:
            raise ValueError("unexpected resource count")
        return dict(cpu_ns=[[x for x, _ in self.samples[i:i+2]] for i in (0, 2, 4)],
                    peak_kib=[n for _, n in self.samples[-2:]])


def measure(source, archive, build):
    if not all(os.environ.get(k) == "1" for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS",
                                                 "MKL_NUM_THREADS")):
        raise ValueError("single-threaded BLAS required")
    sys.path.insert(0, str(source.resolve()))
    import meter
    from threadpoolctl import threadpool_info

    blas = [d for d in threadpool_info() if d["user_api"] == "blas"]
    if meter.HERE.resolve() != source.resolve() or not blas or any(x["num_threads"] != 1 for x in blas):
        raise ValueError("wrong local meter environment")
    usage = Usage()
    with TemporaryDirectory() as tmp, patch.object(meter, "resource", usage):
        result = meter.study(archive, build, Path(__file__).resolve().parents[2], Path(tmp))
    return dict(usage=usage.details(), report=result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "archive", "build"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(measure(args.source, args.archive, args.build), sort_keys=True))
