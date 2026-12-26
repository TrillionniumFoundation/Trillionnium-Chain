"""Reconstruct first-pass and recovery socket, cache, authorization and typed-read evidence."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha1, sha256
from importlib.util import module_from_spec, spec_from_file_location
import json
import os
from pathlib import Path
from statistics import median
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PREVIOUS = HERE.parent / "cell_multisource_delivery"
SNAP = "984ab6ad177ad2cdf275f7890b427a0ae957b1a1"
sys.path.insert(0, str(PREVIOUS))
loader = spec_from_file_location("delivery_oracle", PREVIOUS/"verify.py")
ref = module_from_spec(loader)
loader.loader.exec_module(ref)
check, compact, digest = ref.check, ref.compact, ref.digest
METHODS = ("direct", "parallel", "shared", "hybrid")


def check_sources(meta):
    check(meta["snapshot"] == SNAP and len(bytes.fromhex(meta["receiver"])) == 32, "capture")
    for key, base, names in (
        ("probe", PREVIOUS, ("run.py", "probe.rs", "materials.py", "verify.py")),
        ("previous", ref.BASE, ("run.py", "fixture.py")),
        ("shared", HERE, ("run.py", "shared.rs")),
        ("native", ROOT/"trillionnium/crates/trnm-data-availability/src/cell", ref.NATIVE),
    ):
        check(meta[key] == {name: digest(base/name) for name in names}, key)
    check(meta["lock"] == digest(ROOT/"trillionnium/Cargo.lock"), "lock")
    rows = subprocess.check_output(
        ["git", "ls-tree", "-r", SNAP, "config/pon/work-profile-v1.json",
         "trillionnium/Cargo.toml", "trillionnium/Cargo.lock", "trillionnium/crates"],
        cwd=ROOT, env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
    files = {}
    for row in rows.decode().splitlines():
        info, path = row.split("\t")
        raw = (ROOT/path).read_bytes()
        oid = sha1(b"blob "+str(len(raw)).encode()+b"\x00"+raw).hexdigest()
        check(info.split()[2] == oid, f"snapshot {path}")
        files[path] = sha256(raw).hexdigest()
    check(sha256(compact(files)).hexdigest() == meta["sources"], "all build inputs")


def plan(index):
    orders = ("0132", "1203", "2310", "3021")
    cases = []
    for pair, slot in enumerate(orders[index % 4]):
        start = (index+pair) % 2
        cases.extend([(METHODS[int(slot)], bool(start)), (METHODS[int(slot)], not start)])
    return cases if index < 4 else list(reversed(cases))


def reconcile(row, mode, files, existing, counts, prior):
    result = row["report"]
    known = {p for f in existing for p in ref.pieces(f["data"])}
    cache = ref.inventory(existing)
    masks = []
    for i, member in enumerate(files):
        parts = ref.pieces(member["data"])
        mask = sum(1 << j for j, part in enumerate(parts) if part in known)
        if prior:
            has_manifest, observed = prior["present"][i]
            check(observed | mask == observed and observed < 1 << len(parts), "old mask retained")
            for j, part in enumerate(parts):
                if (observed ^ mask) & (1 << j):
                    cache[0] += 32+len(part)
                    cache[1] += 1
            if has_manifest:
                cache[0] += 32+len(member["wire"])
                cache[2] += 1
            masks.append((has_manifest, observed))
        else:
            masks.append((False, mask))
    check(result["state"][0] == cache and (not prior or cache == prior["state"]), "initial inventory")
    planned = [i for i, f in enumerate(files) if masks[i][1]+1 != 1 << len(ref.pieces(f["data"]))]
    check([s[0] for s in row["seeds"]] == planned, "only sources with missing pieces")
    peers = {i: (seed, ledger, status, length) for (i, seed, ledger), status, length in zip(
        row["seeds"], row["exits"], row["seed_input"], strict=True)}
    ports = [0]*5
    staged = {"parallel": list(range(5)), "hybrid": [2]}.get(mode, [])
    prefill, merged, present = [0, 0], [0, 0], []
    success, last, intervals = True, 0, {}
    for i, (member, item) in enumerate(zip(files, result["sessions"], strict=True)):
        parts = ref.pieces(member["data"])
        has_manifest, mask = masks[i]
        waiting = [j for j in range(len(parts)) if not (mask >> j & 1)]
        cached = [j for j in range(len(parts)) if mask >> j & 1]
        check(item["id"] == member["key"].hex() and item["i"] == i, "identity")
        begin, start, stop = item["window"]
        check(result["wall_ns"][0] <= begin <= start < stop <= result["wall_ns"][1], "clock")
        if mode == "direct" or (mode == "hybrid" and i != 2):
            check(begin >= last, "single final writer")
            last = stop
        if waiting:
            seed, used, closed, length = peers[i]
            ports[i] = seed["port"]
            logical, chunks, manifests = ref.inventory([member])
            check(seed == dict(id=item["id"], magnet=member["magnet"], port=ports[i],
                               cas=dict(chunks=chunks, files=manifests, logical=logical))
                  and 0 < ports[i] <= 65535 and ports.count(ports[i]) == 1, "source identity")
            expected = len(compact(dict(manifest="", payload="")))+1
            expected += 2*(len(member["wire"])+len(member["data"]))
            check(length == expected, "local seed setup length")
            counts["seed_input"] += length
        check(item["port"] == ports[i], "port")
        error = item.get("error")
        early = error == "CacheWriterBusy"
        online = bool(waiting) and not early
        if error:
            success = False
            check(mode == "shared" and "pieces" not in item, "retained refusal")
            if early:
                check(item["reasons"] == [] and item["refused"] == 0, "early local refusal")
                counts["early_busy"] += 1
                observed = persisted = 0
            else:
                check(online and error == 'Invalid("BEP52 pinned chunks unavailable")'
                      and item["reasons"] == ["cell: CELL_CACHE_WRITER_BUSY"]
                      and item["refused"] == 1, "reported local publication refusal")
                counts["chunk_busy"] += 1
                observed = item["tcp"][5]-4
                check(1 <= observed <= len(waiting), "received prefix")
                persisted = observed-1
        else:
            observed = persisted = len(waiting)
            check(item["pieces"] == [len(cached), len(waiting), sum(len(parts[j]) for j in waiting)],
                  "complete member counts")
        incoming = sum(len(parts[j]) for j in waiting[:observed])
        added = sum(len(parts[j]) for j in waiting[:persisted])
        if online:
            received, sent = ref.frames(len(member["data"]), len(parts), observed, incoming)
            rx_messages = tx_messages = 4+observed
            if error:
                sent -= 5
                tx_messages -= 1
            check(closed == "closed" and used == dict(complete=0, udp=0, tcp=1, rx=sent, tx=received,
                                                      rx_msg=tx_messages+1, tx_msg=rx_messages),
                  "server and client framing including EOF")
            check(received <= 1 << 20 and sent <= 1 << 20 and rx_messages+tx_messages+1 <= 256,
                  "session bounds")
            check(item["tcp"] == [1, 0, int(not error), received, sent, rx_messages, tx_messages],
                  "client ledger")
            counts.update(tcp=1, rx=received, tx=sent)
            intervals[i] = (start, stop)
        else:
            check(item["tcp"] == [0, 0, int(not error), 0, 0, 0, 0], "no network")
            if waiting:
                check(closed == "unused" and all(v == 0 for v in used.values()), "unused endpoint")
                counts.update(unused=1, control=9)
        if not early and not has_manifest:
            cache[0] += len(member["wire"])+32
            cache[2] += 1
        cache[0] += 32*persisted+added
        cache[1] += persisted
        present.append([has_manifest or not early, mask+sum(1 << j for j in waiting[:persisted])])
        counts.update(payload=incoming, added=added, arrived=observed, stored=persisted)
        if i in staged:
            prefill[0] += len(cached)
            prefill[1] += sum(len(parts[j]) for j in cached)
            merged[0] += persisted
            merged[1] += added
    check(cache == result["state"][1] == row["reopen"]["state"], "post-close inventory")
    check(result["staged"] == [ref.inventory([files[j]]) for j in staged]
          and result["prefill"] == prefill and result["merge"] == merged, "temporary copies")
    if not success:
        check(row["reopen"]["present"] == present, "reopened 101-position mask and manifests")
    else:
        check(cache == ref.inventory(existing+files), "complete version")
    counts.update(extra_bytes=prefill[1]+merged[1], extra_chunks=prefill[0]+merged[0])
    if 1 in intervals and 2 in intervals:
        a, b = intervals[1], intervals[2]
        counts["overlap"] += int(max(a[0], b[0]) < min(a[1], b[1]))
    return ports, success


def observe(row, mode, warm, material, old, expected, seen, prior=None):
    files, owner = material
    report = row["report"]
    generation = owner["generation"]
    check(row["mode"] == mode and row["warm"] == warm, "schedule")
    check(len(row["owner_files"]) == 4 and row["owner_files"][:2] == [2047, 3573], "CPK2 and CPV4")
    for key in row["owner_files"][2:]:
        check(len(bytes.fromhex(key)) == 32 and key not in seen, "independent credentials")
        seen.add(key)
    check(report["version"] == owner["tcv1"] and report["content"] == owner["tcv2"], "pins")
    counts = Counter()
    ports, success = reconcile(row, mode, files, old[0] if warm else [], counts, prior)
    request = dict(owner=owner, mode=mode, ports=ports, operations=["0"*64]*5)
    if old:
        parent = bytes.fromhex(old[1]["content"])
        request.update(parent=parent[8:8+int.from_bytes(parent[4:8], "big")].hex(),
                       parent_pin=old[1]["tcv1"])
    check(row["receiver_input"] == len(compact(request)), "caller input length")
    wall, cpu = report["wall_ns"], report["cpu_ns"]
    check(all(len(v) == 5 and v == sorted(v) and v[0] > 0 for v in (wall, cpu))
          and wall[-1] < 20_000_000_000 and min(row["child_cpu_us"]) > 0
          and wall[-1] < row["elapsed_ns"], "resource windows")
    if success:
        check(report["cpv4"] == [generation, 120, 1, 1573202, 101] and report["typed"] == expected,
              "authorization and typed output")
        check(row["reopen"] == dict(cpv4=[generation, 121, 1, 1573202, 101], typed=expected,
                                    state=report["state"][1]), "second CPV4 after provider exit")
        counts.update(complete=1, scans=2, scan_bytes=2*1573202, typed_values=2*393216,
                      credited=524318 if warm else 1573202, typed_ns=wall[-1])
    else:
        check(report["cpv4"] is None and report["typed"] is None
              and row["reopen"]["cpv4"] is None and row["reopen"]["typed"] is None,
              "no application admission")
        counts.update(withheld=1, retained=counts["added"])
    counts.update(attempts=1, decision_ns=wall[3], cpu_ns=cpu[3], fetch_ns=wall[1]-wall[0],
                  elapsed_ns=row["elapsed_ns"], receiver_input=len(compact(request)), owner_input=5620)
    return counts


def summary(rows, repair=False):
    total = sum(rows, Counter())
    if not rows:
        return {"attempts": 0}
    result = {k: round(median(r[k+"_ns"] for r in rows)/1e6, 3)
              for k in ("decision", "cpu", "fetch", "elapsed")}
    if total["complete"]:
        result["typed"] = round(median(r["typed_ns"] for r in rows if r["complete"])/1e6, 3)
    result["mean_decision"] = round(total["decision_ns"]/len(rows)/1e6, 3)
    quantity = "added" if repair else "credited"
    result[quantity+"_MiB_per_decision_s"] = round(
        total[quantity]*1e9/total["decision_ns"]/(1 << 20), 4)
    return dict(counts=total, ms=result)


def verify(folder):
    meta = json.loads((folder/"metadata.json").read_text())
    check_sources(meta)
    keys = [f"cycle-{i+1}.json" for i in range(8)]
    check(set(meta["records"]) == set(keys), "eight cycles")
    old = ref.release(2)
    new = ref.release(3, bytes.fromhex(old[1]["root"]))
    base_typed, target = ref.typed(*old), ref.typed(*new)
    groups, seen, journal = defaultdict(list), set(), sha256()
    origin, first, repairs = Counter(), Counter(), Counter()
    positions, order = Counter(), Counter()
    for i, name in enumerate(keys):
        path = folder/name
        check(digest(path) == meta["records"][name], "cycle digest")
        block = json.loads(path.read_text())
        origin += observe(block["origin"], "direct", False, old, None, base_typed, seen)
        for j, (row, (mode, warm)) in enumerate(zip(block["tests"], plan(i), strict=True)):
            if j % 2 == 0:
                order[mode, warm] += 1
                positions[mode, j//2] += 1
            retry = row.pop("repair", None)
            journal.update(compact(dict(cycle=i, order=j, first=row))+b"\n")
            observation = observe(row, mode, warm, new, old, target, seen)
            first += observation
            groups[mode, warm].append(observation)
            check(bool(retry) == bool(observation["withheld"]), "recovery exactly once iff incomplete")
            if mode == "shared":
                joint = observation.copy()
                if retry:
                    extra = observe(retry, "direct", warm, new, old, target, seen, row["reopen"])
                    repairs += extra
                    groups["repair", warm].append(extra)
                    check(extra["complete"] and extra["added"] == extra["payload"], "serial recovery")
                    joint += extra
                    joint["typed_ns"] += observation["decision_ns"]
                groups["combined", warm].append(joint)
                check(joint["complete"] == 1 and joint["added"] == joint["credited"]
                      and joint["stored"] == (33 if warm else 101)
                      and joint["payload"] >= joint["added"], "per-release conservation")
    check(journal.hexdigest() == meta["first_pass_journal"], "first attempts recorded before repair")
    check(order == Counter({(m, w): 4 for m in METHODS for w in (True, False)})
          and positions == Counter({(m, j): 2 for m in METHODS for j in range(4)}), "balance")
    total = origin+first+repairs
    check(len(seen) == 2*total["attempts"] and origin["complete"] == 8 and first["attempts"] == 64
          and first["withheld"] == repairs["complete"] and total["complete"] == 72
          and first["tcp"]+first["unused"] == 256 and origin["tcp"] == 40, "attempts and endpoints")
    check(total["payload"] >= total["added"] == total["credited"] == 40*1573202+32*524318
          and total["arrived"] - total["stored"] == total["chunk_busy"]
          and total["stored"] == 40*101+32*33 and total["extra_bytes"] == 16*(1573202+524376)
          and total["typed_values"] == 144*393216, "global conservation")
    report = dict(status="PASS", total=total, origin=origin, first=first, repairs=repairs)
    for warm, label in ((False, "cold"), (True, "warm")):
        result = {name: summary(groups[name, warm], name == "repair") for name in METHODS+("repair", "combined")}
        for other in ("direct", "parallel", "combined"):
            pairs = zip(groups["hybrid", warm], groups[other, warm], strict=True)
            result["hybrid_faster_than_"+other] = sum(a["decision_ns"] < b["decision_ns"]
                                                        for a, b in pairs)
        report[label] = result
    if folder.resolve() == HERE/"records":
        check(meta["shm"], "memory filesystem for this capture")
        setup = json.loads((HERE/"startup.json").read_text())
        controls = json.loads((HERE/"startup-replay.json").read_text())
        check(setup["binary_sha256"] == controls["binary"] == meta["receiver"]
              and setup["complete_candidates"] == 0 and setup["error"] == "ValueError: seed startup"
              and controls["size"] == 524376 and controls["readiness_limit_s"] == 10, "startup control")
        trials = controls["trials"]
        check([t["path"] for t in trials] == ["/dev/shm", "/tmp", "/tmp", "/dev/shm"], "order")
        for t in trials:
            if t["path"] == "/tmp":
                check(t["status"] == "timeout" and t["elapsed_ns"] >= 10_000_000_000, "disk timeout")
            else:
                check(t["status"] == "unused" and t["input_length"] == 1051623
                      and 0 < t["ready_ns"] <= t["elapsed_ns"], "ready control")
        report["startup_controls"] = trials
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?", default=HERE/"records")
    verify(parser.parse_args().folder)
