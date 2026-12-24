"""Author a bounded HIA emitter from the independently readable Linux ISA."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
PROFILE = HERE.parent
ROOT = PROFILE.parents[2]
MAGIC = b'LIO26ELF'


def generate():
    with tempfile.TemporaryDirectory(prefix='witness-linux-io-v26-author-') as tmp:
        output = Path(tmp) / 'unix.o'
        result = subprocess.run(['/usr/bin/as', '--64', PROFILE / 'unix_linux_x64.S',
                                 '-o', output], capture_output=True, timeout=30,
                                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        if result.returncode or result.stdout or result.stderr:
            raise ValueError('Independent ISA assembler failed: ' + repr(result.stderr))
        raw = output.read_bytes()
    if len(raw) % 8 or not 64 <= len(raw) <= 65536:
        raise ValueError('Expected bounded aligned ELF object')
    sys.path.insert(0, str(ROOT / 'hia/platform/model_state_owner/authoring'))
    sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
    from structured_ssa import compile_source
    from hepta.hia_agent_assembly import assemble_program
    words = [(8 + i, int.from_bytes(raw[i:i+8], 'little'))
             for i in range(0, len(raw), 8) if any(raw[i:i+8])]
    groups = [words[i:i+96] for i in range(0, len(words), 96)]
    lines = ['def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:',
             '    if length(r) != 8:', '        return 100',
             '    if io26_read(r) != ' + str(int.from_bytes(MAGIC, 'little')) + ':',
             '        return 100', '    if length(o) != ' + str(len(raw)+8) + ':',
             '        return 102', '    fill(o, 0, ' + str(len(raw)+8) + ', 0)',
             '    io26_put(o, 0, ' + str(len(raw)) + ')']
    lines += ['    io26_chunk_' + str(i) + '(o)' for i in range(len(groups))]
    lines += ['    return 0', '']
    for i, group in enumerate(groups):
        lines += ['def io26_chunk_' + str(i) + '(o: mutbuf) -> u64:']
        lines += ['    io26_put(o, ' + str(at) + ', ' + str(value) + ')' for at, value in group]
        lines += ['    return 0', '']
    lines += ['def io26_read(r: readbuf) -> u64:', '    value = 0', '    i = 0',
              '    while i < 8:', '        value = value | (byte(r, i) << (8 * i))',
              '        i = i + 1', '    return value', '',
              'def io26_put(o: mutbuf, at: u64, value: u64) -> u64:', '    i = 0',
              '    while i < 8:', '        store_byte(o, at + i, value >> (8 * i))',
              '        i = i + 1', '    return 0', '']
    source = compile_source('\n'.join(lines), {}, program='trnm_witness_linux_io_v26').encode()
    program = assemble_program(source).as_dict()
    digest = lambda data: hashlib.sha256(data).hexdigest()
    return source, {'schema': 'trnm.witness-linux-io-authoring.v26',
        'object_bytes': len(raw), 'object_sha256': digest(raw),
        'assembly_sha256': digest((PROFILE / 'unix_linux_x64.S').read_bytes()),
        'source_bytes': len(source), 'source_sha256': digest(source),
        'functions': len(program['functions']), 'runtime_c_carrier': False,
        'assembler_reference_linked': False, 'native_emitter_required': True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--receipt', required=True, type=Path)
    args = parser.parse_args()
    source, receipt = generate()
    path = PROFILE / 'io_emitter.hepta'
    if args.check:
        if path.read_bytes() != source:
            raise ValueError('HIA emitter and independent ISA reference differ')
    else:
        with path.open('xb') as stream:
            stream.write(source)
    with args.receipt.open('x') as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
