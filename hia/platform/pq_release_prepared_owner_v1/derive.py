"""Derive a fresh prepared-cache owner namespace from frozen native owners.

The owner emitters contain platform ISA, not a claim that the lifetime bridge
is a pure HIA implementation. All key preparation and signature equations are
the real, separately compiled HIA programs.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ANCHOR = "d7624f818394c5d365f5d610dbd125396aa3cf7d"


def identity(raw):
    return {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def replace_once(raw, before, after):
    if raw.count(before) != 1:
        raise ValueError("Frozen source edit is not unique: " + before[:80])
    return raw.replace(before, after, 1)


def initial_map(raw):
    raw = replace_once(raw, ".set MAGIC,0x31524e574f4c5250",
                       ".set MAGIC,0x3130494e49353650")
    raw = replace_once(raw, ".set MAP_BYTES,3328", ".set MAP_BYTES,3968\n"
                       ".set MAP_GENERATION,3296\n.set MAP_TAG,3304\n"
                       ".set MAP_CACHE,3328\n.set PREPARED_TAG,0x313050414d353650")
    raw = replace_once(raw,
        " mov qword ptr [rax],1\n mov qword ptr [r12+24],0",
        " mov qword ptr [rax],1\n mov rbx,[r12]\n mov rcx,[rbx+HEADER+40]\n"
        " mov [rax+MAP_GENERATION],rcx\n movabs rcx,PREPARED_TAG\n"
        " mov [rax+MAP_TAG],rcx\n mov qword ptr [r12+24],0")
    raw = replace_once(raw,
        " cmp rax,3\n jne validate_root_invalid_key\n mov r13,[r12+16]\n"
        " mov rcx,[r13+8]\n mov rax,[r12+80]",
        " cmp rax,3\n jne validate_root_invalid_key\n"
        " mov rsi,[r12+16]\n mov rdi,[r12+80]\n mov rdx,[rsi+8]\n"
        " mov rcx,[rsi+MAP_GENERATION]\n call trnm_prepared_cache_new\n"
        " test rax,rax\n jnz validate_root_failure\n"
        " mov r13,[r12+16]\n mov rcx,[r13+8]\n"
        " mov [r13+MAP_CACHE+rcx*8],rdx\n mov rax,[r12+80]")
    raw = replace_once(raw,
        " jae map_release_free\n mov rdi,[rbx+16+rbp*8]",
        " jae map_release_free\n mov rdi,[rbx+MAP_CACHE+rbp*8]\n"
        " call trnm_prepared_cache_drop\n mov rdi,[rbx+16+rbp*8]")
    return raw


def transition(raw):
    raw = replace_once(raw, ".set T_MAGIC,0x31534e4152545150",
                       ".set T_MAGIC,0x31304e5254353650")
    start, end = raw.index("t_accept_verify:\n"), raw.index("t_accept_propose:\n")
    raw = raw[:start] + """t_accept_verify:
 mov rcx,[r12+440]
 cmp rcx,[r12+24]
 jae t_accept_propose
 mov rsi,[r12+280+rcx*8]
 imul rax,rcx,48
 add rax,[r12+16]
 mov r8,[rax+32]
 mov r9d,3309
 mov rdi,[r12+424]
 lea rdx,[r12+64]
 mov ecx,MESSAGE_BYTES
 call trnm_prepared_map_verify
 cmp rax,1
 je t_accept_signature
 test rax,rax
 jnz t_accept_abi_from_rax
 inc qword ptr [r12+440]
 jmp t_accept_verify
""" + raw[end:]
    return raw


def rotation(raw):
    raw = initial_map(raw)
    raw = replace_once(raw, ".set R_MAGIC,0x31544f5252515150",
                       ".set R_MAGIC,0x3130544f52353650")
    start, end = raw.index("r_verify:\n"), raw.index("/* Atomic root transition.")
    raw = raw[:start] + """r_verify:
 ENTER 72
 mov [r12],rdi
 mov [r12+8],rsi
 mov [r12+16],rdx
 mov [r12+24],rcx
 mov [r12+56],r8
 mov qword ptr [r12+32],0
r_verify_next:
 mov rbx,[r12+32]
 cmp rbx,[r12+16]
 jae r_verify_success
 mov rax,[r12+24]
 mov rsi,[rax+rbx*8]
 mov rdi,[r12+56]
 mov rdx,[r12]
 mov ecx,ROOT_MESSAGE_BYTES
 imul rax,rbx,48
 add rax,[r12+8]
 mov r8,[rax+32]
 mov r9d,3309
 call trnm_prepared_map_verify
 cmp rax,1
 je r_verify_rejected
 test rax,rax
 jnz r_verify_done
 inc qword ptr [r12+32]
 jmp r_verify_next
r_verify_rejected:
 mov eax,22
r_verify_done:
 LEAVE 72
r_verify_success:
 xor eax,eax
 LEAVE 72

""" + raw[end:]
    raw = replace_once(raw, " lea rcx,[r12+400]\n call r_verify",
                       " lea rcx,[r12+400]\n mov r8,[r12+112]\n call r_verify")
    return replace_once(raw, " lea rcx,[r12+528]\n call r_verify",
                        " lea rcx,[r12+528]\n mov r8,[r12+64]\n call r_verify")


SELECTOR_ENTRY = '''hia-asm.v1 hepta.hia.program.v8 trnm_prepared_owner_selection_v1
fn f0(input:readbuf,output:mutbuf,work:mutbuf) -> (u32) effects(read,write,trap) entry(entry)
block entry(input:readbuf,output:mutbuf,work:mutbuf)
  available:usize = buffer.len(output)
  needed:usize = const() {"value":128}
  fits:bool = compare.ge(available,needed)
  branch fits run(input,output,work) short()
block run(ri:readbuf,ro:mutbuf,rw:mutbuf)
  scoped:bool = const() {"value":false}
  run_code:u32 = call(ri,rw,scoped) {"function":"prepared_select_run"}
  zero:u32 = const() {"value":0}
  okay:bool = compare.eq(run_code,zero)
  branch okay copy_begin(ri,ro,rw) refused(run_code)
block copy_begin(ci:readbuf,co:mutbuf,cw:mutbuf)
  start:usize = const() {"value":0}
  width:usize = const() {"value":128}
  zero_byte:u8 = const() {"value":0}
  _ = buffer.fill_range(co,start,width,zero_byte)
  at:usize = const() {"value":2}
  count:u64 = call(ci,at) {"function":"rb_le16"}
  eight:u64 = const() {"value":8}
  limit64:u64 = int.mul.wrap(count,eight)
  limit:usize = int.cast(limit64) {"mode":"wrap"}
  borrow:readbuf = borrow.read(cw)
  jump copying(co,cw,borrow,start,limit)
block copying(oo:mutbuf,ww:mutbuf,rr:readbuf,index:usize,loop_limit:usize)
  more:bool = compare.lt(index,loop_limit)
  branch more item(oo,ww,rr,index,loop_limit) finish(ww,rr)
block item(io:mutbuf,iw:mutbuf,ir:readbuf,ii:usize,il:usize)
  base:usize = const() {"value":32768}
  source:usize = int.add.wrap(base,ii)
  byte:u8 = buffer.load(ir,source)
  _ = buffer.store(io,ii,byte)
  one:usize = const() {"value":1}
  next:usize = int.add.wrap(ii,one)
  jump copying(io,iw,ir,next,il)
block finish(fw:mutbuf,fr:readbuf)
  _ = loan.end(fr)
  begin:usize = const() {"value":0}
  extent:usize = const() {"value":32896}
  final_byte:u8 = const() {"value":0}
  _ = buffer.fill_range(fw,begin,extent,final_byte)
  success:u32 = const() {"value":0}
  ret(success)
block refused(refused_code:u32)
  ret(refused_code)
block short()
  short_code:u32 = const() {"value":102}
  ret(short_code)
end
'''


def selection(composed):
    functions = {m.group(1): m.group(0) for m in re.finditer(
        r"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)", composed)}
    run = replace_once(functions["rq_run"], "fn rq_run(", "fn prepared_select_run(")
    run = replace_once(run,
        '  branch admitted math(bi,bw,bs,bb) clear(bw,preflight)\n'
        'block math(mi:readbuf,mw:mutbuf,ms:u64,mb:u64)\n'
        '  proof:u32 = call(mi,mw,ms,mb) {"function":"rq_verify"}\n'
        '  jump clear(mw,proof)\n',
        '  branch admitted selected(preflight) clear(bw,preflight)\n'
        'block selected(code:u32)\n  ret(code)\n')
    functions["prepared_select_run"] = run
    chosen = {}

    def visit(body):
        for name in re.findall(r'"function":"([A-Za-z_][A-Za-z_0-9]*)"', body):
            if name in chosen:
                continue
            chosen[name] = functions[name]
            visit(functions[name])

    visit(SELECTOR_ENTRY)
    if {"rq_verify", "md_verify", "rq_run"} & chosen.keys():
        raise ValueError("Selection is a distinct preflight phase, never a verifier substitute")
    return (SELECTOR_ENTRY + "\n" + "\n".join(chosen.values())).encode()


def emitter(assembly, tag, name):
    from hia.platform.model_state_owner.authoring.structured_ssa import compile_source
    with tempfile.TemporaryDirectory(prefix="pq-prepared-author-") as tmp:
        source, target = Path(tmp, "owner.S"), Path(tmp, "owner.o")
        source.write_bytes(assembly)
        result = subprocess.run(["/usr/bin/as", "--64", str(source), "-o", str(target)],
                                capture_output=True, timeout=30)
        if result.returncode or result.stdout or result.stderr:
            raise ValueError("Owner assembler failed: " + repr(result.stderr))
        raw = target.read_bytes()
    if len(raw) % 8:
        raise ValueError("Owner relocation object is not ELF64 aligned")
    words = [(8 + at, int.from_bytes(raw[at:at + 8], "little"))
             for at in range(0, len(raw), 8) if any(raw[at:at + 8])]
    groups = [words[at:at + 96] for at in range(0, len(words), 96)]
    lines = ["def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:",
             "    if length(r) != 8:", "        return 100",
             "    if tu_read(r) != " + str(int.from_bytes(tag, "little")) + ":",
             "        return 100", "    if length(o) < " + str(len(raw) + 8) + ":",
             "        return 101", "    fill(o, 0, " + str(len(raw) + 8) + ", 0)",
             "    tu_put(o, 0, " + str(len(raw)) + ")"]
    lines += ["    tu_chunk_" + str(i) + "(o)" for i in range(len(groups))]
    lines += ["    return 0", ""]
    for i, rows in enumerate(groups):
        lines += ["def tu_chunk_" + str(i) + "(o: mutbuf) -> u64:"]
        lines += ["    tu_put(o, " + str(at) + ", " + str(value) + ")" for at, value in rows]
        lines += ["    return 0", ""]
    lines += ["def tu_read(r: readbuf) -> u64:", "    index = 0", "    value = 0",
              "    while index < 8:", "        value = value | (byte(r, index) << (index * 8))",
              "        index = index + 1", "    return value", "",
              "def tu_put(o: mutbuf, at: u64, value: u64) -> u64:", "    index = 0",
              "    while index < 8:", "        store_byte(o, at + index, value >> (index * 8))",
              "        index = index + 1", "    return 0", ""]
    source = compile_source("\n".join(lines), {}, program="trnm_prepared_" + name + "_emitter_v1").encode()
    return source, raw


def generate():
    sys.path.insert(0, str(ROOT))
    from hia.tools.toolchain import pinned_toolchain, compose_source
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program
    inputs = {}

    def original(path):
        source = ROOT / path
        raw = source.read_bytes()
        frozen = subprocess.run(["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":" + path],
                                capture_output=True, check=True, timeout=30).stdout
        if raw != frozen:
            raise ValueError("Frozen derivation input differs: " + path)
        inputs[path] = identity(raw)
        return raw

    sources, objects = {}, {}
    for kind, path, transform, tag in (
        ("initial", "pq_release_owner", initial_map, b"P65INI01"),
        ("transition", "pq_release_transition", transition, b"P65TRN01"),
        ("rotation", "pq_release_rotation", rotation, b"P65ROT01"),
    ):
        assembly = transform(original("hia/platform/" + path + "/owner_linux_x64.S").decode()).encode()
        sources[kind + "_owner.S"] = assembly
        sources[kind + "_emitter.hepta"], objects[kind] = emitter(assembly, tag, kind)
    bridge = original("hia/platform/pq_release_bundle_v1/owner_bridge.c").decode()
    bridge = replace_once(bridge, '#include "pq_release_bundle_v1.h"', '#include "prepared_owner.h"')
    bridge = replace_once(bridge, "extern PRIVATE hia_unit trnm_bundle_v1_quorum;",
        "extern PRIVATE uint64_t trnm_prepared_callback_verify(const void *, const uint8_t *,\n"
        "                                                        uint64_t, uint8_t *, uint64_t);")
    bridge = replace_once(bridge,
        "code = trnm_bundle_v1_quorum(quorum, quorum_size, w->digest, 0, scratch, scratch_size);",
        "code = trnm_prepared_callback_verify(pointer_at(initial, 40), quorum, quorum_size,\n"
        "                                         scratch, scratch_size);")
    sources["bundle_bridge.c"] = bridge.encode()
    composed, dependencies = compose_source(ROOT / "hia/src/release_bundle/pq_bundle_callback_quorum.hepta")
    graph_path = ROOT / "hia/components.json"
    frozen_graph = json.loads(subprocess.run(
        ["git", "-C", str(ROOT), "cat-file", "blob", ANCHOR + ":hia/components.json"],
        capture_output=True, check=True, timeout=30).stdout)
    current_graph = json.loads(graph_path.read_bytes())
    declarations = {}
    for path, raw in dependencies:
        if path == graph_path:
            continue
        if original(path.relative_to(ROOT).as_posix()) != raw:
            raise ValueError("Composed source changed")
        name = path.relative_to(ROOT / "hia").as_posix()
        declarations[name] = frozen_graph["includes"].get(name, [])
        if current_graph["includes"].get(name, []) != declarations[name]:
            raise ValueError("Used frozen include declaration changed: " + name)
    sources["bundle_selection.hepta"] = selection(composed.decode())
    for name, raw in sources.items():
        if name.endswith(".hepta"):
            assemble_program(raw)
    binding = {"schema": "trnm.pq-prepared-owner-source-binding.v1", "anchor": ANCHOR,
        "inputs": inputs, "outputs": {name: identity(raw) for name, raw in sorted(sources.items())},
        "component_declarations": declarations,
        "objects": {name: identity(raw) for name, raw in sorted(objects.items())},
        "map_bytes": 3968, "cache_bytes": 36992, "cache_slot_capacity": 80,
        "generation_offset": 3296, "cache_pointer_offset": 3328,
        "private_lifetime_language": "C17-and-platform-ISA", "pure_hia_owner": False}
    return sources, binding


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    sources, binding = generate()
    sources["source-binding.json"] = (json.dumps(binding, indent=2, sort_keys=True) + "\n").encode()
    for name, raw in sources.items():
        target = HERE / name
        if args.check:
            if target.read_bytes() != raw:
                raise ValueError("Generated source differs: " + name)
        else:
            target.write_bytes(raw)
    print(json.dumps({"status": "SOURCE_DERIVATION_CHECKED", "sources": len(sources),
                      "objects": binding["objects"]}, sort_keys=True))


if __name__ == "__main__":
    main()
