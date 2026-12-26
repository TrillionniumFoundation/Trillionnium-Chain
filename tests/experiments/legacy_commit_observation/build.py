"""Build two isolated libraries. Repository files and target inputs stay read-only."""
from pathlib import Path
import difflib
from hashlib import sha256
import json
import os
import re
import subprocess

CRATE = Path("trillionnium/crates/trnm-pon-node")
HISTORY = CRATE/"src/store/native_authenticated/history_arithmetic.rs"
STORE = CRATE/"src/store.rs"
INVENTORY = CRATE/"examples/support/distributed_source_inventory.rs"
SNAPSHOT = "e8b4e0de06c44cbab26edff2878244e29f3f0296cf86eb6aa6b53ea7041227ff"
PREVIOUS_LIB = "b6be5e493c097fbe480bcf253f5b98f11f75448f955085b79f54329951a3ecd8"
FLAGS = ["--edition=2021", "--crate-name=trnm_pon_node", "--crate-type=rlib",
         "--cfg", 'feature="default"', "-C", "opt-level=3", "-C", "debug-assertions=yes",
         "-C", "overflow-checks=yes", "-C", "debuginfo=0", "-C", "codegen-units=2"]


def check(ok, why):
    if not ok:
        raise ValueError(why)


def digest(raw):
    return sha256(raw).hexdigest()


def sha(path):
    with path.open("rb") as f:
        h = sha256()
        for chunk in iter(lambda: f.read(1<<20), b""):
            h.update(chunk)
        return h.hexdigest()


def snapshot(root):
    check(sha(root/INVENTORY) == "499a991d94a2b609ecfc4e7670eb1bbcdc880b92bfd7f49fdfa30dc1275caa39",
          "public inventory")
    listed = [Path(k[10:]) for k in re.findall(r'"(/[^"]+)"', (root/INVENTORY).read_text())]
    members = sorted(set(listed) | {q.relative_to(root) for q in (root/CRATE/"src").rglob("*")
                                     if q.is_file()} | {INVENTORY, Path("config/systemd/trnmponpublic.slice")})
    check(len(members) == 1746, "inventory count")
    for path in members:
        check(not path.is_absolute() and ".." not in path.parts and (root/path).resolve() == root/path,
              "copied public regular files only")
    return members, digest("".join(f"{x} {sha(root/x)}\n" for x in members).encode())


def altered(root):
    old = (root/STORE).read_text()
    a = """        let commit_observation = (self.state_backend == StateBackend::AuthenticatedV1).then(|| {
            self.authenticated_arithmetic
                .history
                .observe_sql_commit(native_authenticated::SqlCommitSite::AdmissionPersistence)"""
    b = a.replace("V1).then", "V1\n            || self.native_legacy_reorg_observation_enabled())\n        .then")
    c = """            || self.legacy_reorg_step_observation_enabled(commit_site))
        .then(|| {"""
    d = """            || self.legacy_reorg_step_observation_enabled(commit_site)
            || (matches!(commit_site, native_authenticated::SqlCommitSite::Atomic)
                && self.native_legacy_reorg_observation_enabled()))
        .then(|| {"""
    check(old.count(a) == old.count(c) == 1, "expected commit sites")
    new = old.replace(a, b).replace(c, d)
    original = (root/HISTORY).read_text()
    scope = '        value["scope"] = json!("explicitly enabled Legacy owner only;'
    lines = original.splitlines(keepends=True)
    previous, = [x for x in lines if x.startswith(scope)]
    updated = original.replace(previous,
        '        value["scope"] = json!("Temporary Legacy diagnostics cover admission persistence, shared atomic and reorganization commits. Only API intervals are measured.");\n')
    updated = updated.replace("pon-native-legacy-reorg-sql-commit-call-observation-v1",
                              "experimental-legacy-sql-commit-call-observation-v1")
    return {STORE:new,HISTORY:updated}


def patch_text(root):
    delta = []
    for name,after in altered(root).items():
        delta.extend(difflib.unified_diff((root/name).read_text().splitlines(True),
                     after.splitlines(True), fromfile=f"a/{name}", tofile=f"b/{name}"))
    return "".join(delta)


def cached_dependencies(deps):
    """Bind the 20 library arguments through the original Cargo fingerprint."""
    old, = [p for p in deps.glob("libtrnm_pon_node-*.rlib") if sha(p) == PREVIOUS_LIB]
    fp = deps.parent/".fingerprint"
    meta = fp/("trnm-pon-node-"+old.stem.split("-")[-1])/"lib-trnm_pon_node.json"
    info = json.loads(meta.read_bytes())
    check(json.loads(info["features"]) == ["default"] and not info["rustflags"], "feature profile")
    libraries = {}
    for _,name,_,number in info["deps"]:
        want = number.to_bytes(8, "little").hex()
        found, = [p for p in fp.glob("*/lib-"+name) if p.read_text().strip()==want]
        tag = found.parent.name.split("-")[-1]
        libraries[name] = deps/f"lib{name}-{tag}.rlib"
    check(len(libraries) == 20 and all(p.is_file() for p in libraries.values()), "dependencies")
    return libraries


def build(root, tmp, libraries, patch):
    converted = altered(root)
    paths,before = snapshot(root)
    check(before == SNAPSHOT and patch_text(root) == patch, "source and patch")
    isolated = tmp/"source"
    isolated.mkdir()
    for name in paths:
        dest = isolated/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes((root/name).read_bytes())
    rustc = os.environ.get("RUSTC","rustc")
    deps = libraries["trnm_protocol"].parent
    hashes = {k:sha(v) for k,v in libraries.items()}
    cmd = [rustc, *FLAGS, "-L", "dependency="+str(deps)]
    for key, value in sorted(libraries.items()):
        cmd += ["--extern", f"{key}={value}"]
    env = {**os.environ, "CARGO_MANIFEST_DIR":str(isolated/CRATE), "TMPDIR":str(tmp)}
    meta = {"rustc":subprocess.check_output([rustc,"--version"],text=True).strip(),
            "flags":FLAGS,"dependencies":hashes,"patch_sha256":digest(patch.encode())}
    for label in ("base","instrumented"):
        if label == "instrumented":
            for name, text in converted.items():
                (isolated/name).write_text(text)
        _, revision = snapshot(isolated)
        check((revision == before) == (label=="base"), "snapshot")
        out = tmp/label
        out.mkdir()
        target = out/"libtrnm_pon_node.rlib"
        subprocess.run([*cmd, "src/lib.rs","-o",target], cwd=isolated/CRATE, env=env, check=True)
        meta[label] = dict(snapshot=revision, binary=sha(target))
        (tmp/"build.json").write_text(json.dumps(meta,sort_keys=True,indent=2)+"\n")
    check(snapshot(root)[1] == before and all(sha(v)==hashes[k] for k,v in libraries.items()),
          "source and dependencies after build")
    return meta
