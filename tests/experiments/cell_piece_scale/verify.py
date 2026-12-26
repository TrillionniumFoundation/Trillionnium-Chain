"""Offline arithmetic, composition and counter checks for the bounded BEP52 comparison."""
import argparse
import array
from collections import Counter, defaultdict
from fractions import Fraction
import json
from pathlib import Path
from statistics import median
import sys

from probe import (HERE, LIBS, SNAP, check, compact, libraries, scripts, sha, source_id)
from fixture import frame, h, u16, u32, u64

N = 4194304
MIB = 1048576
K = 16384
WIDTHS = [16, 64, 512, 1024, 4096]


def tensor(data):
    body = b'{"w":{"dtype":"F32","shape":[%d],"data_offsets":[0,%d]}}' % (len(data)//4, len(data))
    body += b" "*(-len(body) % 8)
    return len(body).to_bytes(8, "little") + body + data


def files():
    """Independent raw model generator. Retain only digests and piece lengths."""
    initial = array.array("f", range(1, N+1))
    if sys.byteorder != "little":
        initial.byteswap()
    data = bytearray(initial)
    del initial
    check(len(data) == N*4, "native F32 width")
    for change in range(3):
        mask = range(128+512*(change-1), N, N//16) if change else ()
        for i in mask:
            data[4*i+3] ^= 128
        logical = h(data).hex()
        for split in (False, True):
            if split:
                hot, base = bytearray(), bytearray()
                start = 0
                for i in range(128, N, N//16):
                    base.extend(memoryview(data)[start:4*i])
                    hot.extend(data[4*i:4*i+4])
                    start = 4*i+4
                base.extend(memoryview(data)[start:])
                rules = b'{"layout":"split","length":4194304,"start":128,"stride":262144}'
                objects = [(b"base.safetensors", 1, tensor(base)), (b"hot.safetensors", 4, tensor(hot))]
                del base, hot
            else:
                rules = b'{"layout":"dense","length":4194304}'
                objects = [(b"base.safetensors", 1, tensor(data))]
            objects += [(b"rules.json", 6, rules), (b"runtime.bin", 6, b"scale-fixture-runtime")]
            for ki in WIDTHS:
                row = []
                for name, role, payload in objects:
                    chunks = []
                    for i in range(0, len(payload), ki*1024):
                        piece = memoryview(payload)[i:i+ki*1024]
                        chunks.append((h(piece), len(piece)))
                    row.append((name, role, len(payload), h(payload), chunks))
                yield (ki*1024, split, change), (row, logical, h(rules))
            del objects
        for i in mask:
            data[4*i+3] ^= 128


def make_manifest(f, context, width):
    _, _, size, digest, pieces = f
    raw = (b"TCM1"+context+u64(size)+digest+u32(width)+u32(len(pieces))+
           b"".join(u32(n)+k for k, n in pieces))
    return h(b"trnm.cell-manifest.v1\0"+raw), raw, f


def closure(ctx, gen, profile, members):
    entry = b"TCR1"+ctx+u32(len(members))+b"".join(sorted(m[0] for m in members))
    raw = b"TCD1"+u64(gen)+bytes([profile])*32+frame(entry)+u16(1)+u16(0)+u16(len(members))
    for i, (key, _, (name, role, size, digest, _)) in enumerate(members):
        deps = range(1, len(members)) if i == 0 else ()
        raw += u16(len(name))+name+bytes([role])+key+digest+u64(size)
        raw += u16(len(deps))+b"".join(u16(j) for j in deps)
    return raw


def identity(files, rule, width, parent):
    prefix = b"\x0acell-scale"+b"\x01"*32
    ec = prefix+b"".join(bytes([i])*32 for i in range(2, 6))
    runtime = make_manifest(files[-1], ec, width)
    env = closure(ec, 1, 6, [runtime])
    env_key = h(b"trnm.cell-dependency-closure.v1\0"+env)
    ctx = prefix+(parent[0] if parent else b"\x02"*32)+b"\x03"*32+rule+env_key
    model = [make_manifest(f, ctx, width) for f in files[:-1]]
    body = closure(ctx, 2 if parent else 1, 7, model)
    root = b"TMR1"+frame(body)+h(b"trnm.cell-model-router-roster.v1\0"+u16(0))
    root += b"\x01"+parent[0] if parent else b"\x00"
    rid = h(b"trnm.cell-model-release-root.v1\0"+root)
    all_members = sorted(model+[runtime])
    v1 = b"TCV1"+frame(root)+frame(env)+u16(len(files))+b"".join(frame(m[1]) for m in all_members)
    n = sum(len(f[4]) for f in files)
    size = sum(f[2] for f in files)
    tcv2 = 10+len(v1)+len(files)*100+n*64
    contract = b"TMT1\x01\x01"+rid+u16(len(model)-1)
    for j in range(len(model)-1):
        count = (N-16*(len(model)-2)) if j == 0 else 16
        contract += u16(j)+u16(1)+u16(1)+b"w\x01\x01"+u64(count)
    tma = b"TMA1"+frame(root)+frame(contract)
    cts = 46+len(v1)+len(tma)
    maps = 52*len(files)+n*32
    return ((rid, len(root)), all_members,
            [size, n, len(v1), tcv2, len(tma), cts, maps, 2047, 3573, parent[1] if parent else 0])


def peer(width, size, count, payload, blocks):
    if blocks == 0:
        return [0]*5
    # Each transcript has one 68 B handshake in each direction. Prefixes count in bytes.
    info = (b"d9:file treed8:cell.bind0:d6:lengthi%de11:pieces root32:" % size+bytes(32)
            + b"eee12:meta versioni2e4:name8:cell.bin12:piece lengthi%dee" % width)
    ext = b"\x14\0d1:md11:ut_metadatai1ee"
    meta = b"\x14\x01d8:msg_typei%de5:piecei0e"
    tx = 68+len(frame(ext+b"e"))+len(frame(meta % 0+b"e"))+10+17*blocks
    rx = 68+len(frame(ext+b"13:metadata_sizei%dee" % len(info)))
    rx += len(frame((meta % 1)+b"10:total_sizei%dee" % len(info)+info))
    rx += 5+(count+7)//8+5+payload+13*blocks
    return [1, tx, rx, 5+blocks, 4+blocks]


def trace(data, generated, summary, timing, tally):
    width, split, rev = data["piece"], data["split"], data["reverse"]
    parent, cas, manifests, wall = None, {}, {}, 0
    check(min(data["elapsed"], data["cpu_us"], data["files"], data["rss_kib"]) > 0, "host counters")
    for phase, row in zip(([0, 2, 1] if rev else [0, 1, 2]), data["reads"], strict=True):
        fileset, logical, rule = generated[width, split, phase]
        root, members, sizes = identity(fileset, rule, width, parent)
        check(row["logical"] == logical and row["change"] == phase and
              row["root"] == root[0].hex() and row["sizes"] == sizes, "all weights, root and declaration sizes")
        if not phase:
            parent = root
        b, n, v1, tcv, tma, cts, mappings, key, grant, old = sizes
        ledger, client, new, calls = [], [0]*5, 0, 0
        for mid, wire, (_, _, length, digest, parts) in members:
            manifests[mid] = len(wire)
            missing = [(k, size) for k, size in parts if k not in cas]
            payload = sum(size for _, size in missing)
            count = sum((size+K-1)//K for _, size in missing)
            cas.update(parts)
            remote = peer(width, length, len(parts), payload, count)
            a, x, y, i, o = remote
            check(x <= 18*MIB and y <= 18*MIB and i+o <= 2200, "per-seed allowance")
            client = [left+right for left, right in zip(client, [a, y, x, o, i-a], strict=True)]
            ledger.append([digest.hex(), len(parts)-len(missing), len(missing), payload, remote])
            new += payload
            calls += count
        usage = [sum(cas.values())+sum(manifests.values())+32*(len(cas)+len(manifests)),
                 len(cas), len(manifests)]
        check(row["tally"] == dict(rows=ledger, client=client, verified=[1, 1, b, n])
              and row["cache"] == usage, "both ledgers, readback, cache")
        conn, rx, tx, used, sent = client
        check(0 < conn <= 4 and 0 < max(rx, tx) <= 18*MIB and used+sent <= 2200, "session bounds")
        check(new == (b if not phase else 128 if split and phase == 1 else min(16*width, 16*MIB)),
              "matched sparse edit payload")
        pub, start, fetch, complete, auth, end = row["ns"]
        check(0 < pub < 30*10**9 and min(fetch, start) > 0 and
              start+fetch < complete < auth < end < 30*10**9, "clock bounds")
        wall += pub+end
        # Measured binary lengths for already local owner objects plus the composition fields.
        local = tcv+tma+34+mappings+key+grant+old
        check(cts == tma+v1+46, "snapshot encoding")
        key = (width//1024, "split" if split else "dense", ["initial", "hit", "miss"][phase])
        base = [new, calls, rx+tx, local, rx+tx+local]
        check(summary.setdefault(key, base) == base, "same bytes under reversed order")
        timing[key].append((fetch, end))
        tally.update(transfers=1, payload=new, blocks=calls, connections=conn, rx=rx, tx=tx,
                     owner_objects=local, scanned=b, typed=N, fetch_ns=fetch, receiver_ns=end)
    check(0 < wall < data["elapsed"], "process time")


def hypothetical():
    # Width feasibility only. F32 word count, 8-aligned header, rules and environment are counted.
    output, serial = {}, {}
    for gib in (1, 4, 8, 15, 16):
        raw = gib*1024*MIB
        hdr = b'{"w":{"dtype":"F32","shape":[%d],"data_offsets":[0,%d]}}' % (raw//4, raw)
        length = raw+8+len(hdr)+(-len(hdr) % 8)
        members = (length, len(b'{"layout":"dense","length":%d}' % (raw//4)), len(b"scale-fixture-runtime"))
        eligible = []
        for exponent in range(14, 23):
            piece = 2**exponent
            if (sum(members) <= 16*1024*MIB and
                    sum((n+piece-1)//piece for n in members) <= 4096):
                eligible.append(piece)
        output[gib] = min(eligible)//1024 if eligible else None
        if eligible:
            calls = sum((n+K-1)//K for n in members)
            serial[gib] = [calls, calls*10, calls*100]
    check(output == {1: 512, 4: 2048, 8: 4096, 15: 4096, 16: None}, "GiB piece floor")
    return dict(min_piece_kib=output, blocks_ms10_ms100=serial)


def frontier(summary, initial):
    # Weighted byte objective per warm request plus optional one-time initial fill.
    lines = {}
    for piece in WIDTHS:
        for layout in ("dense", "split"):
            cold, hit, miss = [summary[piece, layout, phase][-1] for phase in ("initial", "hit", "miss")]
            lines[f"{piece}-{layout}"] = (miss+initial*cold, hit-miss)
    spans = {}
    for name, (a, b) in lines.items():
        lo, hi = Fraction(0), Fraction(1)
        for c, d in lines.values():
            if b < d:
                lo = max(lo, Fraction(c-a, b-d))
            elif b > d:
                hi = min(hi, Fraction(c-a, b-d))
            elif c < a:
                hi = -1
        if lo < hi:
            spans[name] = [lo, hi]
    check(sum(hi-lo for lo, hi in spans.values()) == 1, "exact lower envelope")
    # Cross-check a finite grid with direct all-choice evaluation.
    for j in range(1001):
        p = Fraction(j, 1000)
        best = min(a+b*p for a, b in lines.values())
        check(any(lo <= p <= hi and lines[k][0]+p*lines[k][1] == best
                  for k, (lo, hi) in spans.items()), "byte-optimal ranges")
    return {k: list(map(str, v)) for k, v in spans.items()}


def verify(folder, work, cache):
    data = json.loads((folder/"receipt.json").read_bytes())
    check(data["scripts"] == scripts() and data["build"] == source_id() and data["snap"] == SNAP
          and data["nice"] == 10 and data["jobs"] == 1 and data["rust"].startswith("rustc 1.95.0 ")
          and set(data["libs"]) == set(LIBS) and
          all(len(bytes.fromhex(d)) == 32 for d in [*data["libs"].values(), data["binary"]]),
          "source and receipt")
    if work:
        check(sha(work/"scale") == data["binary"] and sha(work/"scale.rs") == data["scripts"]["scale.rs"]
              and data["libs"] == {name: sha(p) for name, p in libraries((cache or work).resolve()).items()},
              "build artifacts")
    first = [(width*1024, alternate, False) for j, width in enumerate(WIDTHS)
             for alternate in (bool(j % 2), not bool(j % 2))]
    order = first+[(w, s, True) for w, s, _ in reversed(first)]
    check(sorted(data["cases"]) == [f"case-{i:02d}.json" for i in range(len(order))], "case count")
    generated = dict(files())
    summary, timing, total = {}, defaultdict(list), Counter()
    peaks, lengths = [], []
    for j, config in enumerate(order):
        name = f"case-{j:02d}.json"
        path = folder/name
        check(sha(path) == data["cases"][name], name)
        item = json.loads(path.read_bytes())
        check((item["piece"], item["split"], item["reverse"]) == config, "execution order")
        trace(item, generated, summary, timing, total)
        peaks.append(item["rss_kib"])
        lengths.append(item["files"])
    table = []
    for k in sorted(summary):
        samples = timing[k]
        check(len(samples) == 2, "two orders")
        ms = [round(median(pair)/1e6, 3) for pair in zip(*samples)]
        table.append([*k, *summary[k], *ms])
    groups = {}
    for name in ("dense", "split"):
        for phase in ("initial", "hit", "miss"):
            keys = [k for k in summary if k[1:] == (name, phase)]
            samples = [pair for k in keys for pair in timing[k]]
            payload = sum(summary[k][0]*len(timing[k]) for k in keys)
            durations = [sum(t) for t in zip(*samples)]
            medians = [round(median(t)/1e6, 4) for t in zip(*samples)]
            groups[f"{name}-{phase}"] = dict(count=len(samples), payload=payload, median_ms=medians,
                fetch_Bps=round(payload*1e9/durations[0]),
                typed_logical_Bps=round(len(samples)*4*N*1e9/durations[1]))
    return dict(status="PASS", totals=total, groups=groups, max_rss_kib=max(peaks), max_final_files=max(lengths),
                fs=data["fs"], scale_bounds=hypothetical(), table=table,
                byte_model=dict(warm=frontier(summary, 0), pair=frontier(summary, 1)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--records", type=Path, default=HERE/"records")
    p.add_argument("--cached", type=Path)
    p.add_argument("--work", type=Path)
    a = p.parse_args()
    print(compact(verify(a.records, a.work, a.cached)).decode())
