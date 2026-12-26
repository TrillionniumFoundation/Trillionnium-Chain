"""Local-only bounded request-window control for the existing 16 MiB scale fixture."""
import argparse
import base64
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import zlib

HERE = Path(__file__).resolve().parent
SCALE = HERE.parent/"cell_piece_scale"
sys.path.insert(0, str(SCALE))
import probe

ROOT = probe.ROOT
check, sha, compact = probe.check, probe.sha, probe.compact
M09 = ROOT/"trillionnium/crates/trnm-data-availability/src"
PEER = Path("cell/bep52_storage/peer.rs")
DIRECT = ("borsh", "ed25519_dalek", "fs2", "getrandom", "libc", "rusqlite", "serde",
          "serde_json", "sha2", "trnm_crypto_primitives", "trnm_protocol", "zeroize", "rustix")
ARMS = ((0, 0), (1, 1000), (2, 0), (4, 1000), (1, 0), (2, 1000), (4, 0))


def scripts():
    check(probe.scripts() == {"scale.rs": "4e2e5d9fd3ebd73f7bb83fa50e413b85d9b5e0a6c7929b14e4cfd7d9e56f1721",
                              "probe.py": "b349a10660b826a88ffbd525a99b19353fa120bba689ab20a929c18ba49cde68"}
          and sha(M09/PEER) == "0acbb7cabd2619415e06a0d593d416ddcc600a823b9fece46d8f605c0cb8d9fc",
          "unchanged originals")
    return {name: sha(HERE/name) for name in ("run_window.py", "window.rs")}


def candidate():
    """Only the receive loop and measurements are replaced in a private source copy."""
    text = (M09/PEER).read_text()
    head = text.index("fn fetch_peer(")
    first = text.index("    let deadline = session.request_deadline()?;", head)
    start = text.index("        let mut rejected = false;", first)
    end = text.index("        if rejected {\n            continue;", start)
    last = text.index("    stream.shutdown(Shutdown::Write)?;", end)
    return (text[:head]+'include!("window.rs");\n\n'+text[head:first]+
            '    let mut metrics = Metrics::new();\n'+text[first:start]+
            '        let rejected = receive_piece(&mut stream, &mut state, session, index as u32, '
            'chunk.size, &mut bytes, &mut metrics)?;\n'+text[end:last]+
            '    metrics.finish();\n'+text[last:])


def libraries(cache):
    result = {}
    for row in (cache/"cargo.jsonl").read_text().splitlines():
        item = json.loads(row)
        name = item.get("target", {}).get("name")
        if item["reason"] != "compiler-artifact" or name not in DIRECT:
            continue
        if name == "sha2" and not item["package_id"].endswith("sha2@0.10.9"):
            continue
        path, = [Path(f) for f in item["filenames"] if f.endswith(".rlib")]
        check(name not in result and path.is_relative_to(cache/"target/release"), "link input")
        result[name] = path
    check(set(result) == set(DIRECT), "M09 inputs")
    return {**result, **probe.libraries(cache)}


def artifacts(work):
    return {str(p): sha(work/p) for p in (Path("src")/PEER, Path("src")/PEER.parent/"window.rs",
            "scale.rs", "control", "candidate", "libtest_window.rlib")}


def build(work, cache):
    if work.exists() and (work/"src").exists():
        raise ValueError("choose fresh work directory")
    work.mkdir(parents=True, exist_ok=True)
    (work/"tmp").mkdir(mode=0o700, exist_ok=True)
    os.environ["TMPDIR"] = str(work/"tmp")
    version = subprocess.check_output(["rustc", "--version"], text=True).strip()
    check(version.startswith("rustc 1.95.0 ") and os.nice(0) == 10, "environment")
    meta = dict(sources=probe.source_id(), snapshot=probe.SNAP, scripts=scripts(),
                rustc=version, nice=10, jobs=1)
    if not cache:
        probe.compile_libs(ROOT, work)
        cache = work
    paths = libraries(cache)
    meta["linked"] = {k: sha(v) for k, v in paths.items()}
    base = ["rustc", "--edition", "2021", "-L", f"dependency={cache/'target/release/deps'}"]
    def extern(names):
        return [arg for name in names for arg in ("--extern", f"{name}={paths[name]}")]
    shutil.copytree(M09, work/"src")
    (work/"src"/PEER).write_text(candidate())
    shutil.copyfile(HERE/"window.rs", work/"src"/PEER.parent/"window.rs")
    shutil.copyfile(SCALE/"scale.rs", work/"scale.rs")
    auxiliary = work/"libtest_window.rlib"
    cmd = base + ["--crate-type", "lib", "--crate-name", "trnm_data_availability",
                  "--cfg", 'feature="default"', "-C", "opt-level=3", "-C", "codegen-units=1"]
    env = dict(os.environ, CARGO_MANIFEST_DIR=str(M09.parent), CARGO_PKG_NAME="trnm-data-availability")
    subprocess.run(cmd+extern(DIRECT)+[work/"src/lib.rs", "-o", auxiliary], env=env, check=True)
    for name in ("control", "candidate"):
        if name == "candidate":
            paths["trnm_data_availability"] = auxiliary
        cmd = base + ["-C", "opt-level=2", "-C", "codegen-units=1", "-C", "overflow-checks=yes"]
        subprocess.run(cmd+extern(probe.LIBS)+[work/"scale.rs", "-o", work/name], check=True)
    meta["artifacts"] = artifacts(work)
    return meta


def trial(work, temp, depth, delay, reverse):
    check(shutil.disk_usage(temp).free >= 1024**3 and
          int(Path("/proc/meminfo").read_text().split("MemAvailable:")[1].split()[0])
          >= 2*1024*1024, "available capacity")
    name = "candidate" if depth else "control"
    env = dict(os.environ, WINDOW_TEST_WIDTH=str(depth), WINDOW_TEST_US=str(delay))
    with tempfile.TemporaryDirectory(dir=temp) as folder, tempfile.TemporaryFile() as out, \
            tempfile.TemporaryFile() as err:
        start = time.monotonic_ns()
        args = [work/name, "1048576", "true", str(reverse).lower()]
        proc = subprocess.Popen(args, cwd=folder, env=env, stdout=out, stderr=err)
        try:
            pid, status, usage = os.wait4(proc.pid, 0)
            proc.returncode = os.waitstatus_to_exitcode(status)
        finally:
            if proc.returncode is None:
                proc.kill()
                proc.wait()
        elapsed = time.monotonic_ns()-start
        err.seek(0)
        if proc.returncode or pid != proc.pid:
            raise RuntimeError(err.read().decode()[:2048])
        metrics = [json.loads(line) for line in err]
        out.seek(0)
        body = json.load(out)
    check(len(metrics) == (6 if depth else 0), "connection observations")
    body.update(cpu_us=round((usage.ru_utime+usage.ru_stime)*1e6), elapsed=elapsed,
                rss_kib=usage.ru_maxrss, depth=depth, delay=delay, connections=metrics)
    return body


def schedule():
    for group in range(3):
        for j in range(7):
            order = ARMS if group != 1 else ARMS[::-1]
            yield group, j, order[j:]+order[:j]


def run(work, out, cache, temp):
    meta = build(work, cache)
    out.mkdir()
    meta["filesystem"] = subprocess.check_output(["stat", "-f", "-c", "%T", temp], text=True).strip()
    meta["rounds"] = {}
    for g, j, order in schedule():
        first = time.monotonic()
        reverse = bool((g+j) % 2)
        cases = [trial(work, temp, d, us, reverse) for d, us in order]
        raw = compact(cases)
        file = out/f"round-{g*7+j:02d}.txt"
        file.write_bytes(base64.b64encode(zlib.compress(raw, 9))+b"\n")
        meta["rounds"][file.name] = sha(file)
        print(file.name, len(raw), file.stat().st_size, round(time.monotonic()-first, 3), flush=True)
    check(artifacts(work) == meta["artifacts"] and scripts() == meta["scripts"]
          and {k: sha(v) for k, v in libraries(cache or work).items()} == meta["linked"],
          "unchanged build")
    (out/"receipt.json").write_bytes(compact(meta)+b"\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--cached", type=Path)
    p.add_argument("--temp", type=Path, default=Path("/dev/shm"))
    args = p.parse_args()
    subprocess.run(["bash", "scripts/project-preflight.sh"], cwd=ROOT, check=True)
    os.environ.update(RUSTUP_TOOLCHAIN="1.95.0", CARGO_BUILD_JOBS="1", CARGO_NET_OFFLINE="true")
    run(args.work.resolve(), args.out.resolve(), args.cached.resolve() if args.cached else None, args.temp.resolve())
