"""Bind only the four observed model IDs to one immutable environment and local policy."""
from hashlib import sha512
from importlib.util import module_from_spec, spec_from_file_location
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
V5 = HERE.parent/"cell_v5_materialization"
WINDOW = HERE.parent/"model_window_retention"
sys.path.insert(0, str(V5))
import run as old
from publisher import (FORMAL, ROOT, check, closure, compact, context, frame, h, mapping,
                       member, sha, strong, u16, u32, u64)
from contract_wire import H
sys.path.pop(sys.path.index(str(V5)))
MANIFEST = FORMAL/"vectors/model-task-windows-v1.manifest.json"
ARMS = ("old72", "new72", "both72", "all185")
STEPS = ((0, 1, 0, 2, 0, 3, 0), (0, 3, 0, 2, 0, 1, 0))
INPUTS = {"run.py": "2e925b3e660a10f8f42f65522e646b7f0561dbe7bbf524a4eea60b51fe29bf76",
          "publisher.py": "73e601317231daa3dccdd909ce5017ddaa03db20afa31b0ca7fd777d2f45ea05",
          "adapter.rs": "4df4adfa06da7d9c8fac0644175f5a960d413d8a568383f096ab0575e9fe4553"}
PLANS = {"plan.py": "5af2020b6e6ab35eaa43c381832d9f342d0edace2cc56dba5d125d3d2bd36a4c",
         "observations/receipts.json": "67703c1b83488d9963fa58b1fc76175d05f7cd1ba9bffb2409852efd5e5a45ec"}


def wire_version(raw, anchor, previous):
    n = anchor["n"]
    check(h(raw).hex() == anchor["digest"] and (previous is None) == (n == 1), "version")
    env = member(context(bytes([5])*32), MANIFEST.read_bytes())
    declaration, env_id = closure(env, 1, 6, b"windows.json", 6)
    ctx = context(env_id)
    if previous:
        # The native adoption boundary requires the exact parent model root in
        # the child Cell contexts, with the other fields unchanged.
        ctx = ctx[:-128]+bytes.fromhex(previous["root"])+ctx[-96:]
    assigned = mapping(raw, "parts")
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
    pins = dict(anchor=anchor, layout="parts", model=model_id.hex(), env=env_id.hex(),
                root=root_id.hex(), tcv1=strong(b"CompleteVersion/v1", meta).hex(),
                tcv2=strong(b"CompleteVersionContent/v2", content).hex())
    owner = dict(pins=pins, content=content.hex(),
                 parent=None if n == 1 else previous["wire"])
    return dict(meta=meta, files=files, owner=owner, wire=root.hex(), root=root_id.hex())


def build(path):
    check({name: sha(path/name) for name in PLANS} == PLANS and
          {name: sha(V5/name) for name in INPUTS} == INPUTS, "public support and history hashes")
    spec = spec_from_file_location("window_plan", path/"plan.py")
    helper = module_from_spec(spec)
    spec.loader.exec_module(helper)
    plan = helper.make()
    meta = json.loads((path/"observations/receipts.json").read_bytes())
    check(h((json.dumps(plan, sort_keys=True, indent=2)+"\n").encode()).hex() == meta["plan"],
          "retained candidate plan")
    vector = helper.evo.vector()
    family = bytes.fromhex(vector["context"]["family"])
    rows = [helper.evo.EMPIRICAL["tasks"]]+[w["rows"] for w in json.loads(
        (FORMAL/"vectors/model-task-windows-v1.json").read_bytes())["windows"]]
    payloads, roles = {}, set()
    for j, receipt in enumerate(meta["runs"]):
        record = path/f"observations/trial-{j}.json"
        check(sha(record) == receipt["stdout"] and receipt["exit"] == 0, "native receipt")
        d = json.loads(record.read_bytes())
        arm = d["strategy"]
        roles.add((arm, d["producer"]))
        origin, child = d["rounds"]
        check(child["start_tip"] == origin["end_tip"] and child["parent"] == origin["release"]
              and origin["start_tip"] == d["genesis"] and child["end_tip"] == child["observations"][-1][1]
              and arm in ARMS[1:], "same branch")
        for name, case in (("old72", origin), (arm, child)):
            current = (d["genesis"], d["network"], case)
            check(payloads.setdefault(name, current) == current, "common parent and backend equivalence")
    check(len(meta["runs"]) == len(roles) == 6 and set(payloads) == set(ARMS)
          and all({(name, s) for s in ("legacy", "authenticated_v1")} <= roles for name in ARMS[1:]),
          "paired observations")
    packages, predictions = [], []
    for index, name in enumerate(ARMS):
        genesis, network, item = payloads[name]
        n = 1 if index == 0 else 2
        at = (n-1)*128+56
        obs = item["observations"]
        for d, point in zip((0, 5, 6), obs, strict=True):
            check(point == [at+d, point[1], at+d, d, 2*d, 12, d == 6], "depth/work threshold")
        check(item["closure"][-2:] == [True, 666666] and
              item["evidence"][:5] == [plan["roots"][n-1], 2 if n == 1 else 0, 6, 2, 666666],
              "same native score")
        score = (666666).to_bytes(8, "little")
        cid = bytes.fromhex(item["candidate"])
        leaf = H("allocation-leaf", cid, bytes.fromhex(vector["author"]), score)
        check(H("release", bytes.fromhex(item["parent"]), cid, (1000).to_bytes(8, "little"),
                leaf, score).hex() == item["release"], "release binding")
        model = plan["models"][name]
        raw = bytes.fromhex(model["model"])
        values, mask = helper.evo.decode_model(raw, family)
        check(item["artifact"] == model["artifact"] == helper.evo.artifact(family, values, mask).hex(),
              "exact ILM3 artifact")
        pred = [helper.evo.predictions(values, mask, [r["features"] for r in batch]) for batch in rows]
        hits = [sum(v == t["label"] for v, t in zip(ys, tasks, strict=True))
                for ys, tasks in zip(pred, rows, strict=True)]
        check(hits == model["correct"], "independent panels")
        predictions.append(dict(predictions=pred, correct=hits))
        anchor = dict(n=n, name=name, family=family.hex(), genesis=genesis, network=network,
                      parent=item["parent"], release=item["release"], artifact=item["artifact"],
                      candidate=item["candidate"], tx=item["transaction"], observed=obs[2][1],
                      owner=plan["owner"], windows=plan["sha256"], roots=plan["roots"],
                      observation=sha512(compact(item)).hexdigest(),
                      evaluation=sha512(compact(item["evidence"])).hexdigest(), digest=h(raw).hex())
        packages.append(wire_version(raw, anchor, packages[0] if index else None))
    pins = [p["owner"]["pins"] for p in packages]
    for field in ("candidate", "release", "tx", "artifact", "observed", "digest"):
        check(len({p["anchor"][field] for p in pins}) == 4, "distinct "+field)
    check(len({p["env"] for p in pins}) == 1 and len({p["tcv1"] for p in pins}) == 4
          and len({p["tcv2"] for p in pins}) == 4, "four local versions sharing one environment")
    return packages, pins, predictions
