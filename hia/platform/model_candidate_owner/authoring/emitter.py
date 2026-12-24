"""Author one fixed four-image adapter; the builder executes its HIA emitter."""
from __future__ import annotations
import json
import re
import struct
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source


def original_literal(source: bytes) -> bytes:
    out = bytearray(1560)
    written = set()
    for body in re.findall(r'(?ms)^fn el_chunk_\d+\([^\n]+\n(.*?)^end', source.decode()):
        values = {}
        for line in body.splitlines():
            match = re.fullmatch(r'  (v\d+):u64 = const\(\) (.*)', line)
            if match:
                values[match[1]] = json.loads(match[2])['value']
            match = re.fullmatch(r'  v\d+:u64 = call\(v0,(v\d+),(v\d+),(v\d+)\) \{"function":"el_put"\}', line)
            if match:
                at, value, width = (values[v] for v in match.groups())
                if width != 8 or not 0 <= at <= len(out)-width or written.intersection(range(at, at+width)):
                    raise ValueError('Original adapter literal extent/overlap differs')
                out[at:at+width] = value.to_bytes(width, 'little')
                written.update(range(at, at+width))
    if written != set(range(1560)):
        raise ValueError('Original adapter literal coverage differs')
    return bytes(out)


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
        self.fixups.append((at, target))

    def address(self, image):
        self.rel('48 8d 05', 4096)
        for at in (1552, 1560, 1568)[:image]:
            self.rel('48 03 05', at)

    def finish(self):
        for at, target in self.fixups:
            dest = self.labels[target] if isinstance(target, str) else target
            struct.pack_into('<i', self.data, at, dest-(self.origin+at+4))
        return bytes(self.data)


def generate(original_source: bytes) -> tuple[bytes, bytes]:
    old = original_literal(original_source)
    main = Stub(1600)
    for phase in (2, 3, 4):
        main.emit('49 83 78 70 ' + format(phase, '02x'))
        main.rel('0f 84', 'model')
    main.emit('48 83 fe 08')
    main.rel('0f 82', 'owner')
    for magic in (b'MSP00001', b'MCP00001'):
        main.emit('48 b8'); main.data.extend(magic)
        main.emit('48 39 07'); main.rel('0f 84', 'model')
    main.label('owner'); main.address(0); main.emit('ff e0')
    main.label('model'); main.address(2); main.emit('ff e0')

    kernel = Stub(1800)
    kernel.emit('4c 8b 55 28')
    for phase in (2, 3, 4):
        kernel.emit('49 83 7a 70 ' + format(phase, '02x'))
        kernel.rel('0f 84', 'model')
    kernel.address(1); kernel.emit('ff e0')
    kernel.label('model')
    kernel.emit('49 8b 92 00 01 00 00 4c 01 d2 49 8b 8a 08 01 00 00')
    kernel.address(3); kernel.emit('ff e0')

    literal = bytearray(4096); literal[:1560] = old
    if old[0x2ea:0x2f1] != bytes.fromhex('488d0527030000'):
        raise ValueError('Original owner call site differs')
    if old[0x3b8:0x3c6] != bytes.fromhex('4c8d15590200004c03154a020000'):
        raise ValueError('Original root call site differs')
    literal[0x2ea:0x2f1] = bytes.fromhex('488d05') + struct.pack('<i', 1600-0x2f1)
    literal[0x3b8:0x3bf] = bytes.fromhex('4c8d15') + struct.pack('<i', 1800-0x3bf)
    literal[0x3bf:0x3c6] = b'\x90'*7
    for stub, maximum in ((main, 1800), (kernel, 4096)):
        raw = stub.finish()
        if stub.origin + len(raw) > maximum:
            raise ValueError('Adapter stubs overlap')
        literal[stub.origin:stub.origin+len(raw)] = raw
    source = '''def f0(wire: readbuf, out: mutbuf, scratch: mutbuf) -> u32:
    if length(wire) < 32:
        return 4294967294
    if length(wire) > 1048576:
        return 4294967294
    owner = me_read(wire, 0)
    root = me_read(wire, 8)
    controller = me_read(wire, 16)
    kernel = me_read(wire, 24)
    if owner == 0:
        return 4294967294
    if root == 0:
        return 4294967294
    if controller == 0:
        return 4294967294
    if kernel == 0:
        return 4294967294
    if owner > length(wire):
        return 4294967294
    if root > length(wire):
        return 4294967294
    if controller > length(wire):
        return 4294967294
    if kernel > length(wire):
        return 4294967294
    total = owner + root + controller + kernel
    if total != length(wire) - 32:
        return 4294967294
    total = total + 4096
    if total > 1048576:
        return 4294967294
    if total > length(out):
        return 4294967294
'''
    for index in range(8):
        source += f'    me_chunk_{index}(out)\n'
    source += '''    me_put(out, 96, total)
    me_put(out, 104, total)
    me_put(out, 1552, owner)
    me_put(out, 1560, root)
    me_put(out, 1568, controller)
    me_put(out, 1576, kernel)
    i = 32
    while i < length(wire):
        store_byte(out, i + 4064, byte(wire, i))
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
        for at in range(index*512, (index+1)*512, 8):
            source += f'    me_put(out, {at}, {int.from_bytes(literal[at:at+8], "little")})\n'
        source += '    return 0\n'
    return compile_source(source, {}, 'selfhost_exec').encode(), bytes(literal)
