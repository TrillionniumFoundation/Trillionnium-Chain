"""Observe an actual isolated native reader, without an oracle result as input."""
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys


def need(value, reason):
    if not value:
        raise ValueError(reason)


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    request = json.loads(sys.stdin.buffer.read())
    need(set(request) == {'image', 'sha256', 'gcn', 'output'}, 'Exact native observation request required')
    path = Path(request['image'])
    raw = path.read_bytes()
    need(identity(raw)['sha256'] == request['sha256'], 'Actual checkpoint image changed')
    gcn = Path(request['gcn']).read_bytes()
    need(gcn[:4] == b'GCN1' and len(gcn) == 236 + int.from_bytes(gcn[168:172], 'little'), 'Actual GCN1 extent')
    output = Path(request['output'])
    need(output.is_absolute() and output.resolve() == output and not output.exists(), 'Fresh native observation output')
    output.mkdir()
    callback_type = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_uint64,
        ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64)
    audits, failures = [], []

    def audit(context, event, payload, count, state, state_count):
        try:
            need(context == 22 and event in (60, 61) and count == (1048576 if event == 60 else 72)
                 and state_count == 65536, 'Native checkpoint audit extent')
            body = ctypes.string_at(payload, count)
            state_body = ctypes.string_at(state, state_count)
            label = 'audit-' + str(len(audits)).zfill(2)
            (output / (label + '.raw')).write_bytes(body)
            (output / (label + '.state.raw')).write_bytes(state_body)
            audits.append({'event': event, 'body': identity(body), 'state': identity(state_body)})
        except BaseException as error:
            failures.append(repr(error))

    callback = callback_type(audit)
    fd = os.memfd_create('generation-checkpoint-v22', os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC)
    with os.fdopen(fd, 'w+b') as capture:
        capture.write(raw)
        capture.flush()
        need(fcntl.fcntl(fd, getattr(fcntl, 'F_ADD_SEALS', 1033), 15) == 0
             and fcntl.fcntl(fd, getattr(fcntl, 'F_GET_SEALS', 1034)) == 15, 'Checkpoint native image not sealed')
        library = ctypes.CDLL('/proc/self/fd/' + str(fd), mode=os.RTLD_NOW | os.RTLD_LOCAL)
        function = library.trnm_generation_owned_mutation_v22_checkpoint
        function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                             ctypes.c_uint64, callback_type, ctypes.c_void_p]
        function.restype = ctypes.c_uint64
        guard = bytes([0xa5]) * 32
        incoming = ctypes.create_string_buffer(gcn + guard)
        published = ctypes.create_string_buffer(bytes([0xa5]) * 104)
        code = function(incoming, len(gcn), published, 72, callback, 22)
        need(incoming.raw == gcn + guard + b'\0' and published.raw[72:] == guard + b'\0'
             and not failures, 'Native checkpoint input/output/audit borrow changed')
        if code:
            need(published.raw[:72] == bytes([0xa5]) * 72, 'Failure published a checkpoint')
        else:
            need([row['event'] for row in audits] == [60, 61], 'Native successful checkpoint audit sequence')
            need((output / 'audit-01.raw').read_bytes() == published.raw[:72], 'Native published checkpoint differs')
        need(path.read_bytes() == raw, 'Native checkpoint image changed during execution')
        need(not any(name == 'hepta' or name.startswith(('hepta.', 'hia.')) for name in sys.modules),
             'Hosted compiler/business module loaded in native process')
        (output / 'input.raw').write_bytes(gcn)
        (output / 'output.raw').write_bytes(published.raw[:104])
        print(json.dumps({'schema': 'trnm.generation-checkpoint-native-observation.v22', 'status': 'OBSERVED',
            'code': code, 'checkpoint': published.raw[:72].hex() if code == 0 else None,
            'audits': audits, 'caller_buffers_unchanged': True, 'sealed_native_image': True,
            'image': identity(raw), 'oracle_result_supplied_to_native': False,
            'witness_callback_used': False, 'whole_chain_native': False}, sort_keys=True))


if __name__ == '__main__':
    main()
