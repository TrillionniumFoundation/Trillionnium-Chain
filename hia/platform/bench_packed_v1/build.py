"""Explicit source-bound Bench producer with canonical build-time framing.

The original producer and raw-payload guard remain unchanged. The selected native
constructor rebuilds the original adapter and nine runtime machine components.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import stat
import struct
import subprocess
import sys
from hia.platform.bench import main_build as legacy
from hia.platform.build import Build, INPUTS, inspect_executable, sha256
from hia.tools.toolchain import HIA_ROOT, build_native, checked_source

COMPONENTS=legacy.COMPONENTS
DIAGNOSTIC_SOURCE=legacy.DIAGNOSTIC_SOURCE
ADAPTER_SHA256=legacy.ADAPTER_SHA256
PREFIX,BASE=legacy.PREFIX,legacy.BASE
exact_native_text=legacy.exact_native_text
diagnostics_catalog=legacy.diagnostics_catalog
EMITTER="platform/bench_packed_v1/emitter.hepta"
MAGIC=b"BMZE0001"
FRAME_LIMIT,IMAGE_LIMIT,DECODED_LIMIT=950272,1048576,1043920
PINS={
    "hia/platform/bench/main_build.py":"41face7f054b9eeb3b1180b05f50d404cb7a97fe59a41f5eeaa59b997efb78f3",
    "hia/platform/bench/main_emitter.hepta":"4902c93649a580906930f20a6a6ee600e149d29213302d27d93048dd8d3b2410",
    "hia/platform/bench_packed_v1/emitter.hepta":"e8911536109098cb4cd8d403cc37daf94af2d3e961de6703b31d9fdc9ba589b1",
}
PRODUCER_INPUTS=(
    "hia/platform/bench_packed_v1/build.py","hia/platform/bench_packed_v1/CONTRACT.md",
    "hia/platform/build.py","hia/tools/toolchain.py","hia/toolchain.lock.json",
    *("hia/"+name for name in INPUTS),*PINS,
)


def byte_identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}


def read_owned(path):
    path=path.absolute()
    if path.resolve(strict=True)!=path:
        raise ValueError("Symlinked packed producer source")
    before=path.lstat()
    if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_uid!=os.geteuid():
        raise ValueError("Unowned or non-regular packed producer source")
    if stat.S_IMODE(before.st_mode)!=0o644 or before.st_size>4<<20:
        raise ValueError("Packed producer source mode or size differs")
    fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
    try:
        opened=os.fstat(fd);raw=bytearray()
        while True:
            block=os.read(fd,1<<16)
            if not block:break
            raw+=block
            if len(raw)>4<<20:raise ValueError("Packed producer source grew")
        after=os.fstat(fd)
    finally:os.close(fd)
    def stamp(info):
        return (info.st_dev,info.st_ino,info.st_mode,info.st_uid,info.st_gid,
                info.st_nlink,info.st_size,info.st_mtime_ns,info.st_ctime_ns)
    if not stamp(before)==stamp(opened)==stamp(after)==stamp(path.lstat()) or len(raw)!=before.st_size:
        raise ValueError("Packed producer source changed during read")
    return bytes(raw)


def capture_inputs(names):
    return {name:byte_identity(read_owned(HIA_ROOT.parent/name)) for name in sorted(names)}


def admit_inputs():
    root=HIA_ROOT.parent
    for name,expected in PINS.items():
        if byte_identity(read_owned(root/name))["sha256"]!=expected:
            raise ValueError("Packed producer source pin differs: "+name)
    prior,_,_,_,old_inputs=checked_source(HIA_ROOT/legacy.EMITTER)
    current,_,_,_,new_inputs=checked_source(HIA_ROOT/EMITTER)
    before={fn["name"]:fn for fn in prior.as_dict()["functions"] if fn["name"]!="f0"}
    after={fn["name"]:fn for fn in current.as_dict()["functions"]}
    required={*("bmp_emit"+str(i) for i in range(11)),"tr_put"}
    if set(before)!=required or set(after)!=required|{"f0","bpk_read8","bpk_validate","bpk_expand"}:
        raise ValueError("Packed constructor function inventory differs")
    if any(after[name]!=fn for name,fn in before.items()):
        raise ValueError("Packed constructor changed an original adapter helper")
    names=set(PRODUCER_INPUTS)
    names.update(str(path.relative_to(root)) for path,_ in [*old_inputs,*new_inputs])
    return capture_inputs(names)


def encode_payload(payload):
    if type(payload) is not bytes or not 0<len(payload)<=DECODED_LIMIT:
        raise ValueError("Packed Bench logical payload is outside its fixed domain")
    frame=bytearray(MAGIC+struct.pack("<Q",len(payload)));at=0
    while at<len(payload):
        if payload[at]:frame.append(payload[at]);at+=1
        else:
            end=at+1
            while end<len(payload) and payload[end]==0 and end-at<255:end+=1
            frame.extend((0,end-at));at=end
    if len(frame)>FRAME_LIMIT:
        raise ValueError("Packed Bench frame is outside its fixed input domain")
    return bytes(frame)


def build(output: Path, *, bind_profile_output=False):
    producer_sources = admit_inputs()
    # The only eligible output authority is this build's private, repo-shaped
    # original Cargo anchor. No path is supplied by any process argv or env.
    root = output.parent / "isolated-source/trillionnium"
    anchor = b""
    if bind_profile_output:
        root = root.absolute()
        if (root != root.resolve(strict=True) or not root.is_dir()
                or root.is_relative_to(HIA_ROOT.parent)
                or (root / "Cargo.lock").read_bytes() != (HIA_ROOT.parent / "trillionnium/Cargo.lock").read_bytes()
                or output.parent.lstat().st_mode & 0o077
                or output.parent.lstat().st_uid != os.geteuid()):
            raise ValueError("Expected private, exact, repo-shaped Bench profile anchor")
        anchor = str(root).encode("utf-8")
        if len(anchor) > 1024 or b"\0" in anchor or b"\n" in anchor:
            raise ValueError("Bench profile anchor is not in the bounded display path domain")
    if not __debug__:
        raise RuntimeError("Optimized Python source qualification refused")
    pinned = Build(output)
    sources, wires, parts, object_receipts = {}, {}, [], {}
    for rel in (*COMPONENTS, legacy.EMITTER, EMITTER):
        _, wire, _, _, captured = checked_source(HIA_ROOT / rel)
        sources[rel] = {p.relative_to(HIA_ROOT).as_posix(): sha256(raw) for p, raw in captured}
        wires[rel] = wire
    explicit_object = {"src/bench/main_cli.hepta": "cli", "src/bench/report.hepta": "report",
                       "src/bench/main_diagnostics.hepta": "diagnostics",
                       "src/bench/launcher_env.hepta": "launcher_env"}
    for rel in COMPONENTS:
        if rel in explicit_object:
            # The fixed-core flat profile refuses these CFGs. The self-host
            # object profile is selected explicitly; there is no host fallback.
            name = explicit_object[rel]
            obj = output / f"{name}.o"
            receipt, _ = build_native(HIA_ROOT / rel, obj, byte_exports=("f0",), kind="object",
                backend="selfhost", compiler=os.environ["HIA_NATIVE_COMPILER"],
                compiler_sha256=os.environ["HIA_NATIVE_COMPILER_SHA256"])
            object_receipts[name] = receipt
            record = output / f"{name}.canonical-input.hepta"
            value = checked_source(HIA_ROOT / rel)[0].as_dict()
            value["module"] = "selfhost_elf"
            from hepta.hia_agent_assembly import render_assembly
            wire = render_assembly(value).encode()
            if sha256(wire) != receipt["compiler_wire_sha256"]:
                raise ValueError("Exact Bench object compiler request changed: " + name)
            record.write_bytes(wire)
            raw = exact_native_text(obj.read_bytes())
        else:
            raw = pinned.stage(pinned.compiler, wires[rel], "compile-" + Path(rel).stem)
        if not raw:
            raise ValueError("Empty native Bench component")
        parts.append(raw)
    catalog_raw = (HIA_ROOT / DIAGNOSTIC_SOURCE).read_bytes()
    catalog = diagnostics_catalog(catalog_raw)
    sources[DIAGNOSTIC_SOURCE] = {DIAGNOSTIC_SOURCE: sha256(catalog_raw)}
    addresses = []
    position = BASE + PREFIX + 8 * (len(parts) + 4)
    for raw in parts:
        addresses.append(position)
        position += len(raw)
    payload = struct.pack("<13Q", *addresses[:6], position + len(catalog) if anchor else 0, len(anchor),
                          *addresses[6:8], position, len(catalog), addresses[8]) + b"".join(parts) + catalog
    if anchor:
        payload += anchor + b"\0"
    logical_payload = payload
    payload = encode_payload(logical_payload)
    # The larger machine prefix selects the pinned object profile explicitly.
    # A disposable host process transports bytes to the emitted HIA emitter;
    # the packed Bench executable has no loader or host runtime.
    emitter_path = output / "emitter.so"
    emitter_receipt, emitter_canonical = build_native(HIA_ROOT / EMITTER, emitter_path,
        byte_exports=("f0",), kind="shared", backend="selfhost",
        compiler=os.environ["HIA_NATIVE_COMPILER"],
        compiler_sha256=os.environ["HIA_NATIVE_COMPILER_SHA256"])
    emitter_case = output / "emit-bench-main"
    emitter_case.mkdir(mode=0o700)
    (emitter_case / "stdin.raw").write_bytes(payload)
    from hepta.hia_agent_assembly import render_assembly
    emitter_wire = emitter_canonical.copy()
    emitter_wire["module"] = "selfhost_elf"
    rendered = render_assembly(emitter_wire).encode()
    if sha256(rendered) != emitter_receipt["compiler_wire_sha256"]:
        raise ValueError("Emitter compiled request differs")
    (emitter_case / "compiler-input.hepta").write_bytes(rendered)
    runner = """import ctypes as c, sys
library = c.CDLL(sys.argv[1])
entry = library.f0
entry.argtypes = [c.c_void_p,c.c_size_t] * 3
entry.restype = c.c_uint32
source = sys.stdin.buffer.read()
raw = c.create_string_buffer(source)
out = c.create_string_buffer(1 << 20)
scratch = c.create_string_buffer(1)
n = entry(raw,len(source),out,len(out),scratch,len(scratch))
if not 0 < n <= len(out): raise SystemExit(2)
sys.stdout.buffer.write(out.raw[:n])
"""
    result = subprocess.run([sys.executable,"-B","-c",runner,str(emitter_path)],
        input=payload, capture_output=True, env={"PATH": ""}, timeout=30)
    (emitter_case / "stdout.raw").write_bytes(result.stdout)
    (emitter_case / "stderr.raw").write_bytes(result.stderr)
    (emitter_case / "receipt.json").write_text(json.dumps({
        "exit": result.returncode, "payload_sha256": sha256(payload),
        "output_sha256": sha256(result.stdout), "stderr_sha256": sha256(result.stderr),
        "emitter_sha256": sha256(emitter_path.read_bytes())}, indent=2) + "\n")
    if (result.returncode or result.stderr
            or sha256(emitter_path.read_bytes()) != emitter_receipt["artifact_sha256"]):
        raise ValueError("The pinned HIA emitter refused or changed")
    image = result.stdout
    elf = inspect_executable(image)
    if image[PREFIX:] != logical_payload or sha256(image[176:PREFIX]) != ADAPTER_SHA256:
        raise ValueError("Unexpected machine adapter or component output")
    for captured in sources.values():
        for relative, identity in captured.items():
            if sha256((HIA_ROOT / relative).read_bytes()) != identity:
                raise ValueError("Native Bench source changed during construction")
    pinned.check_pin()
    report = {"diagnostics_catalog": {"sha256": sha256(catalog), "bytes": len(catalog)},
              "schema": "trnm.hia.bench-packed-main.build.v1",
              "status": "BUILD_PASS", "compiler_sha256": sha256(pinned.compiler),
              "toolchain_revision": pinned.lock["revision"], "source_inputs": sources,
              "native_elf": {**elf, "sha256": sha256(image), "bytes": len(image)},
              "adapter_sha256": ADAPTER_SHA256, "adapter_bytes": PREFIX - 176,
              "argument_object": object_receipts["cli"], "report_object": object_receipts["report"],
              "diagnostics_object": object_receipts["diagnostics"],
              "launcher_environment_object": object_receipts["launcher_env"],
              "emitter_object": emitter_receipt,
              "contained_parts": [{"source": rel, "entry_address": addr, "sha256": sha256(raw),
                                   "bytes": len(raw)}
                                  for rel, addr, raw in zip(COMPONENTS, addresses, parts, strict=True)],
              "stages": pinned.stages, "whole_bench_native_qualified": False,
              "production_entrypoint_activated": False,
              "runtime_rust_or_python_fallback": False,
              "compiled_profile_root": anchor.decode("utf-8") if anchor else None}
    if capture_inputs(producer_sources) != producer_sources:
        raise ValueError("Packed producer source changed during construction")
    report["packed_construction"] = {
        "schema": "trnm.hia.bench-zero-escape-frame.v1", "magic": MAGIC.decode(),
        "frame": byte_identity(payload), "logical_payload": byte_identity(logical_payload),
        "input_limit": FRAME_LIMIT, "decoded_limit": DECODED_LIMIT,
        "output_limit": IMAGE_LIMIT, "decoder_runs_only_during_construction": True,
        "runtime_machine_bytes_reencoded": False, "legacy_guard_unchanged": True,
        "source_inputs": producer_sources,
    }
    (output / "build.json").write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    return image, report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args();_,report=build(args.output)
    print(json.dumps({"status":report["status"],"native_elf":report["native_elf"],
                      "packed_construction":report["packed_construction"]},sort_keys=True))


if __name__=="__main__":
    main()
