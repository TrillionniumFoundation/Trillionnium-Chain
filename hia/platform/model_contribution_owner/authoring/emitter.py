"""Fixed three-code-graph adapter with two source-bound immutable data spans."""
from __future__ import annotations
import struct
from hia.platform.model_candidate_owner.authoring.emitter import Stub,generate as original_emitter
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source

def generate(original_source:bytes,table_a:int,table_b:int,table_c:int):
    if table_c!=2648:raise ValueError('Exact private Value table extent differs')
    if not 0<table_a<=20000 or not 0<table_b<=20000:
        raise ValueError("Immutable table would overlap its decoded workspace")
    _,old=original_emitter(original_source)
    main=Stub(1600)
    for phase in (2,3,4):
        main.emit("49 83 78 70 "+format(phase,"02x"));main.rel("0f 84","model")
    main.emit("48 83 fe 08");main.rel("0f 82","owner")
    for magic in (b"MSP00001",b"MCP00001"):
        main.emit("48 b8");main.data.extend(magic)
        main.emit("48 39 07");main.rel("0f 84","model")
    main.label("owner");main.address(0);main.emit("ff e0")
    main.label("model")
    main.emit("49 81 f9 00 10 00 00");main.rel("0f 82","dispatch")
    main.rel("48 8b 05",1576);main.emit("48 3d");main.data.extend(struct.pack("<I",table_c))
    main.rel("0f 85","refuse")
    main.emit("57 56 51");main.address(3)
    main.emit("48 89 c6 49 8d b8 00 04 00 00 b9");main.data.extend(struct.pack("<I",table_c))
    main.emit("f3 a4 59 5e 5f")
    main.label("dispatch");main.address(2);main.emit("ff e0")
    main.label("refuse");main.emit("b8 06 00 00 00 c3")
    main_bytes=main.finish()
    if 1600+len(main_bytes)>2000:raise ValueError("Main copy overlaps kernel dispatch")
    kernel=Stub(2000)
    kernel.emit("4c 8b 55 28")
    for phase in (2,3,4):
        kernel.emit("49 83 7a 70 "+format(phase,"02x"));kernel.rel("0f 84","model")
    # The original root receives the reusable output allocation. Give its
    # private dispatcher exactly the 32-byte result span, only after checking
    # that the supplied allocation is large enough. No tail bytes are exposed.
    kernel.emit("48 83 f9 20");kernel.rel("0f 82","refuse")
    kernel.emit("b9 20 00 00 00")
    kernel.address(1);kernel.emit("ff e0")
    kernel.label("model")
    kernel.emit("49 83 ba 00 02 00 00 00");kernel.rel("0f 84","dispatch")
    kernel.emit("49 81 f9 00 00 02 00");kernel.rel("0f 82","refuse")
    for at,size in ((1576,table_c),(1584,table_a),(1592,table_b)):
        kernel.rel("48 8b 05",at);kernel.emit("48 3d");kernel.data.extend(struct.pack("<I",size))
        kernel.rel("0f 85","refuse")
    kernel.emit("57 56 51")
    kernel.address(3);kernel.rel("48 03 05",1576)
    kernel.emit("b9");kernel.data.extend(struct.pack("<I",table_a))
    for phase in (5,6):
        kernel.emit("49 83 ba 00 02 00 00 "+format(phase,"02x"));kernel.rel("0f 84","freeze")
    kernel.rel("e9","copy")
    kernel.label("freeze")
    kernel.emit("48 05");kernel.data.extend(struct.pack("<I",table_a))
    kernel.emit("b9");kernel.data.extend(struct.pack("<I",table_b))
    kernel.label("copy")
    kernel.emit("48 89 c6 49 8d b8 00 10 00 00 f3 a4 59 5e 5f")
    kernel.label("dispatch")
    kernel.emit("49 8b 92 00 01 00 00 4c 01 d2 49 8b 8a 08 01 00 00")
    kernel.address(1);kernel.emit("ff e0")
    kernel.label("refuse");kernel.emit("b8 06 00 00 00 c3")
    stub=kernel.finish()
    if 2000+len(stub)>4096:raise ValueError("Adapter overlaps first code image")
    literal=bytearray(old);literal[1600:]=bytes(4096-1600)
    literal[1600:1600+len(main_bytes)]=main_bytes
    literal[2000:2000+len(stub)]=stub
    literal[0x3b8:0x3bf]=bytes.fromhex("4c8d15")+struct.pack("<i",2000-0x3bf)
    source="""def f0(wire: readbuf, out: mutbuf, scratch: mutbuf) -> u32:
    if length(wire) < 48:
        return 4294967294
    if length(wire) > 1048576:
        return 4294967294
    owner = me_read(wire, 0)
    compute = me_read(wire, 8)
    controller = me_read(wire, 16)
    table_c = me_read(wire, 24)
    table_a = me_read(wire, 32)
    table_b = me_read(wire, 40)
"""
    source+=f"    if table_c != {table_c}:\n        return 4294967294\n"
    source+=f"    if table_a != {table_a}:\n        return 4294967294\n"
    source+=f"    if table_b != {table_b}:\n        return 4294967294\n"
    for name in ("owner","compute","controller","table_c","table_a","table_b"):
        source+=f"    if {name} == 0:\n        return 4294967294\n    if {name} > length(wire):\n        return 4294967294\n"
    source+="""    total = owner + compute + controller + table_c + table_a + table_b
    if total != length(wire) - 48:
        return 4294967294
    total = total + 4096
    if total > 1048576:
        return 4294967294
    if total > length(out):
        return 4294967294
"""
    for i in range(8):source+=f"    me_chunk_{i}(out)\n"
    source+="""    me_put(out, 96, total)
    me_put(out, 104, total)
    me_put(out, 1552, owner)
    me_put(out, 1560, compute)
    me_put(out, 1568, controller)
    me_put(out, 1576, table_c)
    me_put(out, 1584, table_a)
    me_put(out, 1592, table_b)
    i = 48
    while i < length(wire):
        store_byte(out, i + 4048, byte(wire, i))
        i = i + 1
    return total

def me_read(wire: readbuf, at: u64) -> u64:
    value = 0
    i = 0
    while i < 8:
        value = value | (byte(wire, at + i) << (i * 8))
        i = i + 1
    return value

def me_put(out: mutbuf, at: u64, value: u64) -> u64:
    i = 0
    while i < 8:
        store_byte(out, at + i, value >> (i * 8))
        i = i + 1
    return 0
"""
    for index in range(8):
        source+=f"\ndef me_chunk_{index}(out: mutbuf) -> u64:\n"
        for at in range(index*512,(index+1)*512,8):
            source+=f"    me_put(out, {at}, {int.from_bytes(literal[at:at+8],'little')})\n"
        source+="    return 0\n"
    return compile_source(source,{},"selfhost_exec").encode(),bytes(literal),{
        "code_images":3,"immutable_data_images":3,"adapter_bytes":4096,
        "data_sizes":[table_c,table_a,table_b],"data_headers":[1576,1584,1592],
        "value_template_header_range":[1024,3672],"main_copy_bytes":table_c,
        "private_continuation_word":512,"freeze_copy_phases":[5,6],"copy_destination":4096,
        "minimum_scratch_bytes":131072,"code_cap_bytes":1048576,
        "kernel_stub_bytes":len(stub),"main_stub_bytes":len(main_bytes),
        "kernel_stub_offset":2000,"root_call_site_change":[0x3b8,0x3bf],
        "root_output_span_bytes":32,"root_minimum_output_bytes":32,
        "original_syscall_body_except_root_call_unchanged":literal[:0x3b8]==old[:0x3b8] and literal[0x3bf:1560]==old[0x3bf:1560],
        "same_private_state_heap":True,"runtime_host_supplied_policy":False}
