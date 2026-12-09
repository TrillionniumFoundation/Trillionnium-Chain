"""Four native code images and one exact immutable policy table in the same ELF."""
from __future__ import annotations
import struct
from hia.platform.model_candidate_owner.authoring.emitter import Stub,generate as candidate_emitter
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source

class DataStub(Stub):
    def address(self,image):
        self.rel('48 8d 05',4096)
        for at in (1552,1560,1568,1576)[:image]:self.rel('48 03 05',at)

def generate(original_source:bytes,table_size:int)->tuple[bytes,bytes,dict]:
    if not 0<table_size<=20000:raise ValueError('Immutable compressed policy span differs')
    _,old=candidate_emitter(original_source)
    kernel=DataStub(1800)
    kernel.emit('4c 8b 55 28')
    for phase in (2,3,4):
        kernel.emit('49 83 7a 70 '+format(phase,'02x'));kernel.rel('0f 84','model')
    kernel.address(1);kernel.emit('ff e0')
    kernel.label('model')
    # The old private phases retain their original scratch and bytes. Only the
    # new same-owner continuation word selects this fixed immutable-table copy.
    kernel.emit('49 83 ba 00 02 00 00 00');kernel.rel('0f 84','dispatch')
    kernel.emit('49 81 f9 00 00 02 00');kernel.rel('0f 82','refuse')
    kernel.rel('48 8b 05',1584)
    kernel.emit('48 3d');kernel.data.extend(struct.pack('<I',table_size))
    kernel.rel('0f 85','refuse')
    kernel.emit('57 56 51')
    kernel.address(4)
    kernel.emit('48 89 c6 49 8d b8 00 10 00 00 b9')
    kernel.data.extend(struct.pack('<I',table_size))
    kernel.emit('f3 a4 59 5e 5f')
    kernel.label('dispatch')
    kernel.emit('49 8b 92 00 01 00 00 4c 01 d2 49 8b 8a 08 01 00 00')
    kernel.address(3);kernel.emit('ff e0')
    kernel.label('refuse');kernel.emit('b8 06 00 00 00 c3')
    stub=kernel.finish()
    if 1800+len(stub)>4096:raise ValueError('Fixed data copy overlaps native images')
    literal=bytearray(old);literal[1800:]=bytes(4096-1800);literal[1800:1800+len(stub)]=stub
    source='''def f0(wire: readbuf, out: mutbuf, scratch: mutbuf) -> u32:
    if length(wire) < 40:
        return 4294967294
    if length(wire) > 1048576:
        return 4294967294
    owner = me_read(wire, 0)
    root = me_read(wire, 8)
    controller = me_read(wire, 16)
    kernel = me_read(wire, 24)
    table = me_read(wire, 32)
'''
    source+=f'    if table != {table_size}:\n        return 4294967294\n'
    for name in ('owner','root','controller','kernel','table'):
        source+=f'    if {name} == 0:\n        return 4294967294\n    if {name} > length(wire):\n        return 4294967294\n'
    source+='''    total = owner + root + controller + kernel + table
    if total != length(wire) - 40:
        return 4294967294
    total = total + 4096
    if total > 1048576:
        return 4294967294
    if total > length(out):
        return 4294967294
'''
    for index in range(8):source+=f'    me_chunk_{index}(out)\n'
    source+='''    me_put(out, 96, total)
    me_put(out, 104, total)
    me_put(out, 1552, owner)
    me_put(out, 1560, root)
    me_put(out, 1568, controller)
    me_put(out, 1576, kernel)
    me_put(out, 1584, table)
    i = 40
    while i < length(wire):
        store_byte(out, i + 4056, byte(wire, i))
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
'''
    for index in range(8):
        source+=f'\ndef me_chunk_{index}(out: mutbuf) -> u64:\n'
        for at in range(index*512,(index+1)*512,8):
            source+=f'    me_put(out, {at}, {int.from_bytes(literal[at:at+8],"little")})\n'
        source+='    return 0\n'
    receipt={'adapter_bytes':4096,'code_images':4,'immutable_data_images':1,
      'data_size':table_size,'data_offset':'4096 + four exact native image sizes',
      'data_size_header_offset':1584,'continuation_header_offset':512,
      'copy_destination':4096,'copy_bytes':table_size,'minimum_private_scratch_bytes':131072,
      'kernel_dispatch_stub_offset':1800,'kernel_dispatch_stub_bytes':len(stub),
      'old_main_dispatch_unchanged':bytes(literal[1600:1800])==old[1600:1800],
      'original_syscall_body_unchanged':bytes(literal[:1560])==old[:1560],
      'runtime_host_policy_source':False,'original_elf_cap_bytes':1048576}
    return compile_source(source,{},'selfhost_exec').encode(),bytes(literal),receipt
