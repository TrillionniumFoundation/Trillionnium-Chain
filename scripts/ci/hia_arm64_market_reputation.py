#!/usr/bin/env python3
"""Exact-source hosted ARM64 scalar diagnostic; no stock target change."""
from __future__ import annotations

from itertools import product
import json
import os
from pathlib import Path
from random import Random
import re
import shutil
import struct
import sys

from hia_arm64_cache_capacity import PIN, RUST_COMMIT, TARGET, digest, elf, git, require, require_arm, run

SOURCE = "hia/src/types/market_reputation.hepta"
ORACLE = "hia/tests/test_market_reputation.py"
ORIGINAL = "trillionnium/crates/trnm-types/src/market_reputation.rs"
PINS = {
    SOURCE: "859d3842adf2305ffa71ebbab575ec26d3660ca682f9d4403fd326a19755caba",
    ORACLE: "cf47482afa8b38b94e9e5db502da9b0e8cf8b6ebd35d84c7fbd169718c10313a",
    ORIGINAL: "e27ce377793f6230d97fed3cc05a1337fd19cff64aca5859bea5be0f8c269b0a",
    "hia/toolchain.lock.json": "8aaacde67240008f4a241bdde99683dd360d648fa68ac84ab5b04461a16adc71",
}
EXPORTS = ("reputation_score_bps", "reputation_tier")
CORE = "3cdfed4f8bd90450b165ac50a7061745ee69ab3ec6e36c3c20dd98111b3e35e3"
IR = "6c9437f84759062ea108251ead415cd2a72c0ad08fa8c822f45263131468d09a"
SCHEMA = "trnm-hia-arm64-market-reputation-v1"
ROWS = 71178
TIERS = 65536
FILES = ("score-inputs.bin", "original.bin", "hia.bin", "native.o", "native-driver.rs", "reference.rs")

# Only typed stdin/out and foreign calls. Rust does not reconstruct HIA.
DRIVER = r"""
use std::io::{self, BufRead, Write};
extern "C" {
    fn reputation_score_bps(s:u16,t:u16,d:u16,p:u16)->u16;
    fn reputation_tier(score:u16)->u8;
}
fn main() {
    let mut out=io::BufWriter::new(io::stdout().lock());
    for line in io::stdin().lock().lines() {
        let fields:Vec<u16>=line.unwrap().split_whitespace()
            .map(|value|value.parse().unwrap()).collect();
        match fields[..] {
            [v] => writeln!(out,"{}",unsafe{reputation_tier(v)}).unwrap(),
            [s,t,d,p] => writeln!(out,"{}",unsafe{reputation_score_bps(s,t,d,p)}).unwrap(),
            _ => panic!("expected one or four u16 values")
        }
    }
    out.flush().unwrap();
}
"""


def score_rows():
    rates = (0, 1, 4999, 5000, 9999, 10000, 10001, 65535)
    penalties = (0, 1, 49, 50, 51, 32768, 65535)
    rows = [(65535,0,0,0), (9500,200,100,0), (9500,200,100,3),
            (10000,0,0,49), (10000,0,0,50), (10000,0,0,65535),
            (65535,65535,65535,65535), (10000,799,100,45),
            (10000,800,100,45), (10000,801,100,45)]
    rows += list(product(rates, rates, rates, penalties))
    rng = Random(0x4D325250)
    rows += [tuple(rng.randrange(65536) for _ in range(4)) for _ in range(1024)]
    for _ in range(1024):
        t, d, p = rng.randrange(1000), rng.randrange(1000), rng.randrange(35)
        rows.append((max(0, t + 2*d + 200*p + rng.choice((-2,-1,0,1,2))), t, d, p))
    require(len(rows) == ROWS - TIERS, "wrong frozen market score corpus")
    return rows


def corpus():
    rows = score_rows()
    request = ("".join(f"{s}\n" for s in range(TIERS))
               + "".join(" ".join(map(str,row)) + "\n" for row in rows)).encode("ascii")
    packed = b"".join(struct.pack("<4H", *row) for row in rows)
    return request, packed


def pack_outputs(raw):
    require(raw.endswith(b"\n"), "missing output terminator")
    fields = raw[:-1].split(b"\n")
    require(len(fields) == ROWS, "incomplete native or original stream")
    require(all(re.fullmatch(rb"(0|[1-9][0-9]{0,4})", field) for field in fields), "noncanonical scalar output")
    values = list(map(int, fields))
    require(all(value <= 2 for value in values[:TIERS])
            and all(value <= 10000 for value in values[TIERS:]), "scalar outside result type")
    tiers, scores = values[:TIERS], values[TIERS:]
    require([tiers.count(i) for i in range(3)] == [2001,3000,60535]
            and [tiers[i] for i in (4999,5000,7999,8000,10000,10001,65535)] == [2,1,1,0,0,2,2]
            and scores[:10] == [10000,9100,8500,200,0,0,0,1,0,0], "baseline controls differ")
    return bytes(tiers) + struct.pack(f"<{len(scores)}H", *scores)


def same_outputs(original, native):
    require(original == native and len(original) == TIERS + 2*(ROWS - TIERS),
            "actual native market reputation differs")


def bindings(root, head):
    require(re.fullmatch(r"[0-9a-f]{40}", head) and git(root,"rev-parse","HEAD") == head
            and not git(root,"status","--porcelain","--untracked-files=no"), "wrong or dirty candidate")
    for name, sha in PINS.items():
        p = root / name
        require(p.is_file() and not p.is_symlink() and digest(p.read_bytes()) == sha,
                f"frozen input differs: {name}")
    return git(root, "rev-parse", "HEAD^{tree}")


def core_ir(root, upstream):
    require(git(upstream,"rev-parse","HEAD") == PIN
            and not git(upstream,"status","--porcelain","--untracked-files=no"), "wrong Hepta pin")
    sys.path[:0] = [str(upstream), str(root)]
    from hepta.hia_agent_assembly import assemble_program
    from hepta.hia_program_llvm import emit_program_llvm
    require(Path(sys.modules["hepta"].__file__).resolve().parent == upstream/"hepta", "wrong imported Hepta")
    core = assemble_program((root/SOURCE).read_bytes())
    ir = emit_program_llvm(core, target=TARGET)
    require(core.sha256 == CORE and ir.sha256 == IR and ir.exports == EXPORTS, "wrong complete scalar IR interface")
    return core, ir


def verify(out, head, tree, run_id, attempt):
    p = out/"report.json"
    require(p.stat().st_size <= 32768, "oversized report")
    report = json.loads(p.read_bytes())
    require((report["schema"],report["status"],report["head"],report["tree"],report["run"],report["attempt"])
            == (SCHEMA,"PASS_DIAGNOSTIC_ONLY",head,tree,run_id,attempt), "wrong candidate/run receipt")
    require(report["target"] == TARGET and report["host"][0] == "Linux" and report["host"][-1] == "aarch64"
            and report["runner_arch"] == "ARM64" and report["source"] == PINS and report["hepta"] == PIN
            and report["core"] == CORE and report["ir"] == IR and report["exports"] == list(EXPORTS)
            and report["rows"] == ROWS and report["whole_chain_gate"] is False
            and report["stock_direct_or_selfhost"] is False, "wrong scope or target")
    data = {}
    for name in FILES:
        q = out/name
        require(q.is_file() and not q.is_symlink() and q.stat().st_size <= 131072, "invalid evidence file")
        data[name] = q.read_bytes()
    request, score_input = corpus()
    require(data["score-inputs.bin"] == score_input and report["request_sha256"] == digest(request)
            and data["native-driver.rs"] == DRIVER.encode()
            and report["raw_bytes_sha256"] == {name:digest(raw) for name,raw in data.items()},
            "retained input/evidence mismatch")
    obj = elf(data["native.o"], {1})
    require(report["images"]["native.o"] == obj
            and report["compiler"]["target"] == TARGET
            and report["compiler"]["cross_target_compilation"] is False
            and report["compiler"]["artifact_sha256"] == obj["sha256"]
            and all(report["images"][name]["machine"] == 183 and report["images"][name]["type"] in {2,3}
                    for name in ("reference", "native-driver")), "wrong ARM compiler or ELF binding")
    same_outputs(data["original.bin"], data["hia.bin"])


def qualify(root, upstream, out, head):
    require_arm()
    tree = bindings(root, head)
    host = tuple(os.uname())
    for key in ("CC","CFLAGS","RUSTFLAGS","CARGO_ENCODED_RUSTFLAGS","LD_PRELOAD","LD_LIBRARY_PATH"):
        require(not os.environ.get(key), f"unsupported compiler override: {key}")
    rust = Path(shutil.which("rustc")).resolve(strict=True)
    clang, gcc, ld = (Path("/usr/bin/"+name).resolve(strict=True) for name in ("clang-20","gcc","ld"))
    tools = {str(p):digest(p.read_bytes()) for p in (rust,clang,gcc,ld)}
    versions = {str(p):run([p,"-vV" if p == rust else "--version"]).decode() for p in (rust,clang,gcc,ld)}
    require(f"host: {TARGET}\n" in versions[str(rust)] and f"commit-hash: {RUST_COMMIT}\n" in versions[str(rust)]
            and "release: 1.95.0\n" in versions[str(rust)], "wrong original Rust pin/host")
    core, ir = core_ir(root, upstream)
    from hepta.hia_program_llvm import compile_program_llvm
    from hepta.object_symbols import inspect_object_symbols
    from hia.tests import test_market_reputation as oracle
    require(Path(oracle.__file__).resolve() == root/ORACLE, "wrong original fixture import")
    obj, driver, native = out/"native.o", out/"native-driver.rs", out/"native-driver"
    commands = []
    compiled = compile_program_llvm(ir, program=core, output=obj, clang=str(clang), kind="object",
                                    command_log=commands)
    symbols = inspect_object_symbols(obj.read_bytes(), "ELF64", 183)
    require(symbols["defined"] == frozenset(EXPORTS) and symbols["undefined"] <= {"abort"},
            "unexpected HIA functions or runtime undefined symbols")
    original = oracle.build_reference(out)
    driver.write_text(DRIVER, encoding="ascii")
    link = [rust, "--edition=2021", "-C", "strip=symbols", "-C", f"linker={gcc}",
            "-C", f"link-arg={obj}", driver, "-o", native]
    run(link, timeout=12)
    images = {p.name:elf(p.read_bytes(), {1} if p == obj else {2,3}) for p in (obj, original, native)}
    request, packed = corpus()
    expected = pack_outputs(run([original], raw=request, timeout=5))
    observed = pack_outputs(run([native], raw=request, timeout=5))
    same_outputs(expected, observed)
    require_arm()
    require(tuple(os.uname()) == host and bindings(root,head) == tree
            and git(upstream,"rev-parse","HEAD") == PIN
            and not git(upstream,"status","--porcelain","--untracked-files=no")
            and all(digest(Path(p).read_bytes()) == sha for p,sha in tools.items())
            and all(digest((out/p).read_bytes()) == data["sha256"] for p,data in images.items()),
            "host/source/tool/ELF changed")
    for name,value in (("score-inputs.bin",packed),("original.bin",expected),("hia.bin",observed)):
        (out/name).write_bytes(value)
    run_id, attempt = os.environ["GITHUB_RUN_ID"], os.environ["GITHUB_RUN_ATTEMPT"]
    report = dict(schema=SCHEMA,status="PASS_DIAGNOSTIC_ONLY",head=head,tree=tree,
                  run=run_id,attempt=attempt,host=host,runner_arch="ARM64",target=TARGET,
                  hepta=PIN,core=CORE,ir=IR,exports=EXPORTS,source=PINS,rows=ROWS,
                  whole_chain_gate=False,stock_direct_or_selfhost=False,
                  tools=tools,versions=versions,images=images,compiler=compiled,
                  llvm_commands=commands,link=list(map(str,link)),
                  invocations=[[str(original)],[str(native)]],request_sha256=digest(request),
                  raw_bytes_sha256={name:digest((out/name).read_bytes()) for name in FILES})
    (out/"report.json").write_text(json.dumps(report, sort_keys=True, indent=2)+"\n")
    verify(out,head,tree,run_id,attempt)


if __name__ == "__main__":
    require(len(sys.argv) == 5, "ROOT HEPTA OUTPUT HEAD required")
    root, upstream, out = map(lambda x:Path(x).resolve(strict=True),sys.argv[1:4])
    require(out.is_dir() and not any(out.iterdir()), "empty output directory required")
    qualify(root,upstream,out,sys.argv[4])
