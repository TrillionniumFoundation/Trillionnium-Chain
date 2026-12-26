"""Replay admission on application-owned public material, using native M09 and M06."""
import argparse
from contextlib import ExitStack
from hashlib import sha512
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/"cell_window_authority"
sys.path.insert(0, str(OLD))
import experiment as prev
from binding import ROOT, check, compact, context, frame, h, mapping, member, old, sha, strong, u16, u32, u64, INPUTS

KIT = "3d5972a2f88d9b4e5fddc354fb64fb7bcaf15488a61d915cd11351e32d7f6ef6"
SUPPORT = {"experiment.py": "5b257c5801b2f3dc2e328ccc7e04bc834e123a5f9c07470db43c65f6117466b0",
           "authority.rs": "891be854f74e764a929e2fbc8f888ddf0a406deced63ae6bb1dee7d82bf62e54"}
SCRIPTS = ("screen.py", "delivery.py", "consumer.rs")


def inputs(path):
    if path is None:
        raw = subprocess.check_output([sys.executable, "-B", HERE/"screen.py", "--kit"]).strip()
    else:
        raw = path.read_bytes()
    check(h(raw).hex() == KIT, "exact study, judgments, receipts, models, windows and template pin")
    return json.loads(raw)


def wire_version(raw, anchor, previous, manifest):
    n = anchor["n"]
    check(h(raw).hex() == anchor["digest"] and (previous is None) == (n == 1), "version")
    check(len(manifest) == 13492 and h(manifest).hex() == anchor["windows"], "original windows")
    env_ctx = context(bytes([5])*32)
    chunks = [member(env_ctx, manifest[j:j+6746]) for j in (0, 6746)]
    env_release = b"TCR1"+env_ctx+u32(2)+b"".join(sorted(x["key"] for x in chunks))
    declaration = b"TCD1"+u64(1)+bytes([6])*32+frame(env_release)+u16(1)+u16(0)+u16(2)
    for i, piece in enumerate(chunks):
        path = f"windows{i}.bin".encode()
        declaration += u16(len(path))+path+b"\x06"+piece["key"]+h(piece["data"])+u64(len(piece["data"]))
        declaration += u16(0) if i else u16(1)+u16(1)
    env_id = h(b"trnm.cell-dependency-closure.v1\0"+declaration)
    ctx = context(env_id)
    if previous:
        # The native adoption boundary requires the exact parent model root in
        # the child Cell contexts, with the other fields unchanged.
        ctx = ctx[:-128]+bytes.fromhex(previous["root"])+ctx[-96:]
    assigned = mapping(raw, "parts")
    model = [member(ctx, data) for _, _, data in assigned]
    files = model+chunks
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


def assemble_inputs(kit):
    check(kit["eligible"] == {"189": [], "190": ["joint"]}, "observed child eligibility")
    items = []
    for a in kit["anchors"]:
        name = a["name"]
        check(name == ("joint" if items else "parent"), "observed role")
        raw = bytes.fromhex(kit["models"][name])
        items.append(wire_version(raw, a, items[0] if items else None, bytes.fromhex(kit["manifest"])))
    return items


def once(text, before, after):
    check(text.count(before) == 1, "helper fragment "+before)
    return text.replace(before, after)


def sources(kit, items):
    check({p: sha(OLD/p) for p in SUPPORT} == SUPPORT, "authority helper")
    check({p: sha(prev.V5/p) for p in INPUTS} == INPUTS, "mapping helper")
    helper = prev.code()
    serve = once(helper["support.rs"].decode(), "2 | 5", "2 | 6")
    reader = helper["windows.rs"].decode()
    # Two environment files, one exact signed document when joined.
    for x, y in [
            ("const ENV: u64 = 3988;", "const ENV: u64 = 13492;"),
            ("max_chunks: if model { 4 } else { 1 }", "max_chunks: if model { 4 } else { 2 }"),
            ("self.model.max_chunks + 1", "self.model.max_chunks + self.env.max_chunks"),
            ("let env = copy(&view.environment().files()[0]);",
             "let env:Vec<_> = view.environment().files().iter().flat_map(copy).collect();"),
            ('"predictions":predictions}', '"predictions":predictions,"grade":grades(&m)}')]:
        reader = once(reader, x, y)
    glue = (OLD/"authority.rs").read_text().split("\n", 1)[1]
    for x, y in [
            ("(10204, 5, 5, 2)", "(19708, 6, 6, 2)"),
            ("assert_eq!(sequence, 3);", "assert_eq!(sequence, if r.n==1 {1}else{3});"),
            ('let kind = if req["rollback"]', '''let panel=if r.n==2 {
                admit_panel(&r,version,&store,end)
            }else{Value::Null};
            let kind=if req["rollback"]'''),
            ("hex::encode(receipt.evidence_set_commitment())", "hex::encode(receipt.evidence_set_commitment()),panel"),
            ('"fetch" => emit(', '''"review" => emit(review(&req)),
        "fetch" if req["ports"].as_array().unwrap().len()==2 => emit(environment(&req,&Release::from(&req["owner"]))),
        "fetch" => emit(''')]:
        glue = once(glue, x, y)
    return {"consumer.rs": (HERE/"consumer.rs").read_bytes(), "generated.rs": glue.encode(),
            "support.rs": serve.encode(), "windows.rs": reader.encode(), "templates.json": compact(kit["templates"]),
            "pins.json": compact([p["owner"]["pins"] for p in items])}


def assemble(work, cached, helper):
    if cached is None:
        old.compile_libs(ROOT, work)
        cached = work
    libs = old.libraries(cached)
    digests = {k: sha(v) for k, v in libs.items()}
    for name, data in helper.items():
        (work/name).write_bytes(data)
    binary = work/"consumer"
    cmd = ["rustc", "--edition", "2021", "-C", "opt-level=2", "-C", "codegen-units=1",
           "-C", "overflow-checks=yes", "-L", f"dependency={cached/'target/release/deps'}"]
    for name in old.LIBS:
        cmd.extend(["--extern", f"{name}={libs[name]}"])
    subprocess.run(cmd+[str(work/"consumer.rs"), "-o", str(binary)], check=True)
    check(digests == {k: sha(v) for k, v in libs.items()}, "linked inputs unchanged")
    return binary, digests


def choose(parent, target, revision, floor, sequence, now, digest):
    # Journal a local review that binds the study result, exact grant and current view.
    msg = prev.decision(parent, target, revision, floor)
    body = compact([KIT, msg["review"], sequence, now, digest])
    msg.update(review=sha512(b"local-joint-review-v1\0"+body).hexdigest(),
               request=h(b"local-joint-request-v1\0"+body).hex())
    return msg


def run(binary, path, items, stack):
    start = time.monotonic_ns()
    owners = [p["owner"] for p in items]
    for d in ("owner", "receiver"):
        (path/d).mkdir(mode=0o700)
    env = dict(owner=owners[0], files=items[0]["files"][4:])
    deliveries = [prev.stage(binary, path, env, range(2)), prev.stage(binary, path, items[0], range(4)),
                  prev.stage(binary, path, items[1], [0])]
    check({p.name for p in path.iterdir()} == {"receiver", "owner"}, "source stores closed and gone")
    cache = path/"receiver/cas.sqlite"
    original = sha(cache)
    issuers = [prev.start(binary, path, "issuer", stack) for _ in owners]
    roster, grants, log, commands = [], [[], []], [], []

    def message(name, doc, issuer=None):
        t = time.monotonic_ns()
        if issuer is None:
            result = old.call(binary, path, name, doc)
        else:
            result = prev.exchange(issuers[issuer], doc)
        commands.append([name, len(compact(doc))+int(issuer is not None), time.monotonic_ns()-t])
        check(sha(cache) == original, "unchanged main cache")
        return result

    def issue(i, t, expiry, withdrawal=False):
        doc = dict(now=t, until=expiry, withdrawn=withdrawal)
        g = message("issue", doc, i)
        check(g[:4] == [len(grants[i])+1, t, expiry, withdrawal], "issuer result")
        grants[i].append(g)

    for i, owner in enumerate(owners):
        roster.append(message("init", dict(owner=owner), i))
    issue(0, 120, 140)
    issue(1, 120, 123)
    catalog = message("catalog", dict(parent=owners[0], candidates=owners))
    floor, rev = catalog["floor"], 0

    def access(t, i, op, expected="current"):
        nonlocal rev, floor
        grant = grants[i][-1]
        if op == "decide":
            doc = choose(owners[0], owners[i], rev+1, floor, grant[0], t, grant[-1])
        else:
            doc = dict(parent=owners[0], chosen=owners[i], floor=floor)
        doc.update(sequence=grant[0], roster=roster[i][1], statement=grant[-1], now=t)
        result = message(op, doc)
        check(result["status"] == expected, "access status")
        if op == "decide" and expected == "current":
            rev += 1
            floor = result["value"][0]
        check(result["revision"] == rev, "owner state")
        log.append([t, i, op, grant[0], result])

    access(121, 0, "decide")
    access(122, 0, "read")
    access(123, 1, "decide", "lifetime")
    access(123, 0, "read")
    issue(1, 124, 136)
    access(124, 1, "decide")
    access(124, 1, "read")
    access(125, 1, "read")
    issue(1, 126, 136, True)
    access(126, 1, "read", "withdrawn")
    access(127, 0, "decide")
    access(128, 0, "read")
    access(140, 0, "read", "lifetime")
    for p in issuers:
        prev.finish(p)
    return dict(deliveries=deliveries, roster=roster, grants=grants, catalog=catalog, log=log,
                commands=commands, cas_hash=original, cas_files=prev.usage(path/"receiver"),
                documents=prev.usage(path/"owner"), adoption=(path/"adoption.db").stat().st_size,
                elapsed_ns=time.monotonic_ns()-start)


def deliver(work, cached, out, path):
    kit = inputs(path)
    source = old.source_id()
    rust = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(rust.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "host profile")
    items = assemble_inputs(kit)
    helper = sources(kit, items)
    binary, libs = assemble(work, cached, helper)
    start = time.monotonic_ns()
    msg = dict(models=kit["models"])
    results = old.call(binary, work, "review", msg)
    elapsed = time.monotonic_ns()-start
    check(results == {k: {f: kit["matrix"][k][f] for f in ("digest", "artifact", "grade")}
                      for k in kit["models"]}, "all public reviews")
    records = {"screen.json": dict(matrix=kit["matrix"], eligible=kit["eligible"], review=results,
                                   input=len(compact(msg)), elapsed_ns=elapsed)}
    with tempfile.TemporaryDirectory(dir=work/"tmp") as temp, ExitStack() as stack:
        records["delivery.json"] = run(binary, Path(temp), items, stack)
    out.mkdir(parents=True, exist_ok=False)
    for name, obj in records.items():
        (out/name).write_bytes(compact(obj)+b"\n")
    meta = dict(source=source, snapshot=old.SNAP, linked=libs, binary=sha(binary), rustc=rust,
                scripts={p: sha(HERE/p) for p in SCRIPTS}, kit=KIT,
                support={k: h(v).hex() for k, v in helper.items()}, jobs=1, nice=10,
                records={k: sha(out/k) for k in records})
    (out/"metadata.json").write_bytes(compact(meta)+b"\n")
    print([(a, b, c, d, e["status"], e["revision"]) for a, b, c, d, e in records["delivery.json"]["log"]])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--kit", type=Path)
    p.add_argument("--cached", type=Path)
    args = p.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    work = args.work.resolve()
    work.mkdir(mode=0o700, parents=True, exist_ok=False)
    (work/"tmp").mkdir(mode=0o700)
    os.environ.update(CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true", RUSTUP_TOOLCHAIN="1.95.0",
                      TMPDIR=str(work/"tmp"))
    deliver(work, args.cached.resolve() if args.cached else None, args.out.resolve(), args.kit)
