"""Execute the actual sealed native HIA emitter, without a hosted compiler."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def main():
    request = json.loads(sys.stdin.buffer.read())
    image_path = Path(request['image'])
    image = image_path.read_bytes()
    need(hashlib.sha256(image).hexdigest() == request['sha256'], 'Actual emitter image differs')
    count = request['object_bytes']
    need(type(count) is int and 0 < count < 1048576, 'Actual ELF object extent')
    target = Path(request['output'])
    need(target.is_absolute() and target.resolve() == target and not target.exists(), 'Fresh emitted object required')
    fd = os.memfd_create('generation-owned-witness-v20-emitter', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    with os.fdopen(fd, 'w+b') as stream:
        stream.write(image)
        stream.flush()
        need(os.uname().sysname == 'Linux' and os.uname().machine == 'x86_64',
             'Pinned native Linux x86-64 ABI required')
        need(fcntl.fcntl(fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15) == 0 and
             fcntl.fcntl(fd, getattr(fcntl, 'F_GET_SEALS', 1034)) == 15,
             'Actual emitter capture not sealed')
        library = ctypes.CDLL('/proc/self/fd/' + str(fd), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        entry = library.f0
        entry.argtypes = [ctypes.c_void_p, ctypes.c_uint64] * 3
        entry.restype = ctypes.c_uint64
        guard = bytes([0xa5]) * 32
        incoming = ctypes.create_string_buffer(b'GC20ELF!' + guard)
        output = ctypes.create_string_buffer(bytes([0xa5]) * (count + 8 + 32))
        scratch = ctypes.create_string_buffer(bytes([0xa5]) * 40)
        code = entry(incoming, 8, output, count + 8, scratch, 8)
        need(code == 0 and incoming.raw == b'GC20ELF!' + guard + b'\0'
             and output.raw[count + 8:] == guard + b'\0'
             and scratch.raw[8:] == guard + b'\0', 'Actual emitted object ABI/guard failed')
        need(int.from_bytes(output.raw[:8], 'little') == count, 'Actual emitted object count differs')
        raw = output.raw[8:8 + count]
        need(raw.startswith(b'\x7fELF\x02\x01\x01'), 'Actual emitted object is not ELF64LE')
        with target.open('xb') as destination:
            destination.write(raw)
        forbidden = sorted(name for name in sys.modules if name == 'hepta' or name.startswith(('hepta.', 'hia.')))
        need(not forbidden and image_path.read_bytes() == image, 'Emitter interval changed')
        print(json.dumps({'status': 'PASS', 'object_bytes': count,
                          'object_sha256': hashlib.sha256(raw).hexdigest(),
                          'host_compiler_modules_loaded': forbidden,
                          'input_and_output_guards': True, 'actual_native_emission': True,
                          'sealed_memfd': True}, sort_keys=True))


if __name__ == '__main__':
    main()
