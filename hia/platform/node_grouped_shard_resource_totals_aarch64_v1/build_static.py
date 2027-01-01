#!/usr/bin/env python3
"""Emit the fixed AArch64 grouped resource-totals profile without claiming execution."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import stat
import struct
import subprocess
import sys

if not __debug__ or os.environ.get("PYTHONOPTIMIZE"):
    raise RuntimeError("Optimized Python is forbidden")
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[3]
HERE = "hia/platform/node_grouped_shard_resource_totals_aarch64_v1/"
SOURCE = "hia/platform/node_grouped_shard_resource_totals_v1/step.hepta"
COMPILER = "62649f3b05e84ef1309837de52958ca6df8fb923"
COMPILER_TREE = "189b18b3532ac745743e4deed2d560ec10250f27"
TARGET = "aarch64-unknown-linux-gnu"
SYMBOL = "trnm_node_grouped_shard_resource_totals_hia_v1"
ARCHIVE = "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_aarch64.hex"
MANIFEST = "trillionnium/crates/trnm-sqlite-io-boundary/native/grouped_shard_resource_totals_aarch64.manifest"
PINS = {
    "original-aarch64.o": {"bytes": 7944, "sha256": "207f986357115beb36be3e3c0803151dca3ec34d7a72d788c38dab6b50770926"},
    "grouped_shard_resource_totals_aarch64.o": {"bytes": 7976, "sha256": "00c375812a19448f40d18d0d0f9ee55f2b823f2ca5a692da763a9a2bf57e11cc"},
    "libtrnm_node_grouped_shard_resource_totals_aarch64.a": {"bytes": 8262, "sha256": "c5a06597d565d33b9b7856b1b765ed1efc9bce440de891981ae5276695aa385f"},
}
ORIGINAL_HELPERS = {
    "hia/tools/direct_target.py": (12500, "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8"),
    "hia/toolchain-targets.lock.json": (734, "91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951"),
    "hia/tools/toolchain.py": (14370, "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63"),
}
SOURCES = (
    "hia/components.json",
    "hia/platform/node_grouped_shard_resource_totals_aarch64_v1/CONTRACT.md",
    "hia/platform/node_grouped_shard_resource_totals_aarch64_v1/build_static.py",
    "hia/platform/node_grouped_shard_resource_totals_v1/CONTRACT.md",
    "hia/platform/node_grouped_shard_resource_totals_v1/arithmetic_cases.rs.in",
    "hia/platform/node_grouped_shard_resource_totals_v1/build_static.py",
    "hia/platform/node_grouped_shard_resource_totals_v1/step.hepta",
    "hia/toolchain-targets.lock.json",
    "hia/toolchain.lock.json",
    "hia/tools/direct_target.py",
    "hia/tools/toolchain.py",
    "trillionnium/Cargo.lock",
    "trillionnium/Cargo.toml",
    "trillionnium/crates/trnm-data-availability/src/cell/erasure/custody.rs",
    "trillionnium/crates/trnm-pon-node/Cargo.toml",
    "trillionnium/crates/trnm-pon-node/src/lib.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/engine.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/mod.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/resource_totals_hia.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/shard/plan/grouped_v3/types.rs",
    "trillionnium/crates/trnm-pon-node/src/store/storage_service/version_grouped_shard_v3_tests.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/Cargo.toml",
    "trillionnium/crates/trnm-sqlite-io-boundary/build.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/build_grouped_shard_resource_totals_aarch64.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/grouped_shard_resource_totals.rs",
    "trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs",
)


def need(condition, message):
    if not condition:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def physical(s):
    return [s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size,
            s.st_mtime_ns, s.st_ctime_ns, s.st_uid, s.st_gid]


def read(path):
    need(path.resolve(strict=True) == path, "canonical source or tool path required")
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1, "regular single-owner source required")
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as stream:
        need(physical(os.fstat(stream.fileno())) == physical(before), "opened source differs")
        raw = stream.read()
        need(physical(os.fstat(stream.fileno())) == physical(before), "source changed while read")
    need(physical(path.lstat()) == physical(before), "source changed after read")
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode), "physical": physical(before)}


def save(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
    need(read(path)[0] == raw, "complete output readback differs")
    return identity(raw)


def machine(raw, expected_symbol):
    need(raw[:7] == b"\x7fELF\x02\x01\x01" and len(raw) >= 64, "ELF64 little-endian object required")
    need(struct.unpack_from("<HHI", raw, 16) == (1, 183, 1), "exact AArch64 relocatable machine")
    offset = struct.unpack_from("<Q", raw, 40)[0]
    stride, count, names = struct.unpack_from("<HHH", raw, 58)
    need(stride == 64 and count == 7 and offset + count * stride <= len(raw), "complete ELF section roster")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, offset + i * stride) for i in range(count)]

    def body(s):
        need(s[4] + s[5] <= len(raw), "bounded ELF section")
        return raw[s[4]:s[4] + s[5]]

    def string(table, at):
        need(0 <= at < len(table) and b"\0" in table[at:], "bounded ELF string")
        return table[at:].split(b"\0", 1)[0].decode("ascii")

    need(names < count, "section names index")
    labels = [string(body(sections[names]), s[0]) for s in sections]
    need(labels == ["", ".text", ".rela.text", ".symtab", ".strtab", ".shstrtab", ".note.GNU-stack"], "exact native section names")
    sym = sections[3]
    need(sym[1] == 2 and sym[6] == 4 and sym[9] == 24 and sym[5] % 24 == 0, "exact symbol table")
    imports, exports = [], []
    for start in range(0, sym[5], 24):
        name, info, other, index, entry_offset, entry_size = struct.unpack_from("<IBBHQQ", body(sym), start)
        if info >> 4 == 0:
            continue
        need(info >> 4 == 1 and other == 0, "strong default native symbol required")
        name = string(body(sections[4]), name)
        if index == 0:
            imports.append(name)
        else:
            need(info & 15 == 2 and index == 1, "native function in text required")
            need((entry_offset, entry_size) == (5908, 736)
                 and entry_offset + entry_size <= len(body(sections[1])),
                 "fixed nonzero native entry extent differs")
            exports.append(name)
    need(imports == ["abort"] and exports == [expected_symbol], "exact entry point and closed abort import")
    need(identity(body(sections[1])) == {"bytes": 6644, "sha256": "856a3f3c072669c26759d6993e7c59b79d1b66350b15410e73752ee84d6be114"}, "unchanged actual ARM machine text")
    return {"machine": 183, "defined": exports, "undefined": imports,
            "text": identity(body(sections[1])), "entry_offset": 5908, "entry_size": 736}


def manifest(sources):
    header = ("trnm-node-grouped-shard-resource-totals-aarch64-direct-v1\n"
              + "compiler " + COMPILER + " " + COMPILER_TREE + "\n"
              + "target aarch64-unknown-linux-gnu ELF64-little 183\n"
              + "abi borrowed-buffer-packed64-v1 80 40 1048576\n"
              + "object 7976 " + PINS["grouped_shard_resource_totals_aarch64.o"]["sha256"] + "\n"
              + "archive 8262 " + PINS["libtrnm_node_grouped_shard_resource_totals_aarch64.a"]["sha256"] + "\n"
              + "entry 5908 736\n"
              + "exports " + SYMBOL + "\nimports abort\n")
    return (header + "".join(f"source {sources[n]['bytes']} {sources[n]['sha256']} {n}\n" for n in SOURCES)).encode()


def build(output, toolchain_root, objcopy, ar):
    output = Path(output).absolute()
    need(not os.path.lexists(output) and output.parent.resolve(strict=True) == output.parent
         and ROOT not in output.parents and output not in ROOT.parents, "fresh disjoint external output required")
    need(SOURCES == tuple(sorted(set(SOURCES))) and len(SOURCES) == 28
         and ARCHIVE not in SOURCES and MANIFEST not in SOURCES, "complete acyclic source roster")
    need(not any(os.environ.get(n) for n in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")), "loader override refused")
    output.mkdir(mode=0o700)
    (output / "commands").mkdir()
    before = {n: read(ROOT / n)[1] for n in SOURCES}
    for name, pin in ORIGINAL_HELPERS.items():
        need((before[name]["bytes"], before[name]["sha256"]) == pin, "unchanged original compiler adapter required")
    tools = {"objcopy": Path(objcopy).resolve(strict=True), "ar": Path(ar).resolve(strict=True)}
    tool_before = {n: read(p)[1] for n, p in tools.items()}
    commands = []
    report = {"schema": "trnm.node-grouped-shard-resource-totals-aarch64-static.v1",
              "status": "FAIL_PRESERVED", "source_root": str(ROOT), "target": TARGET,
              "native_execution_qualified": False, "self_hosted_compiler": False,
              "whole_node_qualified": False, "production_activation": False,
              "commands": commands}

    def command(label, argv, timeout=30):
        value = subprocess.run([str(x) for x in argv], cwd=ROOT, capture_output=True, timeout=timeout)
        commands.append({"label": label, "argv": [str(x) for x in argv], "timeout_seconds": timeout,
                         "returncode": value.returncode,
                         "stdout": save(output / "commands" / (label + ".stdout.raw"), value.stdout),
                         "stderr": save(output / "commands" / (label + ".stderr.raw"), value.stderr)})
        need(value.returncode == 0 and not value.stderr, "original source or packaging command failed: " + label)
        return value.stdout

    try:
        command("original-dev-preflight", ["bash", "scripts/project-preflight.sh", "--dev"], 120)
        sys.path.insert(0, str(ROOT))
        sys.path.insert(0, str(ROOT / "hia/tools"))
        import toolchain as stock_toolchain
        from hia.tools import direct_target, toolchain
        need(Path(direct_target.__file__).resolve(strict=True) == ROOT / "hia/tools/direct_target.py"
             and Path(toolchain.__file__).resolve(strict=True) == ROOT / "hia/tools/toolchain.py"
             and Path(stock_toolchain.__file__).resolve(strict=True) == ROOT / "hia/tools/toolchain.py"
             and direct_target._stock_toolchain is stock_toolchain,
             "source compiler adapter origin differs")
        original = output / "original-aarch64.o"
        receipt, _ = direct_target.build_direct_target_object(
            ROOT / SOURCE, original, target=TARGET, byte_exports=("f0",),
            toolchain_root=Path(toolchain_root).resolve(strict=True))
        migration = receipt["chain_migration"]
        need(receipt["status"] == "native_emitted_not_executed" and receipt["target"] == TARGET
             and receipt["binary_inventory"] == {"defined": ["f0"], "undefined": ["abort"]}
             and migration["toolchain_revision"] == COMPILER and migration["toolchain_tree"] == COMPILER_TREE
             and migration["external_execution_attempts"] == []
             and migration["native_execution_qualified"] is False, "original direct-emission contract differs")
        report["original_producer_receipt"] = save(output / "original-producer-receipt.json", receipt)
        original_raw, original_owner = read(original)
        need(identity(original_raw) == PINS[original.name], "fixed original ARM machine identity differs")
        original_machine = machine(original_raw, "f0")
        renamed = output / "grouped_shard_resource_totals_aarch64.o"
        command("rename-exact-symbol", [tools["objcopy"], "--redefine-sym", "f0=" + SYMBOL, original, renamed])
        need(read(original)[1] == original_owner, "packaging mutated its original object input")
        renamed_raw = read(renamed)[0]
        need(identity(renamed_raw) == PINS[renamed.name], "fixed renamed ARM machine identity differs")
        renamed_machine = machine(renamed_raw, SYMBOL)
        need(renamed_machine["text"] == original_machine["text"], "native machine text changed in packaging")
        archive = output / "libtrnm_node_grouped_shard_resource_totals_aarch64.a"
        command("archive", [tools["ar"], "crsD", archive, renamed])
        need(command("archive-table", [tools["ar"], "t", archive]).decode().splitlines() == [renamed.name]
             and command("archive-member", [tools["ar"], "p", archive, renamed.name]) == renamed_raw,
             "complete archive member differs")
        archive_raw = read(archive)[0]
        need(identity(archive_raw) == PINS[archive.name], "fixed independently observed ARM archive differs")
        sources = {n: {k: p[k] for k in ("bytes", "sha256")} for n, p in before.items()}
        hexraw = (archive_raw.hex() + "\n").encode()
        manifest_raw = manifest(sources)
        save(output / Path(ARCHIVE).name, hexraw)
        save(output / Path(MANIFEST).name, manifest_raw)
        report.update(status="EMITTED_AARCH64_NOT_EXECUTED", source_count=len(sources), sources=sources,
                      artifacts=PINS, machine=renamed_machine, archive=identity(archive_raw),
                      encoded=identity(hexraw), manifest=identity(manifest_raw),
                      compiler_revision=COMPILER, compiler_tree=COMPILER_TREE)
    except BaseException:
        import traceback
        report["error"] = traceback.format_exc()
        raise
    finally:
        try:
            need({n: read(ROOT / n)[1] for n in SOURCES} == before, "complete source full-nine interval changed")
            need({n: read(p)[1] for n, p in tools.items()} == tool_before, "complete packaging tool interval changed")
            report["source_full9_unchanged"] = report["tools_full9_unchanged"] = True
        except BaseException:
            report["status"] = "FAIL_PRESERVED"
            raise
        finally:
            save(output / "source-before.json", before)
            save(output / "tool-before.json", tool_before)
            save(output / "receipt.json", report)
    print(json.dumps(report, sort_keys=True))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    parser.add_argument("--toolchain-root", required=True)
    parser.add_argument("--objcopy", required=True)
    parser.add_argument("--ar", required=True)
    args = parser.parse_args()
    build(args.output, args.toolchain_root, args.objcopy, args.ar)
