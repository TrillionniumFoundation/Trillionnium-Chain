"""Independently read retained compiler, file, lock and lifetime observations."""
from pathlib import Path
import errno
import json
import math
import struct

from hia.platform.worker_journal_file import contract
from hia.platform.worker_journal_file.original import (
    DECLARATIONS, ORIGINAL_SHA256, digest, fixture_source, identity, require,
)
from hia.platform.worker_journal_file.observe import (
    OPEN_CASES, NAMED_CASES, NAMED_AT_CASES, LOCK_CASES, FAULT_CASES, SCENARIOS, SENTINEL,
)

# Independently reviewed deterministic products of this checked-in emitter and
# the exact compiler. A source change must regenerate and review these pins;
# matching caller-controlled receipt hashes is not sufficient provenance.
CORE_FILE_SHA256 = '68a990ecf5cf0629618ebb368ccd6904d1b7d3a07882b75b9fec1aae4b9cefe6'
CORE_SHA256 = '960b953d0f98abb2ec0be5a0e9970af174fd539ea4fcd308cdcb6a4f66cd58e8'
WIRE_SHA256 = '4cc875317ace07db4ece5426a9560997128016c2a62841b716859d986984cdc7'
OBJECT_SHA256 = '76ade16783838eaeaaf5b1b706e131e0b56076cac9b5bdc198cb5600345e1228'


def command(directory, stem, expected_argv=None, expected_code=0):
    directory = Path(directory)
    row = json.loads((directory / (stem + '.command.json')).read_text())
    require(isinstance(row['argv'], list) and row['argv'] and row['exit_code'] == expected_code
            and row['timed_out'] is False and type(row['timeout_seconds']) in (int, float)
            and 0 < row['timeout_seconds'] <= 60 and type(row['seconds']) in (int, float)
            and math.isfinite(row['seconds']) and row['seconds'] >= 0,
            'Actual bounded command did not complete as declared: ' + stem)
    if expected_argv is not None:
        require(row['argv'] == list(map(str, expected_argv)), 'Exact command differs: ' + stem)
    streams = {}
    for name in ('stdin', 'stdout', 'stderr'):
        raw = (directory / (stem + '.' + name + '.raw')).read_bytes()
        require(digest(raw) == row[name + '_sha256'], 'Raw command stream differs: ' + stem + ':' + name)
        streams[name] = raw
    return row, streams


def original(directory, proof, executed):
    directory, executed = Path(directory), Path(executed)
    driver, declarations = fixture_source()
    require(proof['status'] == 'PASS' and proof['source_sha256'] == ORIGINAL_SHA256
            and proof['declarations_sha256'] == declarations and set(declarations) == set(DECLARATIONS)
            and proof['driver_sha256'] == digest(driver)
            and (directory / 'journal-reference.rs').read_bytes() == driver
            and proof['original_operation_bodies_unchanged'] is True
            and proof['original_complete_worker_suite_run'] is False,
            'Complete byte-identical original helper construction omitted')
    require(set(proof['tools']) == {'rustc', 'cargo'} and set(proof['artifacts']) == {'bin', 'cdylib'},
            'Original compiler/artifact roster differs')
    for name, row in proof['tools'].items():
        require(identity(directory / (name + '-retained')) == {k: row[k] for k in ('bytes', 'sha256')},
                'Actual retained original compiler differs: ' + name)
    rustc = proof['tools']['rustc']['path']
    row, streams = command(directory, 'rustc-version', [rustc, '--version', '--verbose'])
    require(streams['stdin'] == b'' and streams['stderr'] == b''
            and streams['stdout'].decode().splitlines()[0] == proof['rustc_version']
            and proof['rustc_version'].startswith('rustc 1.95.0 ')
            and b'host: x86_64-unknown-linux-gnu\n' in streams['stdout']
            and b'release: 1.95.0\n' in streams['stdout'], 'Original Rust version/host differs')
    retained = proof['retained_dependency_inputs']
    require(retained and all(identity(directory / name)['sha256'] == value for name, value in retained.items()),
            'Retained exact locked libraries differ')
    require(any('/libanyhow-' in name and name.endswith('.rlib') for name in retained)
            and any('/librustix-' in name and name.endswith('.rlib') for name in retained),
            'Original library dependency omitted')
    from hia.platform.worker_subreaper_install import original as dependencies
    from hia.tools.ml_dsa_original import ENVIRONMENT_GUARD
    require(proof['environment_guard'] == ENVIRONMENT_GUARD,
            'Original compiler environment guard differs')
    full_lock, packages = dependencies.locked_packages()
    dependencies.check_dependency_lock((directory / 'dependencies/Cargo.lock').read_bytes(), packages)
    dependencies.check_features((directory / 'dependency-0.stdout').read_bytes())
    require((directory / 'dependencies/Cargo.toml').read_bytes() == dependencies.MANIFEST.encode()
            and proof['dependency_construction'] == {'mode': 'exact-offline-build',
                'original_lock_sha256': digest(full_lock),
                'dependency_lock_sha256': digest((directory / 'dependencies/Cargo.lock').read_bytes())},
            'Actual locked dependency construction differs')
    require(len(proof['dependency_commands']) == 2 and len(proof['compiler_commands']) == 2,
            'Actual Cargo and Rust executions omitted')
    for index, recorded in enumerate(proof['dependency_commands']):
        row = json.loads((directory / f'dependency-{index}.command.json').read_text())
        cargo = proof['tools']['cargo']['path']
        expected = ([cargo, 'metadata', '--offline', '--locked', '--format-version=1',
                     '--filter-platform', 'x86_64-unknown-linux-gnu', '--manifest-path',
                     str(executed / 'dependencies/Cargo.toml')] if index == 0 else
                    [cargo, 'build', '--offline', '--locked', '--lib', '--manifest-path',
                     str(executed / 'dependencies/Cargo.toml'), '--target-dir',
                     str(executed / 'dependency-target'), '--message-format=json'])
        require(row == recorded and row['exit_code'] == 0 and row['timed_out'] is False
                and row['argv'] == expected and row['timeout_seconds'] == 60
                and row['environment']['RUSTC'] == rustc
                and row['environment']['CARGO_INCREMENTAL'] == '0'
                and row['environment']['CARGO_BUILD_JOBS'] == '2'
                and row['environment']['CARGO_NET_OFFLINE'] == 'true',
                'Original locked Cargo execution differs')
        for stream in ('stdout', 'stderr'):
            require(digest((directory / f'dependency-{index}.{stream}').read_bytes()) == row[stream + '_sha256'],
                    'Original raw Cargo output differs')
    for index, (kind, filename) in enumerate((('bin', 'journal-reference'), ('cdylib', 'journal-reference.so'))):
        row, streams = command(directory, kind)
        externs = []
        for name in ('anyhow', 'rustix'):
            selected = [key for key in retained if '/lib' + name + '-' in key and key.endswith('.rlib')]
            require(len(selected) == 1, 'Ambiguous retained original dependency')
            externs += ['--extern', name + '=' + str(executed / selected[0])]
        expected = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind,
                    str(executed / 'journal-reference.rs'), '-L',
                    'dependency=' + str(executed / 'dependency-target/debug/deps'), *externs,
                    '-o', str(executed / filename)]
        require(row == proof['compiler_commands'][index] and row['argv'] == expected
                and not streams['stdout'] and not streams['stderr'], 'Original compiler command differs')
        artifact = proof['artifacts'][kind]
        require(artifact['filename'] == filename and identity(directory / filename) ==
                {k: artifact[k] for k in ('bytes', 'sha256')}, 'Original compiler artifact differs')


def native(directory, proof, sources, executed=None):
    directory = Path(directory)
    executed = Path(executed) if executed is not None else directory
    raw = (directory / 'owner.elf').read_bytes()
    inspection = contract.inspect_image(raw)
    require(proof['schema'] == 'trnm.worker-journal-file-build.v1' and proof['status'] == 'PASS'
            and proof['artifact'] == {'bytes': len(raw), 'sha256': digest(raw), 'elf': inspection}
            and proof['entries'] == contract.ENTRIES
            and proof['composition_entries'] == contract.COMPOSITION_ENTRIES
            and proof['source_inputs'] == proof['source_after']
            and all(proof[name] is False for name in ('runtime_host_language', 'runtime_host_business_proxy',
                                                       'whole_worker_native', 'production_activation'))
            and set(proof['source_inputs']) == set(contract.BUILD_INPUTS) | {'components.json'},
            'Native source/build closure differs')
    for name, value in proof['source_inputs'].items():
        require(sources['hia/' + name]['sha256'] == value
                and identity(directory / 'source' / name)['sha256'] == value,
                'Retained/current native source differs: ' + name)
    from hia.tools.ml_dsa_original import boundary_inputs
    from hia.platform.worker_journal_file.original import ROOT
    expected_root = set(contract.ROOT_INPUTS) | set(boundary_inputs(ROOT))
    require(proof['repository_source_inputs'] == proof['repository_source_after']
            and set(proof['repository_source_inputs']) == expected_root,
            'Complete original preflight source roster differs')
    for name, value in proof['repository_source_inputs'].items():
        require(sources[name]['sha256'] == value and identity(directory / 'repository-source' / name)['sha256'] == value,
                'Actual preflight source omitted: ' + name)
    from hia.platform.qualification_preflight import require_audit
    require_audit(directory / 'preflight')
    from hia.platform.worker_proc_identity.build import TOOLS
    require(set(proof['build_tools_sha256']) == set(TOOLS), 'Native inspection tool roster differs')
    for name, value in proof['build_tools_sha256'].items():
        require(identity(directory / 'inspection-tools' / name)['sha256'] == value, 'Inspection tool omitted')
    require(identity(directory / 'native-compiler.elf')['sha256'] == contract.COMPILER_SHA256,
            'Held native compiler omitted')
    require(identity(directory / 'emitter.core.json')['sha256'] == CORE_FILE_SHA256
            and identity(directory / 'emitter.wire')['sha256'] == WIRE_SHA256
            and identity(directory / 'emitter.o')['sha256'] == OBJECT_SHA256,
            'Reviewed source-derived core/wire/native object differs')
    core = json.loads((directory / 'emitter.core.json').read_text())
    require(digest(json.dumps(core, sort_keys=True, separators=(',', ':')).encode()) == CORE_SHA256,
            'Native compiler core canonical content differs')
    object_receipt = json.loads((directory / 'emitter-object.receipt.json').read_text())
    require(object_receipt == proof['emitter_object_receipt'], 'Actual object receipt differs')
    emitter_name = 'platform/worker_journal_file/emitter.hepta'
    expected_chain = {'backend': 'selfhost', 'composed_source_sha256': sources['hia/' + emitter_name]['sha256'],
        'core_sha256': CORE_SHA256, 'hosted_build_driver': True,
        'inputs': [{'path': name, 'sha256': sources['hia/' + name]['sha256']}
                   for name in (emitter_name, 'components.json')],
        'source_sha256': sources['hia/' + emitter_name]['sha256'],
        'toolchain_repository': 'TrillionniumFoundation/Hepta',
        'toolchain_revision': 'f33d8da316de8fdf27b504371f1a5310997ff548', 'whole_chain_native': False}
    for kind, row, filename in (('object', object_receipt, 'emitter.o'), ('shared', proof['emitter'], 'emitter.so')):
        require(row['schema'] == 'trnm.hia.selfhost-build.v1' and row['ok'] is True
                and row['status'] == 'native_emitted_not_executed' and row['kind'] == kind
                and row['borrowed_entry_profile'] == 'legacy-f0-private-buffers'
                and row['output_profile_selection'] == 'selfhost_elf' and row['exports'] == ['f0']
                and row['chain_migration'] == expected_chain and row['compiler_sha256'] == contract.COMPILER_SHA256
                and row['compiler_wire_sha256'] == WIRE_SHA256 and row['object_sha256'] == OBJECT_SHA256
                and identity(directory / filename) == {'bytes': row['artifact_bytes'], 'sha256': row['artifact_sha256']}
                and row['claims'] == {'direct_machine_code': True, 'external_linker_used': kind == 'shared',
                    'fallback_used': False, 'python_emitter_used': False, 'self_hosted': True,
                    'whole_native_delivery_qualified': False}, 'Complete actual native producer binding differs')
    require(object_receipt['output'] == str(executed / 'emitter.o'), 'Actual object output command target differs')
    call = json.loads((directory / 'compiler-invocation.receipt.json').read_text())
    require(call == proof['compiler_invocation'] and call['exit_code'] == 0 and call['timed_out'] is False
            and call['compiler_sha256'] == contract.COMPILER_SHA256 and call['seals'] == 15
            and call['environment'] == {'PATH': ''} and len(call['pass_fds']) == 1
            and call['timeout_seconds'] == 30 and call['seconds'] >= 0
            and call['argv'] == ['/proc/self/fd/' + str(call['pass_fds'][0])], 'Actual held native compiler call differs')
    for name in ('stdin', 'stdout', 'stderr'):
        require(digest((directory / ('compiler-invocation.' + name + '.raw')).read_bytes()) == call[name + '_sha256'],
                'Held native compiler raw stream omitted')
    require((directory / 'compiler-invocation.stdin.raw').read_bytes() == (directory / 'emitter.wire').read_bytes()
            and (directory / 'compiler-invocation.stdout.raw').read_bytes() == (directory / 'emitter.o').read_bytes()
            and not (directory / 'compiler-invocation.stderr.raw').read_bytes(), 'Native producer bytes differ')
    link = json.loads((directory / 'emitter-link.receipt.json').read_text())
    expected_link = [str(Path('/usr/bin/ld').resolve(strict=True)), '-m', 'elf_x86_64', '-shared',
                     '-z', 'defs', '-z', 'noexecstack', '-z', 'relro', '-z', 'now',
                     '--build-id=none', '--hash-style=both', str(executed / 'emitter.o'),
                     '-lc', '-o', str(executed / 'emitter-relinked.so')]
    require(link == proof['emitter_link_receipt'] and link['exit_code'] == 0 and link['timed_out'] is False
            and link['timeout_seconds'] == 30 and link['argv'] == expected_link
            and identity(directory / 'linker.elf')['sha256'] == link['linker_sha256']
            and (directory / 'emitter-relinked.so').read_bytes() == (directory / 'emitter.so').read_bytes()
            and not (directory / 'emitter-link.stdout.raw').read_bytes()
            and not (directory / 'emitter-link.stderr.raw').read_bytes(), 'Actual native object relink omitted')
    require(proof['emitter']['claims']['fallback_used'] is False
            and proof['emitter']['claims']['python_emitter_used'] is False, 'Native emitter selected fallback')
    names = ['exact', 'empty', 'short', 'long', 'wrong', 'empty-output', 'short-output', 'invalid-before-capacity']
    require([r['name'] for r in proof['emitter_calls']] == names, 'Source-owned emitter control roster differs')
    for row in proof['emitter_calls']:
        at = directory / 'emitter-calls' / row['name']
        require(json.loads((at / 'receipt.json').read_text()) == row and row['status'] == 'returned'
                and row['process_exit_code'] == 0 and row['abi_status'] == 0,
                'Actual emitter call did not return')
        before = [(at / (name + '.before.raw')).read_bytes() for name in ('request', 'output', 'scratch')]
        after = [(at / (name + '.after.raw')).read_bytes() for name in ('request', 'output', 'scratch')]
        if row['name'] == 'exact':
            require(row['value'] == contract.IMAGE_BYTES and before[0] == contract.REQUEST
                    and after == [before[0], raw + b'\xa5'*17, before[2]], 'Native emitted image differs')
        else:
            require(row['value'] == 0xfffffffe and after == before, 'Emitter refusal modified caller buffers')


def project(step):
    result = {k: value for k, value in step.items()
              if k not in ('seconds', 'snapshot_hex', 'actual_metadata', 'owner', 'native_mapping_before',
                           'native_mapping_after', 'rows')}
    if 'snapshot_hex' in step:
        words = list(struct.unpack('<16Q', bytes.fromhex(step['snapshot_hex'])))
        # Native arena extent, FD number, inode, path length and internal retry
        # count are owner-specific observations; the complete original body is
        # never instrumented to fake an equivalent retry counter.
        result['snapshot_semantics'] = [words[i] for i in (0, 4, 5, 6, 9, 10, 11, 12, 14, 15)]
    if 'rows' in step:
        result['rows'] = [{key: project(value) for key, value in row.items()} for row in step['rows']]
    return result


def expected_open(scenario):
    errors = {
        'open-readonly-create': (3, 7), 'open-nul': (3, 6), 'open-nul-readonly-create': (3, 6),
        'open-empty': (1, errno.ENOENT), 'open-missing': (1, errno.ENOENT),
        'open-symlink': (1, errno.ELOOP), 'open-hardlink': (3, 2), 'open-directory': (3, 1),
        'open-directory-write': (1, errno.EISDIR), 'open-fifo': (3, 1), 'open-fifo-write': (3, 1),
        'open-mode660': (3, 2), 'open-mode602': (3, 2), 'open-mode000': (1, errno.EACCES),
        'open-foreign-owner': (3, 2), 'open-trailing-slash': (1, errno.ENOTDIR),
        'open-overlong-component': (1, errno.ENAMETOOLONG), 'fault-open-eacces': (1, errno.EACCES),
        'fault-open-eio': (1, errno.EIO), 'fault-warm-statx-eintr': (1, errno.EINTR),
        'fault-warm-statx-eio': (1, errno.EIO),
    }
    kind, detail = errors.get(scenario, (0, 0))
    return kind << 32 | detail


def case(directory, scenario, executed, python, artifacts):
    directory, executed = Path(directory), Path(executed)
    pair = {}
    for backend in ('original', 'native'):
        expected = [python, '-B', '-m', 'hia.platform.worker_journal_file.observe', '--backend', backend,
                    '--artifact', artifacts[backend], '--scenario', scenario, '--output', executed / backend]
        _, streams = command(directory, backend, expected)
        report = json.loads((directory / backend / 'report.json').read_text())
        require(not streams['stdin'] and not streams['stderr']
                and json.loads(streams['stdout']) == {'status': 'PASS', 'scenario': scenario, 'steps': len(report['steps'])},
                'Actual observer output differs: ' + scenario)
        require(report['status'] == 'PASS' and report['scenario'] == scenario and report['backend'] == backend
                and type(report['uid']) is int and report['uid'] > 0
                and report['runtime_host_business_proxy'] is False, 'Actual observation owner differs')
        openings = [r for r in report['steps'] if r['call'] == 'open' and not r.get('warmup')]
        require(len(openings) == 1 and openings[0]['status'] == expected_open(scenario),
                'Actual original open outcome differs from named case: ' + scenario)
        for step in report['steps']:
            require(step.get('output_untouched_on_failure', True) is True, 'Refusal overwrote caller output')
            if step['call'] == 'open' and step['status'] == 0:
                words = struct.unpack('<16Q', bytes.fromhex(step['snapshot_hex']))
                require(words[0] == contract.MAGIC and list(words[7:13]) == step['actual_metadata']
                        and step['descriptor_flags'] & 1 and step['status_flags'] & 0o4000,
                        'Opened descriptor/snapshot/flags evidence differs')
            if step['call'] == 'release':
                require(step['status'] == 0 and step['fd_closed'] == (scenario != 'fault-close-eio'),
                        'Owned descriptor release differs')
                if backend == 'native':
                    require(step['native_mapping_before'] == 0 and step['native_mapping_after'] == [-1, errno.ENOMEM],
                            'Actual native owner lifetime omitted')
        if backend == 'native':
            mapping = report['mapping']
            require(mapping['bytes'] == contract.IMAGE_BYTES and mapping['seals'] == 15 and len(mapping['maps']) == 2
                    and mapping['maps'][0].split()[1] == 'r-xp' and mapping['maps'][1].split()[1] == 'rw-p',
                    'Actual native mapping custody omitted')
        else:
            require(report['mapping'] is None, 'Original observer invented a native mapping')
        if scenario == 'lock-deadline':
            lock = next(r for r in report['steps'] if r['call'] == 'lock_for_io')
            require(lock['status'] == (3 << 32 | 5) and lock['seconds'] >= .5, 'Original fixed lock deadline weakened')
        if scenario == 'lock-delayed-release':
            lock = next(r for r in report['steps'] if r['call'] == 'lock_for_io')
            require(lock['status'] == 0 and lock['seconds'] >= .02, 'Actual delayed lock release omitted')
        checks = [r for r in report['steps'] if r['call'] in ('check_named', 'check_named_at')]
        if scenario in (*NAMED_CASES, *NAMED_AT_CASES) or scenario.startswith('fault-named'):
            errors = {'named-replaced-inode': 3 << 32 | 4, 'named-unlinked': 1 << 32 | errno.ENOENT,
                      'named-symlink': 3 << 32 | 3, 'named-directory': 3 << 32 | 3,
                      'named-at-wrong-inode': 3 << 32 | 4, 'named-at-missing': 1 << 32 | errno.ENOENT,
                      'named-at-nul': 3 << 32 | 6, 'named-at-empty': 1 << 32 | errno.ENOENT,
                      'fault-named-statx-eio': 1 << 32 | errno.EIO,
                      'fault-named-directory-opened-eio': 1 << 32 | errno.EIO,
                      'fault-named-missing-opened-eio': 1 << 32 | errno.ENOENT}
            require(len(checks) == 1 and checks[0]['status'] == errors.get(scenario, 0),
                    'Original named metadata/refusal ordering differs')
        attempts = [r for r in report['steps'] if r['call'] == 'try_lock']
        if scenario in LOCK_CASES or scenario.startswith('fault-flock'):
            failed = {'fault-flock-eintr': errno.EINTR, 'fault-flock-ebadf': errno.EBADF,
                      'fault-flock-eio': errno.EIO}
            for index, attempt in enumerate(attempts):
                code = (2 << 32 | failed[scenario]) if scenario in failed else 0
                acquired = SENTINEL if code else int(scenario not in (
                    'lock-exclusive-conflict', 'lock-shared-conflict', 'fault-flock-again')
                    and not (scenario == 'lock-conversion-conflict' and index == 1))
                require((attempt['status'], attempt['acquired']) == (code, acquired),
                        'Actual original flock result differs')
        if scenario == 'independent-owners':
            rows = next(r['rows'] for r in report['steps'] if r['call'] == 'independent_owners')
            require(len(rows) == 8 and len({r['open']['owner'] for r in rows}) == 8
                    and all(r['open']['status'] == r['release']['status'] == 0 for r in rows),
                    'Independent native/Rust owners omitted')
        pair[backend] = report
    require([project(row) for row in pair['original']['steps']] == [project(row) for row in pair['native']['steps']],
            'Complete original/native operation/effect comparison differs: ' + scenario)
    require(pair['original']['artifact_sha256'] == artifacts['original_sha256']
            and pair['native']['artifact_sha256'] == contract.IMAGE_SHA256, 'Actual compared artifact identity differs')
    return {'name': scenario, 'same_original_result': True, **pair}
