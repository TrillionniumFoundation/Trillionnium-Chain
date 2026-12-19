"""Independently read retained complete journal read, compiler and lifetime observations."""
from pathlib import Path
import errno
import json
import math
import struct

from hia.platform.worker_journal_read import contract, validator
from hia.platform.worker_journal_read.original import (
    DECLARATIONS, CONSTANTS, ORIGINAL_SHA256, digest, fixture_source, identity, require,
)
# Independently reviewed deterministic products of this checked-in emitter and
# the exact compiler. A source change must regenerate and review these pins;
# matching caller-controlled receipt hashes is not sufficient provenance.
CORE_FILE_SHA256 = 'ce1bce3675604c09e28903f5bcd32063949ca7c1358a79b741b9deeff5d121d2'
CORE_SHA256 = '980e465062c31f1b3c1fc7b0bdd323bf003fe293675c6f38b0866a8d7f339115'
WIRE_SHA256 = 'f1ec675cacfd24ccb2e824376c7e2dee5c7038e461683c1a695d5c631a9570b7'
OBJECT_SHA256 = '269262820240501c2306ff3e7ae82e80c5aa6393622bba9b1ab38ec031a1b350'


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
            and proof['declarations_sha256'] == declarations and set(declarations) == set(DECLARATIONS) | set(CONSTANTS)
            and proof['driver_sha256'] == digest(driver)
            and (directory / 'journal-read-reference.rs').read_bytes() == driver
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
    for index, (kind, filename) in enumerate((('bin', 'journal-read-reference'), ('cdylib', 'journal-read-reference.so'))):
        row, streams = command(directory, kind)
        externs = []
        for name in ('anyhow', 'rustix'):
            selected = [key for key in retained if '/lib' + name + '-' in key and key.endswith('.rlib')]
            require(len(selected) == 1, 'Ambiguous retained original dependency')
            externs += ['--extern', name + '=' + str(executed / selected[0])]
        expected = [rustc, '--edition=2021', '-Dwarnings', '--crate-type=' + kind,
                    str(executed / 'journal-read-reference.rs'), '-L',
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
    require(proof['schema'] == 'trnm.worker-journal-read-build.v1' and proof['status'] == 'PASS'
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
    text = validator.verify(directory / 'validator', proof['validator'], sources, executed / 'validator')
    require(raw[contract.VALIDATOR_IMAGE_AT:contract.VALIDATOR_IMAGE_AT+len(text)] == text
            and (directory / 'adapter.text').read_bytes() == raw[contract.ENTRY:contract.FILE_IMAGE_AT]
            and identity(directory / 'adapter.text') == {'bytes': contract.BODY_BYTES,
                                                        'sha256': contract.BODY_SHA256}
            and identity(directory / 'source/platform/worker_journal_read/adapter_linux_x64.S')['sha256']
                == contract.ASSEMBLY_SHA256, 'Actual HIA validator and reviewed I/O composition differs')
    from hia.tools.ml_dsa_original import boundary_inputs
    from hia.platform.worker_journal_read.original import ROOT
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
    emitter_name = 'platform/worker_journal_read/emitter.hepta'
    emitter_bytes = (directory / 'source' / emitter_name).read_bytes()
    manifest = json.loads((directory / 'source/components.json').read_text())
    require(manifest['includes'].get(emitter_name, []) == [], 'Unexpected emitter source composition')
    # The checked composition driver normalizes trailing source whitespace even
    # when the emitter includes no other functions. Retain the raw source hash
    # separately and independently derive the exact composed compiler input.
    expected_chain = {'backend': 'selfhost', 'composed_source_sha256': digest(emitter_bytes.rstrip() + b'\n'),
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
            require(row['value'] == contract.IMAGE_BYTES and before[0] == contract.REQUEST + text
                    and after == [before[0], raw + b'\xa5'*17, before[2]], 'Native emitted image differs')
        else:
            require(row['value'] == 0xfffffffe and after == before, 'Emitter refusal modified caller buffers')



def controlled_io(report, directory, scenario):
    from hia.platform.worker_journal_read.observe import ActualControl, RACE_CASES, FAULT_CASES, mutated_bytes
    controller = report['kernel_control']
    if scenario not in (*RACE_CASES, *FAULT_CASES):
        require(controller is None, 'Unexpected controlled I/O')
        return
    require(controller['name'] == scenario and type(controller['tid']) is int and controller['tid'] > 0
            and controller['successful_io_fabricated'] is False and controller['actual_action_count'] == 1,
            'Actual bounded syscall control omitted')
    count = len(ActualControl.NUMBERS)
    rows = [(0x20, 0, 0, 0)] + [(0x15, count-i, 0, nr) for i, nr in enumerate(ActualControl.NUMBERS)] + [
        (6, 0, 0, 0x7fff0000), (6, 0, 0, 0x7fc00000)]
    require(controller['filter_hex'] == b''.join(struct.pack('<HBBI', *row) for row in rows).hex(),
            'Actual syscall filter differs')
    actions = []
    for event in controller['events']:
        identifier, tid, flags, nr, arch, ip, *args = struct.unpack('<QIIiIQ6Q', bytes.fromhex(event['request_hex']))
        reply_id, value, error, reply_flags = struct.unpack('<QqiI', bytes.fromhex(event['response_hex']))
        require(identifier > 0 and identifier == reply_id and tid == controller['tid'] and flags == 0
                and nr in ActualControl.NUMBERS and arch == 0xc000003e and ip > 0
                and nr == event['syscall'] and args == event['arguments']
                and value == 0 and error == -event['errno']
                and reply_flags == (0 if error else 1)
                and event['continue_actual_io'] == (error == 0),
                'Actual syscall notification/continuation bytes differ')
        if event['action'] is not None:
            actions.append(event['action'])
    require(len(actions) == 1, 'Exactly one actual controlled action is required')
    action = actions[0]
    if scenario in ('grow-after-metadata', 'shrink-after-metadata', 'grow-over-capacity'):
        before, after = (Path(directory) / 'mutation.before.raw'), (Path(directory) / 'mutation.after.raw')
        require(action == {'kind': 'actual-inode-content-mutation-before-seek',
                           'before': identity(before), 'after': identity(after)}
                and after.read_bytes() == mutated_bytes(scenario),
                'Actual retained inode content mutation differs')
    elif scenario in RACE_CASES:
        require(action['kind'] == 'actual-named-inode-change'
                and action['named_check_ordinal'] == (1 if scenario == 'raw-replace-before-name' else 2)
                and (action['after'] is None or action['before'][:2] != action['after'][:2]),
                'Actual named inode change/check ordering differs')
    else:
        number = {'eintr': errno.EINTR, 'eio': errno.EIO, 'ebadf': errno.EBADF,
                  'eagain': errno.EAGAIN, 'eacces': errno.EACCES, 'enoent': errno.ENOENT}[scenario.rsplit('-', 1)[1]]
        require(action == {'kind': 'actual-kernel-errno-once', 'errno': number},
                'Actual one-shot errno control differs')


def _result(report, directory, expected_result, controlled):
    result = report['result']
    words = list(struct.unpack('<16Q', bytes.fromhex(result['snapshot_hex'])))
    data_path = Path(directory) / 'result.data.raw'
    observed = identity(data_path)
    require(observed == result['data'] and observed == {k: expected_result[k] for k in ('bytes', 'sha256')}
            and words[0] == contract.MAGIC and words[3] == observed['bytes']
            and words[4] == expected_result['rows']
            and words[10:12] == [contract.MAX_BYTES, contract.MAX_RECORDS]
            and words[13:] == [0, 0, 0] and result['zero_capacity_at_end'] is True
            and result['invalid_offset_atomic'] is True and result['release']['status'] == 0,
            'Actual complete result data/record bounds differ')
    chunks, offset = [], 0
    with data_path.open('rb') as stream:
        while True:
            raw = stream.read(contract.READ_CHUNK_BYTES)
            if not raw:
                break
            chunks.append({'offset': offset, 'bytes': len(raw), 'sha256': digest(raw), 'canary_unchanged': True})
            offset += len(raw)
    require(result['chunks'] == chunks, 'Actual chunk spans/canaries differ')
    if report['backend'] == 'native':
        require(words[1] in (contract.RESULT_BYTES, contract.EMPTY_RESULT_BYTES)
                and words[2] == contract.DATA_AT and words[6] == words[3] and words[9] == 1
                and result['view_pointer'] == result['owner'] + contract.DATA_AT
                and result['readonly_maps'] and all(row.split()[1] == 'r--p' for row in result['readonly_maps'])
                and result['release']['native_mapping_before'] == 0
                and result['release']['native_mapping_after'] == [-1, errno.ENOMEM]
                and result['fork_probe_omitted_for_active_notifier'] == controlled,
                'Actual immutable result mapping/lifetime differs')
        protection = result['actual_write_protection']
        if controlled:
            require(protection is None, 'Active notifier must not inherit the filter in a write-probe child')
        else:
            require(protection['pid'] > 0 and protection['waited_pid'] == protection['pid']
                    and protection['signal'] == 11 and protection['wait_status'] & 127 == 11
                    and protection['core_limit_bytes'] == 0
                    and protection['attempted_pointer'] == result['view_pointer'],
                    'Actual immutable result write protection observation omitted')
        if report['call'] == 'read_raw':
            require(report['raw_native_source_closed_before_result_use'] is True,
                    'Raw read source descriptor lifetime differs')


def case(directory, scenario, executed, python, artifacts):
    from hia.platform.worker_journal_read.observe import expected, RACE_CASES, FAULT_CASES
    directory, executed = Path(directory), Path(executed)
    expected_result = expected(scenario)
    pair = {}
    controlled = scenario in (*RACE_CASES, *FAULT_CASES)
    for backend in ('original', 'native'):
        argv = [python, '-B', '-m', 'hia.platform.worker_journal_read.observe', '--backend', backend,
                '--artifact', artifacts[backend], '--scenario', scenario, '--output', executed / backend]
        _, streams = command(directory, backend, argv)
        report = json.loads((directory / backend / 'report.json').read_text())
        require(not streams['stdin'] and not streams['stdout'] and not streams['stderr'],
                'Actual isolated observer did not finish cleanly: ' + scenario)
        require(report['schema'] == 'trnm.worker-journal-read-observation.v1' and report['status'] == 'PASS'
                and report['backend'] == backend and report['scenario'] == scenario
                and type(report['uid']) is int and report['uid'] > 0
                and report['runtime_host_business_proxy'] is False and report['successful_io_fabricated'] is False
                and report['original_operation_bodies_unchanged'] == (backend == 'original'),
                'Actual read observer identity differs')
        require(report['read']['status'] == expected_result['status']
                and report['read']['utf8_detail'] == expected_result['utf8_detail']
                and report['read']['owner_output_untouched_on_failure'] is True
                and report['descriptors_before'] == report['descriptors_after']
                and report['initial_fixture'] == expected_result['initial_fixture']
                and identity(directory / backend / 'input.before.raw') == expected_result['initial_fixture'],
                'Original read precedence/output/descriptor effects differ: ' + scenario)
        if scenario == 'raw-lock-exclusive':
            require(report['read']['seconds'] >= .5, 'Fixed 500ms lock deadline weakened')
        artifact_hash = artifacts['original_sha256'] if backend == 'original' else contract.IMAGE_SHA256
        require(report['artifact_sha256'] == artifact_hash
                and report['held_artifact']['sha256'] == artifact_hash
                and report['held_artifact']['seals'] == 15,
                'Actual compared executable custody differs')
        if backend == 'native':
            mapping = report['mapping']
            require(mapping['bytes'] == contract.IMAGE_BYTES and mapping['seals'] == 15 and len(mapping['maps']) == 2
                    and mapping['maps'][0].split()[1] == 'r-xp' and mapping['maps'][1].split()[1] == 'rw-p',
                    'Actual read image mapping permissions differ')
        else:
            require(report['mapping'] is None, 'Original observer invented native memory mapping')
        if expected_result['status']:
            require(report['result'] is None, 'Refused read published a result')
        else:
            _result(report, directory / backend, expected_result['result'], controlled)
        controlled_io(report, directory / backend, scenario)
        pair[backend] = report
    for name in ('call', 'offset_before', 'offset_after', 'borrowed_fd_still_live',
                 'result_retained_after_file_release_and_unlink'):
        require(pair['original'][name] == pair['native'][name], 'Actual original/native read effect differs: ' + name)
    return {'name': scenario, 'same_original_result': True, **pair}
