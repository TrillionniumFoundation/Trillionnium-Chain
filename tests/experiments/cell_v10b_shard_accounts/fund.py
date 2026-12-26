"""Read real synthetic release inputs, then observe independent Task-funded RS arenas."""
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
CONTROL = Path(os.environ.get("CELL_CONTROL", HERE.parent/"cell_v10b_control_projection"))
sys.path.insert(0, str(CONTROL))
import check_projection
from run_projection import source, sha, require, short
from fixture import cases, arguments
from audit_shards import expected_operations

NODE = "trillionnium/crates/trnm-pon-node/src/store/storage_service"
FILES = [NODE+"/"+n for n in ("shard.rs", "version_shard_plan_tests.rs")]
FILES += ["trillionnium/crates/trnm-service-settlement/src/native_budget.rs",
          "trillionnium/crates/trnm-data-availability/src/cell/retention.rs",
          "trillionnium/crates/trnm-pon-node/src/store/funding.rs",
          "config/pon/devnet-v1.json", "config/pon/ledger-v1.json",
          "trillionnium/crates/trnm-mvcc-fee/src/pon_executor.rs"]
ARTIFACTS = dict(trnm_pon_node="0b7c15a1bb9daeb6", trnm_data_availability="e7dc58a320cdda6d",
                 trnm_service_settlement="a4fd972b2dd07ee1", trnm_mvcc_fee="6cb92e9a91928398",
                 trnm_protocol="6014ab795cf7737a", trnm_crypto_primitives="eb88830ec114a33e",
                 serde_json="710556fa38a6f71c", hex="2fc7d26d85c71ab4")


def inputs():
    table = cases()
    q, p = table["packed"], table["parent"]
    jobs = q["jobs"]+p["jobs"][:1]
    pins = arguments(table)
    prior = CONTROL/"records"
    history = json.loads((prior/"metadata.json").read_text())
    require(sha((prior/"metadata.json").read_bytes()) ==
            "85dccec94d7a61e9ae26b39ca23537da417501dbb4e6effbbd63f1801b495073", "control experiment")
    def data(name):
        raw = (prior/name).read_bytes()
        require(sha(raw) == history["files"][name], "control receipt")
        return json.loads(zlib.decompress(base64.b64decode(raw.strip(), validate=True)))
    views = data("publication.txt")
    prior_terms = [v for row in views for v in row["value"]["added"]["published"]]
    require(prior_terms == expected_operations(table, pins), "original shard receipts")
    catalog = check_projection.make_catalog(jobs, pins, prior_terms)
    packets = check_projection.packet_set(data("vectors.txt"), catalog, table,
                                          check_projection.manifests(table, jobs))
    raw_manifest = {}
    for kind, release in (("child", q), ("parent", p)):
        packet = packets["raw", kind][0]
        content = packet[10:10+int.from_bytes(packet[6:10], "big")]
        require(content == release["tcv2"], "original carried TCV2")
        for m, tail in zip(release["pins"]["members"], content.split(b"TCM1")[1:], strict=True):
            raw_manifest[m[0]] = b"TCM1"+tail[:m[-1]-4]
    source_rows = []
    for j, (mid, idx, payload) in enumerate(jobs):
        key, ids, size = pins["codes"][j]
        source_rows.append(dict(manifest=mid.hex(), raw=raw_manifest[mid.hex()].hex(),
                                code=key, ids=ids, index=idx, wire=size))
    return jobs, source_rows


def helper(root):
    text = (root/FILES[1]).read_text()
    # Reuse the public development fixture's normal Task transaction construction.
    body = text[text.index("    let network = node.settings.network()"):text.index("    let parent = node.active()")]
    return ("fn prepare(node:&Node,provider:Hash,amount:u64,until:u64,nonce:u64)->(Hash,Vec<u8>){\n"
            +body.replace("node.settings.", "node.settings().")
            +"    (task,transaction.encode().unwrap())\n}\n").encode()


def provenance(root):
    origin = source(root)
    tree = {}
    for n in FILES:
        actual = (root/n).read_bytes()
        expected = subprocess.check_output(["git", "show", "HEAD:"+n], cwd=root,
                                          env=dict(os.environ, GIT_NO_LAZY_FETCH="1"))
        require(actual == expected, "tracked candidate "+n)
        tree[n] = sha(actual)
    return dict(baseline=origin, owner_sources=tree, fixture=sha(helper(root)))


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
    (work/"settlement.rs").write_bytes((HERE/"settlement.rs").read_bytes())
    (work/"development_fixture.rs").write_bytes(helper(root))
    cmd = ["rustc", "--edition=2021", "-Copt-level=1", "-Ccodegen-units=1", "-Cdebuginfo=0",
           "-Cstrip=debuginfo", "-Coverflow-checks=yes", "settlement.rs",
           "-L", f"dependency={deps}", "-o", "observe"]
    for name, path in sorted(libs.items()):
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run(cmd, cwd=work, check=True)
    meta.update(rustc=rustc, deps={path.name: sha(path.read_bytes()) for path in libs.values()},
                files={n: sha((HERE/n).read_bytes()) for n in ("settlement.rs", "fund.py")},
                binary=sha((work/"observe").read_bytes()), trials={}, smoke=a.smoke)
    return meta


def collect(path, deps):
    result = {}
    for line in path.read_text().splitlines():
        entry = json.loads(line)
        if entry["reason"] != "compiler-artifact":
            continue
        name = entry["target"]["name"]
        if name in ARTIFACTS:
            for f in map(Path, entry["filenames"]):
                if f.suffix == ".rlib" and f.parent.resolve() == deps:
                    require(result.setdefault(name, f) == f, "unambiguous native libraries")
    require(set(result) == set(ARTIFACTS), "all direct libraries")
    return result


def run(a):
    work, out = a.work.resolve(), a.out.resolve()
    out.mkdir(mode=0o700)
    jobs, pins = inputs()
    meta = build(a, work)
    for policy in (["payload"] if a.smoke else ["payload", "arena", "balanced"]):
        n = 1 if a.smoke else len(jobs)
        with tempfile.TemporaryDirectory(dir=a.temp) as home:
            root = Path(home)
            seeds = root/"seeds"
            seeds.mkdir()
            for j in range(n):
                (seeds/str(j)).write_bytes(jobs[j][2])
            (root/"pins.json").write_text(short(pins[:n]))
            sample = {}
            for step in ("fund", "store", "reopen"):
                if step == "reopen":
                    shutil.rmtree(seeds)
                result = subprocess.run([work/"observe", policy, step, str(n)], check=True,
                                        cwd=root, stdout=subprocess.PIPE, timeout=105)
                sample[step] = json.loads(result.stdout)
                print(policy, step, n, sum(f.stat().st_size for f in root.rglob("*") if f.is_file()),
                      flush=True)
            data = base64.b64encode(zlib.compress(short(sample).encode(), 9))+b"\n"
            name = policy+".txt"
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
