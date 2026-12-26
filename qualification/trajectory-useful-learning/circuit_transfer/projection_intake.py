"""Read the public experiment as numeric data only. Do not import the producer."""
from base64 import b64decode, b64encode
from hashlib import sha256
from pathlib import Path
import json
import struct
import sys

FLEET = "8d9f342cf7c6aef6656ff58a8c28385ec027f0ba83829990345117b6025a95f6"
PROGRAM = "b0821f1ea5f567ec7d07335c258685689b7e446abfc5f540e63cfda433d962eb"
WIDTH = {"airline": 14, "retail": 15}
DIM = 16
Q = 2**24


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def canon(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def sha(b):
    return sha256(b).hexdigest()


def decode(fmt, n, data):
    b = b64decode(data, validate=True)
    require(len(b) == n*struct.calcsize("<"+fmt) and b64encode(b).decode() == data, "encoding")
    return struct.unpack("<%d%s" % (n, fmt), b)


def files(folder, receipt):
    mode, role = receipt["stage"], receipt["i"]
    require(mode in ("source", "merge") and role in range(4), "job")
    prefix = mode+str(role)
    script = (folder/(prefix+".py")).read_bytes()
    answer = (folder/(prefix+".json")).read_bytes()
    require(sha(script) == receipt["script_sha256"] and sha(answer) == receipt["reply_sha256"]
            and len(script) == receipt["input_bytes"] and len(answer) == receipt["output_bytes"]
            and receipt["state"] == "succeeded" and receipt["exit_code"] == 0
            and receipt["output_complete"] and not any(receipt["log_truncated"].values()), "files")
    program, suffix = script.rsplit(b"\nprint(execute('", 1)
    require(sha(program) == PROGRAM and suffix.endswith(b"'))\n"), "worker")
    payload = b64decode(suffix[:-4], validate=True)
    job, msg = json.loads(payload), json.loads(answer)
    require(payload == canon(job) and sha(payload) == msg["request"] and job["mode"] == mode
            and job["role"] == msg["role"] == role and job["version"] == "story-last-public-q14-v1"
            and msg["cpu_ns"] == receipt["cpu_ns"] and set(job["domains"]) == set(WIDTH), "linkage")
    return job["domains"], msg["result"]


def from_rows(src, width):
    n = DIM + width
    values = decode("i", 64*n, src["rows"])
    require(max(map(abs, values)) < 2**24, "Q14 magnitude")
    # Build the whole cross-product one row at a time. Includes the lower target block.
    matrix = [[0]*n for _ in range(n)]
    for start in range(0, len(values), n):
        v = values[start:start+n]
        for i in range(n):
            for j in range(n):
                matrix[i][j] += v[i]*v[j]
    return tuple(x for i, row in enumerate(matrix[:DIM]) for x in row[:i+1]+row[DIM:])


def collect(folder, hepta):
    b = (hepta/"projection_fleet.json").read_bytes()
    require(sha(b) == FLEET, "published run")
    fleet = json.loads(b)
    jobs = {(r["stage"], r["i"]): files(folder, r) for r in fleet["receipts"]}
    require(len(jobs) == 8, "job count")
    packet = {}
    for domain, width in WIDTH.items():
        leaves = []
        for i in range(4):
            before, after = jobs["source", i]
            msg, src = after[domain], before[domain]
            data = from_rows(src, width)
            require(msg["n"] == 64 and msg["role"] == i and src["contract"] == msg["contract"]
                    and data == decode("q", len(data), msg["moments"]), "source moments")
            leaves.append(msg)
        require(len({v["contract"] for v in leaves}) == 1, "mixed contracts")
        protection = []
        answers = {}
        for i in range(4):
            job, reply = jobs["merge", i]
            d = job[domain]
            protection.append(d["protect"])
            require(d["contract"] == leaves[0]["contract"], "protection tag")
            require([r["held"] for r in d["jobs"]] == [j for j in range(4) if (i-j) % 4 in (1, 2)],
                    "assignment")
            for entry in d["jobs"]:
                h = entry["held"]
                require(entry["parts"] == [v for k, v in enumerate(leaves) if k != h], "wrong sender")
                key = domain+"_"+str(h)
                actual = reply[key]
                require(answers.setdefault(str(h), actual) == actual, "replica disagreement")
        require(len(set(protection)) == 1, "multiple protection matrices")
        packet[domain] = dict(contract=leaves[0]["contract"], protection=protection[0],
                              statistics=[v["moments"] for v in leaves], answers=answers)
    return dict(fleet=FLEET, domains=packet)


if __name__ == "__main__":
    print(json.dumps(collect(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
