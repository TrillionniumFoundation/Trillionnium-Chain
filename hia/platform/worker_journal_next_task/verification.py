"""Read ordinary transaction evidence without claiming paused independent gates."""
from pathlib import Path
import json
import struct

from hia.platform.worker_journal_next_task import contract, observe, state_parser
from hia.platform.elf_object_storage import verify_retained
from hia.platform.worker_journal_next_task.original import fixture_source, projected_lock, check_metadata, primary_sources, LOCK_SHA256
from hia.platform.worker_journal_next_task import dependency_profile
from hia.platform.worker_journal_next_task.qualification.parser_cases import retained, extended

require = contract.require
sha = contract.digest


def read_json(path):
    return json.loads(Path(path).read_bytes())


def identity(path):
    raw = Path(path).read_bytes()
    return {'bytes': len(raw), 'sha256': sha(raw)}


def command(directory, stem):
    directory = Path(directory)
    receipt = read_json(directory / (stem + '.command.json'))
    for stream in ('stdin', 'stdout', 'stderr'):
        raw = (directory / (stem + '.' + stream + '.raw')).read_bytes()
        require(sha(raw) == receipt[stream + '_sha256'], 'Ordinary process stream identity differs')
    require(receipt['exit_code'] is not None and receipt['timed_out'] is False,
            'Ordinary process lacks a terminal non-timeout observation')
    return receipt


def native(directory):
    directory = Path(directory)
    proof = read_json(directory / 'build.json')
    require(proof['schema'] == 'trnm.worker-journal-next-task-build.v1'
            and proof['status'] == 'PASS' and proof['semantic_qualification_by_this_build'] is False
            and proof['dependency_gates'] == contract.DEPENDENCY_GATES
            and proof['genuine_hia_state_parser'] is True,
            'Ordinary HIA build scope or open dependency gates differ')
    require(proof['entries'] == sorted(contract.ENTRIES)
            and proof['file_image_sha256'] == contract.FILE_IMAGE_SHA256
            and proof['lock_image_sha256'] == contract.LOCK_IMAGE_SHA256,
            'Complete next-task composition identity differs')
    raw = (directory / 'owner.o').read_bytes()
    require(proof['object']['elf'] == contract.inspect_object(raw)
            and {k: proof['object'][k] for k in ('bytes', 'sha256')} == identity(directory / 'owner.o'),
            'Actual HIA object differs from complete reviewed native source')
    require(verify_retained(directory / 'reference-storage') == raw
            and (directory / 'independent-reference.o').read_bytes() == raw,
            'Retained assembler reference differs from the exact complete HIA object')
    for kind, row in proof['artifacts'].items():
        require(kind in ('normal', 'shared')
                and {k: row[k] for k in ('bytes', 'sha256')} == identity(directory / row['filename'])
                and row['elf'] == contract.inspect_linked((directory / row['filename']).read_bytes(), kind),
                'Ordinary linked artifact identity/declared composition shape differs')
    require(set(proof['artifacts']) == {'normal', 'shared'}, 'Both actual product artifact forms are required')
    # These are retained real compiler invocations, not an assertion that the
    # separately paused dynamic-loader readback gate has been completed.
    for selected, expected in ((directory, directory / 'emitter.o'),
                               (directory / 'advance-producer', directory / 'advance.o')):
        receipt = read_json(selected / 'compiler.receipt.json')
        require(receipt['exit_code'] == 0 and receipt['timed_out'] is False and receipt['seals'] == 15
                and receipt['compiler_sha256'] == contract.COMPILER_SHA256
                and sha((selected / 'native-compiler.elf').read_bytes()) == contract.COMPILER_SHA256
                and (selected / 'compiler.stdout.raw').read_bytes() == expected.read_bytes()
                and not (selected / 'compiler.stderr.raw').read_bytes(),
                'Actual fixed HIA compiler invocation/output differs')
        for stream in ('stdin', 'stdout', 'stderr'):
            require(sha((selected / ('compiler.' + stream + '.raw')).read_bytes()) == receipt[stream + '_sha256'],
                    'Retained fixed compiler raw stream differs')
    require(sha((directory / 'advance.o').read_bytes()) == contract.ADVANCE_OBJECT_SHA256
            and sha((directory / 'advance-owned.o').read_bytes()) == contract.ADVANCE_RENAMED_SHA256,
            'Existing actual HIA advance dependency differs')
    parser_shape = state_parser.verify(directory / 'state-parser')
    require(proof['state_parser'] == read_json(directory / 'state-parser/build.json')
            and proof['dependencies']['state_parser'] == parser_shape
            and sha((directory / 'state-parser-owned.o').read_bytes()) == state_parser.RENAMED_SHA256,
            'Actual genuine HIA WorkerState dependency differs')
    require(set(contract.BUILD_INPUTS) <= set(proof['source_inputs']),
            'Complete current native source closure is absent')
    from hia.platform.worker_journal_write import contract as writer
    require(sha((directory / 'writer/owner.o').read_bytes()) == writer.OBJECT_SHA256,
            'Frozen actual HIA writer dependency differs')
    require(verify_retained(directory / 'writer/reference-storage')
            == (directory / 'writer/owner.o').read_bytes(),
            'Retained writer reference storage differs from its unchanged object pin')
    for label, source, renamed, old, new in (
        ('writer', directory / 'writer/owner.o', directory / 'writer-owned.o', '_start', 'trnm_wjw_unused_start'),
        ('advance', directory / 'advance.o', directory / 'advance-owned.o', 'f0', 'trnm_worker_task_state_hia_v1'),
        ('state-parser', directory / 'state-parser/state-parser.o', directory / 'state-parser-owned.o',
         'f0', 'trnm_worker_state_hia_v1'),
    ):
        result = contract.verify_renamed_object(source.read_bytes(), renamed.read_bytes(), old, new)
        require(all(proof['composition_renames'][label][key] == value for key, value in result.items()),
                'Private object symbol namespace changed business bytes')
    require(proof['source_inputs'] == proof['source_after']
            and proof['repository_source_inputs'] == proof['repository_source_after'],
            'Native ordinary build source changed during execution')
    for name, digest in proof['source_inputs'].items():
        require(sha((directory / 'source' / name).read_bytes()) == digest,
                'Native retained construction source differs: ' + name)
    for name, digest in proof['repository_source_inputs'].items():
        require(sha((directory / 'repository-source' / name).read_bytes()) == digest,
                'Native retained repository source differs: ' + name)
    return {'ordinary_construction': 'PASS', 'artifacts': proof['artifacts'],
            'independent_dynamic_loader_gate': 'OPEN', 'c11_cpp17_consumers': 'NOT_EXECUTED'}


def original(directory):
    directory = Path(directory)
    proof = read_json(directory / 'original-build.json')
    require(proof['schema'] == 'trnm.worker-journal-next-task-original-current-build.v1'
            and proof['dependency_profile'] == dependency_profile.profile()
            and proof['full_lock_sha256'] == LOCK_SHA256
            and proof['parser_sources'] == primary_sources()['primary_inputs'],
            'Original current graph/primary-input identity differs')
    driver, declarations = fixture_source()
    require(proof['status'] == 'PASS' and proof['original_operation_bodies_unchanged'] is True
            and proof['original_complete_worker_suite_run'] is False
            and (directory / 'journal-reference.rs').read_bytes() == driver
            and proof['driver_sha256'] == sha(driver)
            and proof['declarations_sha256'] == declarations,
            'Eight complete original helper declarations/derived type differ')
    require(set(declarations) == {'WorkerState', 'parent', 'open_regular', 'try_lock', 'lock_for_io',
                                 'check_named_file', 'lock_snapshot', 'atomic_write', 'next_task_id'},
            'Complete original declaration roster differs')
    require((directory / 'dependencies/Cargo.lock').read_bytes() == projected_lock()
            and proof['projected_lock_sha256'] == sha(projected_lock()),
            'Complete original locked dependency projection differs')
    check_metadata((directory / 'cargo-metadata.stdout.raw').read_bytes())
    for stem in ('rustc-version', 'cargo-metadata', 'cargo-build', 'bin', 'cdylib'):
        receipt = command(directory, stem)
        require(receipt['exit_code'] == 0, 'Original compilation stage did not succeed: ' + stem)
        if stem in ('bin', 'cdylib'):
            require(not (directory / (stem+'.stdout.raw')).read_bytes()
                    and not (directory / (stem+'.stderr.raw')).read_bytes(),
                    'Original exact function compiler emitted unexpected output')
            require('--check-cfg=cfg(worker_task_state_hia)' in receipt['argv']
                    and '--cfg' not in receipt['argv']
                    and not any(value.startswith('--cfg=') for value in receipt['argv']),
                    'Original default Rust business branch was changed')
    for kind, row in proof['artifacts'].items():
        require(kind in ('bin', 'cdylib')
                and identity(directory / row['filename']) == {k: row[k] for k in ('bytes', 'sha256')},
                'Actual original artifact differs')
    require(set(proof['artifacts']) == {'bin', 'cdylib'}, 'Both actual original artifact forms required')
    for name, expected in proof['parser_sources'].items():
        require(identity(directory / 'parser-source' / name) == expected,
                'Retained exact serde parser/derive source differs')
    for name, expected in proof['getrandom_sources'].items():
        require(identity(directory / 'getrandom-source' / name) == expected,
                'Retained original entropy backend source differs')
    return {'original_untouched_functions': len(declarations)-1, 'derived_original_type': True,
            'actual_original_artifacts': proof['artifacts']}


def checked_call(call, raw, magic, parser=False):
    words = call['words']
    require(len(words) == 10 and words[0] == magic
            and struct.unpack('<12Q', bytes.fromhex(call['result_with_guards_hex']))
                == (observe.GUARD, *words, observe.GUARD)
            and bytes.fromhex(call['input_after_hex']) == b'\xc7' + raw + b'\xd9\0',
            'Actual ordinary call storage/result/borrowed input differs')
    if parser:
        require(call['scratch_edges_hex'] == 'b6b600' and 0 <= words[8] <= words[9] <= len(raw),
                'Actual parser scratch guards/token range differ')
    require(type(call['status']) is int and 0 <= call['status'] <= observe.MAX_ID,
            'Ordinary status is not an ABI u64')
    if call['status']:
        require(words[1] == 0, 'Failed original/native transaction exposed an identity')
    else:
        require(words[2:] == [0]*8, 'Successful typed response contains stale diagnostics')
    return observe.core_result(call)


def parser_pairs(original_dir, native_dir):
    original_dir, native_dir = Path(original_dir), Path(native_dir)
    reports = [read_json(root / 'report.json') for root in (original_dir, native_dir)]
    expected_inputs = retained() + extended()
    for backend, root, proof in zip(('original', 'native'), (original_dir, native_dir), reports):
        require(proof['schema'] == 'trnm.worker-journal-next-task-parser-observation.v1'
                and proof['status'] == 'PASS' and proof['backend'] == backend
                and proof['cases'] == len(expected_inputs) == 29546
                and proof['rows_sha256'] == sha((root / 'rows.jsonl').read_bytes())
                and proof['fault_injection'] is False and proof['illegal_memory_write_probe'] is False,
                'Complete ordinary parser observation scope/roster differs')
    names, retained_expected = [], {}
    with (original_dir / 'rows.jsonl').open() as left, (native_dir / 'rows.jsonl').open() as right:
        for name, raw in expected_inputs:
            a, b = json.loads(next(left)), json.loads(next(right))
            require(a['name'] == b['name'] == name and a['input_hex'] == b['input_hex'] == raw.hex(),
                    'Complete original/native parser input order differs')
            actual_original = checked_call(a['call'], raw, observe.PARSE_MAGIC, True)
            actual_native = checked_call(b['call'], raw, observe.PARSE_MAGIC, True)
            diagnostic = a['diagnostic']
            encoded = bytes.fromhex(diagnostic['raw_hex'])
            require(len(encoded) == diagnostic['bytes'] and json.loads(encoded) == diagnostic['value']
                    and 0 < len(encoded) <= diagnostic['capacity'] == len(raw)*8+2048
                    and diagnostic['unused_tail_sha256'] == sha(b'\xa5'*(diagnostic['capacity']+1-len(encoded))+b'\0'),
                    'Actual original diagnostic text/storage evidence differs')
            expected = observe.diagnostic_result(diagnostic['value'])
            require(all(actual_original[key] == value for key, value in expected.items() if key not in ('kind', 'bits')),
                    'Original numeric adapter disagrees with the actual derived error: ' + name)
            require(all(actual_native[key] == value for key, value in expected.items()),
                    'Ordinary HIA parser differs from the actual original derive: ' + name)
            if name.startswith('retained-'):
                retained_expected[name] = expected
            names.append(name)
        require(left.read() == right.read() == '', 'Unaccounted ordinary parser observations')
    roster = sha(('\n'.join(names)+'\n').encode())
    require(all(report['row_roster_sha256'] == roster for report in reports), 'Parser roster digest differs')
    return {'actual_original_native_pairs': len(names), 'retained': 1164, 'extended': 28382,
            'row_roster_sha256': roster}, retained_expected


def normalized_tree(before, after):
    original = {row['path_hex']: row for row in before}
    result = []
    for row in after:
        value = {key: data for key, data in row.items() if key not in ('dev', 'ino', 'size')}
        if row['kind'] == 0o100000:
            value['size'] = row['size']
        old = original.get(row['path_hex'])
        value['same_inode_as_before'] = None if old is None else (old['dev'], old['ino']) == (row['dev'], row['ino'])
        if 'data_hex' in value:
            require(sha(bytes.fromhex(value['data_hex'])) == value['data_sha256']
                    and len(bytes.fromhex(value['data_hex'])) == value['size'],
                    'Actual retained regular-file bytes/size differ')
        result.append(value)
    return result


def normal_tree(tree):
    return normalized_tree([], tree)


def transaction_pairs(original_dir, native_dir, parser_expected):
    original_dir, native_dir = Path(original_dir), Path(native_dir)
    a, b = (read_json(path / 'report.json') for path in (original_dir, native_dir))
    expected_names = [name for name, _ in retained()] + list(observe.FILESYSTEM_CASES)
    for backend, root, proof in (('original', original_dir, a), ('native', native_dir, b)):
        require(proof['schema'] == 'trnm.worker-journal-next-task-transaction-observation.v1'
                and proof['status'] == 'PASS' and proof['backend'] == backend
                and proof['cases'] == len(expected_names)
                and [row['name'] for row in proof['rows']] == expected_names
                and proof['rows'] == [json.loads(line) for line in (root / 'rows.jsonl').read_text().splitlines()]
                and proof['fault_injection'] is False and proof['illegal_memory_write_probe'] is False
                and proof['power_loss_durability_claimed'] is False,
                'Complete ordinary transaction scope/row roster differs')
    by_name = {}
    for left, right in zip(a['rows'], b['rows']):
        name = left['name']
        require(left['raw_path_hex'] == right['raw_path_hex'] and not left['fixture_fds_after']
                and not right['fixture_fds_after'], 'Raw Unix path or actual descriptor lifetime differs: ' + name)
        path = bytes.fromhex(left['raw_path_hex'])
        require(normal_tree(left['before']) == normal_tree(right['before'])
                and normalized_tree(left['before'], left['after']) == normalized_tree(right['before'], right['after']),
                'Actual ordinary file bytes/policy/inode effects differ: ' + name)
        require(len(left['calls']) == len(right['calls']), 'Ordinary call roster differs')
        for one, two in zip(left['calls'], right['calls']):
            checked_call(one, path, observe.NEXT_MAGIC)
            checked_call(two, path, observe.NEXT_MAGIC)
            require((one['status'], one['words'][:6]) == (two['status'], two['words'][:6]),
                    'Complete original/HIA transaction result differs: ' + name)
        if name.startswith('retained-'):
            initial = next(row for row in left['before'] if row['path_hex'] == b'state'.hex())
            raw = bytes.fromhex(initial['data_hex'])
            expected = parser_expected[name]
            if len(raw) > 4096:
                status, value = (3 << 32) | 13, 0
            elif expected['status']:
                status, value = expected['status'], 0
            elif expected['value'] == observe.MAX_ID:
                status, value = (3 << 32) | 14, 0
            else:
                status, value = 0, expected['value'] + 1
            call = left['calls'][0]
            require((call['status'], call['words'][1]) == (status, value),
                    'Metadata/actual cap, exact derive or checked advance precedence differs: ' + name)
            final = next(row for row in left['after'] if row['path_hex'] == b'state'.hex())
            require(bytes.fromhex(final['data_hex']) == (raw if status else observe.canonical(value)),
                    'Refusal changed input or success omitted canonical pretty JSON/LF: ' + name)
            require(((initial['dev'], initial['ino']) == (final['dev'], final['ino'])) == bool(status),
                    'Actual original state replacement lifetime differs: ' + name)
            sidecar = next(row for row in left['after'] if row['path_hex'] == b'.state.snapshot.lock'.hex())
            require(sidecar['kind'] == 0o100000 and sidecar['mode'] == 0o600
                    and sidecar['nlink'] == 1 and sidecar['data_hex'] == '',
                    'Ordinary invalid/successful state omitted the persistent original sidecar')
        if name.startswith('held-'):
            for row in (left, right):
                held = row['held_lock']
                require(held is not None and held['probe_errno'] in (11, 35),
                        'Ordinary contention lacks an independently observed actual held lock')
                if name == 'held-sidecar-deadline':
                    require(row['calls'][0]['status'] == (3 << 32) | 5
                            and 0.45 <= row['calls'][0]['seconds'] < 3,
                            'Held sidecar did not retain one bounded original deadline')
                else:
                    require(row['calls'][0]['status'] == 0 and row['calls'][0]['words'][1] == 42,
                            'Ordinary released sidecar/independent state lock outcome differs')
        by_name[name] = left
    statuses = lambda name: [row['status'] for row in by_name[name]['calls']]
    values = lambda name: [row['words'][1] for row in by_name[name]['calls']]
    require(statuses('concurrent-missing') == [0, 0] and values('concurrent-missing') == [1001, 1002],
            'Two successful ordinary competing calls did not allocate unique consecutive identities')
    require(statuses('concurrent-max-boundary') == [0, (3 << 32) | 14]
            and values('concurrent-max-boundary') == [observe.MAX_ID, 0],
            'Ordinary competing maximum-boundary calls reused or overflowed an identity')
    late = by_name['parent-0300-late-open-error']
    require(late['actual_parent_mode_during_call'] == 0o300
            and statuses(late['name']) == [(1 << 32) | 13, 0]
            and values(late['name']) == [0, 43]
            and bytes.fromhex(late['between_visible_state']['data_hex']) == observe.canonical(42),
            'Actual late parent-open failure lost visible rename/no-reuse semantics')
    failed = by_name['failed-later-work-does-not-reuse']
    require(failed['actual_unrelated_followup_errno'] == 2
            and statuses(failed['name']) == [0, 0] and values(failed['name']) == [42, 43],
            'Ordinary later work failure rolled back/reused an allocated identity')
    require(statuses('state-other-writable-before-capacity') == [(3 << 32) | 2]
            and statuses('sidecar-before-invalid-state') == [(3 << 32) | 2],
            'Original admission precedence changed before state capacity/parsing')
    return {'actual_original_native_pairs': len(expected_names), 'retained_file_inputs': 1164,
            'ordinary_filesystem_lock_cases': len(observe.FILESYSTEM_CASES),
            'concurrent_success_and_deadline_separate': True,
            'visible_late_rename_without_directory_durability_claim': True,
            'power_loss_durability_claimed': False}
