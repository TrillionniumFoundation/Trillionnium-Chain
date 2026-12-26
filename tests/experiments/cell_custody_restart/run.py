"""Copy cleanly closed synthetic TCA3 stores to fresh directories and renew local CPV4."""
import argparse
from contextlib import contextmanager
from hashlib import sha512
from importlib.util import module_from_spec, spec_from_file_location
import io
import json
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
TYPED = HERE.parent / "cell_typed_inference"
sys.path.insert(0, str(TYPED))


def module(name, source):
    loader = spec_from_file_location(name, source)
    result = module_from_spec(loader)
    loader.loader.exec_module(result)
    return result


native = module("earlier_inference", TYPED / "run.py")
oracle = module("earlier_oracle", TYPED / "verify.py")
peers, digest, compact, check = native.peers, native.digest, native.compact, oracle.check
SOURCES = (*native.SOURCE, "pq.rs", "version_retention.rs", "version_retention/codec.rs",
           "version_retention/catalog.rs", "retention.rs")
ARENA = ("objects/payload.arena", "objects/retention.sqlite", "versions.sqlite")


def build(tree, target):
    peer, previous = peers.build(tree, target)
    dest = tree / "example" if target else tree / peers.CRATE / "examples/custody_restart"
    dest.mkdir()
    (dest / "main.rs").write_text("mod task;\nfn main() { task::dispatch(); }\n")
    (dest / "task.rs").write_bytes((TYPED / "inference.rs").read_bytes()
                                   + b'\ninclude!("recovery.rs");\n')
    shutil.copyfile(TYPED / "forward.rs", dest / "forward.rs")
    shutil.copyfile(HERE / "recovery.rs", dest / "recovery.rs")
    if target:
        deps = target.resolve() / "release/deps"
        paths = {"trnm_data_availability": target.resolve() / "tmp/libm09_0.rlib"}
        for name in ("serde_json", "hex", "zeroize", "trnm_crypto_primitives", "trnm_protocol"):
            (paths[name],) = deps.glob(f"lib{name}-*.rlib")
        for name, version in (("sha2", "0.10.9"), ("getrandom", "0.2.17")):
            (paths[name],) = [p for p in deps.glob(f"lib{name}-*.rlib")
                              if f"{name}-{version}/" in (deps / (p.stem[3:]+".d")).read_text()]
        hashes = {k: digest(p) for k, p in paths.items()}
        check(all(hashes[name] == v for name, v in previous.items()), "native library agreement")
        cmd = ["rustc", "--edition", "2021", "-C", "codegen-units=1", "-C", "opt-level=1",
               "-L", f"dependency={deps}"]
        for name, path in paths.items():
            cmd.extend(["--extern", f"{name}={path}"])
        binary = tree / "recovery"
        subprocess.run(cmd + [str(dest / "main.rs"), "-o", str(binary)], check=True)
        check(hashes == {k: digest(p) for k, p in paths.items()}, "library changed")
        return peer, binary, hashes
    subprocess.run(["cargo", "build", "--release", "--locked", "--offline", "-j", "1",
                    "--target-dir", str(tree / "target"), "-p", "trnm-data-availability",
                    "--example", "custody_restart"], cwd=tree / "trillionnium", check=True)
    return peer, tree / "target/release/examples/custody_restart", None


def unpack(reader):
    data = reader.read(4)
    check(len(data) == 4, "frame header")
    count = int.from_bytes(data, "big")
    check(0 < count <= 8192, "bounded authority frame")
    payload = reader.read(count)
    check(len(payload) == count, "frame body")
    return payload


def names(root):
    return tuple(sorted(f.relative_to(root).as_posix() for f in root.rglob("*") if f.is_file()))


def inventory(directory):
    return {key: [(directory / key).stat().st_size, digest(directory / key)] for key in names(directory)}


def transplant(source, destination, tracked):
    destination.mkdir(mode=0o700)
    (destination / "objects").mkdir(mode=0o700)
    for relative in ARENA:
        initial, final = source / relative, destination / relative
        check(initial.is_file() and not initial.is_symlink(), "closed regular source")
        final.write_bytes(initial.read_bytes())
        stat = final.stat()
        key = (stat.st_dev, stat.st_ino)
        check(key not in tracked and stat.st_nlink == 1, "independent regular destination")
        tracked.add(key)
    check(inventory(source) == inventory(destination), "exact physical store bytes")


def recover(binary, directory, action, clock, conn=subprocess.DEVNULL):
    expected = tuple(sorted([*(f"retained/{s}" for s in ARENA), "trust/expectations.json",
                             "trust/roster", "trust/floor",
                             *(["trust/previous"] if action == "expired" else [])]))
    check(names(directory) == expected, "no previous CAS or metadata")
    output = subprocess.run([binary, action, str(clock)], cwd=directory, stdin=conn,
                            close_fds=True, stdout=subprocess.PIPE, check=True, timeout=35)
    return json.loads(output.stdout)


@contextmanager
def local_pair():
    host, client = socket.socketpair()
    with host, client:
        yield host, client


def trial(peer, binary, work, arm, first):
    n, rate = (3, 2.) if arm == "normal" else (4, .125)
    initial, parent = native.release(2)
    weights = oracle.update(initial, rate)["update"]
    files, owner = native.release(n, weights, bytes.fromhex(parent["root"]))
    source, authority = work / "source", work / "authority"
    for folder in (source, source / "owner", source / "cold", authority):
        folder.mkdir(mode=0o700)
    (authority / "publication.json").write_bytes(compact(owner))
    routes = ["full", "grant"] if first == "full" else ["grant", "full"]
    all_paths = [*routes, "missing", "expired"]
    copies = {k: work / k for k in all_paths}
    with local_pair() as (host, client):
        proc = subprocess.Popen([binary, "issuer"], cwd=authority, stdin=host, close_fds=True,
                                stdout=subprocess.PIPE)
        host.close()
        try:
            # Use a private endpoint for owner setup. The remaining stream goes directly to Rust.
            client.settimeout(10)
            with client.makefile("rb", buffering=8192) as reader:
                init = io.BytesIO(unpack(reader))
            client.settimeout(None)
            cpk, cpv = unpack(init), unpack(init)
            check(not init.read() and len(cpk) == 2047 and len(cpv) == 3573, "initial credentials")
            (source / "owner" / f"{n}.cpk").write_bytes(cpk)
            (source / "owner" / f"{n}.cpv").write_bytes(cpv)
            incoming = native.receive(peer, binary, source, files, owner, "cold")
            # All UDP fixtures and TCP providers are closed before creating the retained copy.
            check(set(x.name for x in source.iterdir()) == {"cold", "owner"}, "seed removal")
            archive = json.loads(subprocess.check_output([binary, "archive"], cwd=source,
                                                        input=compact(owner), timeout=35))
            retained = source / "retained"
            check(names(retained) == ARENA, "quiescent three-file store required")
            physical = inventory(retained)
            tracked = {(p.stat().st_dev, p.stat().st_ino) for p in (retained / k for k in ARENA)}
            floor = (source / "owner/floor").read_bytes()
            check(floor.hex() == archive["floor"], "independent floor")
            policy = {k: v for k, v in owner.items() if k not in ("snapshot", "content", "magnets")}
            policy["operation"] = archive["operation"]
            for action, directory in copies.items():
                directory.mkdir(mode=0o700)
                transplant(retained, directory / "retained", tracked)
                trust = directory / "trust"
                trust.mkdir(mode=0o700)
                (trust / "expectations.json").write_bytes(compact(policy))
                (trust / "roster").write_bytes(cpk)
                (trust / "floor").write_bytes(floor)
                if action == "expired":
                    (trust / "previous").write_bytes(cpv)
            shutil.rmtree(source)
            shutil.rmtree(authority)
            check(not source.exists() and not authority.exists(), "no issuer files or download CAS")
            results = []
            for now, action in enumerate(routes, 180):
                results.append(recover(binary, copies[action], action, now, client))
            proc.wait(timeout=5)
            check(proc.returncode == 0, "issuer shutdown")
            issuance = json.loads(proc.stdout.read())
            check(issuance["first"] == sha512(cpv).hexdigest()
                  and issuance["roster"] == sha512(cpk).hexdigest(), "original identity")
            check(issuance["ledger"] == [x["ledger"] for x in results], "both socket directions")
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=5)
            proc.stdout.close()
    # No live issuer, IPC endpoint, source CAS or seed remains. Each route gets a new process.
    for prior in routes:
        shutil.rmtree(copies[prior])
    for action in ("missing", "expired"):
        results.append(recover(binary, copies[action], action, 182))
        shutil.rmtree(copies[action])
    return dict(arm=arm, incoming=incoming, archive=archive, owner=issuance, copies=results,
                store=physical, expectation_bytes=len(compact(policy)), distinct_files=len(tracked))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cached-target", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="cell-recovery-") as tmp:
        tree = Path(tmp)
        peer, binary, libraries = build(tree, args.cached_target)
        meta = dict(source=peers.MAIN, lock=digest(peers.ROOT / peers.LOCK), libraries=libraries,
                    probe={f: digest(HERE / f) for f in ("run.py", "recovery.rs")},
                    typed={f: digest(TYPED / f) for f in (
                        "run.py", "model.py", "inference.rs", "forward.rs", "verify.py")},
                    previous={f: digest(native.BASE / f) for f in (
                        "run.py", "fixture.py", "retrieve.rs")},
                    native={f: digest(peers.ROOT / peers.CRATE / "src/cell" / f) for f in SOURCES},
                    rustc=subprocess.check_output(["rustc", "--version"], text=True).strip(),
                    peer=digest(peer), recovery=digest(binary), records={})
        for i, (arm, first) in enumerate((("normal", "full"), ("small", "grant"),
                                         ("small", "full"), ("normal", "grant")), 1):
            with tempfile.TemporaryDirectory(dir=tree) as where:
                block = trial(peer, binary, Path(where), arm, first)
            out = args.out / f"restart-{i}.json"
            with out.open("xb") as handle:
                handle.write(compact(block) + b"\n")
            print(i, arm, first, "first", flush=True)
            meta["records"][out.name] = digest(out)
        check(digest(peer) == meta["peer"] and digest(binary) == meta["recovery"], "binary change")
        with (args.out / "metadata.json").open("x", encoding="utf8") as out:
            print(json.dumps(meta, indent=2, sort_keys=True), file=out)


if __name__ == "__main__":
    main()
