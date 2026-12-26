"""Read-only reconstruction of public owner objects, socket ledgers and native observations."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha512
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import statistics
import struct
import sys
import zlib

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.parent / "cell_typed_inference"
sys.path.insert(0, str(PREVIOUS))
spec = spec_from_file_location("typed_oracle", PREVIOUS / "verify.py")
ref = module_from_spec(spec)
spec.loader.exec_module(ref)
check, compact, digest = ref.check, ref.compact, ref.digest
METHODS = ("json", "binary", "zlib", "cache", "miss")


def fingerprint(value):
    return sha512(value).hexdigest()


def image(owner, files):
    # Recreate the binding table from the publisher's five files rather than the received map.
    tcv2, cts1 = [bytes.fromhex(owner[k]) for k in ("content", "snapshot")]
    check(tcv2[:4] == b"TCV2" and cts1[:4] == b"CTS1", "canonical inputs")
    length, = struct.unpack(">I", tcv2[4:8])
    check(tcv2[4:8+length] == cts1[4:8+length] and tcv2[8:12] == b"TCV1",
          "exact common TCV1")
    expected = {f["key"].hex(): f["magnet"] for f in files}
    check(expected == owner["magnets"], "independent magnet bindings")
    ordered = sorted((f["key"], bytes.fromhex(f["magnet"][-64:])) for f in files)
    return (struct.pack(">I", len(tcv2)) + tcv2 + struct.pack(">I", len(cts1)) + cts1
            + struct.pack(">H", len(ordered)) + b"".join(key + topic for key, topic in ordered))


def reproduce(status, raw, binary, dictionary, stream=None):
    if status == "J":
        return raw
    if status == "B":
        return binary
    if stream is not None:
        coded = stream
    elif status == "D":
        encoder = zlib.compressobj(6, zdict=dictionary)
        coded = encoder.compress(binary) + encoder.flush()
    else:
        coded = zlib.compress(binary, level=6)
    decoder = zlib.decompressobj(zdict=dictionary) if status == "D" else zlib.decompressobj()
    check(decoder.decompress(coded) + decoder.flush() == binary and decoder.eof
          and not decoder.unused_data, "full compressed stream")
    return coded


def ipc(row, files, owner, rate):
    costs = row["ipc"]
    # Verify the exact ASCII stdio lengths of all probe invocations, including JSON newlines.
    n = owner["generation"]
    stage = row["mode"]
    seeds = row["seeds"]
    supplied = [files[2], files[4]] if stage == "reuse" else files
    seed_in = sum(len(compact(dict(manifest=f["wire"].hex(), payload=f["data"].hex())))
                  for f in supplied)
    seed_out = sum(len(compact({k: v for k, v in s.items() if k != "usage"}))
                   + len(compact(s["usage"])) + 2 for s in seeds.values())
    packet = dict(owners=[owner])
    scope = sorted([*row["udp"], *(s["port"] for s in seeds.values())])
    fetch = dict(**packet, cold=stage != "origin", scope=scope, bootstrap=row["udp"][0],
                 operations=["0"*64]*3, transactions=["0"*16]*10)
    command, extra = ("train", dict(rate=rate)) if n == 2 else ("cold", {})
    expected = dict(seed=[seed_in, seed_out],
                    issue=[len(compact(packet)), len(compact(dict(issued=n)))+1],
                    transfer=[len(compact(fetch)), len(compact(row["report"]))+1])
    expected[command] = [len(compact(dict(**packet, **extra))), len(compact(row["typed"]))+1]
    check(expected == costs, "local process adapter accounting")
    return sum(sum(v) for v in costs.values())


def measured(row, method, owner, files, previous, identities, timing, streams):
    c = row["control"]
    raw = compact(owner)
    binary = image(owner, files)
    stage = row["mode"]
    status = {"json": "J", "binary": "B", "zlib": "Z", "cache": "N", "miss": "N"}[method]
    if stage == "reuse" and status == "N":
        status = "D" if method == "cache" else "M"
    key = previous if status in ("D", "M") else b""
    sample = None
    if streams is not None and status not in ("J", "B"):
        sample = streams[c["body_digest"]]
    stream = reproduce(status, raw, binary, key, sample)
    check(c["status"] == status and c["owner_digest"] == fingerprint(raw), "reconstructed identity")
    check([c["dictionary_id"], c["dictionary_bytes"]] ==
          [fingerprint(key) if key else "", len(key)], "prior public dictionary")
    check([c["wire_bytes"], c["owner_bytes"], c["body_bytes"]] ==
          [len(binary), len(raw), len(stream)], "metadata size")
    check(c["body_digest"] == fingerprint(stream), "public stream digest and zlib reproduction")
    check([c["cpk"], c["cpv"]] == [2047, 3573], "complete roster and grant")
    for name in ("cpk_digest", "cpv_digest"):
        stamp = bytes.fromhex(c[name])
        check(len(stamp) == 64 and stamp not in identities[name], "distinct credential delivery")
        identities[name].add(stamp)
    ports = set(row["udp"]) | {s["port"] for s in row["seeds"].values()}
    check(c["endpoint"] not in ports and 0 < c["endpoint"] < 65536, "distinct control TCP")
    # All frames include a four-byte envelope. Host sends complete independent pins.
    host_tx = 4+4+1
    host_rx = (4+4+1+32+32+8+8 + 3*32+3*64 + 64 + 4+2047
               + 1+6*len(ports) + 6+6)
    tcp_tx = 4+4+1+64 + (64 if key else 0)
    tcp_rx = 4+4+1+4+len(stream)+4+3573
    check(c["host"] == [host_rx, host_tx, host_tx, host_rx]
          and c["tcp"] == [tcp_rx, tcp_tx, tcp_tx, tcp_rx], "both control directions")
    times = c["ns"]
    check(set(times) == {"host", "query", "encode", "decode", "exchange"}
          and min(times.values()) > 0 and 2*times["exchange"] >= sum(times.values())
          and row["ready_ns"] >= times["exchange"] + row["report"]["elapsed_ns"], "nested clocks")
    for key, value in times.items():
        timing[key].append(value)
    timing["ready"].append(row["ready_ns"])
    return host_rx+host_tx, tcp_rx+tcp_tx


def trial(block, method, arm, order, identities, timing, observed, totals, streams):
    check(block["method"] == method and block["arm"] == arm, "matched arms")
    generation, rate = (3, 2.) if arm == "normal" else (4, .125)
    a, parent = ref.release(2)
    learning = ref.update(a, rate)
    b, child = ref.release(generation, learning["update"], bytes.fromhex(parent["root"]))
    check([f["data"] == g["data"] for f, g in zip(a, b, strict=True)] ==
          [True, True, False, True, False], "exact same workload")
    check(not set(parent["magnets"]).intersection(child["magnets"]), "all manifest locators change")
    check(len(set(parent["magnets"].values()).intersection(child["magnets"].values())) == 3,
          "three stable BEP52 topics")
    previous = image(parent, a)
    installed = block["installed"]
    if method in ("cache", "miss"):
        check(installed["ns"] > 0 and installed == dict(
            object_bytes=len(previous), key_chars=128, installed_bytes=2*len(previous),
            publisher_retained=method == "cache", ns=installed["ns"]), "separate cache files")
        timing["install"].append(installed["ns"])
        totals.update(index_file_bytes=installed["installed_bytes"])
    else:
        check(installed is None, "uncached control")
    check([r["mode"] for r in block["runs"]] == order, "matched transfer order")
    for row in block["runs"]:
        stage = row["mode"]
        files, owner = (a, parent) if stage == "origin" else (b, child)
        usage = Counter()
        ref.transfer(row, files, owner, a if stage == "reuse" else [], usage)
        if stage == "origin":
            expected = dict(authorized=ref.authorization(2, 121), training=learning, revision=1,
                            before=ref.evaluation(a, 2), pool=[*ref.inventory(a), 2])
        else:
            expected = dict(authorized=ref.authorization(generation, 123),
                            result=ref.evaluation(b, generation), pool=[*ref.inventory(b), 2])
            check(expected["result"]["correct"] == [16, 16 if arm == "normal" else 8],
                  "typed candidate output")
        check(row["typed"] == expected, "all typed values and second authorization")
        host, tcp = measured(row, method, owner, files, previous, identities, timing, streams)
        stdio = ipc(row, files, owner, rate)
        total = host + tcp + usage["rx"] + usage["tx"]
        observed[method, arm, stage] = total
        totals.update(usage)
        totals.update(transfers=1, cpv4_scans=2, cpv4_reserved_bytes=2*16732,
                      trusted_host=host, metadata_tcp=tcp, delivery=total, local_stdio=stdio,
                      hidden_values=16*4, logits=16*2)


def verify(folder, vectors=False):
    data = json.loads((folder / "metadata.json").read_text())
    streams = None
    if vectors:
        path = HERE / "public-streams.json"
        check(digest(path) == "0fe6c0b1e051c584c8ccd4ca69589c7d8b519b8eeb2eca12bb3d00fda9887257",
              "archived public streams")
        streams = {k: bytes.fromhex(v) for k, v in json.loads(path.read_text()).items()}
        check(len(streams) == 5 and all(fingerprint(v) == k for k, v in streams.items()),
              "compressed body digests")
    else:
        check(data["zlib"] == zlib.ZLIB_RUNTIME_VERSION,
              "zlib version differs, use --vectors for the retained records")
    check(data["source"] == "660e56ddb933c9a30740599d86ea932d07dc6f5e" and
          data["lock"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
          "pinned source and lock")
    if data["libraries"] is not None:
        check(data["libraries"]["trnm_data_availability"] ==
              "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4", "baseline")
    for name, directory, files in (
            ("probe", HERE, ("run.py", "control.py")),
            ("typed", PREVIOUS, ("model.py", "inference.rs", "forward.rs", "run.py", "verify.py")),
            ("previous", ref.BASE, ("run.py", "fixture.py", "retrieve.rs"))):
        check(data[name] == {k: digest(directory / k) for k in files}, f"{name} source files")
    if (ROOT / "trillionnium").exists():
        native = ROOT / "trillionnium/crates/trnm-data-availability/src/cell"
        check(data["native"] == {k: digest(native / k) for k in (*ref.NATIVE, "pq.rs")}
              and digest(ROOT / "trillionnium/Cargo.lock") == data["lock"], "local source tree")
    totals, identities, timing, observed = Counter(), defaultdict(set), defaultdict(list), {}
    check(set(data["records"]) == {m+".jsonl" for m in METHODS}, "all record files")
    for i, method in enumerate(METHODS):
        path = folder / (method + ".jsonl")
        check(digest(path) == data["records"][path.name], "log fingerprint")
        arms = ("normal", "small") if i % 2 == 0 else ("small", "normal")
        for j, (line, arm) in enumerate(zip(path.read_text().splitlines(), arms, strict=True)):
            order = ["origin", "cold", "reuse"] if j == 0 else ["origin", "reuse", "cold"]
            trial(json.loads(line), method, arm, order, identities, timing, observed, totals, streams)
    check(len(observed) == totals["transfers"] == 30 and totals["cpv4_scans"] == 60
          and all(len(v) == 30 for v in identities.values()), "fresh credential and run coverage")
    check(totals["delivery"] == totals["trusted_host"] + totals["metadata_tcp"]
          + totals["rx"] + totals["tx"], "aggregate byte conservation")
    stages = ("origin", "cold", "reuse")
    matrix = {}
    for arm in ("normal", "small"):
        m = {name: [observed[name, arm, stage] for stage in stages] for name in METHODS}
        check(m["zlib"][:2] == m["cache"][:2] == m["miss"][:2]
              and m["miss"][2] == m["zlib"][2]+64
              and m["cache"][2] < m["zlib"][2], "isolated index charge")
        matrix[arm] = m
    clocks = {k: round(statistics.median(values)/1000, 3) for k, values in timing.items()}
    print(json.dumps(dict(status="PASS", stages=stages, delivery_bytes=matrix, totals=totals,
                          median_us=clocks, zlib=data["zlib"], vectors=vectors), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=HERE / "records")
    parser.add_argument("--vectors", action="store_true",
                        help="decode the five archived public streams instead of recompressing")
    args = parser.parse_args()
    verify(args.folder, args.vectors)
