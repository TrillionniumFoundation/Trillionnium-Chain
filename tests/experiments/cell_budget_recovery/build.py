"""Build an isolated Cell version service observer and an unchanged control."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
AREA = Path("trillionnium/crates/trnm-pon-node/src/store/storage_service")
PINS = {
    AREA / "version.rs": "3c39464b2754e3ea5fac754694abf96a89725372d7c1e1c6c3266578b62e33c9",
    AREA / "version_tests.rs": "21179b4f545c03b11db983714a57a912094a00797651e318eaf9f8778137da34",
    AREA / "tests.rs": "e0231abbe51a622e5dd6090acdcaa6f0fdcfe0d77643c89488a69b6631df2ec0",
    Path("trillionnium/Cargo.lock"): "86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e",
}
# Insert only after complete expressions in this exact source. Repeated
# expressions inside loops produce distinct observations in execution order.
EVENTS = {219:"preflight", 224:"open", 228:"reserve", 235:"catalog",
          251:"intent", 277:"copy", 285:"member_receipt", 297:"catalog_ack",
          306:"member_confirm", 323:"outer_receipt"}
LIBS = ("trnm_pon_node", "trnm_mvcc_fee", "trnm_protocol", "trnm_crypto_primitives",
        "trnm_data_availability", "trnm_service_settlement", "hex", "serde_json", "tempfile")


def require(value, label):
    if not value:
        raise ValueError(label)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def pins():
    for f, digest in PINS.items():
        require(sha((ROOT/f).read_bytes()) == digest, str(f))


def observe():
    pins()
    lines = (ROOT/AREA/"version.rs").read_bytes().splitlines(keepends=True)
    out = []
    for i, line in enumerate(lines, 1):
        out.append(line)
        if i in EVENTS:
            require(line.rstrip().endswith(b";"), i)
            out.append(f'        observe_cell_exit("{EVENTS[i]}");\n'.encode())
    out.append((HERE/"checkpoint.rs").read_bytes())
    return b"".join(out)


def stage(work):
    pins()
    work.mkdir()
    for d in ("trillionnium/crates", "config", "formal/pon-nakamoto-v1/vectors"):
        shutil.copytree(ROOT/d, work/d, ignore=shutil.ignore_patterns("target", ".git"))
    for name in ("Cargo.toml", "Cargo.lock"):
        shutil.copyfile(ROOT/"trillionnium"/name, work/"trillionnium"/name)


def library(work, observed, offline):
    source = work/AREA/"version.rs"
    desired = observe() if observed else (ROOT/AREA/"version.rs").read_bytes()
    if source.read_bytes() != desired:
        source.write_bytes(desired)
    env = dict(os.environ, CARGO_TARGET_DIR=str(work/"target"), CARGO_BUILD_JOBS="1",
               CARGO_INCREMENTAL="0", CARGO_PROFILE_TEST_DEBUG="0")
    cmd = ["cargo", "build", "--locked", "--profile", "test", "-p", "trnm-pon-node", "--lib",
           "--config", "profile.test.package.trnm-pon-node.opt-level=0",
           "--config", "profile.test.package.trnm-pon-node.codegen-units=512",
           "--message-format=json-render-diagnostics"]
    if offline:
        cmd.append("--offline")
    result = subprocess.run(cmd, cwd=work/"trillionnium", env=env, stdout=subprocess.PIPE,
                            text=True, check=True)
    libs = {}
    for line in result.stdout.splitlines():
        msg = json.loads(line)
        n = msg.get("target", {}).get("name")
        if msg["reason"] != "compiler-artifact" or n not in LIBS:
            continue
        paths = [p for p in msg["filenames"] if p.endswith(".rlib")]
        if not paths:
            continue
        require(n not in libs and len(paths) == 1, "ambiguous library")
        p = Path(paths[0])
        require(work in p.parents and p.is_file(), n)
        libs[n] = dict(path=str(p), profile=msg["profile"], features=msg["features"],
                       sha256=sha(p.read_bytes()))
    require(set(libs) == set(LIBS), sorted(set(LIBS)-set(libs)))
    profile = libs["trnm_pon_node"]["profile"]
    require(profile["opt_level"] == "0" and profile["debug_assertions"]
            and profile["overflow_checks"] and not profile["test"], "test profile library")
    require(sha((work/"trillionnium/Cargo.lock").read_bytes()) == PINS[Path("trillionnium/Cargo.lock")],
            "Cargo.lock")
    return libs


def link(work, libs, source, label):
    binary = work / label
    probe = work / "joint.rs"
    probe.write_bytes(source)
    dirs = {Path(v["path"]).parent for n,v in libs.items() if n != "trnm_pon_node"}
    require(len(dirs) == 1, "one dependency directory")
    cmd = [os.environ.get("RUSTC", "rustc"), "--edition=2021", "-C", "opt-level=1",
           "-C", "debug-assertions=on", "-L", "dependency=" + str(next(iter(dirs)))]
    for n in LIBS:
        item = libs[n]
        require(sha(Path(item["path"]).read_bytes()) == item["sha256"], "library bytes")
        cmd += ["--extern", n + "=" + item["path"]]
    subprocess.run(cmd + [str(probe), "-o", str(binary)], check=True)
    return binary


def probe():
    """Reuse the pinned upstream development contracts, public keys and transactions."""
    pins()
    tests = (ROOT/AREA/"tests.rs").read_text()
    versions = (ROOT/AREA/"version_tests.rs").read_text()

    def part(source, first, end):
        return source[source.index(first):source.index(end, source.index(first)+1)]

    helpers = part(tests, "fn public(who:", "fn open_node(")
    helpers += part(tests, "fn mine(node:", "fn retention_config()")
    # The external driver only extends the active tip on each of two backends.
    # It uses public accessors instead of private record and backend fields.
    helpers = helpers.replace("node.record(parent).unwrap().height", "node.active().unwrap().1")
    helpers = helpers.replace("node.state_backend == StateBackend::PermanentAccountGrowthV2",
                              'backend() == "growth"')
    helpers = helpers.replace("node.settings.", "node.settings().")
    helpers += tests[tests.index("fn cache_config()"):]
    helpers += part(versions, "fn version_config()", "fn funded_version(")
    binding = part(versions, "fn funded_version(", "fn physical_rows(")
    # Reconstruct the SAME four policy sources after restart without mining
    # another four tasks or creating a second registration of the requests.
    binding = binding.replace("node: &mut Node,", "fund: &mut impl FnMut(u64) -> NativeFundingSourceV1,")
    binding = binding.replace("fund(node, ", "fund(")
    helpers += binding
    return (HERE/"driver.rs").read_bytes() + b"\n" + helpers.encode()
