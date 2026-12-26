"""Independent public TCA3 and CVA3 reconstruction plus observed restart accounting."""
import argparse
from collections import Counter
from hashlib import sha256, sha512
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TYPED = HERE.parent / "cell_typed_inference"
sys.path.insert(0, str(TYPED))
spec = spec_from_file_location("typed_math", TYPED / "verify.py")
ref = module_from_spec(spec)
spec.loader.exec_module(ref)
check, digest, compact = ref.check, ref.digest, ref.compact
SOURCES = (*ref.NATIVE, "pq.rs", "version_retention.rs", "version_retention/codec.rs",
           "version_retention/catalog.rs", "retention.rs")
CASES = (("normal", "full"), ("small", "grant"), ("small", "full"), ("normal", "grant"))


def u64(x):
    return x.to_bytes(8, "big")


def u32(x):
    return x.to_bytes(4, "big")


def frame(raw):
    return u32(len(raw)) + raw


def repeat(x):
    return bytes([x])*32


def h(data):
    return sha256(data).digest()


def reference(files, owner):
    """Construct a single-release TCA3 contract and both CVA3 catalog events from first principles."""
    n = owner["generation"]
    snapshot = bytes.fromhex(owner["snapshot"])
    contents = bytes.fromhex(owner["content"])
    version_length = int.from_bytes(contents[4:8], "big")
    version = contents[8:8+version_length]
    check(snapshot[:4] == b"CTS1" and snapshot[4:8+version_length] == frame(version), "shared TCV1")
    tma = snapshot[12+version_length:-34]
    check(snapshot[8+version_length:-34] == frame(tma) and tma.startswith(b"TMA1")
          and snapshot[-34:] == bytes([0, 3]) + repeat(8), "retained TMA1 and composition")
    env = bytes.fromhex(owner["environment"])
    shared = b"\x14local-cell-retrieval" + b"".join(repeat(i) for i in range(1, 5))
    model_pin = (bytes.fromhex(owner["model"]) + shared + env + u64(n) + repeat(7)
                 + bytes([2, 1, 6]) + u64(16687) + u64(5))
    env_pin = env + shared + repeat(5) + u64(n) + repeat(6) + bytes([1, 6]) + u64(45) + u64(1)
    ordered = sorted(files, key=lambda item: item["key"])
    base = n * 10
    operation = repeat(base)
    wire = (b"TCA3" + operation + repeat(base+100) + repeat(8) + repeat(9)
            + bytes([0, 0, 0, 1]) + u64(10) + u64(200) + u64(199) + frame(version)
            + model_pin + env_pin + bytes([1]) + frame(tma) + bytes([0, 0, 5]))
    arena = b""
    for i, f in enumerate(ordered, 1):
        payload = f["data"]
        wire += (repeat(base+i) + repeat(base+100+i) + u64(10) + u64(200) + u64(len(payload))
                 + bytes([0]) + frame(f["wire"]))
        arena += payload + bytes((-len(payload)) % 4096)
    check(len(wire) == 6121 and len(arena) == 36864, "profile geometry")
    prefix = b"trnm.cell-version-retention-"
    store = repeat(77)
    contract = h(prefix + b"contract.v3\0" + store + wire)
    anchor = h(prefix + b"genesis.v3\0" + store + u64(len(arena)) + u32(5) + u32(1) + u64(1 << 20))
    for number, state in [(1, 0), (2, 1)]:
        anchor = h(prefix + b"event.v3\0" + store + u64(number)
                   + operation + contract + bytes([state]) + anchor)
    floor = b"CVA3" + u64(2) + anchor
    return wire, arena, operation.hex(), floor.hex()


def evidence(meta):
    check(meta["source"] == "660e56ddb933c9a30740599d86ea932d07dc6f5e" and
          meta["lock"] == "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
          "source and dependency lock")
    if meta["libraries"] is not None:
        check(meta["libraries"]["trnm_data_availability"] ==
              "54e5b0d859e35b72c23244274600e5eb227f395e12481e00b2b30ccb0dd0dbf4", "baseline")
    for name, directory, paths in (
            ("probe", HERE, ("run.py", "recovery.rs")),
            ("typed", TYPED, ("run.py", "model.py", "inference.rs", "forward.rs", "verify.py")),
            ("previous", ref.BASE, ("run.py", "fixture.py", "retrieve.rs"))):
        check(meta[name] == {p: digest(directory / p) for p in paths}, name)
    if (ROOT / "trillionnium").exists():
        path = ROOT / "trillionnium/crates/trnm-data-availability/src/cell"
        check(meta["native"] == {f: digest(path / f) for f in SOURCES}
              and digest(ROOT / "trillionnium/Cargo.lock") == meta["lock"], "native sources")


def identity(value, used):
    check(len(bytes.fromhex(value)) == 64 and value not in used, "distinct recorded identity")
    used.add(value)


def trial(d, arm, first, totals, credentials, rosters):
    n, rate = (3, 2.) if arm == "normal" else (4, .125)
    start, parent = ref.release(2)
    files, owner = ref.release(n, ref.update(start, rate)["update"], bytes.fromhex(parent["root"]))
    check(d["arm"] == arm and d["incoming"]["mode"] == "cold", "workload")
    ref.transfer(d["incoming"], files, owner, [], totals)
    wire, arena, operation, floor = reference(files, owner)
    external = {k: v for k, v in owner.items() if k not in ("content", "snapshot", "magnets")}
    external["operation"] = operation
    check(d["expectation_bytes"] == len(compact(external)) == 739, "independent expectation input")
    store = d["store"]
    check(d["distinct_files"] == 15 and set(store) ==
          {"objects/payload.arena", "objects/retention.sqlite", "versions.sqlite"}, "quiescent image")
    check(store["objects/payload.arena"] == [len(arena), sha256(arena).hexdigest()],
          "physical arena bytes including alignment")
    for name in ("objects/retention.sqlite", "versions.sqlite"):
        length, fingerprint = store[name]
        check(0 < length < 1 << 20 and length % 4096 == 0 and len(bytes.fromhex(fingerprint)) == 32,
              "native SQLite inventory")
    geometry = [2, 1, 0, len(arena), 0, 16732, 5]
    expected = dict(generation=n, result=ref.evaluation(files, n), revision=1,
                    snapshot=owner["cts1"], usage=[*ref.inventory(files), 2])
    check(expected["result"]["correct"] == [16, 16 if n == 3 else 8], "task scores")
    check(d["archive"] == dict(authorization=ref.authorization(n, 123), contract_bytes=len(wire),
                               floor=floor, state=geometry, operation=operation, inference=expected),
          "TCA3 acknowledgment, independently recomputed CVA3 and original outputs")
    issuer = d["owner"]
    identity(issuer["first"], credentials)
    identity(issuer["roster"], rosters)
    check(issuer["setup"] == 4+4+2047+4+3573 and len(issuer["ledger"]) == 2, "issuer setup")
    values = [bytes.fromhex(owner[k]) for k in ("content", "snapshot")]
    outputs = [[len(raw), sha512(raw).hexdigest()] for raw in values]
    actions = [first, "full" if first == "grant" else "grant", "missing", "expired"]
    for i, (row, action) in enumerate(zip(d["copies"], actions, strict=True)):
        online = action in ("full", "grant")
        full = action == "full"
        now = 180+i if online else 182
        ledger, grant = None, None
        if online:
            sequence = 2+i
            sig = issuer["ledger"][i][-1]
            identity(sig, credentials)
            grant = [sequence, now, 230, sig]
            tx = 4+4+1+8+64+64
            rx = 4+4+8+8 + 4*4+2047+3573 + (sum(map(len, values)) if full else 0)
            ledger = [sequence, now, full, tx, rx, sig]
            check(issuer["ledger"][i] == ledger, "owner and consumer framing")
            totals[action+"_ipc"] += tx+rx
            status = "current"
        elif action == "expired":
            grant = [1, 110, 180, issuer["first"]]
            status = "PQ content lifetime"
        else:
            status = "no current owner statement"
        count = int(not full) + int(online)
        report = dict(action=action, now=now, anchor=floor, receipt_objects=5,
                      empty=[0, 0, 0], after=ref.state(files), state=geometry,
                      content=outputs[0], snapshot=outputs[1], contract_bytes=len(wire),
                      total_scans=[count, count*16732, count*6],
                      rebuild=[0, 0, 0] if full else [1, 16732, 6], roster=issuer["roster"],
                      status=status, ledger=ledger, credential=grant,
                      inference=expected if online else None)
        check(row == report, f"{action} exact metadata, authorization, scan and output")
        totals.update(restarts=1, authorized_restarts=int(online), withheld=int(not online),
                      rebuilt=int(not full), cpv4_success=int(online), scan_bytes=count*16732)
    totals.update(trials=1, cpv4_success=2, scan_bytes=2*16732,
                  archive_bytes=sum(entry[0] for entry in store.values()),
                  trust_bytes=len(compact(external))+44+2047)


def verify(folder):
    meta = json.loads((folder / "metadata.json").read_text())
    evidence(meta)
    keys = [f"restart-{i}.json" for i in range(1, 5)]
    check(set(meta["records"]) == set(keys), "all trials retained")
    totals, credentials, rosters = Counter(), set(), set()
    for key, (arm, first) in zip(keys, CASES, strict=True):
        path = folder / key
        check(digest(path) == meta["records"][key], "record digest")
        trial(json.loads(path.read_text()), arm, first, totals, credentials, rosters)
    check(len(credentials) == 12 and len(rosters) == 4, "authority coverage")
    check(totals["scan_bytes"] == (totals["cpv4_success"] + totals["rebuilt"])*16732,
          "scan conservation")
    check(totals["full_ipc"] - totals["grant_ipc"] == 4*(3492+3606), "exact metadata tradeoff")
    print(json.dumps(dict(status="PASS", **totals, checked_scores=(4+8)*16*2,
                          checked_hidden=(4+8)*16*4), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=HERE / "records")
    verify(parser.parse_args().folder)
