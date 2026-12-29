#!/usr/bin/env python3
"""Exact, small, whole-domain replication planner. Trusted lab inputs only."""
import argparse
from hashlib import sha256
from io import BytesIO
from itertools import combinations, product
import json
from pathlib import Path
import re


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    out = dict(pairs)
    require(len(out) == len(pairs), "repeated field")
    return out


def read(path):
    with Path(path).open("rb") as f:
        raw = f.read(1_048_577)
    require(0 < len(raw) <= 1_048_576, "input size")
    return json.loads(raw, object_pairs_hook=unique)


class Reader(BytesIO):
    def take(self, n):
        b = self.read(n)
        require(len(b) == n, "short declaration")
        return b

    def num(self, n):
        return int.from_bytes(self.take(n), "big")

    def context(self):
        family = self.take(self.num(1))
        require(re.fullmatch(rb"[a-zA-Z0-9._-]{1,64}", family), "family")
        return (family,) + tuple(self.take(32) for _ in range(5))


def pinned(ident, kind, wire):
    raw = bytes.fromhex(wire)
    actual = sha256(b"trnm.cell-" + kind.encode() + b".v1\0" + raw).hexdigest()
    require(ident == actual, kind + " pin")
    return raw


def manifest(ident, wire):
    raw = pinned(ident, "manifest", wire)
    r = Reader(raw)
    require(r.take(4) == b"TCM1", "manifest header")
    ctx = r.context()
    n, digest, chunk = r.num(8), r.take(32), r.num(4)
    require(16384 <= chunk <= 4194304 and chunk & (chunk - 1) == 0 and 0 < n <= chunk,
            "single-chunk members only")
    require(r.num(4) == 1 and r.num(4) == n and r.take(32) == digest and not r.read(),
            "single-chunk coverage")
    return ctx, digest.hex(), n, len(raw)


def closure(wire, entries):
    """Read the two exact owner-declared member lists. Rust remains the format verifier."""
    c = Reader(wire)
    require(c.take(4) == b"TCD1", "closure header")
    generation = c.num(8)
    c.take(32)
    r = Reader(c.take(c.num(4)))
    require(r.take(4) == b"TCR1", "release header")
    ctx = r.context()
    count = r.num(4)
    require(0 < count <= len(entries), "release size")
    ids = [r.take(32).hex() for _ in range(count)]
    require(not r.read() and sorted(set(ids)) == ids, "release coverage")
    c.take(2 * c.num(2))
    require(c.num(2) == count, "file count")
    files = []
    for _ in range(count):
        c.take(c.num(2) + 1)  # path and role, used only by the native loader
        key, digest, size = c.take(32).hex(), c.take(32).hex(), c.num(8)
        require(key in entries and entries[key][:3] == (ctx, digest, size), "context or file pin")
        files.append(key)
        c.take(2 * c.num(2))
    require(not c.read() and sorted(files) == ids, "file coverage")
    return generation, ctx, ids


def catalog(data):
    require(set(data) == {"versions", "manifests"} and 1 <= len(data["versions"]) <= 8
            and 1 <= len(data["manifests"]) <= 16, "catalog limits")
    entries = {k: manifest(k, v) for k, v in data["manifests"].items()}
    releases, used = {}, set()
    for v in data["versions"]:
        require(set(v) == {"version", "model_root", "environment", "tmr1", "tcd1"}
                and re.fullmatch("[0-9a-f]{128}", v["version"]) and v["version"] not in releases,
                "unique operator-supplied version label")
        root = Reader(pinned(v["model_root"], "model-release-root", v["tmr1"]))
        require(root.take(4) == b"TMR1", "root header")
        gen, ctx, m = closure(root.take(root.num(4)), entries)
        root.take(32)
        root.take(32 * root.num(1))
        require(not root.read(), "root framing")
        env = pinned(v["environment"], "dependency-closure", v["tcd1"])
        e_gen, e_ctx, e = closure(env, entries)
        require(ctx[-1].hex() == v["environment"] and ctx[0] == e_ctx[0] and e_gen == gen,
                "same-generation environment profile")
        used.update(m + e)
        releases[v["version"]] = sorted({entries[key][1] for key in m + e})
    require(set(entries) == used, "only exact union of declared manifests")
    groups = {}
    for k in sorted(entries):
        _, h, n, length = entries[k]
        group = groups.setdefault(h, dict(payload=n, manifests={}, logical=n + 32,
                                          connections=1, responses=n + 9))
        require(group["payload"] == n, "payload length")
        group["manifests"][k] = length
        group["logical"] += length + 32
        group["connections"] += 1
        group["responses"] += length + 9
    return dict(sorted(groups.items(), key=lambda x: (-x[1]["logical"], x[0]))), releases


def schedule(groups, holders, lost, policy):
    """Assign each replacement group to one original survivor. No repair relay."""
    lost = set(lost)
    jobs, calls, responses = [], 0, 0
    for h, g in groups.items():
        sources = tuple(s for s in holders[h] if s not in lost)
        if not sources:
            return None
        for dst in sorted(lost.intersection(holders[h])):
            jobs.append((h, dst, sources))
            calls += g["connections"]
            responses += g["responses"]
    if calls > policy["total_connections"] or responses > policy["total_responses"]:
        return None
    jobs.sort(key=lambda x: (len(x[2]), -groups[x[0]]["responses"]))
    budget = [[policy["source_connections"], policy["source_responses"]]
              for _ in range(policy["domains"])]
    actions = []

    def assign(i):
        if i == len(jobs):
            return True
        h, dst, donors = jobs[i]
        c, b = groups[h]["connections"], groups[h]["responses"]
        for src in donors:
            bal = budget[src]
            if c > bal[0] or b > bal[1]:
                continue
            bal[0] -= c
            bal[1] -= b
            actions.append([src, dst, h])
            if assign(i + 1):
                return True
            actions.pop()
            bal[0] += c
            bal[1] += b
        return False

    if assign(0):
        return dict(lost=sorted(lost), actions=actions, connections=calls, responses=responses)
    return None


def plan(data, policy):
    require(set(policy) == {"domains", "losses", "logical", "chunks", "manifests",
                           "source_connections", "source_responses", "total_connections",
                           "total_responses"} and all(type(k) is int and 0 < k <= 2**30
                                                      for k in policy.values()), "finite policy")
    d, f = policy["domains"], policy["losses"]
    require(3 <= d <= 4 and 1 <= f <= min(d - 2, 2)
            and max(policy["chunks"], policy["manifests"]) <= 1048576, "policy limits")
    groups, releases = catalog(data)
    choices = list(combinations(range(d), f + 1))
    cases = len(choices) ** (len(groups) - 1)
    require(cases <= 100000 and len(groups) <= 8, "outside enumeration limit")
    failures = [s for n in range(1, f + 1) for s in combinations(range(d), n)]
    best, witness = None, None
    # Domains and budgets are homogeneous. Permuting their labels fixes the first group.
    for rest in product(choices, repeat=len(groups) - 1):
        holders = dict(zip(groups, (choices[0],) + rest))
        loads, rows, manifests = [0] * d, [0] * d, [0] * d
        for h, g in groups.items():
            for i in holders[h]:
                loads[i] += g["logical"]
                rows[i] += 1
                manifests[i] += len(g["manifests"])
        if (max(loads) > policy["logical"] or max(rows) > policy["chunks"]
                or max(manifests) > policy["manifests"] or not min(rows)):
            continue
        score = tuple(sorted(loads, reverse=True))
        if best is not None and score >= best:
            continue
        if any(all(i in holders[h] for h in hs) for hs in releases.values() for i in range(d)):
            continue
        repairs = []
        for missing in failures:
            repair = schedule(groups, holders, missing, policy)
            if repair is None:
                break
            repairs.append(repair)
        else:
            best = score
            witness = dict(holders={h: list(v) for h, v in holders.items()}, logical=loads,
                           chunks=rows, manifests=manifests, repairs=repairs)
    return dict(schema="trnm.lab.retention.single.chunk.v1", policy=policy, layout=witness,
                enumerated=cases, groups=groups, releases=releases, execution_authority=False)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("catalog")
    cli.add_argument("policy")
    args = cli.parse_args()
    print(json.dumps(plan(read(args.catalog), read(args.policy)), sort_keys=True))
