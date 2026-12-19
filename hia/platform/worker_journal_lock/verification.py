"""Independently read retained compiler, file, lock and lifetime observations."""
from pathlib import Path
import errno
import json
import math
import os
import stat
import struct

from hia.platform.worker_journal_lock import contract
from hia.platform.worker_journal_lock.original import (
    DECLARATIONS, ORIGINAL_SHA256, STD_SOURCE_SHA256, digest, fixture_source, identity, require,
)
from hia.platform.worker_journal_lock.observe import (
    SCENARIOS, SENTINEL, MAX64,
)

# Independently reviewed deterministic products of this checked-in emitter and
# the exact compiler. A source change must regenerate and review these pins;
# matching caller-controlled receipt hashes is not sufficient provenance.
CORE_FILE_SHA256 = '62a6f8553c60eede1fc937e0795d9b6adafd69d9894211044a75bbff54ebd421'
CORE_SHA256 = 'c420357e269530314cd7716d388c0511a5ae925896ad111acf5373cefeb19547'
WIRE_SHA256 = '75e84cccc06d1acd8f625ba1a6c1c66a936ca27fc69e13899c8655f026812bc5'
OBJECT_SHA256 = '6ba1eebf42a6054590fae7014c40f38a39eefb59198218bfdc3a273bd7de1eaa'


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
            and (directory / 'journal-lock-reference.rs').read_bytes() == driver
            and proof['original_operation_bodies_unchanged'] is True
            and proof['original_complete_worker_suite_run'] is False,
            'Complete byte-identical original helper construction omitted')
    require(proof['rust_std_sources_recompiled'] is False
            and set(proof['rust_std_sources']) == set(STD_SOURCE_SHA256),
            'Mandatory original directory/path standard source roster differs')
    for name, value in STD_SOURCE_SHA256.items():
        require(proof['rust_std_sources'][name] == identity(directory / 'rust-std-source' / name)
                and proof['rust_std_sources'][name]['sha256'] == value,
                'Exact original directory/path standard source differs: ' + name)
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
    for index, (kind, filename) in enumerate((('bin', 'journal-lock-reference'), ('cdylib', 'journal-lock-reference.so'))):
        row, streams = command(directory, kind)
        externs = []
        for name in ('anyhow', 'rustix'):
            selected = [key for key in retained if '/lib' + name + '-' in key and key.endswith('.rlib')]
            require(len(selected) == 1, 'Ambiguous retained original dependency')
            externs += ['--extern', name + '=' + str(executed / selected[0])]
        expected = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind,
                    str(executed / 'journal-lock-reference.rs'), '-L',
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
    require(proof['schema'] == 'trnm.worker-journal-lock-build.v1' and proof['status'] == 'PASS'
            and proof['artifact'] == {'bytes': len(raw), 'sha256': digest(raw), 'elf': inspection}
            and proof['entries'] == contract.ENTRIES
            and proof['file_entries'] == contract.FILE_ENTRIES
            and proof['file_composition_entries'] == contract.FILE_COMPOSITION_ENTRIES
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
    from hia.platform.worker_journal_lock.original import ROOT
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
    emitter_name = 'platform/worker_journal_lock/emitter.hepta'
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


def expected_status(scenario):
    kind, name = scenario.split('-', 1)
    if name in ('nul-leaf', 'nul-parent'):
        return 3 << 32 | 6
    if name == 'nul-before-dotdot':
        return 3 << 32 | (6 if kind == 'try' else 11)
    if name in ('empty', 'dot', 'dotdot'):
        return (3 << 32 | 11) if kind == 'snapshot' else (1 << 32 | (
            errno.ENOENT if name == 'empty' else errno.EISDIR))
    if kind == 'try' and name in ('trailing-slash', 'trailing-dot'):
        return 1 << 32 | (errno.EISDIR if name == 'trailing-slash' else errno.ENOENT)
    errors = {'parent-file': errno.EEXIST, 'parent-file-intermediate': errno.ENOTDIR,
              'parent-symlink-file': errno.EEXIST, 'parent-dangling': errno.EEXIST,
              'parent-loop': errno.EEXIST, 'leaf-directory': errno.EISDIR,
              'leaf-symlink': errno.ELOOP, 'overlong-leaf': errno.ENAMETOOLONG}
    if name in errors:
        return 1 << 32 | errors[name]
    if name in ('leaf-hardlink', 'leaf-writable'):
        return 3 << 32 | 2
    return 0


def projected(report):
    rows = []
    for step in report['operations']:
        if step['action'] == 'release':
            rows.append({k: step[k] for k in ('action', 'status', 'actual_fd_closed')})
            continue
        row = {key: step[key] for key in ('action', 'path_hex', 'status', 'acquired',
                                         'owner_present', 'input_unchanged')}
        if 'observation' in step:
            observed, words = step['observation'], step['observation']['words']
            row['observation'] = {
                'magic': words[0], 'path_length': words[2], 'mode': words[5],
                'nlink': words[6], 'uid': words[7], 'size': words[8],
                'writable_create_lock_mode': words[9:], 'flags': observed['flags'],
                'fd_flags': observed['fd_flags'],
                'resolved_private_path_hex': observed['resolved_private_path_hex'],
            }
        rows.append(row)
    return {'scenario': report['scenario'], 'operations': rows,
            'before': report['before'], 'after': report['after'],
            'stable_inode_on_reacquisition': report.get('stable_inode_on_reacquisition')}


def check_tree(report, scenario):
    kind, name = scenario.split('-', 1)
    before = {bytes.fromhex(row['path_hex']): row for row in report['before']}
    after = {bytes.fromhex(row['path_hex']): row for row in report['after']}
    require(len(before) == len(report['before']) and len(after) == len(report['after'])
            and list(before) == sorted(before) and list(after) == sorted(after),
            'Actual private filesystem roster is ambiguous')
    for raw_path, row in after.items():
        require(raw_path and not raw_path.startswith(b'/') and b'..' not in raw_path.split(b'/')
                and row['kind'] in ('file', 'directory', 'symlink')
                and type(row['uid']) is int and 0 <= row['uid'] < 1 << 32
                and type(row['mode']) is int and 0 <= row['mode'] <= 0o7777
                and type(row['nlink']) is int and row['nlink'] > 0,
                'Invalid actual private filesystem metadata')
        if row['kind'] == 'file':
            require(row['bytes'] == len(bytes.fromhex(row['data_hex'])) <= 4096,
                    'Actual retained file contents differ')
        if raw_path in before:
            # Creating a nested directory legitimately changes its parent nlink.
            old = before[raw_path]
            require({k: v for k, v in row.items() if k != 'nlink'} ==
                    {k: v for k, v in old.items() if k != 'nlink'}
                    and (row['nlink'] == old['nlink'] or row['kind'] == 'directory'),
                    'Existing lock, destination or parent bytes/mode changed')
    require(set(before) <= set(after), 'Constructor removed an existing private fixture')
    leaf = b'lock' if kind == 'try' else b'.state.snapshot.lock'
    new = {}
    success = expected_status(scenario) == 0
    if success and name not in ('existing',):
        target = leaf
        if name in ('nested', 'umask-077', 'umask-002'):
            new.update({b'new': 'directory', b'new/deep': 'directory'})
            target = b'new/deep/' + leaf
        elif name == 'raw-bytes':
            new[b'dir-\xff'] = 'directory'
            target = b'dir-\xff/' + (b'lock-\xfe' if kind == 'try' else b'.state-\xfe.snapshot.lock')
        elif name == 'dot-relative':
            new[b'parent'] = 'directory'; target = b'parent/' + leaf
        elif name == 'repeat-separator':
            new.update({b'a': 'directory', b'a/b': 'directory'}); target = b'a/b/' + leaf
        elif name == 'parent-dotdot':
            new[b'made'] = 'directory'
        elif name in ('parent-symlink-directory', 'parent-symlink-nested'):
            target = b'actual/' + leaf
            if name.endswith('nested'):
                new[b'actual/deeper'] = 'directory'; target = b'actual/deeper/' + leaf
        elif name == 'parent-mode':
            target = b'shared-parent/' + leaf
        new[target] = 'file'
        if name == 'independent-owners':
            new[b'another-lock' if kind == 'try' else b'.another-state.snapshot.lock'] = 'file'
    elif name == 'nul-leaf':
        new[b'new'] = 'directory'
    elif name == 'overlong-leaf':
        new[b'created'] = 'directory'
    require(set(after) - set(before) == set(new), 'Directory/file side effects differ from complete original contract')
    mask = 0o077 if name == 'umask-077' else 0o002 if name == 'umask-002' else 0o022
    require(report['umask'] == mask, 'Actual constructor umask differs')
    for path, expected_kind in new.items():
        row = after[path]
        require(row['kind'] == expected_kind and row['mode'] ==
                ((0o777 if expected_kind == 'directory' else 0o600) & ~mask),
                'Actual created mode does not preserve mkdir/open and umask')
        if expected_kind == 'file':
            require(row['nlink'] == 1 and row['bytes'] == 0 and row['data_hex'] == '',
                    'Constructor truncated or invented lock bytes')


def case(directory, scenario, executed, python, artifacts):
    directory, executed = Path(directory), Path(executed)
    require(scenario in SCENARIOS, 'Unknown full lock scenario')
    kind, name = scenario.split('-', 1)
    pair = {}
    for backend in ('original', 'native'):
        expected = [python, '-B', '-m', 'hia.platform.worker_journal_lock.observe',
                    '--backend', backend, '--artifact', artifacts[backend], '--scenario', scenario,
                    '--output', str(executed / backend)]
        _, streams = command(directory, backend, expected)
        report = json.loads((directory / backend / 'observation.json').read_text())
        require(report['schema'] == 'trnm.worker-journal-lock-observation.v1'
                and report['status'] == 'PASS' and report['backend'] == backend
                and report['scenario'] == scenario and report['owners_remaining'] == 0
                and report['artifact'] == artifacts[backend + '_identity']
                and all(report[field] is False for field in
                        ('runtime_host_business_proxy', 'fault_injection', 'memory_write_fault_probe'))
                and not streams['stdin'] and not streams['stderr'], 'Actual ordinary-kernel lock observation differs')
        operations = report['operations']
        expected_statuses = [expected_status(scenario)]
        if name == 'contention':
            actions = [kind, kind, 'release', kind, 'release']
            expected_statuses = [0, 0 if kind == 'try' else 3 << 32 | 5, 0]
        elif name == 'independent-owners':
            actions = [kind, kind, 'release', 'release']; expected_statuses = [0, 0]
        else:
            actions = [kind] + (['release'] if expected_statuses[0] == 0 else [])
        require([row['action'] for row in operations] == actions,
                'Complete constructor/cleanup operation roster differs')
        constructors = [row for row in operations if row['action'] == kind]
        require([row['status'] for row in constructors] == expected_statuses,
                'Original/native errno or semantic priority differs')
        live = set()
        for row in operations:
            if row['action'] == 'release':
                require(row['status'] == 0 and row['actual_fd_closed'] is True and row['owner'] in live,
                        'Actual original descriptor release omitted')
                live.remove(row['owner'])
                if backend == 'native':
                    require(len(row['native_owner_maps_before']) == 1
                            and row['native_owner_maps_before'][0].split()[1] == 'rw-p'
                            and row['native_owner_maps_after'] == [], 'Native owner allocation remained live')
                else:
                    require(row['native_owner_maps_before'] is None and row['native_owner_maps_after'] is None,
                            'Original owner must not claim native arena observations')
                continue
            require(row['input_unchanged'] is True and type(row['elapsed_ns']) is int
                    and row['elapsed_ns'] >= 0 and row['output_sentinel'] == SENTINEL,
                    'Actual input/output/lifetime observation omitted')
            busy = name == 'contention' and row is constructors[1]
            published = row['status'] == 0 and not busy
            require(row['owner_present'] is published and row['acquired'] ==
                    (1 if published and kind == 'try' else 0 if busy and kind == 'try' else MAX64),
                    'Busy/error publication is not the original Option/File boundary')
            if not published:
                require(row['owner_output'] == SENTINEL and 'observation' not in row,
                        'Refused construction changed output slots')
                if busy and kind == 'snapshot':
                    require(row['elapsed_ns'] >= 450_000_000, 'Original bounded lock returned before its deadline')
                continue
            require(row['owner_output'] not in (0, None, SENTINEL) and row['owner_output'] not in live,
                    'Published owner is absent or aliases another owner')
            live.add(row['owner_output'])
            obs, words = row['observation'], row['observation']['words']
            require(len(words) == 12 and all(type(value) is int and 0 <= value <= MAX64 for value in words)
                    and words[0] == contract.MAGIC and words[3:9] == obs['actual_fd_metadata']
                    and stat.S_ISREG(words[5]) and words[6] == 1 and words[9:] == [1, 1, 2]
                    and (words[5] & 0o022) == 0 and obs['fd_flags'] == 1
                    and obs['flags'] & os.O_ACCMODE == os.O_RDWR
                    and obs['flags'] & os.O_NONBLOCK and obs['flags'] & os.O_NOFOLLOW,
                    'Real metadata, descriptor flags or exclusive owner state differs')
            require(bytes.fromhex(obs['resolved_private_path_hex']) in
                    {bytes.fromhex(item['path_hex']) for item in report['after']},
                    'Owned descriptor was not a retained private inode')
        require(not live, 'Published owner cleanup roster incomplete')
        if name == 'contention':
            require(report['stable_inode_on_reacquisition'] is True and
                    constructors[0]['observation']['words'][3:5] == constructors[2]['observation']['words'][3:5],
                    'Persistent sidecar was replaced during reacquisition')
        if backend == 'native':
            maps = report['native_maps']
            require(len(maps) == 2 and [line.split()[1] for line in maps] == ['r-xp', 'rw-p']
                    and report['native_statx_state'] in (0, 1, 2), 'Native image/cache observation omitted')
        else:
            require(report['native_maps'] == [] and report['native_statx_state'] is None,
                    'Original fixture invented native state')
        check_tree(report, scenario)
        require(report['normalized'] == projected(report) and
                json.loads(streams['stdout']) == {'status': 'PASS', 'scenario': scenario,
                                                 'normalized': projected(report)},
                'Retained actual observer output differs from independently reconstructed result')
        pair[backend] = report
    require(projected(pair['original']) == projected(pair['native']), 'Complete original/native effects differ')
    return {'name': scenario, 'same_original_result': True, **pair}
