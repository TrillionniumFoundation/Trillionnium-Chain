"""Generate HIA emitters for retained mutation and fixed-native ownership transport."""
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
MAGIC = b'GM22ELF!'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def generate(unit):
    with tempfile.TemporaryDirectory(prefix='v22-carrier-author-') as temporary:
        target = Path(temporary) / 'carrier.o'
        result = subprocess.run(['/usr/bin/as', '--64', PROFILE / (unit + '_linux_x64.S'), '-o', target],
                                capture_output=True, timeout=30,
                                env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
        if result.returncode or result.stdout or result.stderr:
            raise ValueError('Actual v22 carrier assembler reference failed: ' + repr(result.stderr))
        raw = target.read_bytes()
    if len(raw) % 8:
        raise ValueError('Actual ELF object extent is not aligned')
    sys.path.insert(0, str(HERE.parents[1] / 'model_state_owner/authoring'))
    sys.path.insert(0, os.environ['HIA_TOOLCHAIN_ROOT'])
    from structured_ssa import compile_source
    from hepta.hia_agent_assembly import assemble_program
    words = [(8 + offset, int.from_bytes(raw[offset:offset + 8], 'little'))
             for offset in range(0, len(raw), 8) if any(raw[offset:offset + 8])]
    groups = [words[index:index + 96] for index in range(0, len(words), 96)]
    lines = ['def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:',
             '    if length(r) != 8:', '        return 100',
             '    if gm22_emit_read(r) != ' + str(int.from_bytes(MAGIC, 'little')) + ':',
             '        return 100',
             '    if length(o) != ' + str(len(raw) + 8) + ':', '        return 102',
             '    fill(o, 0, ' + str(len(raw) + 8) + ', 0)',
             '    gm22_emit_put(o, 0, ' + str(len(raw)) + ')']
    lines += ['    gm22_emit_chunk_' + str(index) + '(o)' for index in range(len(groups))]
    lines += ['    return 0', '']
    for index, entries in enumerate(groups):
        lines.append('def gm22_emit_chunk_' + str(index) + '(o: mutbuf) -> u64:')
        lines += ['    gm22_emit_put(o, ' + str(offset) + ', ' + str(value) + ')' for offset, value in entries]
        lines += ['    return 0', '']
    lines += ['def gm22_emit_read(r: readbuf) -> u64:', '    value = 0', '    i = 0',
              '    while i < 8:', '        value = value | (byte(r, i) << (8 * i))',
              '        i = i + 1', '    return value', '',
              'def gm22_emit_put(o: mutbuf, at: u64, value: u64) -> u64:', '    i = 0',
              '    while i < 8:', '        store_byte(o, at + i, value >> (8 * i))',
              '        i = i + 1', '    return 0', '']
    source = compile_source('\n'.join(lines), {}, program=('trnm_generation_owned_mutation_carrier_v22' if unit == 'mutation' else 'trnm_generation_native_mutation_factory_v29')).encode()
    program = assemble_program(source).as_dict()
    receipt = {'schema': 'trnm.generation-native-mutation-carrier-authoring.v29',
               'object_bytes': len(raw), 'object_sha256': sha(raw),
               'assembly_sha256': sha((PROFILE / (unit + '_linux_x64.S')).read_bytes()),
               'source_bytes': len(source), 'source_sha256': sha(source),
               'functions': len(program['functions']), 'native_emitter_required': True,
               'runtime_c_carrier': False, 'assembler_reference_linked': False}
    return source, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--unit', choices=('mutation', 'factory'), required=True)
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--receipt', type=Path, required=True)
    args = parser.parse_args()
    source, receipt = generate(args.unit)
    path = PROFILE / (args.unit + '_emitter.hepta')
    if args.check:
        if path.read_bytes() != source:
            raise ValueError('Actual v22 HIA emitter source changed')
    else:
        with path.open('xb') as stream:
            stream.write(source)
    with args.receipt.open('x') as stream:
        json.dump(receipt, stream, sort_keys=True, indent=2)
        stream.write('\n')
    print(json.dumps(receipt, sort_keys=True))


if __name__ == '__main__':
    main()
