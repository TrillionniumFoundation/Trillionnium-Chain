#!/usr/bin/env python3
"""Native host replay of the exact frozen experimental Ack external-byte ABI.

No QEMU, loader fallback, stock compiler change, or whole-chain qualification.
Hosted mode requires actual GitHub Linux x64/arm64 and a clean checkout of the
PR head. Local mode is explicitly reported separately. Archive and observation
hashes are immutable admitted inputs, not values obtained from a mutable report.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import resource
import stat
import struct
import subprocess
import sys
import tarfile

EVIDENCE = Path("hia/qualification/chain-ack-external-byte-cross-target-20261224")
OBS_SHA = "ac69cdf4dbf0a326d4d3cefab3bc6097a00985c41d3838cafb2f2c99d9aa6b0e"
ARCHIVE_SHA = "c73afa51d3bb038d330cdbf77133574cff14173a2988625f4423bf0cd4c21ded"
ARCHIVE_BYTES = 28084
EXPECTED_SHA = "bb988850ba0bd0de07e06ba07c66354ab318d05e38bc7c80f4675433b05ecec1"
EXPECTED_BYTES = 158968
HEPTA_PIN = "f33d8da316de8fdf27b504371f1a5310997ff548"
HEPTA_TREE = "378bc0dc613befc7006f1514bd2229357ae0d07c"
PROBE_SHA = "6263250d9d0f021e31a56761fbd3a1cacecf34ae5f03ccd13a2d7b9a400f75c8"
PROBE_IMPLEMENTATION = "3258dc44d0c0e679aea0571a1ef530c4c958c156e8cc98d7b7d9c850db089564"
CORE_SHA = "48fcec9583e43971e385507d74ccb20c1b88c06bcf44a7a7e546e684ddf1f4c6"
ABR1_IR_SHA = "bb61f8d6974b1938e16352ac080b87b2fded94c11d044c16b48226b12066740f"
CHAIN_BLOBS = {
    "hia/src/worker_agent/ack_flush_verdict.hepta": "b18a1ad02da4fb78769d5f9321215f06fbd85218",
    "hia/src/node/sqlite_auth_borrowed_rows_structure.hepta": "5b6cfec4e03ee38354ee43d22925d49ef2439265",
    "hia/tests/test_worker_ack_flush_verdict.py": "f48aba94d9c73de53ebcc9a6865b00633f437f79",
    "hia/tests/worker_ack_flush_original.py": "31c4e2d80cf73d668df2b2a001d89b936ade1591",
    "hia/tests/rust_worker_ack_flush_value_observer.rs": "16d3ab0f721c0eb221e8a5c9cd41e9b8ad54adb2",
    "trillionnium/crates/trnm-worker-agent/src/flush_submission.rs": "76dc889fe5ee02360fa15a852801b966055b4c62",
    "rust-toolchain.toml": "8770b1d875864c5356dc4abad904b69ec484817f",
    "hia/toolchain.lock.json": "72455394a26b79b134218b1f3a6d010ac9f7c0f6",
    "hia/tools/toolchain.py": "fcb35ce207397b5b0bf78dec5ba8b2a38a3424e8",
    "config/hia-migration-v1.json": "8a71d5b73355efccfb16680f8c5e6597d211e59f",
    ".github/workflows/hia-arm64-abr1-borrowed.yml": "4e5c41622984171309392e601516e3fcfb837e48",
    "scripts/ci/hia_arm64_abr1_borrowed.py": "320c6eb909176588be1620bd2095bda978f9996d",
    "scripts/ci/hia_arm64_abr1_driver.rs": "cf21e0a5affd4cbc406e989ca1aaf2e5804f5e9e",
}
HOSTS = {"x86_64": (62, "X64", "x86_64-unknown-linux-gnu", "elf_x86_64",
                    ("x86_64", "direct-x86_64")),
         "aarch64": (183, "ARM64", "aarch64-unknown-linux-gnu", "aarch64linux",
                     ("aarch64",))}
PRIVATE_MARKERS = (b"/home/", b"/tmp/", b"/Users/", b"/private/var/")


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def blob_id(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def ordinary(path, limit):
    path = Path(path)
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and not path.is_symlink() and before.st_size <= limit,
         "expected bounded regular file: " + path.name)
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC), "rb") as handle:
        opened = os.fstat(handle.fileno())
        key = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
        need(key(before) == key(opened), "source file changed before reading")
        raw = handle.read(limit + 1)
        need(len(raw) == before.st_size and key(os.fstat(handle.fileno())) == key(before),
             "source file changed during reading")
    need(key(path.lstat()) == key(before), "source changed after reading")
    return raw


def decode_json(data):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            need(key not in result, "duplicate JSON key")
            result[key] = value
        return result
    return json.loads(data, object_pairs_hook=unique)


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), *args], timeout=20,
                                   env={**os.environ, "GIT_NO_LAZY_FETCH": "1",
                                        "GIT_NO_REPLACE_OBJECTS": "1", "GIT_OPTIONAL_LOCKS": "0"}).decode().strip()


def read_binding(root, head, hosted):
    need(re.fullmatch(r"[0-9a-f]{40}", head) and git(root, "rev-parse", "HEAD") == head,
         "unexpected Chain head")
    if hosted:
        need(not git(root, "status", "--porcelain=v1", "--untracked-files=no"),
             "tracked Chain source drift")
    values = {}
    for name, expected in CHAIN_BLOBS.items():
        data = ordinary(root / name, 1 << 20)
        blob = blob_id(data)
        row = git(root, "ls-tree", head, name)
        need(row and row.split()[1:3] == ["blob", blob], "Chain file differs from head: " + name)
        if expected:
            need(blob == expected, "frozen Chain source changed: " + name)
        else:
            need(digest(data) == "a3fed2b83d684702c4a3a6478d4b2dde1870a0c181aa5ab15022001c5c296bef",
                 "frozen ABR1 source changed")
        values[name] = {"sha256": digest(data), "blob": blob}
    lock = decode_json(ordinary(root / "hia/toolchain.lock.json", 4096))
    need(lock == {"repository": "TrillionniumFoundation/Hepta", "revision": HEPTA_PIN,
                  "language_schema": "hepta.hia.program.v8", "assembly_schema": "hia-asm.v1",
                  "target": "x86_64-linux-gnu"}, "stock lock changed")
    migration = decode_json(ordinary(root / "config/hia-migration-v1.json", 1 << 20))
    need(next(g for g in migration["blocking_gates"] if g["id"] == "cross-target")["state"] == "OPEN",
         "replay does not authorize a migration gate change")
    for path, expected in ((EVIDENCE / "observation.json", OBS_SHA),
                           (EVIDENCE / "artifacts.tar.xz", ARCHIVE_SHA)):
        data = ordinary(root / path, 1 << 20)
        need(digest(data) == expected, "frozen evidence bytes changed")
        if hosted:
            row = git(root, "ls-tree", head, str(path))
            need(row and row.split()[1:3] == ["blob", blob_id(data)], "evidence absent from hosted head")
    runner_sources = {}
    for name in ("scripts/ci/hia_ack_external_byte_native_replay.py",
                 "scripts/ci/test_hia_ack_external_byte_native_replay.py",
                 ".github/workflows/hia-ack-external-byte-native-replay.yml"):
        data = ordinary(root / name, 1 << 20)
        blob = blob_id(data)
        if hosted:
            row = git(root, "ls-tree", head, name)
            need(row and row.split()[1:3] == ["blob", blob],
                 "replay implementation absent from exact hosted head: " + name)
        runner_sources[name] = {"blob": blob, "sha256": digest(data)}
    return {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}"),
            "sources": values, "runner_sources": runner_sources}


def admitted_archive(observation_raw, archive_raw):
    need(digest(observation_raw) == OBS_SHA, "observation identity differs")
    need(len(archive_raw) == ARCHIVE_BYTES and digest(archive_raw) == ARCHIVE_SHA,
         "archive identity differs")
    doc = decode_json(observation_raw)
    manifest = doc["archive"]["members"]
    need(doc["archive"]["sha256"] == ARCHIVE_SHA and len(manifest) == 34,
         "archive member denominator differs")
    need(doc["chain_source"]["blob"] == CHAIN_BLOBS["hia/src/worker_agent/ack_flush_verdict.hepta"]
         and doc["upstream"]["commit"] == HEPTA_PIN and doc["upstream"]["tree"] == HEPTA_TREE
         and doc["upstream"]["experimental_final_module_sha256"] == PROBE_SHA,
         "evidence source context differs")
    files = {}
    total = 0
    with tarfile.open(fileobj=io.BytesIO(archive_raw), mode="r:xz") as tar:
        for member in tar:
            name = member.name
            need(PurePosixPath(name).name == name and name in manifest and name not in files
                 and member.isfile() and member.type in (tarfile.REGTYPE, tarfile.AREGTYPE),
                 "unexpected archive member")
            row = manifest[name]
            need(member.size == row["bytes"] and 0 <= member.size <= 1 << 20,
                 "archive member size differs")
            total += member.size
            need(total <= 8 << 20, "archive expanded budget exceeded")
            handle = tar.extractfile(member)
            need(handle is not None, "archive member not readable")
            raw = handle.read(member.size + 1)
            need(len(raw) == member.size and digest(raw) == row["sha256"],
                 "archive member digest differs: " + name)
            need(not any(marker in raw for marker in PRIVATE_MARKERS),
                 "archive contains private path marker")
            files[name] = raw
    need(set(files) == set(manifest), "incomplete archive member set")
    return doc, files


def expected_from_original(files):
    rows = decode_json(files["cases.json"])
    guards = decode_json(files["guards.json"])
    oracle = decode_json(files["oracle-binding.json"])
    need(len(rows) == 1801 and len(guards) == 30 and oracle["rust_valid_cases"] == 256
         and oracle["refusal_cases"] == 1545, "case count differs")
    need(digest(files["oracle-stdout.raw"]) == oracle["oracle_stdout_sha256"]
         and digest(files["oracle-input.bin"]) == oracle["oracle_input_sha256"]
         and digest(files["oracle.rs"]) == oracle["oracle_source_sha256"],
         "Rust oracle bytes differ")
    rust = files["oracle-stdout.raw"].splitlines()
    input_bytes = files["oracle-input.bin"]
    need(len(rust) == 256 and len(input_bytes) == 256 * 14, "Rust result shape differs")
    tags = {b"idempotent_ok": 0, b"missing_tx_hash_receipt": 1,
            b"commit_rejected_skip_reveal": 2, b"deterministic_rejection": 3,
            b"retry_exhausted_or_transient": 4}
    result = bytearray()
    for index, row in enumerate(rows):
        source = bytes.fromhex(row["input"])
        output_before = bytes.fromhex(row["output_before"])
        output_after = bytes.fromhex(row["output_after"])
        scratch = bytes.fromhex(row["scratch"])
        need(len(source) <= 16 and len(output_before) <= 22 and len(scratch) == 17
             and output_before == b"\xa5" * len(output_before) and scratch == b"\x9c" * 17,
             "case frame differs")
        if index < 256:
            status, reason, detail = rust[index].split(b"\t")
            need(status in {b"accepted", b"failed", b"rejected"} and reason in tags and detail
                 and input_bytes[index * 14:index * 14 + 6] == source and row["status"] == 0
                 and output_after == bytes([tags[reason], 0, 0, 0, 0]) + output_before[5:],
                 "original Rust output differs")
        else:
            need(row["status"] == 1 and output_after == output_before,
                 "atomic Core refusal differs")
        result.extend(struct.pack("<Q", row["status"]) + source.ljust(16, b"\0")
                      + output_after.ljust(32, b"\xa5") + scratch.ljust(32, b"\x9c"))
    distribution = {k: 0 for k in range(5)}
    for guard in guards:
        abi, core = guard["abi"], guard["core"]
        need(type(abi) is int and abi in distribution and core in {0, 1}, "unexpected guard status")
        distribution[abi] += 1
        result.extend(struct.pack("<QQ", (abi << 32) | core, 1))
    need(distribution == {0: 8, 1: 5, 2: 6, 3: 6, 4: 5}, "guard status denominator differs")
    need(bytes(result) == files["expected.bin"] and len(result) == EXPECTED_BYTES
         and digest(result) == EXPECTED_SHA, "reconstructed original expectation differs")
    return bytes(result)


def elf_identity(raw, machine, frozen=None):
    """Independently validate fixed static LP64 ELF and read-only rows symbol."""
    need(len(raw) >= 64 and len(raw) <= 1 << 20 and raw[:7] == b"\x7fELF\x02\x01\x01",
         "expected bounded little-endian ELF64")
    kind, observed_machine, version, entry, phoff, shoff, flags, ehsize, phsize, phnum, shsize, shnum, shstr = struct.unpack_from(
        "<HHIQQQIHHHHHH", raw, 16)
    need(kind == 2 and observed_machine == machine and version == 1 and ehsize == 64
         and phsize == 56 and shsize == 64 and 0 < phnum <= 32 and 0 < shnum <= 1024
         and phoff + phsize * phnum <= len(raw) and shoff + shsize * shnum <= len(raw),
         "ELF host/segment/section profile differs")
    loads = []
    for i in range(phnum):
        typ, flg, off, vaddr, _paddr, filesz, memsz, align = struct.unpack_from(
            "<IIQQQQQQ", raw, phoff + i * phsize)
        need(typ not in (2, 3), "dynamic loader/interpreter not admitted")
        if typ == 0x6474e551:
            need(not flg & 1, "executable stack refused")
        if typ != 1:
            continue
        need(filesz <= memsz and off + filesz <= len(raw) and vaddr + memsz < 1 << 64
             and not (flg & 2 and flg & 1), "unsafe ELF load segment")
        loads.append((i, flg, vaddr, filesz, memsz))
    need(any(flg & 1 and vaddr <= entry < vaddr + filesz
             for _, flg, vaddr, filesz, _ in loads), "entry not executable")
    sections = [struct.unpack_from("<IIQQQQIIQQ", raw, shoff + i * shsize)
                for i in range(shnum)]
    matches = []
    for section in sections:
        _, typ, _, _, off, size, link, _, _, entsize = section
        if typ != 2:
            continue
        need(entsize == 24 and size % entsize == 0 and off + size <= len(raw)
             and link < len(sections), "invalid ELF symbol table")
        string = sections[link]
        need(string[1] == 3 and string[4] + string[5] <= len(raw), "invalid ELF string table")
        names = raw[string[4]:string[4] + string[5]]
        for at in range(off, off + size, entsize):
            no, info, _, index, address, width = struct.unpack_from("<IBBHQQ", raw, at)
            need(no < len(names), "invalid ELF symbol name index")
            end = names.find(b"\0", no)
            need(end >= 0, "unterminated ELF symbol")
            if names[no:end] != b"rows":
                continue
            need(info & 15 == 1 and index < len(sections) and width == 1801 * 32
                 and sections[index][2] & 2 and not sections[index][2] & 1,
                 "fixture rows not a read-only allocated data symbol")
            matches.append((address, width))
    need(len(matches) == 1, "ambiguous fixture rows symbol")
    address, width = matches[0]
    covers = [dict(segment_index=i, flags=flg, virtual_address=vaddr,
                   file_size=filesz, memory_size=memsz)
              for i, flg, vaddr, filesz, memsz in loads
              if vaddr <= address and address + width <= vaddr + filesz]
    need(len(covers) == 1 and covers[0]["flags"] == 4, "fixture rows not PF_R-only")
    observed = {"elf_machine": machine, "rows_symbol_address": address,
                "rows_symbol_bytes": width, "read_only_load_segment": covers[0]}
    if frozen is not None:
        need(observed == frozen, "frozen read-only load identity differs")
    return observed


def _limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CPU, (20, 20))
    resource.setrlimit(resource.RLIMIT_AS, (256 << 20, 256 << 20))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1 << 20, 1 << 20))


def direct_run(data, expected, label, output, machine, mapping=None):
    # Execute exactly admitted ELF from a new file, no interpreter/QEMU,
    # inherited env, credentials, or shell. Raw streams are bounded files.
    ro = elf_identity(data, machine, mapping)
    executable = output / (label + ".elf")
    with executable.open("xb") as handle:
        handle.write(data)
    executable.chmod(0o500)
    before = ordinary(executable, 1 << 20)
    with (output / (label + ".stdout.raw")).open("xb") as stdout, (output / (label + ".stderr.raw")).open("xb") as stderr:
        proc = subprocess.run([str(executable)], cwd=output, env={}, stdin=subprocess.DEVNULL,
                              stdout=stdout, stderr=stderr, timeout=45, check=False,
                              preexec_fn=_limits)
    actual = ordinary(output / (label + ".stdout.raw"), 1 << 20)
    error = ordinary(output / (label + ".stderr.raw"), 1 << 20)
    need(ordinary(executable, 1 << 20) == before == data, "executable changed during replay")
    need(proc.returncode == 0 and error == b"" and actual == expected,
         "native replay differs: " + label)
    return {"mode": "direct-native-ELF", "actual_sha256": digest(actual),
            "actual_bytes": len(actual), "semantic_cases": 1801, "descriptor_controls": 30,
            "exit_code": proc.returncode, "stderr_sha256": digest(error),
            "elf_sha256": digest(data), "read_only_input": ro}


def run_tool(args, timeout=90):
    result = subprocess.run([str(x) for x in args], capture_output=True, timeout=timeout, check=False)
    need(result.returncode == 0 and not result.stderr and len(result.stdout) <= 65536,
         "fresh compiler/linker command refused")
    return result.stdout


def fresh_compile(root, hepta, clang, linker, doc, files, machine, target, linkmode, output):
    need(git(hepta, "rev-parse", "HEAD") == HEPTA_PIN
         and git(hepta, "rev-parse", "HEAD^{tree}") == HEPTA_TREE
         and not git(hepta, "status", "--porcelain=v1"), "fresh Hepta checkout not exact and clean")
    bindings = doc["upstream"]["stock_source_bindings"]
    need(len(bindings) == 190, "stock source binding denominator differs")
    for name, binding in bindings.items():
        p = hepta / name
        data = ordinary(p, 1 << 20)
        need(blob_id(data) == binding["git_blob"] and digest(data) == binding["sha256"],
             "fresh stock source differs: " + name)
    probe = hepta / "hepta/hia_program_llvm_byte_probe.py"
    need(digest(files["final-probe.py"]) == PROBE_SHA, "experimental module differs")
    with probe.open("xb") as handle:
        handle.write(files["final-probe.py"])
    try:
        sys.path.insert(0, str(hepta))
        sys.dont_write_bytecode = True
        from hepta import hia_program_llvm as stock, hia_agent_assembly as assembly
        from hepta import hia_program_llvm_byte_probe as candidate
        for module in (stock, assembly, candidate):
            need(Path(module.__file__).resolve().parent == hepta / "hepta", "wrong imported upstream module")
        ab = assembly.assemble_program(ordinary(root / "hia/src/node/sqlite_auth_borrowed_rows_structure.hepta", 1 << 20))
        need(candidate.emit_byte_probe(ab, target=stock.TARGET_AARCH64, exports=(("f0", 1 << 20),)).sha256 == ABR1_IR_SHA,
             "ABR1 fixed IR drift")
        ack = assembly.assemble_program(files["original.hepta"])
        need(ack.sha256 == CORE_SHA, "Ack Core identity differs")
        ir = candidate.emit_byte_probe(ack, target=target, exports=(("f0", 1 << 20),))
        label = "aarch64" if machine == 183 else "x86_64"
        need(ir.text.encode() == files[label + ".ll"] and ir.implementation_sha256 == PROBE_IMPLEMENTATION,
             "fresh experimental implementation/IR differs")
        try:
            stock.emit_program_llvm(ack, target=target)
        except stock.HIAProgramLLVMRejected:
            pass
        else:
            raise ValueError("stock scalar-only contract unexpectedly changed")
        core_object = output / "fresh-core.o"
        receipt = candidate.compile_byte_probe(ir, program=ack, output=core_object, clang=str(clang))
        core_bytes = ordinary(core_object, 1 << 20)
        need(receipt["artifact_sha256"] == digest(core_bytes), "fresh core object identity differs")
        driver = output / "fresh-driver.c"
        driver.write_bytes(files["driver.c"])
        driver_object = output / "fresh-driver.o"
        executable = output / "fresh-linked.elf"
        version = run_tool([linker, "-flavor", "gnu", "--version"])
        need(b"LLD" in version, "actual LLVM linker required")
        run_tool([clang, "--target=" + target, "-std=c11", "-O2", "-ffreestanding",
                  "-fno-builtin", "-fno-stack-protector", "-nostdinc", "-Wall", "-Wextra",
                  "-Werror", "-c", driver, "-o", driver_object])
        run_tool([linker, "-flavor", "gnu", "-m", linkmode, "-static", "-z", "noexecstack",
                  "-e", "_start", core_object, driver_object, "-o", executable])
        observed = direct_run(ordinary(executable, 1 << 20), files["expected.bin"],
                              "fresh-native", output, machine)
        return {"receipt": receipt, "same_core_object_as_frozen": core_bytes == files[label + ".o"],
                "driver_object_sha256": digest(ordinary(driver_object, 1 << 20)),
                "linker_sha256": digest(ordinary(linker, 32 << 20)),
                "linker_version": version.decode().strip(), "execution": observed}
    finally:
        probe.unlink()
        need(not git(hepta, "status", "--porcelain=v1"), "fresh upstream source changed")
        for name, binding in bindings.items():
            need(digest(ordinary(hepta / name, 1 << 20)) == binding["sha256"],
                 "stock upstream source changed during recompile")


def qualify(args):
    root = args.root.resolve(strict=True)
    hosted = args.mode == "hosted"
    machine_name = platform.machine().lower()
    need(platform.system() == "Linux" and sys.byteorder == "little" and struct.calcsize("P") == 8
         and machine_name in HOSTS, "native Linux x86-64 or AArch64 LP64 required")
    machine, runner_arch, target, linkmode, labels = HOSTS[machine_name]
    if hosted:
        need(os.environ.get("GITHUB_ACTIONS") == "true" and os.environ.get("RUNNER_OS") == "Linux"
             and os.environ.get("RUNNER_ARCH") == runner_arch
             and os.environ.get("GITHUB_RUN_ID", "").isdecimal()
             and os.environ.get("GITHUB_RUN_ATTEMPT", "").isdecimal()
             and not any(os.environ.get(k) for k in ("LD_PRELOAD", "LD_AUDIT", "LD_LIBRARY_PATH")),
             "actual matching GitHub native host required")
        need(args.hepta and args.clang and args.linker, "hosted fresh recompile required")
    before = read_binding(root, args.head, hosted)
    doc, files = admitted_archive(ordinary(root / EVIDENCE / "observation.json", 1 << 20),
                                  ordinary(root / EVIDENCE / "artifacts.tar.xz", 1 << 20))
    need(files["original.hepta"] == ordinary(root / "hia/src/worker_agent/ack_flush_verdict.hepta", 1 << 20),
         "archive source differs from head")
    expected = expected_from_original(files)
    for name in ("x86_64", "aarch64", "direct-x86_64"):
        need(files[name + "-actual.bin"] == expected, "frozen actual observation differs")
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=False, exist_ok=False)
    observations = {}
    for label in labels:
        data = files[label + ".elf"]
        need(digest(data) == doc["execution"]["observations"][label]["linked_elf_sha256"],
             "frozen linked ELF differs")
        observations[label] = direct_run(data, expected, label + "-frozen-native", output, machine,
                                         mapping=doc["read_only_input_elf_mapping"][label])
    fresh = None
    if any((args.hepta, args.clang, args.linker)):
        need(all((args.hepta, args.clang, args.linker)), "recompile requires all three explicit inputs")
        fresh = fresh_compile(root, args.hepta.resolve(strict=True), args.clang.resolve(strict=True),
                              args.linker.resolve(strict=True), doc, files, machine, target, linkmode, output)
    need(read_binding(root, args.head, hosted) == before, "Chain source changed during replay")
    report = {"schema": "trnm.hia.ack-external-byte-native-replay.v1", "mode": args.mode,
              "result": "PASS_EXPERIMENTAL_NATIVE_ACK_EXTERNAL_BYTE",
              "host": {"os": "Linux", "machine": machine_name, "elf_machine": machine},
              "hosted_run_id": os.environ.get("GITHUB_RUN_ID") if hosted else None,
              "hosted_attempt": os.environ.get("GITHUB_RUN_ATTEMPT") if hosted else None,
              "source_binding": before, "archive_sha256": ARCHIVE_SHA, "observation_sha256": OBS_SHA,
              "expected_sha256": EXPECTED_SHA, "frozen_execution": observations, "fresh_compilation": fresh,
              "qemu_used": False, "stock_pin_changed": False, "production": False, "whole_chain_gate": False}
    (output / "report.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(report, sort_keys=True), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--head", required=True)
    parser.add_argument("--mode", choices=("local", "hosted"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--hepta", type=Path)
    parser.add_argument("--clang", type=Path)
    parser.add_argument("--linker", type=Path)
    qualify(parser.parse_args())


if __name__ == "__main__":
    main()
