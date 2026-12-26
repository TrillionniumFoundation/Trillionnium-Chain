"""Two actual V5 releases, plus ordinary traffic only in the unused heights."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from time import monotonic_ns

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "model_chain_replay"
sys.path.insert(0, str(BASE))
from run import FIXTURE, ROOT, VECTOR, LIBS, build, digest, dump, inputs, require, sha

ORDER = (("legacy", 0), ("legacy", 1), ("legacy", 8),
         ("authenticated_v1", 8), ("authenticated_v1", 1), ("authenticated_v1", 0),
         ("authenticated_v1", 0), ("authenticated_v1", 1), ("authenticated_v1", 8),
         ("legacy", 8), ("legacy", 1), ("legacy", 0))
PRIOR = BASE/"observations/receipts.json"


def once(text, old, new):
    require(text.count(old) == 1, "observer revision")
    return text.replace(old, new)


def source():
    text = (BASE/"observer.rs").read_text()
    signer = (ROOT/FIXTURE).read_text()
    signer = signer[signer.index("fn signed("):signer.index("fn step(")]
    signer = once(signer, "fn signed(", "fn signed_at(")
    signer = once(signer, "state: &State", "sequence: u64")
    signer = once(signer, "nonce: nonce(state, who)", "nonce: sequence")
    text = once(text, "assert_eq!(args.len(), 2);", """assert_eq!(args.len(), 3);
    let load: usize = args[2].parse().unwrap();
    assert!(matches!(load, 0 | 1 | 8));
    let mut queued = Vec::new();
    let mut book = Vec::new();
    let mut signing = 0u128;""")
    text = once(text, "0usize..3", "0usize..2")
    text = once(text, "if r < 2 { 128 } else", "if r == 0 { 128 } else")
    text = once(text, "let txs = match k", "let mut txs = match k")
    text = once(text, "            let start = begin.elapsed().as_nanos();", """
            let unused = txs.is_empty();
            if unused && load > 0 {
                let started = begin.elapsed().as_nanos();
                txs = ordinary(&cfg, &states.2, load);
                signing += begin.elapsed().as_nanos() - started;
            }
            let start = begin.elapsed().as_nanos();""")
    text = once(text, "            if !ids.is_empty() {", """
            if unused {
                assert_eq!(ids.len(), load);
                for id in &ids {
                    queued.push((*id, tip, h));
                }
            } else {""")
    text = once(text, "            assert_eq!(states.0, tip);", """            assert_eq!(states.0, tip);
            let row = balances(&states.2);
            assert_eq!(row[2], queued.len() as u64 + r as u64 + u64::from(k >= 56));
            book.push(row);""")
    text = once(text, "    assert_eq!(count, 17);", """    let replay_ns = begin.elapsed().as_nanos();
    assert_eq!(count, 12 + 182 * load);
    let now = s.genesis_time() + 1900;
    let observed = audit_transfers(&a, &queued, now);
    assert_eq!(observed, audit_transfers(&b, &queued, now));
    assert_eq!(observed[1], 176 * load);
    let elapsed = begin.elapsed().as_nanos();
    let extra: Vec<_> = queued.iter().map(|(id, _, _)| hex::encode(id)).collect();
    assert_eq!(extra.iter().collect::<std::collections::BTreeSet<_>>().len(), extra.len());""")
    text = once(text, '"elapsed_ns":begin.elapsed().as_nanos()', """
 "elapsed_ns":elapsed,"replay_ns":replay_ns,"signing_ns":signing,
 "accounts":book,"transfers":extra,"load":load,"audit":observed""")
    return text + "\n" + signer + "\n" + (HERE/"mixed.rs").read_text()


def prepare():
    require(sha(PRIOR) == "0977c6d789489a93a4b7b8dc08136762ef5510ea5d10a9531e886aa700dc53e9",
            "public library record")
    prior = json.loads(PRIOR.read_bytes())
    require(inputs(ROOT, BASE) == prior["source_sha256"], "public observer files")
    return prior


def cached(tmp, deps, prior):
    """Read-only link with each original public artifact selected by digest."""
    libs = {}
    for name in LIBS:
        matches = [p for p in deps.glob(f"lib{name}-*.rlib") if sha(p) == prior["linked_sha256"][name]]
        require(len(matches) == 1, "expected exact library " + name)
        libs[name] = matches[0]
    fixture = (ROOT / FIXTURE).read_text()
    chunks = (("fn public(", "fn vector()"), ("fn compare_witness(", "fn initial("),
              ("fn nonce(", "fn step("), ("fn digest(", "fn close("), ("fn release(", "#[test]"))
    helpers = "".join(fixture[fixture.index(a):fixture.index(b, fixture.index(a))] for a,b in chunks)
    (tmp/"fixture.rs").write_text(helpers)
    require(sha(tmp/"fixture.rs") == prior["helper_sha256"], "public helper")
    (tmp/"oracle.json").write_bytes((ROOT/VECTOR).read_bytes())
    exe = tmp/"observer"
    rustc = os.environ.get("RUSTC", "rustc")
    cmd = [rustc, *prior["flags"], "-L", "dependency=" + str(deps)]
    for name, path in libs.items():
        cmd += ["--extern", f"{name}={path}"]
    subprocess.run([*cmd, "observer.rs", "-o", exe], cwd=tmp, check=True)
    require(all(sha(p) == prior["linked_sha256"][k] for k,p in libs.items()), "read-only inputs")
    meta = {k: prior[k] for k in ("flags", "node_profile", "helper_sha256", "linked_sha256")}
    meta["binary_sha256"] = sha(exe)
    meta["rustc"] = subprocess.check_output([rustc, "--version"], text=True).strip()
    return exe, meta


def compact(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"))+"\n"


def store_history(data, out, load):
    # Split the per-transfer IDs from fixed-size observations.
    ids = data.pop("transfers")
    for first in range(0, len(ids), 512):
        p = out/f"ids-{load}-{first//512}.json"
        if not p.exists():
            p.write_text(compact(ids[first:first+512]))
        require(p.read_text() == compact(ids[first:first+512]), "transaction stream")
    target = out/f"history-{load}.json"
    if not target.exists():
        target.write_text(compact(data))
    require(target.read_text() == compact(data), "full branch per load")


def collect(out, deps=None):
    prior = prepare()
    out.mkdir()
    with tempfile.TemporaryDirectory(prefix="v5-mixed-") as folder:
        tmp = Path(folder)
        generated = tmp/"generated"
        generated.mkdir()
        caller = source()
        (generated/"observer.rs").write_text(caller)
        if deps:
            exe, meta = cached(generated, deps, prior)
        else:
            # Force a fresh, isolated target even if the parent environment sets one.
            os.environ["CARGO_TARGET_DIR"] = str(tmp/"target")
            exe, meta = build(ROOT, generated, tmp)
        meta.update(generated_sha256=digest(caller.encode()), exact_prior_artifacts=bool(deps),
                    source_sha256={name:sha(HERE/name) for name in ("mixed.py","mixed.rs")}, runs=[])
        for trial,(owner, load) in enumerate(ORDER, 1):
            require(sha(exe) == meta["binary_sha256"], "binary")
            with tempfile.TemporaryDirectory(dir=tmp) as data:
                before = monotonic_ns()
                result = subprocess.run([exe, owner, str(load)], cwd=data,
                    env={"LANG":"C","TMPDIR":data,"RAYON_NUM_THREADS":"1"},
                    stdin=subprocess.DEVNULL, capture_output=True, timeout=900)
                wall = monotonic_ns()-before
            if result.returncode or result.stderr:
                print("native failure", trial, result.returncode, result.stderr[-600:], flush=True)
                raise ValueError("native run")
            raw = json.loads(result.stdout)
            require(compact(raw).encode() == result.stdout, "canonical native output")
            timing = {k: raw.pop(k) for k in ("elapsed_ns","replay_ns","timings_ns","samples_ns",
                                               "producer","signing_ns")}
            require(raw["load"] == load and timing["producer"] == owner, "schedule")
            store_history(raw, out, load)
            (out/f"run-{trial}.json").write_text(compact(timing))
            meta["runs"].append(dict(trial=trial, producer=owner, load=load, process_ns=wall,
                                     stdout_sha256=digest(result.stdout), exit=0, stderr_bytes=0))
            (out/"receipts.json").write_text(dump(meta))
            print(trial, owner, load, round(wall/1e9, 3), raw["tip"], flush=True)
        require(prepare() == prior, "unchanged public inputs")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--exact-prior-deps", type=Path)
    args = ap.parse_args()
    collect(args.out.resolve(), args.exact_prior_deps.resolve() if args.exact_prior_deps else None)
