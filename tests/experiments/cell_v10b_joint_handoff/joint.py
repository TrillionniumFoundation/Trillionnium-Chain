"""Independent temporary growth networks for joint native retirement and full lineage recovery."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zlib

HERE = Path(__file__).resolve().parent
Q = Path(os.environ.get("CELL_ACCOUNTS", HERE.parent/"cell_v10b_shard_accounts"))
sys.path.insert(0, str(Q))
import fund
from fund import inputs, require, sha, short, ARTIFACTS, collect


def support(root):
    old = (Q/"settlement.rs").read_bytes()
    require(sha(old) == "5cbe5d10c9389f3e770368dd6694fb8c8331b5f3a4d18d85ae012467f57af68a",
            "prior driver")
    text = old.decode().split("fn main()")[0].lstrip("/!")
    text = text[text.index("use serde_json"): ]
    text = text[:text.index("    let namespace = match")] + """
    let namespace = match policy {
        "six" => "joint-six-paid-v1",
        "four" => "joint-four-paid-v1",
        "mixed" => "joint-four-lapse-v1",
        _ => return Err("policy".into())
    };
""" + text[text.index("    let settings = Settings"):]
    text = text.replace("public(s + 1)", "public(who(s as usize))")
    text = text.replace("public(s as u64 + 1)", "public(who(s))")
    text = text.replace("(1..=6).map(|i|hex::encode(public(i)))",
                        "(0..6).map(|i|hex::encode(public(who(i))))")
    primer = """
        if h == 13 {
            for i in 2..6 {
                let mut payment = public(who(i)).to_vec();
                payment.extend(4096u64.to_le_bytes());
                let tx = signed(node.settings(), 0, start + batch.len() as u64, 1, payment);
                tx_bytes += tx.len();
                batch.push(tx);
            }
        }
"""
    marker = "        let cnt = batch.len();"
    require(marker in text, "float placement")
    text = text.replace(marker, primer + marker)
    path = "trillionnium/crates/trnm-pon-node/src/store/funding/tests.rs"
    original = (root/path).read_bytes()
    require(subprocess.check_output(["git", "show", "HEAD:"+path], cwd=root,
                                    env=dict(os.environ,GIT_NO_LAZY_FETCH="1")) == original, "dev fixture")
    raw = original.decode()
    helper = raw[raw.index("fn signed("):raw.index("fn mine(")].replace("crate::Settings", "Settings")
    return {"accounts.rs": text.encode(), "development_fixture.rs": fund.helper(root)+helper.encode(),
            "joint.rs": (HERE/"joint.rs").read_bytes()}


def provenance(root):
    result = fund.provenance(root)
    for tail in ("retained.rs", "version_content.rs", "version_content_closure_v3.rs",
                 "erasure/provider.rs", "store.rs"):
        n = "trillionnium/crates/trnm-data-availability/src/cell/"+tail
        data = (root/n).read_bytes()
        require(subprocess.check_output(["git", "show", "HEAD:"+n], cwd=root,
                                        env=dict(os.environ, GIT_NO_LAZY_FETCH="1")) == data, n)
        result["owner_sources"][n] = sha(data)
    return result


def build(a, work):
    root = a.candidate.resolve()
    deps = a.deps.resolve()
    subprocess.run(["bash", "scripts/project-preflight.sh", "--audit"], cwd=root, check=True)
    meta = provenance(root)
    rustc = subprocess.check_output(["rustc", "--version"], text=True).strip()
    require(rustc.startswith("rustc 1.95.0 "), "toolchain")
    libs = {n: deps/f"lib{n}-{v}.rlib" for n, v in ARTIFACTS.items()}
    if a.cargo:
        libs = collect(a.cargo, deps)
    work.mkdir(mode=0o700)
    files = support(root)
    for k,v in files.items():
        (work/k).write_bytes(v)
    meta["helpers"] = {k:sha(v) for k,v in files.items()}
    cmd = ["rustc", "--edition=2021", "-Copt-level=1", "-Ccodegen-units=1", "-Cdebuginfo=0",
           "-Cstrip=debuginfo", "-Coverflow-checks=yes", "joint.rs",
           "-L", f"dependency={deps}", "-o", "observe"]
    for name, path in sorted(libs.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    meta.update(rustc=rustc, deps={path.name: sha(path.read_bytes()) for path in libs.values()},
                files={n: sha((HERE/n).read_bytes()) for n in ("joint.rs", "joint.py")},
                binary=sha((work/"observe").read_bytes()), trials={}, smoke=a.smoke)
    return meta


def metadata(root):
    from fixture import cases, arguments, g, num
    table = cases()
    p = arguments(table)
    versions = sorted(bytes.fromhex(x["pins"]["version"]) for x in table.values())
    receipt = {}
    for epoch, start, end in ((7, 20, 100), (8, 98, 110)):
        raw = b"".join(x+num(start, 8)+num(end, 8) for x in versions)
        receipt[str(epoch)] = g(b"RetainedVersions/v1", num(epoch, 8), num(2, 2), raw).hex()
    require(receipt["7"] == p["proof"]["retained"], "old retention metadata")
    data = dict(parent=p["parent"], child=p["child"], proof=p["proof"], windows=receipt)
    (root/"roster.json").write_text(short(data))
    for kind in ("parent", "packed"):
        (root/kind).write_bytes(table[kind]["tcv2"])


STAGES = ("fund", "store", "old", "partial", "resume", "both", "switch",
          "new", "last", "finish", "reopen")
PHASES = {"initial": STAGES[:3], "overlap": STAGES[3:6], "continuity": STAGES[6:9],
          "final": STAGES[9:]}
POLICIES = ("six", "four", "mixed")


def compact(sample):
    # The native stage output includes all receipts. Intern identical values
    # across reopens without assuming that any two replays actually agree.
    for section, table in (("sync", "effects"), ("budgets", "journals")):
        rows, names = [], {}
        for phase in STAGES:
            container = sample[phase]
            if section == "budgets":
                container = container.get("ledger", {})
            if section in container:
                refs = []
                for row in container[section]:
                    key = short(row)
                    if key not in names:
                        names[key] = len(rows)
                        rows.append(row)
                    refs.append(names[key])
                container[section] = refs
        sample["store" if table == "effects" else "partial"][table] = rows


def run(a):
    work, out = a.work.resolve(), a.out.resolve()
    out.mkdir(mode=0o700)
    jobs, pins = inputs()
    meta = build(a, work)
    for policy in (["four"] if a.smoke else POLICIES):
        n = 2 if a.smoke else len(jobs)
        with tempfile.TemporaryDirectory(dir=a.temp) as home:
            root = Path(home)
            seeds = root/"seeds"
            seeds.mkdir()
            for j in range(n):
                (seeds/str(j)).write_bytes(jobs[j][2])
            (root/"pins.json").write_text(short(pins[:n]))
            metadata(root)
            sample = {}
            for step in STAGES:
                if step == "old":
                    shutil.rmtree(seeds)
                if not seeds.exists():
                    scratch = root/"scratch"
                    if scratch.exists():
                        shutil.rmtree(scratch)
                    scratch.mkdir()
                result = subprocess.run([work/"observe", policy, step, str(n)], check=True,
                                        cwd=root, stdout=subprocess.PIPE, timeout=145)
                sample[step] = json.loads(result.stdout)
                print(policy, step, n, sum(f.stat().st_size for f in root.rglob("*") if f.is_file()),
                      flush=True)
            compact(sample)
            for label, fields in PHASES.items():
                record = {k:sample[k] for k in fields}
                data = base64.b64encode(zlib.compress(short(record).encode(), 9))+b"\n"
                name = policy+"-"+label+".txt"
                meta["trials"][name] = sha(data)
                (out/name).write_bytes(data)
    (out/"metadata.json").write_text(json.dumps(meta, sort_keys=True, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "out", "candidate", "deps"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--cargo", type=Path)
    parser.add_argument("--temp", type=Path, default=Path("/tmp"))
    parser.add_argument("--smoke", action="store_true")
    run(parser.parse_args())
