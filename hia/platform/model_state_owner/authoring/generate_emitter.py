"""Author the new fixed adapter literals and their actual HIA emitter.

The native product builder consumes the resulting .hepta, never this assembler.
Only two original call targets are changed. Independent native construction must
re-emit the old adapter and verify every unchanged byte before admitting this one.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
from structured_ssa import compile_source
from hepta.hia_agent_assembly import assemble_program

WORK = Path(sys.argv[2]).resolve()
ROOT = Path(sys.argv[1]).resolve()
old = (WORK/'original-adapter.literal').read_bytes()
if len(old) != 1560:
    raise ValueError('Original literal extent differs')


class Stub:
    def __init__(self, origin):
        self.origin, self.data, self.labels, self.fixups = origin, bytearray(), {}, []
    def emit(self, raw):
        self.data.extend(bytes.fromhex(raw))
    def label(self, name):
        if name in self.labels:
            raise ValueError('Duplicate adapter label')
        self.labels[name] = self.origin + len(self.data)
    def rel(self, opcode, target):
        self.emit(opcode)
        at = len(self.data)
        self.data.extend(bytes(4))
        self.fixups.append((at,target))
    def address(self, image):
        self.rel('48 8d 05',4096)
        for at in (1552,1560,1568,1576)[:image]:
            self.rel('48 03 05',at)
    def finish(self):
        for at, target in self.fixups:
            dest = self.labels[target] if isinstance(target,str) else target
            struct.pack_into('<i',self.data,at,dest-(self.origin+at+4))
        return bytes(self.data)


main = Stub(1600)
main.emit('49 83 78 70 02')
main.rel('0f 84','model')
main.emit('49 83 78 70 03')
main.rel('0f 84','model')
main.emit('49 83 78 70 04')
main.rel('0f 84','model')
main.emit('48 83 fe 08')
main.rel('0f 82','owner')
main.emit('48 b8')
main.data.extend(b'MSP00001')
main.emit('48 39 07')
main.rel('0f 84','model')
main.label('owner')
main.address(0)
main.emit('ff e0')
main.label('model')
main.address(2)
main.emit('ff e0')

kernel = Stub(1800)
kernel.emit('4c 8b 55 28 49 83 7a 70 02')
kernel.rel('0f 84','model')
kernel.emit('49 83 7a 70 03')
kernel.rel('0f 84','model')
kernel.emit('49 83 7a 70 04')
kernel.rel('0f 84','model')
kernel.address(1)
kernel.emit('ff e0')
kernel.label('model')
kernel.emit('49 8b 92 00 01 00 00 4c 01 d2 49 8b 8a 08 01 00 00')
kernel.address(3)
kernel.emit('49 83 7a 70 03')
kernel.rel('0f 85','invoke')
kernel.rel('48 03 05',1576)
kernel.label('invoke')
kernel.emit('ff e0')

literal = bytearray(4096)
literal[:len(old)] = old
if old[0x2ea:0x2f1] != bytes.fromhex('488d0527030000'):
    raise ValueError('Original owner call site changed')
if old[0x3b8:0x3c6] != bytes.fromhex('4c8d15590200004c03154a020000'):
    raise ValueError('Original root call site changed')
literal[0x2ea:0x2f1] = bytes.fromhex('488d05') + struct.pack('<i',1600-0x2f1)
literal[0x3b8:0x3bf] = bytes.fromhex('4c8d15') + struct.pack('<i',1800-0x3bf)
literal[0x3bf:0x3c6] = b'\x90'*7
for stub, maximum in ((main,1800),(kernel,4096)):
    raw = stub.finish()
    if stub.origin + len(raw) > maximum:
        raise ValueError('Adapter stub overlaps another region')
    literal[stub.origin:stub.origin+len(raw)] = raw
(WORK/'new-adapter.literal').write_bytes(literal)

source = '''
def f0(wire: readbuf, out: mutbuf, scratch: mutbuf) -> u32:
    if length(wire) < 40:
        return 4294967294
    if length(wire) > 1048576:
        return 4294967294
    owner = me_read(wire, 0)
    root = me_read(wire, 8)
    controller = me_read(wire, 16)
    loader = me_read(wire, 24)
    binding = me_read(wire, 32)
    if owner == 0:
        return 4294967294
    if root == 0:
        return 4294967294
    if controller == 0:
        return 4294967294
    if loader == 0:
        return 4294967294
    if binding == 0:
        return 4294967294
    if owner > length(wire):
        return 4294967294
    if root > length(wire):
        return 4294967294
    if controller > length(wire):
        return 4294967294
    if loader > length(wire):
        return 4294967294
    if binding > length(wire):
        return 4294967294
    total = owner + root + controller + loader + binding
    if total != length(wire) - 40:
        return 4294967294
    total = total + 4096
    if total > 1048576:
        return 4294967294
    if total > length(out):
        return 4294967294
'''
for index in range(8):
    source += f'    me_chunk_{index}(out)\n'
source += '''
    me_put(out, 96, total)
    me_put(out, 104, total)
    me_put(out, 1552, owner)
    me_put(out, 1560, root)
    me_put(out, 1568, controller)
    me_put(out, 1576, loader)
    me_put(out, 1584, binding)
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
    source += f'\ndef me_chunk_{index}(out: mutbuf) -> u64:\n'
    for at in range(index*512,(index+1)*512,8):
        value = int.from_bytes(literal[at:at+8],'little')
        source += f'    me_put(out, {at}, {value})\n'
    source += '    return 0\n'
raw = compile_source(source, {}, 'selfhost_exec').encode()
assemble_program(raw)
(WORK/'emitter.hepta').write_bytes(raw)
(WORK/'emitter.expanded.py').write_text(source)
report = {'status':'CORE_ADMITTED','new_implementation':True,
          'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),
          'literal_sha256':hashlib.sha256(literal).hexdigest(),
          'main_stub_bytes':len(main.data),'kernel_stub_bytes':len(kernel.data),
          'actual_native_emitter_executed':False}
(WORK/'emitter-core.json').write_text(json.dumps(report,sort_keys=True,indent=2)+'\n')
print(json.dumps(report,sort_keys=True))
