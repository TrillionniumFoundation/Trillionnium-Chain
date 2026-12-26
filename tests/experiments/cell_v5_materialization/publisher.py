"""Gate two retained development anchors and build application mappings for M09."""
from hashlib import sha256
import json
from pathlib import Path
import struct
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
FORMAL = ROOT/"formal/pon-nakamoto-v1"
VECTOR = FORMAL/"vectors/model-evolution-v5.json"
HISTORY = HERE.parent/"model_chain_replay/observations/history.json"
EXPECTED_HISTORY = "770ddcdf6bfe7a76ab229ba50c5fde3100f74af8ba848be7250f5b23e0a94730"
EXPECTED_VECTOR = "c572fea49b7ea4c1beee64623c499fe2565ab462bfe431747aeaea0dc27db1e5"
sys.path[:0] = [str(FORMAL), str(HERE.parent/"cell_dht_pinned_retrieval")]
import model_evolution_oracle as oracle
from fixture import closure, context, frame, h, member, strong, u16, u32, u64

KEYS = ("first", "second", "neutral")
LAYOUTS = ("whole", "parts")
STEPS = ((1, False), (2, True), (2, False))


def check(ok, label):
    if not ok:
        raise ValueError(label)


def compact(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":")).encode("ascii")


def sha(file):
    return sha256(file.read_bytes()).hexdigest()


def prediction(vector, name):
    source = vector[name]
    family = bytes.fromhex(vector["context"]["family"])
    raw = bytes.fromhex(source["model"])
    coeff, mask = oracle.decode_model(raw, family)
    tasks = oracle.EMPIRICAL["tasks"]
    answers = oracle.predictions(coeff, mask, [t["features"] for t in tasks])
    hits = sum(a == b["label"] for a, b in zip(answers, tasks, strict=True))
    check(hits == source["correct"] and mask == source["mask"]
          and oracle.artifact(family, coeff, mask).hex() == source["artifact"], "integer oracle")
    return dict(artifact=source["artifact"], digest=h(raw).hex(), mask=mask, correct=hits,
                predictions=answers, coefficients=len(coeff), bytes=len(raw))


def anchors(path):
    check(sha(path) == EXPECTED_HISTORY and sha(VECTOR) == EXPECTED_VECTOR, "pinned inputs")
    replay = json.loads(path.read_bytes())
    vector = json.loads(VECTOR.read_bytes())
    check(vector == oracle.vector(), "independent V5 witness, release and model bytes")
    ctx, blocks = vector["context"], replay["blocks"]
    check(replay["profile"] == oracle.PROFILE and replay["network"] == ctx["network"]
          and len(blocks) == 318 and replay["transactions"] == 17
          and replay["tip"] == blocks[-1][0] and len(replay["rounds"]) == 3, "observed profile")
    permit = []
    for i, key in enumerate(KEYS):
        src, item = vector[key], replay["rounds"][i]
        parent = vector[KEYS[i-1]]["release"] if i else ctx["params"]["factor_genesis_artifact"]
        at = 128*i + 56
        check(item["parent"] == parent and item["contribution"] == src["contribution"]
              and item["evidence"][:3] == [[3, 24, 200000], [24, 25, 40000], [25, 25, 0]][i]
              and item["closure"][-1][5:] == [True, src["score"]], "observed lineage")
        if key == "neutral":
            check(item["refusal"] == "PUBLIC_EVAL_ADOPTION" and src["score"] == 0
                  and item["release_observations"] == [] and len(item["events"]) == 3
                  and item["current"] == vector["second"]["release"] != src["release"], "withheld")
            continue
        observations = [[at+d, blocks[at+d-1][0], at+d, d, 2*d, 12, d == 6] for d in (0, 5, 6)]
        check(item["release_observations"] == observations and item["refusal"] is None
              and item["current"] == src["release"] and src["score"] > 0, "release observation")
        height, (tx,), length = item["events"][3]
        check(height == at and length == [344], "release transaction")
        permit.append(dict(n=i+1, family=ctx["family"], network=ctx["network"],
                           parameters=ctx["parameters"], release=src["release"], parent=parent,
                           artifact=src["artifact"], contribution=src["contribution"],
                           tx=tx, included=at, block=blocks[at-1][0], confirmed=at+6,
                           observed=blocks[at+5][0], tasks=ctx["params"]["model_evidence_tasks_hash"],
                           digest=h(bytes.fromhex(src["model"])).hex()))
    check(len(permit) == 2, "exactly two observed releases")
    return vector, permit


def environment(anchor, layout):
    # A local data file for this adapter. It binds a fixed read order and
    # observation, not a host executable, signature or authorization decision.
    data = b"LOCAL-ILM3-v1\0" + bytes([LAYOUTS.index(layout), anchor["n"]])
    data += u64(anchor["included"]) + u64(anchor["confirmed"])
    data += b"".join(bytes.fromhex(anchor[k]) for k in (
        "network", "parameters", "family", "release", "parent", "artifact",
        "contribution", "tx", "block", "observed", "tasks", "digest"))
    check(len(data) == 416, "environment width")
    return data


def mapping(raw, layout):
    check(len(raw) == 7758, "ILM3 width")
    if layout == "whole":
        return [(b"complete.ilm3", 1, raw)]
    # This fixture has identical expert 0 and 2 payloads. TCD1 requires unique
    # manifests so represent the pair as one file with two application uses.
    check(layout == "parts" and raw[3132:4674] == raw[6216:], "paired expert bytes")
    return [(b"a-header-base.bin", 1, raw[:1590]), (b"b-router.bin", 5, raw[1590:3132]),
            (b"c-experts02.bin", 4, raw[3132:4674]), (b"d-expert1.bin", 4, raw[4674:6216])]


def package(raw, anchor, layout, previous):
    n = anchor["n"]
    check(n in (1, 2) and (n == 1) == (previous is None) and h(raw).hex() == anchor["digest"],
          "approved model and generation")
    env = member(context(bytes([5])*32), environment(anchor, layout))
    declaration, env_id = closure(env, n, 6, b"layout.bin", 6)
    ctx = context(env_id)
    assigned = mapping(raw, layout)
    model = [member(ctx, data) for _, _, data in assigned]
    files = model+[env]
    k = len(model)
    release = b"TCR1"+ctx+u32(k)+b"".join(sorted(f["key"] for f in model))
    closure_body = b"TCD1"+u64(n)+bytes([7])*32+frame(release)+u16(1)+u16(0)+u16(k)
    routers = []
    for i, ((path, role, payload), f) in enumerate(zip(assigned, model, strict=True)):
        deps = list(range(1, k)) if i == 0 else []
        head = u16(len(path))+path
        tail = f["key"]+h(payload)+u64(len(payload))
        closure_body += head+bytes([role])+tail+u16(len(deps))+b"".join(map(u16, deps))
        if role == 5:
            routers.append(head+tail)
    model_id = h(b"trnm.cell-dependency-closure.v1\0"+closure_body)
    roster = h(b"trnm.cell-model-router-roster.v1\0"+u16(len(routers))+b"".join(routers))
    root = b"TMR1"+frame(closure_body)+roster
    root += b"\x00" if n == 1 else b"\x01"+bytes.fromhex(previous["root"])
    root_id = h(b"trnm.cell-model-release-root.v1\0"+root)
    ordered = sorted(files, key=lambda f: f["key"])
    meta = b"TCV1"+frame(root)+frame(declaration)+u16(len(files))+b"".join(frame(f["wire"]) for f in ordered)
    content = b"TCV2"+frame(meta)+u16(len(files))+b"".join(f["record"] for f in ordered)
    pins = dict(anchor=anchor, layout=layout, model=model_id.hex(), env=env_id.hex(),
                root=root_id.hex(), tcv1=strong(b"CompleteVersion/v1", meta).hex(),
                tcv2=strong(b"CompleteVersionContent/v2", content).hex())
    owner = dict(pins=pins, content=content.hex(),
                 parent=None if n == 1 else previous["wire"])
    return dict(files=files, owner=owner, wire=root.hex(), root=root_id.hex())


def materials(path):
    vector, confirmed = anchors(path)
    plans = {}
    for layout in LAYOUTS:
        row = {}
        for a in confirmed:
            n = a["n"]
            raw = bytes.fromhex(vector[KEYS[n-1]]["model"])
            row[n] = package(raw, a, layout, row.get(n-1))
        plans[layout] = row
    pins = [rec["owner"]["pins"] for row in plans.values() for rec in row.values()]
    return vector, plans, pins
