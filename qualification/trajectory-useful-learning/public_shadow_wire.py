"""Temporary fixtures and process barriers. Only trusted local test code calls these functions."""
from contextlib import contextmanager
import fcntl
import os
from pathlib import Path
import select
from struct import pack, unpack_from
import subprocess
import sys
import tempfile
from time import perf_counter_ns


HERE = Path(__file__).resolve().parent
DOMAINS = ("airline", "retail")
ROLES = ("parent", "reference", "candidate")
HEADS = (("parent",), ("reference",), ("after_user", "after_tool"))
TAGS = (b"p", b"r", b"ut")
READY = b"READY\n"
LIMIT = 8 << 24
BINDING = slice(4, 79)
REVISION = 7


def require(ok, why):
    if not ok:
        raise ValueError(why)


def package(domain, role, revision, source, heads, vocabulary, contract, *, withdrawn=False):
    d, k = DOMAINS.index(domain), ROLES.index(role)
    require(type(revision) is int and 0 < revision < 2**64 and type(withdrawn) is bool, "state")
    require(contract["generation"] == 1 and contract["feature_width"] == 64
            and contract["action_ids"] == vocabulary and len(vocabulary) == d+15, "feature contract")
    out = bytearray(b"HQA1" + pack("<BBBQ", d, k, 1, revision) + source[role].encode())
    out.extend(pack("<QQB", 10, 30, withdrawn))
    for key in ("encoder_digest", "feature_schema_digest"):
        out.extend(contract[key].encode())
    out.extend(" ".join(vocabulary).encode())
    out.append(len(HEADS[k]))
    for name, tag in zip(HEADS[k], TAGS[k], strict=True):
        require(len(heads[name]) == d+15, "wrong actions")
        out.extend([tag, d+15, 65])
        for row in heads[name]:
            require(len(row) == 65 and all(type(x) is int and abs(x) <= LIMIT for x in row), "wrong head")
            out.extend(pack("<65i", *row))
    return bytes(out)


def request(state, features, start=10, finish=29):
    require(1 <= len(features) <= 16384, "batch")
    require(all(len(x) == 64 and all(type(i) is int and i in (0, 1) for i in x) for x in features),
            "invalid binary prefix")
    return (b"HQS1" + state[BINDING] + pack("<QI", start, len(features))
            + b"".join(map(bytes, features)) + pack("<Q", finish))


def decode(raw, domain, count):
    width = 15+DOMAINS.index(domain)
    size = 2+4*width
    require(len(raw) == count*size, "partial scores")
    result = []
    for i in range(count):
        edge, winner, *scores = unpack_from(f"<BB{width}i", raw, i*size)
        require(edge in (0, 1) and all(abs(x) <= LIMIT for x in scores), "output range")
        best = max(scores)
        require(winner == (scores.index(best) if scores.count(best) == 1 else 255), "invalid winner")
        result.append((edge, winner, scores))
    return result


def durable(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name, path)
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


@contextmanager
def exclusive(root):
    with (root/"lock").open("a+b") as stream:
        fcntl.flock(stream, fcntl.LOCK_EX)
        yield


def revision(raw):
    return unpack_from("<Q", raw, REVISION)[0]


def initialize(root, initial):
    root.mkdir()
    durable(root/"expected", initial)
    durable(root/"cached", initial)


def switch(root, old, new, fault=0):
    # Single controller, exact old snapshot, no writer fallback to a stale cache.
    with exclusive(root):
        require((root/"expected").read_bytes() == old and (root/"cached").read_bytes() == old,
                "compare failed")
        require(revision(new) == revision(old)+1 and old[4] == new[4], "wrong successor")
        durable(root/"prepared", new)
        if fault == 1:
            os._exit(81)
        durable(root/"expected", new)
        if fault == 2:
            os._exit(82)
        durable(root/"cached", new)
        if fault == 3:
            os._exit(83)


def recover(root, external):
    with exclusive(root):
        require((root/"expected").read_bytes() == external, "recovery pin")
        durable(root/"cached", external)


def crash(root, old, new, point):
    require(point in (1, 2, 3), "unregistered failure")
    command = [sys.executable, "-B", str(Path(__file__).resolve()), str(root), str(point)]
    shared = pack("<I", len(old))+old+new
    result = subprocess.run(command, input=shared, capture_output=True, timeout=30, cwd=HERE)
    require(result.returncode == 80+point and not result.stdout and not result.stderr, "fault missed")


def process(exe, root, query, *, interrupt=None, failure=None):
    cmd = [exe, root/"cached", root/"expected"]
    begin = perf_counter_ns()
    if interrupt is None:
        child = subprocess.run(cmd, input=query, capture_output=True, timeout=30)
        out, err = child.stdout, child.stderr
    else:
        # The small race-control request fits in a pipe even if the reader rejects.
        require(len(query) <= 4096, "oversize race fixture")
        with subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
            try:
                child.stdin.write(query[:-8])
                child.stdin.flush()
                require(select.select([child.stdout], [], [], 10)[0] and child.stdout.readline() == READY,
                        "pre-release barrier")
                interrupt()
                body, err = child.communicate(input=query[-8:], timeout=30)
                out = READY+body
            finally:
                if child.poll() is None:
                    child.kill()
                    child.wait()
    elapsed = perf_counter_ns() - begin
    if failure is not None:
        require(child.returncode == 2 and err == (failure+"\n").encode() and out in (b"", READY),
                "incorrect refusal for "+failure)
        return None
    require(child.returncode == 0 and not err and out.startswith(READY), "scoring process failed")
    return out[len(READY):], elapsed


if __name__ == "__main__":
    raw = sys.stdin.buffer.read(32773)
    n = unpack_from("<I", raw)[0]
    require(0 < n <= 16384 and 0 < len(raw)-4-n <= 16384, "state size")
    switch(Path(sys.argv[1]), raw[4:4+n], raw[4+n:], int(sys.argv[2]))
