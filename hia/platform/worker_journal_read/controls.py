"""Real process streams and separately compiled C11/C++17 public ABI consumers."""
from pathlib import Path
import json
import os
import shutil
import struct

from hia.platform.worker_journal_read import contract, verification
from hia.platform.worker_journal_read.original import HERE, ROOT, execute, identity, require, save

PROTOCOLS = ('ordinary', 'borrowed', 'missing', 'invalid-utf8', 'incomplete', 'live-eof',
             'empty', 'unknown', 'partial-header', 'partial-path', 'bad-boolean',
             'missing-owner', 'duplicate-result', 'unused-field', 'oversize-path')
DATA = b'one\r\n two\n'


def request(op, a=0, b=0, path=b''):
    return struct.pack('<4Q', op, a, b, len(path)) + path


def protocol_spec(name, path):
    raw = os.fsencode(path)
    ordinary = request(1, path=raw)
    if name == 'ordinary':
        return ordinary + request(4, 0, 2) + request(4, 2, 65536) + request(10) + request(5), 0
    if name == 'borrowed':
        return (request(2, path=raw) + request(7, 7) + request(8) + request(9) + request(3)
                + request(6) + request(4, 0, 65536) + request(5)), 0
    if name == 'missing':
        return request(1, path=raw+b'.missing') + request(4, 0, 65536) + request(5), 0
    if name in ('invalid-utf8', 'incomplete', 'live-eof'):
        return ordinary, 0
    if name == 'empty':
        return b'', 0
    if name == 'unknown':
        return request(99), 64
    if name == 'partial-header':
        return bytes(31), 64
    if name == 'partial-path':
        return struct.pack('<4Q', 1, 0, 0, 8) + b'short', 64
    if name == 'bad-boolean':
        return request(2, 2, path=raw), 64
    if name == 'missing-owner':
        return request(3), 64
    if name == 'duplicate-result':
        return ordinary + ordinary, 64
    if name == 'unused-field':
        return request(1, 1, path=raw), 64
    if name == 'oversize-path':
        return struct.pack('<4Q', 1, 0, 0, 2**64-1), 71
    raise ValueError('Unknown ordinary protocol control')


def projection(raw):
    out, cursor = [], 0
    while cursor < len(raw):
        require(len(raw)-cursor >= 192, 'Incomplete ordinary result frame')
        words = struct.unpack_from('<24Q', raw, cursor)
        require(words[0] == int.from_bytes(b'WJREAD01', 'little')
                and words[6] <= 65536 and cursor+192+words[6] <= len(raw), 'Ordinary frame span/magic differs')
        payload = raw[cursor+192:cursor+192+words[6]]
        out.append({'header': list(words[:8]),
                    'snapshot': [words[8+i] for i in (0, 3, 4, 6, 10, 11, 13, 14, 15)],
                    'payload_hex': payload.hex()})
        cursor += 192+words[6]
    return out


def expected_protocol(name, rows):
    count = {'ordinary': 5, 'borrowed': 8, 'missing': 3, 'invalid-utf8': 1,
             'incomplete': 1, 'live-eof': 1, 'duplicate-result': 1}.get(name, 0)
    require(len(rows) == count, 'Ordinary protocol response count differs: ' + name)
    for row in rows:
        require(row['header'][4] in (0, 1) and row['header'][5] in (0, 1),
                'Ordinary protocol owner flag differs')
    if name in ('ordinary', 'borrowed'):
        require(all(row['header'][1] == 0 for row in rows)
                and b''.join(bytes.fromhex(row['payload_hex']) for row in rows) == DATA,
                'Ordinary public result stream differs')
    if name == 'missing':
        require(all(row['header'][1] == 0 and row['payload_hex'] == '' and row['snapshot'][1:3] == [0, 0]
                    for row in rows), 'Ordinary missing path empty result differs')
    if name == 'invalid-utf8':
        require(rows[0]['header'][1:4] == [6 << 32, 0, 1], 'Ordinary UTF8 refusal detail differs')
    if name == 'incomplete':
        require(rows[0]['header'][1] == (3 << 32 | 9), 'Ordinary incomplete-record precedence differs')


def run_protocols(directory, artifacts):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    rows = []
    for name in PROTOCOLS:
        at = directory / name
        at.mkdir()
        path = at / 'journal'
        path.write_bytes(b'\xff\n' if name == 'invalid-utf8' else b'\xff' if name == 'incomplete' else DATA)
        path.chmod(0o600)
        raw, exit_code = protocol_spec(name, path)
        compared = {}
        for backend in ('original', 'native'):
            receipt, stdout, stderr = execute([artifacts[backend]], at, backend, stdin=raw, timeout=10)
            require(receipt['exit_code'] == exit_code and not receipt['timed_out'] and not stderr,
                    'Actual ordinary protocol process failed: ' + name + ':' + backend)
            compared[backend] = projection(stdout)
            expected_protocol(name, compared[backend])
        require(compared['original'] == compared['native'], 'Original/native ordinary protocol streams differ')
        rows.append({'name': name, 'exit_code': exit_code, 'projection': compared['native']})
    proof = {'status': 'PASS', 'controls': len(rows), 'rows': rows}
    save(directory / 'report.json', proof)
    return proof


def verify_protocols(directory, proof, executed, artifacts):
    directory, executed = Path(directory), Path(executed)
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and proof['controls'] == len(PROTOCOLS) and [row['name'] for row in proof['rows']] == list(PROTOCOLS),
            'Ordinary protocol roster differs')
    for row in proof['rows']:
        name = row['name']
        raw, code = protocol_spec(name, executed / name / 'journal')
        require(row['exit_code'] == code, 'Ordinary exit declaration differs')
        for backend in ('original', 'native'):
            _, streams = verification.command(directory / name, backend, [artifacts[backend]], expected_code=code)
            require(streams['stdin'] == raw and not streams['stderr']
                    and projection(streams['stdout']) == row['projection'], 'Actual ordinary stream differs')
            expected_protocol(name, row['projection'])


def caller_source():
    text = (HERE / 'caller.c').read_text()
    values = {'IMAGE_BYTES': contract.IMAGE_BYTES, 'RX_BYTES': contract.RX_BYTES,
              **{name.upper(): value for name, value in contract.ENTRIES.items()}}
    for name, value in values.items():
        text = text.replace('@' + name + '@', str(value))
    require('@' not in text, 'Unexpanded independent caller source')
    return text.encode()


def caller_expected(language):
    return {'status': 'PASS', 'language': language, 'independent_results': True, 'raw_unix_path': True,
            'borrowed_fd_retained': True, 'offset_preserved': True, 'retained_after_unlink': True,
            'chunk_bounds': True, 'actual_unmap': True}


def caller_command(compiler, language, directory, unit):
    return [compiler, '-x', 'c' if language == 'c11' else 'c++', '-std=' + language,
            '-O2', '-Wall', '-Wextra', '-Werror', '-pedantic', '-DTRNM_CALLER_LANGUAGE="' + language + '"',
            '-I', str(directory), str(directory / 'caller.c'), '-o', str(unit / 'caller')]


def run_callers(directory, artifact):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=False)
    (directory / 'caller.c').write_bytes(caller_source())
    headers = {}
    for name in ('worker_journal_read', 'worker_journal_file'):
        relative = name + '/' + name + '.h'
        source = HERE.parent / relative
        target = directory / relative
        target.parent.mkdir()
        shutil.copyfile(source, target)
        headers[relative] = identity(target)
    rows = []
    for language, command_name in (('c11', 'cc'), ('c++17', 'c++')):
        unit = directory / language
        unit.mkdir()
        fixtures = unit / 'fixtures'
        fixtures.mkdir()
        compiler = Path(shutil.which(command_name) or command_name).resolve(strict=True)
        shutil.copyfile(compiler, unit / 'compiler-retained')
        version, stdout, stderr = execute([compiler, '--version'], unit, 'version', timeout=10)
        require(version['exit_code'] == 0 and not version['timed_out'] and stdout and not stderr,
                'Actual independent C/C++ compiler identification failed')
        build_row, stdout, stderr = execute(caller_command(compiler, language, directory, unit), unit, 'build')
        require(build_row['exit_code'] == 0 and not build_row['timed_out'] and not stdout and not stderr,
                'Actual independent public ABI consumer compilation failed: ' + language)
        run_row, stdout, stderr = execute([unit / 'caller', artifact, fixtures], unit, 'run', timeout=10)
        require(run_row['exit_code'] == 0 and not run_row['timed_out'] and not stderr
                and json.loads(stdout) == caller_expected(language), 'Independent public ABI consumer failed')
        rows.append({'language': language, 'compiler': {'path': str(compiler), **identity(compiler)},
                     'version': version, 'build': build_row, 'run': run_row,
                     'binary': identity(unit / 'caller'), 'observed': json.loads(stdout)})
    proof = {'status': 'PASS', 'source': identity(directory / 'caller.c'), 'headers': headers,
             'artifact': identity(artifact), 'callers': rows}
    save(directory / 'report.json', proof)
    return proof


def verify_callers(directory, proof, executed, artifact):
    directory, executed = Path(directory), Path(executed)
    require(proof == json.loads((directory / 'report.json').read_text()) and proof['status'] == 'PASS'
            and (directory / 'caller.c').read_bytes() == caller_source()
            and identity(directory / 'caller.c') == proof['source']
            and [row['language'] for row in proof['callers']] == ['c11', 'c++17']
            and proof['artifact'] == {'bytes': contract.IMAGE_BYTES, 'sha256': contract.IMAGE_SHA256},
            'Independent compiled consumer closure differs')
    expected_headers = {'worker_journal_read/worker_journal_read.h', 'worker_journal_file/worker_journal_file.h'}
    require(set(proof['headers']) == expected_headers, 'Public consumer header roster differs')
    for name, value in proof['headers'].items():
        require(identity(directory / name) == value == identity(HERE.parent / name), 'Exact public header differs')
    for row in proof['callers']:
        language = row['language']
        unit, executed_unit = directory / language, executed / language
        compiler = row['compiler']
        require(identity(unit / 'compiler-retained') == {k: compiler[k] for k in ('bytes', 'sha256')}
                and identity(unit / 'caller') == row['binary'], 'Actual compiler/consumer bytes omitted')
        version, streams = verification.command(unit, 'version', [compiler['path'], '--version'])
        require(version == row['version'] and streams['stdout'] and not streams['stdin'] and not streams['stderr'],
                'Actual public consumer compiler version differs')
        build_row, streams = verification.command(unit, 'build',
            caller_command(compiler['path'], language, executed, executed_unit))
        require(build_row == row['build'] and not streams['stdin'] and not streams['stdout'] and not streams['stderr'],
                'Actual public consumer build command differs')
        run_row, streams = verification.command(unit, 'run',
            [executed_unit / 'caller', artifact, executed_unit / 'fixtures'])
        require(run_row == row['run'] and not streams['stdin'] and not streams['stderr']
                and json.loads(streams['stdout']) == row['observed'] == caller_expected(language),
                'Actual public ABI consumer execution differs')
