"""Read only the three stated local evidence directories, including the original packets."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

PROOF = 49188


def check(condition, label):
    if not condition:
        raise ValueError(label)


def digest(tag, *parts):
    h = sha256(b"TRNM-PON1\0" + len(tag).to_bytes(2, "little") + tag)
    for part in parts:
        h.update(len(part).to_bytes(4, "little"))
        h.update(part)
    return h.digest()


@dataclass(frozen=True)
class Block:
    height: int
    parent: bytes
    ident: bytes
    tx: tuple


def packet(wire):
    check(wire[:6] == b"PNH1\x01\x00" and 320 + PROOF <= len(wire) <= 1048576, "packet")
    count, = struct.unpack_from("<H", wire, 318)
    check(count <= 256, "count")
    pos, transactions = 320, []
    for _ in range(count):
        length, = struct.unpack_from("<H", wire, pos)
        pos += 2
        tx = wire[pos:pos+length]
        check(159 <= length <= 2048 and length == len(tx) and tx.startswith(b"PNX1")
              and struct.unpack_from("<H", tx, 93)[0] + 159 == length, "transaction")
        transactions.append(tx)
        pos += length
    check(len(wire) == pos + PROOF and wire[pos:pos+4] == b"PNW1", "proof envelope")
    return Block(struct.unpack_from("<Q", wire, 102)[0], wire[70:102],
                 digest(b"block", wire[:318], wire[-32:]), tuple(transactions))


class Inventory:
    def __init__(self):
        self.hash = sha256()
        self.count = self.size = self.tx = 0

    def add(self, wire):
        self.hash.update(len(wire).to_bytes(4, "little"))
        self.hash.update(wire)
        block = packet(wire)
        self.size += len(wire)
        self.count += 1
        self.tx += len(block.tx)
        return block

    def stats(self):
        return dict(packets=self.count, bytes=self.size, transaction_positions=self.tx,
                    proof_bytes=PROOF*self.count, ordered_sha256=self.hash.hexdigest())


def js(path):
    return json.loads(path.read_bytes())


def pool(path):
    summary = js(path / "summary.json")
    obs, head, prior, sequence = Inventory(), bytes(32), None, 0
    admissions = list(map(json.loads, (path / "signed-raws.jsonl").read_text().splitlines()))
    records = list(map(json.loads, (path / "block-receipts.jsonl").read_text().splitlines()))
    check(len(admissions) == 4500 and len(records) == 563, "pool roster")
    packet_files = sorted((path / "packets").iterdir())
    stages = []
    for i, (p, rec) in enumerate(zip(packet_files, records, strict=True), 1):
        check(p.name == f"{i:04d}.pnw1", "name")
        wire = p.read_bytes()
        b = obs.add(wire)
        check(i == b.height == rec["height"] and b.ident.hex() == rec["block"], "block")
        check(prior is None or b.parent == prior, "pool linkage")
        prior = b.ident
        check(len(b.tx) == rec["transactions"] == (8 if i < 563 else 4), "batch")
        for tx in b.tx:
            a = admissions[sequence]
            sequence += 1
            check(struct.unpack_from("<Q", tx, 68)[0] == sequence == a["sequence"], "nonce")
            check(len(tx) == 199 and tx.hex() == a["raw"], "admission")
            check(digest(b"tx-id", tx).hex() == a["digest"], "tx digest")
        pd = digest(b"local-pool-v2-observed-packet", wire)
        check(pd.hex() == rec["packet_digest"] and sequence == rec["last_sequence"], "receipt")
        head = digest(b"local-pool-v2-observed-block-chain", head, prior, pd, struct.pack("<Q", sequence))
        check(head.hex() == rec["receipt_head"], "running head")
        check(len(wire) == rec["packet_bytes"] and PROOF == rec["proof_bytes"], "size")
        stages.append(rec["actual_make_admit_activate_ns"])
    check(head.hex() == summary["receipt_head"] and sequence == 4500, "final pool head")
    check(obs.size == summary["packet_bytes"] and PROOF*obs.count == summary["proof_bytes"], "totals")
    check(all(type(x) is int and x > 0 for x in stages) and sum(stages) <= summary["actual_elapsed_ns"],
          "timer")
    times = sorted(stages)
    return dict(obs.stats(), last_nonce=sequence, receipt_head=head.hex(), stage_ns=sum(times),
                stage_median_ns=times[281], stage_p95_ns=times[534], stage_max_ns=times[-1])


def renewal(path):
    s = js(path / "summary.json")
    raw = (path / "renewal.pnx1").read_bytes()
    files = sorted((path / "packets").iterdir())
    check(len(files) == 1010, "renewal count")
    obs, used, i = Inventory(), [], 0
    ancestor = bytes.fromhex(s["genesis"])
    for start, end in ((1,899), (900,901), (900,906), (900,1001)):
        last = ancestor
        for height in range(start, end+1):
            p = files[i]
            i += 1
            wire = p.read_bytes()
            expected = digest(b"v4-overlap-receipt", wire).hex()
            check(p.name == f"{i:04d}-{expected}.pn", "renewal packet receipt")
            b = obs.add(wire)
            check((b.height,b.parent) == (height,last), "renewal branch")
            last = b.ident
            if b.tx:
                check(b.tx == (raw,), "renewal raw")
                used.append(height)
        if end == 899:
            ancestor = last
    check(last.hex() == s["final_tip"] and used == s["same_raw_valid_containing_heights"]
          == [900,905,999], "activation")
    return dict(obs.stats(), final_tip=last.hex(), renewed=used)


def evaluation(path):
    s = js(path / "completion.json")
    checkpoint = s["archived_observation"]
    check(js(path / "cli.stdout")["result"] == checkpoint, "CLI checkpoint")
    obs, chain, fork, last = Inventory(), {}, {}, bytes.fromhex(checkpoint["genesis"])
    for folder, lo, hi, index in [("packets", 1, 4224, chain), ("fork-packets", 4097, 4225, fork)]:
        files = sorted((path/folder).iterdir())
        if lo > 1:
            last = chain[4096]
        for h, p in zip(range(lo, hi+1), files, strict=True):
            check(p.name == f"{h:05d}.bin", "evaluation file")
            block = obs.add(p.read_bytes())
            check(h == block.height and block.parent == last, "evaluation branch")
            count = {4097: 2, 4112: 3, 4128: 3}.get(h, 0) if index is chain else 0
            check(len(block.tx) == count, "round transaction positions")
            if index is chain and h == 4097:
                tx = checkpoint["candidate_anchor"]["transaction"]
                check([digest(b"tx-id", row).hex() for row in block.tx].count(tx) == 1, "candidate raw")
            index[h] = last = block.ident
    check(last.hex() == s["fork_tip"] and fork[4097] != chain[4097], "fork")
    timeline = []
    for h in [4112,4128,4144,4150,4224]:
        rec = checkpoint if h == 4224 else js(path / f"observation-{h}.json")
        check(h == rec["observed_height"] and rec["confirmed_round_prefix_height"] == h-6,
              "prefix extent")
        check(rec["observed_tip"] == chain[h].hex() and rec["candidate"] == s["candidate"], "view")
        check(rec["confirmed_round_prefix_block"] == chain[h-6].hex(), "prefix identity")
        for key in ("execution_authority","adoption_authority","reward_authority","finalized",
                    "public_ready","objective_model_quality","global_confirmed_prefix"):
            check(rec[key] is False, key)
        if h in (4144, 4150):
            check(rec["closure_anchor"]["confirmed"] is (h == 4150), "confirmation")
            check(rec["closed_result"] == checkpoint["closed_result"], "result drift")
        timeline.append([h,rec["admitted_phase"],rec["confirmed_phase"],h-6])
    check(checkpoint["candidate_anchor"]["block"] == chain[4097].hex(), "candidate")
    check(checkpoint["closure_anchor"]["block"] == chain[4144].hex(), "closure")
    return dict(obs.stats(), branch_tip=last.hex(), timeline=timeline)


def review(paths):
    return {key: fn(Path(p)) for key, fn, p in zip(("pool","renewal","evaluation"),
                                                    (pool,renewal,evaluation),paths,strict=True)}


if __name__ == "__main__":
    print(json.dumps(review(sys.argv[1:]), sort_keys=True, separators=(",", ":")))
