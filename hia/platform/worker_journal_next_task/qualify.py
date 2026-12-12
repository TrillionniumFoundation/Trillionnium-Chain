"""Run ordinary complete-function observations; paused qualification gates stay open."""
from pathlib import Path
import argparse
import ast
import errno
import json
import os
import stat
import struct
import sys

from hia.platform.build import new_output
from hia.platform.worker_journal_next_task import contract, observe, verification
from hia.platform.worker_journal_next_task.build import build
from hia.platform.worker_journal_next_task.original import (
    ROOT, HERE, compile_original, execute, identity, require, save,
)
from hia.tools.ml_dsa_original import boundary_inputs, check_environment
from hia.platform.worker_journal_next_task import dependency_profile

CLOSED = {
    'closed-stdin': (0,), 'closed-stdout': (1,), 'closed-stderr': (2,),
    'closed-stdin-stdout': (0, 1), 'closed-stdin-stderr': (0, 2),
    'closed-stdout-stderr': (1, 2), 'closed-all': (0, 1, 2),
}
PROTOCOLS = (
    'next-existing', 'next-missing', 'next-repeated', 'next-max', 'next-cap4096', 'next-cap4097',
    'next-raw-path', 'next-nul', 'next-empty-path', 'next-trailing-dot', 'next-numeric-lf',
    'parse-object', 'parse-array', 'parse-ignored-invalid-utf8', 'parse-large-deep-ignored',
    'parse-empty', 'parse-empty-object', 'parse-known-string', 'mixed-requests',
    'empty', 'unknown-command', 'reserved-first', 'reserved-second', 'partial-header',
    'partial-input', 'extra-argument', 'trailing-partial-request',
    'next-length-u64max', 'next-length-highbit', 'next-length-isizemax',
    'parse-length-u64max', 'parse-length-highbit', 'parse-length-isizemax',
    'readerless-stdout', 'stdout-enospc', 'stdin-directory', *CLOSED,
)
FLAGS = ('complete_independent_qualification', 'c11_cpp17_consumers_executed',
         'independent_dynamic_loader_gate_closed', 'fault_injection', 'illegal_memory_write_probe',
         'whole_worker_native', 'whole_journal_native', 'rust_retired', 'production_activation',
         'exact_allocator_unwind_parity', 'power_loss_durability_claimed')


def source_paths():
    names = {'hia/platform/worker_journal_next_task/' + name for name in contract.OWN_FILES}
    names.add('hia/tests/test_worker_journal_next_task.py')
    names.update('hia/' + name for name in contract.BUILD_INPUTS)
    names.update(contract.ROOT_INPUTS)
    names.update(dependency_profile.LOCKS)
    names.update(boundary_inputs(ROOT))
    visited = set()
    while True:
        pending = sorted(name for name in names - visited if name.endswith('.py'))
        if not pending:
            return tuple(sorted(names))
        for name in pending:
            visited.add(name)
            for node in ast.walk(ast.parse((ROOT / name).read_bytes())):
                modules = ([item.name for item in node.names] if isinstance(node, ast.Import) else
                    [node.module, *(node.module + '.' + item.name for item in node.names)]
                    if isinstance(node, ast.ImportFrom) and node.module and node.level == 0 else [])
                for module in modules:
                    if module.startswith('hia.'):
                        for relative in (module.replace('.', '/')+'.py', module.replace('.', '/')+'/__init__.py'):
                            if (ROOT / relative).is_file():
                                names.add(relative)


def sources():
    return {name: identity(ROOT / name) for name in source_paths()}


def frame(command, raw):
    return struct.pack('<4Q', command, len(raw), 0, 0) + raw


def response(status, value=0, line=0, column=0, category=0, code=0, parser=False):
    return b'WJNORM01' + struct.pack('<7Q', status,
        observe.PARSE_MAGIC if parser else observe.NEXT_MAGIC, value, line, column, category, code)


def protocol_spec(name):
    path = b'raw-\xff-state' if name == 'next-raw-path' else b'state'
    initial = b'{"last_task_id":41}'
    if name == 'next-missing':
        initial = None
    if name == 'next-max':
        initial = b'{"last_task_id":18446744073709551615}'
    if name in ('next-cap4096', 'next-cap4097'):
        initial = b'[41]' + b' ' * ((4096 if name.endswith('4096') else 4097)-4)
    if name == 'next-numeric-lf':
        initial = b'[9]'
    payload, code, output, changed, new_value = frame(1, path), 0, response(0, 42), True, 42
    if name == 'next-missing':
        output, new_value = response(0, 1001), 1001
    elif name == 'next-repeated':
        payload += frame(1, path)
        output += response(0, 43)
        new_value = 43
    elif name == 'next-max':
        output, changed = response((3 << 32) | 14), False
    elif name == 'next-cap4097':
        output, changed = response((3 << 32) | 13), False
    elif name == 'next-numeric-lf':
        output, new_value = response(0, 10), 10
    elif name == 'next-nul':
        payload, output, changed = frame(1, path+b'\0bad'), response((3 << 32) | 6), False
    elif name == 'next-empty-path':
        payload, output, changed = frame(1, b''), response((3 << 32) | 11), False
    elif name == 'next-trailing-dot':
        payload, output, changed = frame(1, path+b'/.'), response((1 << 32) | errno.ENOTDIR), False
    elif name.startswith('parse-') and not name.startswith('parse-length-'):
        raw = {'parse-object': b'{"last_task_id":41}', 'parse-array': b'[123]',
               'parse-ignored-invalid-utf8': b'{"x":"\xff","last_task_id":7}',
               'parse-large-deep-ignored': b'{"x":'+b'['*3000+b'0'+b']'*3000+b',"last_task_id":7}',
               'parse-empty': b'', 'parse-empty-object': b'{}',
               'parse-known-string': b'{"last_task_id":"1"}'}[name]
        payload, changed = frame(2, raw), False
        output = {
            'parse-object': response(0, 41, parser=True),
            'parse-array': response(0, 123, parser=True),
            'parse-ignored-invalid-utf8': response(0, 7, parser=True),
            'parse-large-deep-ignored': response(0, 7, parser=True),
            'parse-empty': response((9 << 32) | 4, line=1, column=0, category=3, code=4, parser=True),
            'parse-empty-object': response((9 << 32) | 40, line=1, column=2, category=2, code=40, parser=True),
            'parse-known-string': response((9 << 32) | 44, line=1, column=19, category=2, code=44, parser=True),
        }[name]
    elif name == 'mixed-requests':
        payload = frame(2, b'[123]') + frame(1, path) + frame(2, b'{"last_task_id":9}')
        output = response(0, 123, parser=True) + response(0, 42) + response(0, 9, parser=True)
    elif name == 'empty':
        payload, output, changed = b'', b'', False
    elif name in ('unknown-command', 'reserved-first', 'reserved-second', 'partial-header',
                  'partial-input', 'extra-argument'):
        payload = (struct.pack('<4Q', 3, 0, 0, 0) if name == 'unknown-command' else
                   struct.pack('<4Q', 1, 0, 1, 0) if name == 'reserved-first' else
                   struct.pack('<4Q', 1, 0, 0, 1) if name == 'reserved-second' else
                   payload[:31] if name == 'partial-header' else payload[:-1] if name == 'partial-input' else payload)
        code, output, changed = 64, b'', False
    elif name == 'trailing-partial-request':
        payload += b'\x01'
        code = 64
    elif name.startswith(('next-length-', 'parse-length-')):
        huge = {'u64max': observe.MAX_ID, 'highbit': 1 << 63, 'isizemax': (1 << 63)-1}[name.rsplit('-', 1)[1]]
        payload = struct.pack('<4Q', 2 if name.startswith('parse') else 1, huge, 0, 0)
        code, output, changed = 71, b'', False
    elif name in ('readerless-stdout', 'stdout-enospc'):
        code, output = 71, b''
    elif name == 'stdin-directory':
        payload, code, output, changed = b'', 64, b'', False
    elif name in CLOSED:
        changed = 0 not in CLOSED[name]
        output = response(0, 42) if changed and 1 not in CLOSED[name] else b''
    return {'path_hex': path.hex(), 'initial_hex': None if initial is None else initial.hex(),
            'payload_hex': payload.hex(), 'exit_code': code, 'stdout_hex': output.hex(),
            'state_changed': changed, 'new_value': new_value,
            'argv_tail': ['unexpected'] if name == 'extra-argument' else []}


def normal_process(backend, artifact, name, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    fixture = directory / 'fixture'
    fixture.mkdir(mode=0o700)
    spec = protocol_spec(name)
    path = os.fsencode(fixture) + b'/' + bytes.fromhex(spec['path_hex'])
    if spec['initial_hex'] is not None:
        observe.write_file(path, bytes.fromhex(spec['initial_hex']))
    before = observe.tree(fixture)
    opened = []
    options = {}
    if name == 'readerless-stdout':
        read_fd, write_fd = os.pipe2(os.O_CLOEXEC)
        os.close(read_fd)
        st = os.fstat(write_fd)
        require(stat.S_ISFIFO(st.st_mode), 'Actual readerless output is not a pipe')
        opened.append(write_fd)
        options.update(stdout_fd=write_fd, stdout_sink={'kind': 'readerless-pipe', 'actual_mode': st.st_mode,
                                                      'read_end_closed_before_child': True})
    elif name == 'stdout-enospc':
        fd = os.open('/dev/full', os.O_WRONLY | os.O_CLOEXEC)
        st = os.fstat(fd)
        require(stat.S_ISCHR(st.st_mode) and (os.major(st.st_rdev), os.minor(st.st_rdev)) == (1, 7),
                'Actual ordinary full output device differs')
        opened.append(fd)
        options.update(stdout_fd=fd, stdout_sink={'kind': 'dev-full', 'actual_mode': st.st_mode,
                                                 'major': os.major(st.st_rdev), 'minor': os.minor(st.st_rdev)})
    elif name == 'stdin-directory':
        fd = os.open(fixture, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        st = os.fstat(fd)
        require(stat.S_ISDIR(st.st_mode), 'Actual ordinary input is not a directory')
        opened.append(fd)
        options.update(stdin_fd=fd, stdin_source={'kind': 'private-directory', 'actual_mode': st.st_mode})
    elif name in CLOSED:
        options['closed_standard_fds'] = CLOSED[name]
    try:
        receipt, stdout, stderr = execute([artifact, *spec['argv_tail']], directory, 'process',
            stdin=bytes.fromhex(spec['payload_hex']), cwd=fixture, timeout=15, **options)
    finally:
        for fd in opened:
            os.close(fd)
    after = observe.tree(fixture)
    proof = {'backend': backend, 'name': name, 'spec': spec, 'process': receipt,
             'before': before, 'after': after, 'artifact': identity(artifact)}
    save(directory / 'report.json', proof)
    require(receipt['exit_code'] == spec['exit_code'] and receipt['timed_out'] is False
            and not stderr and stdout.hex() == spec['stdout_hex'],
            'Actual ordinary process protocol differs: ' + backend + '/' + name)
    state = observe.fact(path)
    expected = observe.canonical(spec['new_value']) if spec['state_changed'] else (
        None if spec['initial_hex'] is None else bytes.fromhex(spec['initial_hex']))
    require((None if state is None else bytes.fromhex(state['data_hex'])) == expected,
            'Ordinary process result/file side effect differs: ' + backend + '/' + name)
    return proof


def validate_protocols(directory):
    directory = Path(directory)
    rows = []
    for name in PROTOCOLS:
        left, right = (verification.read_json(directory / backend / name / 'report.json')
                       for backend in ('original', 'native'))
        spec = protocol_spec(name)
        for backend, proof in (('original', left), ('native', right)):
            root = directory / backend / name
            receipt = verification.command(root, 'process')
            require(proof['backend'] == backend and proof['name'] == name and proof['spec'] == spec
                    and receipt == proof['process'] and receipt['exit_code'] == spec['exit_code']
                    and not (root / 'process.stderr.raw').read_bytes()
                    and (root / 'process.stdout.raw').read_bytes().hex() == spec['stdout_hex'],
                    'Raw ordinary process readback differs: ' + backend + '/' + name)
            if name == 'stdin-directory':
                require(receipt['stdin_source']['kind'] == 'private-directory', 'Actual redirected stdin omitted')
            else:
                require((root / 'process.stdin.raw').read_bytes().hex() == spec['payload_hex'],
                        'Actual ordinary request bytes differ')
            if name in ('readerless-stdout', 'stdout-enospc'):
                require(receipt['stdout_was_captured'] is False
                        and receipt['empty_stdout_raw_is_capture_placeholder'] is True,
                        'Redirected output was falsely treated as captured output')
            if name in CLOSED:
                require(receipt['closed_standard_fds_before_exec'] == list(CLOSED[name]),
                        'Actual closed-standard-FD roster differs')
        require(verification.normal_tree(left['before']) == verification.normal_tree(right['before'])
                and verification.normalized_tree(left['before'], left['after'])
                    == verification.normalized_tree(right['before'], right['after']),
                'Ordinary process file/sidecar/inode effects differ: ' + name)
        rows.append(name)
    return {'actual_original_native_pairs': len(rows), 'cases': rows,
            'fault_injection': False, 'c11_cpp17_consumer_claimed': False}


def retained_files(directory):
    rows = {}
    for path in sorted(Path(directory).rglob('*')):
        name = path.relative_to(directory).as_posix()
        if name in ('qualification.json', 'readback.json') or 'fixture' in Path(name).parts or 'fixtures' in Path(name).parts:
            continue
        require(not path.is_symlink(), 'Ordinary evidence member may not be a mutable symlink')
        if path.is_file():
            rows[name] = identity(path)
    return rows


def validate(directory):
    directory = Path(directory)
    proof = verification.read_json(directory / 'qualification.json')
    require(proof['schema'] == 'trnm.worker-journal-next-task-ordinary-qualification.v2'
            and proof['dependency_profile'] == dependency_profile.profile()
            and proof['status'] == 'ORDINARY_OBSERVATIONS_PASS_INDEPENDENT_GATES_OPEN'
            and all(proof[name] is False for name in FLAGS)
            and proof['dependency_gates'] == contract.DEPENDENCY_GATES,
            'Ordinary evidence was promoted into an unexecuted/paused qualification claim')
    current = sources()
    require(proof['source_before'] == proof['source_after'] == current,
            'Full source closure changed before ordinary evidence readback')
    for name, expected in current.items():
        require(identity(directory / 'source' / name) == expected, 'Retained ordinary source differs: ' + name)
    require(proof['retained'] == retained_files(directory), 'Ordinary raw evidence member set/content differs')
    native = verification.native(directory / 'native')
    original = verification.original(directory / 'original')
    parser, expected = verification.parser_pairs(directory / 'parser/original', directory / 'parser/native')
    transactions = verification.transaction_pairs(directory / 'transactions/original', directory / 'transactions/native', expected)
    protocols = validate_protocols(directory / 'protocols')
    require(parser == proof['parser'] and transactions == proof['transactions'] and protocols == proof['protocols'],
            'Ordinary raw records disagree with summarized result counts')
    return {'status': proof['status'], 'sources': len(current), 'native': native, 'original': original,
            'parser': parser, 'transactions': transactions, 'protocols': protocols,
            'dependency_gates': contract.DEPENDENCY_GATES, **{name: False for name in FLAGS}}


def qualify(output):
    check_environment(ROOT, os.environ)
    dependency_profile.require_current_locks(ROOT)
    out = new_output(Path(output))
    before = sources()
    for name in before:
        target = out / 'source' / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / name).read_bytes())
    native_path, _ = build(out / 'native')
    original_paths, _ = compile_original(out / 'original')
    artifacts = {'original': original_paths['cdylib'], 'native': native_path.with_name('owner.so')}
    commands = []
    for kind in ('parser', 'transactions'):
        for backend in ('original', 'native'):
            argv = [sys.executable, '-B', '-m', 'hia.platform.worker_journal_next_task.observe',
                    '--backend', backend, '--artifact', artifacts[backend], '--output', out / kind / backend,
                    '--kind', kind]
            receipt, stdout, stderr = execute(argv, out / 'commands', kind+'-'+backend, timeout=180)
            commands.append(receipt)
            require(receipt['exit_code'] == 0 and receipt['timed_out'] is False and not stderr,
                    'Ordinary complete-function observation failed: ' + kind + '/' + backend)
            print(stdout.decode().strip(), flush=True)
    parser, expected = verification.parser_pairs(out / 'parser/original', out / 'parser/native')
    transactions = verification.transaction_pairs(out / 'transactions/original', out / 'transactions/native', expected)
    for backend, artifact in (('original', original_paths['bin']), ('native', native_path)):
        for name in PROTOCOLS:
            normal_process(backend, artifact, name, out / 'protocols' / backend / name)
    protocols = validate_protocols(out / 'protocols')
    after = sources()
    require(before == after, 'Source closure changed during ordinary complete-function qualification')
    proof = {'schema': 'trnm.worker-journal-next-task-ordinary-qualification.v2',
             'status': 'ORDINARY_OBSERVATIONS_PASS_INDEPENDENT_GATES_OPEN',
             'dependency_profile': dependency_profile.profile(),
             'source_before': before, 'source_after': after, 'commands': commands,
             'parser': parser, 'transactions': transactions, 'protocols': protocols,
             'dependency_gates': contract.DEPENDENCY_GATES, **{name: False for name in FLAGS},
             'retained': retained_files(out)}
    save(out / 'qualification.json', proof)
    checked = validate(out)
    save(out / 'readback.json', checked)
    return checked


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--validate', type=Path)
    args = parser.parse_args()
    require((args.output is None) != (args.validate is None), 'Choose one ordinary run or retained readback')
    result = qualify(args.output) if args.output is not None else validate(args.validate)
    print(json.dumps(result, sort_keys=True))
