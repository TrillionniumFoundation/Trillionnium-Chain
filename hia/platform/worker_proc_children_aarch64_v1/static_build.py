"""Emit the original HIA child parser as an explicit AArch64 callable candidate.

The locked direct object retains its packed borrowed-buffer status. A small
AAPCS64 adapter preserves the existing u32 public ABI without dropping errors.
No current Worker selection, ARM9 qualification, or compiler self hosting is
claimed by this producer.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import stat
import struct
import subprocess
import sys
import traceback
import types

TARGET = "aarch64-unknown-linux-gnu"
PUBLIC = "trnm_worker_proc_children_hia_v1"
BORROWED = "trnm_worker_proc_children_borrowed_aarch64_v1"
ARCHIVE = "libtrnm_worker_proc_children_hia.a"
MEMBERS = ("child-arm.o", "child-abi.o")
LEGACY = "hia/platform/worker_proc_children_callable_v1/static_build.py"
DIRECT = "hia/tools/direct_target.py"
COMPOSITION = "hia/tools/toolchain.py"
ARM_ELF = "hia/platform/worker_process_aarch64_v1/elf_binding.py"
ARM_ARCHIVE = "hia/platform/worker_process_aarch64_v1/static_build.py"
FIXED = {
    LEGACY: "c2ab6fd4b3ac0bc3854edc86de3f29efe3d79e084b72fe4652d64c38307d3d8c",
    DIRECT: "944d6912a734c6f2cd59e101123b07ca43f8751e2ee2385f30cc072d350f4ef8",
    COMPOSITION: "c4495158e68ac88d8625886f55722d6ea0f288c70061996ff853c970fc44fa63",
    ARM_ELF: "9e7dc4e1150a50a722823d4ce2dee4bf0f4cb47e1a24a1eb1da9e7f3e0ad552e",
    ARM_ARCHIVE: "2b6fefaffeee00125bc9a3101341624805ee56b4b8bea2bbb80593db2f5f31ba",
    "hia/toolchain-targets.lock.json": "91b00bb6616220fcdc8697f3e46a937c678d7d22f4122e627645fa3a34e12951",
}
OWN_NAMESPACE = "hia/platform/worker_proc_children_aarch64_v1"
OWN_FILES = ("__init__.py", "static_build.py", "abi_linux_aarch64.S",
             "CONTRACT.md", "qualify.py", "abi_probe.c")
PHYSICAL = ("st_dev", "st_ino", "st_mode", "st_nlink", "st_uid", "st_gid",
            "st_size", "st_mtime_ns", "st_ctime_ns")


def need(ok, message):
    if not ok:
        raise ValueError(message)


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def read(path):
    path = Path(path)
    need(path.is_absolute() and path.resolve(strict=True) == path,
         "canonical source path required: " + str(path))
    before = path.lstat()
    need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1,
         "single regular source required: " + str(path))
    raw = path.read_bytes()
    after = path.lstat()
    need(all(getattr(before, key) == getattr(after, key) for key in PHYSICAL),
         "source changed while reading: " + str(path))
    return raw, {**identity(raw), "mode": stat.S_IMODE(before.st_mode),
                 "physical": {key: getattr(before, key) for key in PHYSICAL}}


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def put(path, raw):
    path = Path(path)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o644)
    need(read(path)[0] == raw, "created output differs")
    return {"path": str(path), **identity(raw)}


def clean_env():
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_REPLACE_OBJECTS="1",
               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0",
               PYTHONDONTWRITEBYTECODE="1")
    return env


def git(root, *args):
    result = subprocess.run(["git", "--no-replace-objects", "--no-lazy-fetch",
                             "-C", str(root), *args], env=clean_env(),
                            capture_output=True, timeout=60)
    need(result.returncode == 0 and not result.stderr,
         "real source Git observation failed: " + repr((args, result.stderr)))
    return result.stdout


def source_view(root, head):
    root = Path(root)
    need(root.is_absolute() and root.resolve(strict=True) == root,
         "canonical actual source root required")
    need(git(root, "rev-parse", "--show-toplevel").decode().strip() == str(root)
         and git(root, "rev-parse", "--verify", "HEAD^{commit}").decode().strip() == head,
         "actual source root or HEAD differs")
    status = git(root, "status", "--porcelain=v1", "--untracked-files=all")
    need(status == b"", "actual source checkout is not clean")
    entries = {}
    for row in git(root, "ls-tree", "-rz", "--full-tree", head).split(b"\0"):
        if not row:
            continue
        header, path = row.split(b"\t", 1)
        mode, kind, oid = header.decode("ascii").split()
        name = path.decode("utf-8")
        need(name not in entries and kind == "blob" and mode in ("100644", "100755"),
             "ordinary complete Git source entry required")
        entries[name] = (mode, oid)
    view = {"head": head, "tree": git(root, "rev-parse", "HEAD^{tree}").decode().strip(),
            "logical_index": identity(git(root, "ls-files", "--stage", "-z")),
            "flags": identity(git(root, "ls-files", "-v", "-z"))}
    return view, entries


def committed(root, entries, name):
    need(name in entries, "source absent from actual commit: " + name)
    raw, state = read(root / name)
    mode, oid = entries[name]
    actual = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    need(actual == oid and bool(state["mode"] & 0o111) == (mode == "100755"),
         "source bytes or execution class differ from Git: " + name)
    if name in FIXED:
        need(identity(raw)["sha256"] == FIXED[name], "retained helper changed: " + name)
    return raw, state


def own_sources(root, head, entries):
    """Bind all six own files to the actual root, or label an external candidate."""
    root = Path(root)
    here = Path(__file__).absolute().parent
    need(here.resolve(strict=True) == here, "canonical own source directory required")
    inside = here.is_relative_to(root)
    if inside:
        need(here == root / OWN_NAMESPACE,
             "inside-root candidate must use the exact declared namespace")
    owned = {}
    records = {}
    for filename in OWN_FILES:
        path = here / filename
        relative = str(path.relative_to(root)) if inside else None
        row = committed(root, entries, relative) if inside else read(path)
        need(row[1]["mode"] == 0o644, "own source mode must be 0644: " + str(path))
        if inside:
            need(entries[relative][0] == "100644",
                 "own source must be a non-executable Git blob: " + relative)
        owned[path] = row
        records[relative if inside else str(path)] = {
            **row[1],
            "git_blob": entries[relative][1] if inside else None,
        }
    return {
        "scope": "actual-current-commit" if inside else "external-candidate",
        "candidate_source_committed": inside,
        "root": str(root) if inside else None,
        "head": head if inside else None,
        "sources": records,
    }, owned


def module(root, entries, relative, name):
    need(name not in sys.modules, "fresh helper module required: " + name)
    raw, _ = committed(root, entries, relative)
    value = types.ModuleType(name)
    value.__file__ = str(root / relative)
    value.__package__ = ""
    sys.modules[name] = value
    try:
        exec(compile(raw, value.__file__, "exec", dont_inherit=True), value.__dict__)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return value


class Commands:
    def __init__(self, output):
        self.output = Path(output)
        self.rows = []

    def run(self, argv, cwd, *, input=None, timeout=120):
        argv = [str(value) for value in argv]
        stem = "command-%03d" % len(self.rows)
        result = subprocess.run(argv, cwd=cwd, input=input, env=clean_env(),
                                capture_output=True, timeout=timeout)
        row = {"argv": argv, "cwd": str(cwd), "timeout_seconds": timeout,
               "exit_code": result.returncode,
               "stdout": put(self.output / (stem + ".stdout.raw"), result.stdout),
               "stderr": put(self.output / (stem + ".stderr.raw"), result.stderr)}
        if input is not None:
            row["stdin"] = put(self.output / (stem + ".stdin.raw"), input)
        self.rows.append(row)
        put(self.output / (stem + ".json"), encoded(row))
        need(result.returncode == 0 and not result.stderr,
             "actual command failed: " + repr(row))
        return result.stdout


def adapter_object(proof, raw):
    image = proof.elf_parts(raw)
    need(image["header"][0] == 1 and image["header"][1] == 183,
         "AArch64 relocatable adapter required")
    exported = [s for s in image["symbols"] if s["bind"] == 1 and s["index"] > 0]
    undefined = [s for s in image["symbols"] if s["bind"] == 1 and s["index"] == 0]
    need(len(exported) == 1 and exported[0]["name"] == PUBLIC,
         "exact public adapter symbol required")
    need(len(undefined) == 1 and undefined[0]["name"] == BORROWED,
         "adapter may call only the original borrowed HIA entry")
    alloc = [(i, s) for i, s in enumerate(image["sections"]) if s[2] & 2 and s[5]]
    need(len(alloc) == 1 and image["names"][alloc[0][0]] == ".text"
         and alloc[0][1][2] == 6, "adapter has additional allocated state")
    rels = image["relocations"]
    need(len(rels) == 1 and rels[0]["type"] == 283 and rels[0]["addend"] == 0
         and rels[0]["target_section"] == alloc[0][0]
         and rels[0]["symbol"]["name"] == BORROWED,
         "adapter must contain only its single original HIA CALL26")
    return {"object": identity(raw), "public_symbol": PUBLIC,
            "borrowed_entry": BORROWED, "relocation_count": 1,
            "allocated_sections": [".text"]}


def build(root, head, compiler, output):
    root, compiler, output = Path(root), Path(compiler), Path(output)
    need(platform.system() == "Linux" and platform.machine() == "aarch64",
         "actual native Linux AArch64 host required")
    before, entries = source_view(root, head)
    own_origin, owned = own_sources(root, head, entries)
    need(output.is_absolute() and output.resolve(strict=False) == output
         and not output.exists()
         and all(not output.is_relative_to(p) and not p.is_relative_to(output)
                 for p in (root, compiler)), "fresh independent candidate output required")
    output.mkdir()
    commands = Commands(output)
    need(not any(n == "hepta" or n.startswith("hepta.") for n in sys.modules),
         "fresh pinned compiler module namespace required")
    sys.dont_write_bytecode = True
    sys.pycache_prefix = str(output / "unpopulated-bytecode-prefix")
    legacy = module(root, entries, LEGACY, "child_arm_retained_x64_contract")
    legacy.source_map(root)
    required = tuple(sorted(set(legacy.ROSTER) | set(FIXED)))
    captured = {name: committed(root, entries, name) for name in required}
    if own_origin["candidate_source_committed"]:
        captured.update({str(path.relative_to(root)): row for path, row in owned.items()})
    module(root, entries, COMPOSITION, "toolchain")
    direct = module(root, entries, DIRECT, "child_arm_locked_direct_target")
    proof = module(root, entries, ARM_ELF, "child_arm_retained_elf_proof")
    archives = module(root, entries, ARM_ARCHIVE, "child_arm_retained_archive_parser")
    tool_paths = {name: Path("/usr/bin", name).resolve(strict=True)
                  for name in ("gcc", "objcopy", "ar")}
    tool_pins = {name: identity(path.read_bytes()) for name, path in tool_paths.items()}
    need(commands.run(["/usr/bin/gcc", "-dumpmachine"], output).strip()
         == b"aarch64-linux-gnu", "native C/assembly target differs")
    original = output / "direct-original.o"
    receipt, core = direct.build_direct_target_object(
        root / legacy.SOURCE, original, target=TARGET,
        byte_exports=("f0",), toolchain_root=compiler)
    need([f["name"] for f in core["functions"]] == list(legacy.FUNCTIONS),
         "complete retained child HIA function order differs")
    receipt_pin = put(output / "original-compiler-receipt.json", encoded(receipt))
    core_pin = put(output / "original-core.json", encoded(core))
    expected_inputs = {"components.json", *(name.removeprefix("hia/")
                       for name in legacy.PINS if name.endswith(".hepta"))}
    actual_inputs = receipt["chain_migration"]["inputs"]
    need({row["path"] for row in actual_inputs} == expected_inputs
         and len(actual_inputs) == len(expected_inputs),
         "complete original HIA composition roster differs")
    for item in actual_inputs:
        name = "hia/" + item["path"]
        need(name in captured and captured[name][1]["sha256"] == item["sha256"],
             "compiler used an undeclared or changed HIA composition input")
    original_raw, _ = read(original)
    commands.run(["/usr/bin/objcopy", "--redefine-sym", "f0=" + BORROWED,
                  original, output / MEMBERS[0]], output)
    direct_raw, _ = read(output / MEMBERS[0])
    adaptation = proof.public_symbol_adaptation(original_raw, direct_raw, BORROWED)
    image = proof.elf_parts(direct_raw)
    imports = {s["name"] for s in image["symbols"]
               if s["bind"] == 1 and s["index"] == 0}
    need(imports == {"abort", "memset"},
         "exact original trap and single fill-range memory imports required")
    memory_ops = [(f["name"], op["op"]) for f in core["functions"]
                  for block in f["blocks"] for op in block["ops"]
                  if op["op"] in ("buffer.fill", "buffer.fill_range",
                                  "buffer.copy", "buffer.copy_range",
                                  "buffer.move_within", "buffer.new", "buffer.try_new")]
    need(memory_ops == [("wpc_collect", "buffer.fill_range")],
         "retained Core memory operation roster differs")
    memory_calls = [r for r in image["relocations"] if r["symbol"]["name"] == "memset"]
    need(receipt["source_identity"]["hia_program_aarch64_direct.py"]
         == "d21bd17a3d06a4d94c2ef3208afa6227aaae0d56e62f0d7325ca3b333ef3d95c",
         "locked compiler private-function naming source differs")
    collect_name = "__hia_aarch64_fn_" + str(legacy.FUNCTIONS.index("wpc_collect"))
    collect = proof.unique_symbol(image, collect_name)
    need(collect["bind"] == 0 and collect["type"] == 2 and collect["other"] == 2,
         "actual compiler-private collection function differs")
    need(len(memory_calls) == 1
         and memory_calls[0]["symbol"]["index"] == 0
         and memory_calls[0]["type"] == 283 and memory_calls[0]["addend"] == 0
         and memory_calls[0]["target_section"] == collect["index"]
         and collect["value"] <= memory_calls[0]["offset"] < collect["value"] + collect["size"],
         "single retained wpc_collect fill-range call differs")
    commands.run(["/usr/bin/gcc", "-c", "-x", "assembler-with-cpp",
                  Path(__file__).with_name("abi_linux_aarch64.S").resolve(),
                  "-o", output / MEMBERS[1]], output)
    adapter_raw, _ = read(output / MEMBERS[1])
    adapter = adapter_object(proof, adapter_raw)
    commands.run(["/usr/bin/ar", "crsD", output / ARCHIVE, *MEMBERS], output)
    archive_raw, _ = read(output / ARCHIVE)
    members = archives.archive_members(archive_raw)
    need(tuple(members) == MEMBERS and members[MEMBERS[0]] == direct_raw
         and members[MEMBERS[1]] == adapter_raw, "complete two-object archive differs")
    for name, captured_row in captured.items():
        need(committed(root, entries, name) == captured_row, "source interval changed")
    for path, value in owned.items():
        need(read(path) == value, "candidate producer source changed")
    need(tool_pins == {name: identity(path.read_bytes()) for name, path in tool_paths.items()},
         "assembler or archive tools changed during production")
    after, _ = source_view(root, head)
    need(after == before, "actual source checkout changed during production")
    result = {"schema": "trnm.worker-proc-children-aarch64.callable-candidate.v1",
              "status": "AARCH64_CALLABLE_EMITTED_NOT_EXECUTED",
              "target": TARGET, "source_view": before,
              "source_map": {n: {k: v[1][k] for k in ("bytes", "sha256", "mode")}
                             for n, v in captured.items()},
              "candidate_sources": {str(p): v[1] for p, v in owned.items()},
              "own_source_binding": own_origin,
              "candidate_source_committed": own_origin["candidate_source_committed"],
              "original_compiler_receipt": receipt_pin, "original_core": core_pin,
              "original_object": identity(original_raw), "symbol_adaptation": adaptation,
              "adapter": adapter, "archive": identity(archive_raw),
              "runtime_imports": sorted(imports), "retained_memory_operations": memory_ops,
              "memset_call_count": len(memory_calls),
              "members": {name: identity(raw) for name, raw in members.items()},
              "public_symbol": PUBLIC, "borrowed_symbol": BORROWED,
              "commands": commands.rows,
              "tools": {name: {"path": str(tool_paths[name]), **pin}
                        for name, pin in tool_pins.items()},
              "source_interval_unchanged": True,
              "direct_machine_code": True, "self_hosted_compiler": False,
              "target_execution_qualified": False, "ordinary_worker_selected": False,
              "old_nine_arm_carriers_qualified": False, "installed": False}
    put(output / "result.json", encoded(result))
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--head", required=True)
    parser.add_argument("--compiler", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = build(args.root, args.head, args.compiler, args.output)
    except BaseException:
        failure = traceback.format_exc()
        if args.output.is_dir() and not (args.output / "failure.json").exists():
            put(args.output / "failure.json", encoded({"status": "FAIL", "traceback": failure}))
        traceback.print_exc()
        raise
    print(json.dumps({"status": result["status"],
                      "result": str(args.output / "result.json"),
                      "archive": result["archive"]}, sort_keys=True))


if __name__ == "__main__":
    main()
