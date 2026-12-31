#!/usr/bin/env python3
'Execute retained generation-checkpoint-v22 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
import argparse
import importlib
import json
from pathlib import Path
import stat
import sys
import traceback

import hia_exact_ci_inputs as inputs
import hia_current_profiles_current_v48_v64 as current_profile
import run_generation_witness_request_v16 as original_lineage

ROOT = Path(__file__).resolve().parents[2]
PROFILE = Path('hia/platform/generation_owned_mutation_v22')
ENTRY = 'trnm_generation_owned_mutation_v22_checkpoint'
CI_FILES = ('scripts/ci/run_generation_checkpoint_v22.py',
            '.github/workflows/generation-checkpoint-v22.yml')
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-checkpoint-v22'))
CASES = ('empty', 'prepared', 'two_records', 'cancelled',
         'head_mismatch', 'payload_root_mismatch')
COUNTS = {'actual_native_checkpoint_reads': 12, 'actual_valid_checkpoints': 8,
          'actual_invalid_history_refusals': 4, 'actual_original_checkpoint_calls': 6,
          'actual_same_path_history_changes_observed': 6}
TRUE_FLAGS = ('all_native_calls_before_original', 'source_interval_unchanged',
              'original_source_interval_unchanged')
FALSE_FLAGS = ('all_error_domains_qualified', 'old_native_images_reused',
               'oracle_result_supplied_to_native', 'witness_callback_used',
               'fixture_mutation_is_production_mutation', 'mutation_coordinator_qualified',
               'whole_chain_native', 'production_activation')
NATIVE_OBJECTS = ('v11-step-private.o', 'v11-snapshot-private.o',
                  'checkpoint-gate-private.o', 'checkpoint-carrier.o')
PROVIDER_OBJECTS = ('provider-sqlite.o', 'provider-witness.o', 'provider-provider.o')
LINK_FLAGS = '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--no-relax,-Bsymbolic-functions'


def exact(actual, expected, reason):
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), reason)


def file_identity(path):
    path = Path(path)
    info = path.lstat()
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Ordinary canonical evidence file required: ' + str(path))
    return inputs.identity(path)


def check_commands(directory, commands, root):
    streams = []
    for index, row in enumerate(commands):
        inputs.require(row['cwd'] == str(root) and type(row['returncode']) is int
                       and row['returncode'] == 0 and row['timed_out'] is False,
                       'Actual command failed or used another producer')
        record = {}
        for stream in ('stdout', 'stderr'):
            name = 'command-' + str(index).zfill(3) + '.' + stream + '.raw'
            exact(row[stream]['path'], name, 'Actual command stream name differs')
            record[stream] = file_identity(directory / name)
            exact(record[stream], {key: row[stream][key] for key in ('bytes', 'sha256')},
                  'Actual command stream changed')
        file_identity(directory / ('command-' + str(index).zfill(3) + '.stdin.raw'))
        streams.append(record)
    return streams


def check_build(gate, backend, expected, root):
    from hia.platform.generation_witness_constructor_v17.link_readback import check_object
    from hia.platform.generation_sqlite_owner_v2.link_readback import Image, check_linked_provider

    directory = gate / (backend + '-build')
    exact(file_identity(directory / 'build.json'), expected['receipt'], 'Actual build receipt changed')
    build = json.loads((directory / 'build.json').read_bytes())
    required = {'schema': 'trnm.generation-checkpoint-native-build.v22',
                'status': 'NATIVE_CHECKPOINT_EMITTED_NOT_EXECUTED', 'backend': backend,
                'native_object_count': 4, 'provider_object_count': 3,
                'source_interval_unchanged': True, 'runtime_c_carrier': False,
                'witness_response_invented': False, 'native_cases_executed': False,
                'mutation_coordinator_qualified': False, 'whole_chain_native': False,
                'production_activation': False}
    exact({key: build[key] for key in required}, required, 'Checkpoint build scope differs')
    image = directory / 'generation-checkpoint-v22.so'
    exact(build['image'], str(image), 'Native image path differs')
    exact(file_identity(image), expected['image'], 'Actual checkpoint image changed')
    exact(build['image_identity'], expected['image'], 'Image receipt differs')
    exact(build['public_exports'], [ENTRY], 'Checkpoint export surface differs')
    inputs.require(set(build['dependency_objects']) == set(NATIVE_OBJECTS)
                   and set(build['provider_objects']) == set(PROVIDER_OBJECTS)
                   and set(build['linked_machine_readback']) == set(NATIVE_OBJECTS),
                   'Actual linked object roster differs')
    for group in ('dependency_objects', 'provider_objects'):
        for name, identity in build[group].items():
            exact(file_identity(directory / name), identity, 'Actual linked object changed')
    permitted = {'trnm_task_provider', 'trnm_task_provider_new',
                 'trnm_task_provider_reset', 'trnm_task_provider_free'}
    for name in NATIVE_OBJECTS:
        object_image = Image((directory / name).read_bytes(), 1)
        permitted |= {symbol[0] for table in object_image.tables.values()
                      for symbol in table if symbol[0] and symbol[2]}
    raw = image.read_bytes()
    anchors = ('trnm_generation_current_v11_step', 'trnm_generation_current_v11_snapshot',
               ENTRY + '_gate', ENTRY)
    for name, anchor in zip(NATIVE_OBJECTS, anchors):
        actual = check_object(raw, (directory / name).read_bytes(), anchor, permitted)
        exact(actual, build['linked_machine_readback'][name], 'Linked HIA instructions/relocations changed')
        inputs.require(actual['actual_native_targets_bound_inside_image'] is True
                       and actual['complete_text_equal_after_exact_relocations'] is True,
                       'Complete HIA machine readback is missing')
    exact(check_linked_provider(raw, (directory / 'provider-provider.o').read_bytes(),
          (directory / 'provider-witness.o').read_bytes(), (directory / 'provider-sqlite.o').read_bytes()),
          build['sqlite_direct_targets'], 'Actual provider machine readback changed')
    carrier = build['carrier']
    inputs.require(carrier['assembler_reference_linked'] is False
                   and carrier['actual_native_carrier_linked'] is True
                   and carrier['native_execution']['status'] == 'PASS'
                   and carrier['native_execution']['actual_native_emission'] is True
                   and carrier['native_execution']['sealed_memfd'] is True
                   and carrier['native_build']['claims']['fallback_used'] is False
                   and build['gate']['build']['claims']['fallback_used'] is False
                   and build['gate']['private_rename_text_equal'] is True,
                   'Actual native gate/carrier emission is missing')
    exact(file_identity(directory / 'checkpoint-carrier.o')['sha256'],
          carrier['authoring']['object_sha256'], 'Emitted carrier differs from authoring identity')
    inputs.require((directory / 'checkpoint-carrier.o').read_bytes() ==
                   (directory / 'checkpoint-reference.o').read_bytes(), 'Carrier reference differs')
    exact(file_identity(directory / 'native-readback-dependency/build.json'),
          build['predecessor_build'], 'Actual fresh V11 build receipt changed')
    commands = build['commands']
    inputs.require(len(commands) == 10, 'Checkpoint build command census differs')
    streams = check_commands(directory, commands, root)
    exact([row['timeout_seconds'] for row in commands], [60] * 10, 'Build time budgets differ')
    exact(commands[0]['argv'], ['bash', str(root / 'scripts/project-preflight.sh')], 'Build preflight differs')
    links = [row['argv'] for row in commands if '-shared' in row['argv']]
    exact(links, [['/usr/bin/cc', '-shared', LINK_FLAGS,
          '-Wl,--version-script=' + str(root / PROFILE / 'checkpoint-exports.map'),
          *(str(directory / name) for name in NATIVE_OBJECTS + PROVIDER_OBJECTS),
          '-lm', '-ldl', '-lpthread', '-o', str(image)]], 'Checkpoint link command differs')
    exact(commands[-1]['argv'], ['/usr/bin/nm', '-D', '--defined-only', str(image)], 'Actual export probe differs')
    exports = {line.split()[-1] for line in (directory / 'command-009.stdout.raw').read_text().splitlines()
               if line.strip()}
    exact(sorted(exports), [ENTRY], 'Actual image contains another public entry')
    return {'streams': streams, 'sources': build['sources']}


def validate_observation(gate, observed, original_root, *, producer_root=ROOT):
    """Recheck retained actual bytes; the caller separately binds their source interval."""
    gate, root = Path(gate), Path(producer_root)
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    module = importlib.import_module('hia.platform.generation_owned_mutation_v22.checkpoint_qualify')
    fixture_module = importlib.import_module('hia.platform.generation_owned_mutation_v22.checkpoint_fixtures')
    expected_keys = {'schema', 'status', 'sources', 'commands', 'native', 'original',
                     'original_build', 'original_source', 'builds', *COUNTS, *TRUE_FLAGS, *FALSE_FLAGS}
    inputs.require(set(observed) == expected_keys, 'Checkpoint result schema keys differ')
    exact(observed['schema'], 'trnm.generation-checkpoint-qualification.v22', 'Wrong checkpoint schema')
    exact(observed['status'], 'CHECKPOINT_DOMAIN_PASS', 'Actual checkpoint gate did not pass')
    exact({key: observed[key] for key in COUNTS}, COUNTS, 'Actual checkpoint census differs')
    for flag in TRUE_FLAGS:
        inputs.require(observed[flag] is True, 'Missing checkpoint observation: ' + flag)
    for flag in FALSE_FLAGS:
        inputs.require(observed[flag] is False, 'Checkpoint scope changed: ' + flag)
    inputs.require(set(observed['builds']) == set(observed['native']) == {'selfhost', 'direct'}
                   and set(observed['original']) == set(CASES), 'Actual case/backend roster differs')
    exact(module.original_snapshot(Path(original_root)), observed['original_source'], 'Original Rust source changed')
    commands = observed['commands']
    inputs.require(len(commands) == 23, 'Actual original/native command census differs')
    evidence = {'qualification_streams': check_commands(gate, commands, root), 'builds': {}}
    exact([row['timeout_seconds'] for row in commands], [60, 60, 60, 900, 180] + [60] * 18,
          'Actual checkpoint command time budgets differ')
    exact(commands[0]['argv'], ['bash', str(root / 'scripts/project-preflight.sh')], 'Qualification preflight differs')
    reference = observed['original_build']
    inputs.require(reference['fresh_locked_offline_original_build'] is True, 'Missing fresh original build')
    inputs.require(set(reference['libraries']) == {'trnm_service_settlement', 'borsh', 'serde_json'},
                   'Actual original reference library roster differs')
    for index, name in ((1, 'rustc'), (2, 'cargo')):
        argv = commands[index]['argv']
        exact(argv[1:], ['--version'], 'Original compiler version command differs')
        exact(file_identity(argv[0]), reference[name], 'Original compiler identity changed')
        inputs.require((gate / ('command-' + str(index).zfill(3) + '.stdout.raw')).read_text().split()[1]
                       == '1.95.0', 'Wrong original Rust/Cargo version')
    target, oracle = gate / 'original-cargo-target', gate / 'original-checkpoint-reference'
    exact(commands[3]['argv'], [commands[2]['argv'][0], 'build', '--locked', '--offline',
          '--manifest-path', str(Path(original_root) / 'trillionnium/Cargo.toml'),
          '--target-dir', str(target), '--lib', '-p', 'trnm-service-settlement', '--message-format=json'],
          'Actual original settlement build command differs')
    events = [json.loads(line) for line in (gate / 'command-003.stdout.raw').read_bytes().splitlines()]
    inputs.require(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
                   'Original Cargo did not finish')
    for name, identity in reference['libraries'].items():
        candidates = [row for row in events if row.get('reason') == 'compiler-artifact'
                      and row['target']['name'] == name and row['target']['kind'] == ['lib']
                      and not row['profile']['test']]
        inputs.require(len(candidates) == 1 and candidates[0]['fresh'] is False, 'Original library was reused')
        files = [Path(value) for value in candidates[0]['filenames'] if value.endswith('.rlib')]
        inputs.require(len(files) == 1 and files[0].is_absolute() and files[0].is_relative_to(target)
                       and files[0].resolve(strict=True) == files[0]
                       and stat.S_ISREG(files[0].lstat().st_mode), 'Original library escaped private build')
        # Cargo hard-links a root package's output to its private deps artifact.
        # Retain that ordinary Cargo layout; all names remain in this fresh target.
        exact(inputs.identity(files[0]), identity, 'Original library changed')
        if name == 'trnm_service_settlement':
            exact(candidates[0]['target']['src_path'],
                  str(Path(original_root) / 'trillionnium/crates/trnm-service-settlement/src/lib.rs'),
                  'Wrong original settlement library')
    exact(commands[4]['argv'][0], commands[1]['argv'][0], 'Original observer compiler differs')
    exact(commands[4]['argv'][1:5], ['--edition=2024', '-Dwarnings', '-C', 'debuginfo=0'], 'Observer flags differ')
    exact(commands[4]['argv'][-3:], [str(root / 'hia/tests/rust_generation_checkpoint_v22_reference.rs'),
                                   '-o', str(oracle)], 'Original observer source/output differs')
    exact(file_identity(oracle), reference['oracle'], 'Original checkpoint oracle changed')
    corpus = fixture_module.fixtures()
    bad_head, bad_payload = bytearray(corpus['cancelled']), bytearray(corpus['cancelled'])
    bad_head[140] ^= 1
    bad_payload[220] ^= 1
    corpus.update(head_mismatch=bytes(bad_head), payload_root_mismatch=bytes(bad_payload))
    interpreter = commands[5]['argv'][0]
    inputs.require(Path(interpreter).resolve(strict=True) == Path(sys.executable).resolve(strict=True),
                   'Actual native probe used another Python interpreter')
    for backend, start in (('selfhost', 5), ('direct', 11)):
        evidence['builds'][backend] = check_build(gate, backend, observed['builds'][backend], root)
        image = gate / (backend + '-build') / 'generation-checkpoint-v22.so'
        rows = observed['native'][backend]
        exact([row['case'] for row in rows], list(CASES), 'Actual native case order differs')
        for offset, row in enumerate(rows):
            label, actual = row['case'], row['observation']
            directory = gate / backend / label
            prefix = 'command-' + str(start + offset).zfill(3)
            exact(commands[start + offset]['argv'],
                  [interpreter, '-I', '-S', '-B', str(root / PROFILE / 'checkpoint_probe.py')],
                  'Actual isolated native probe invocation differs')
            exact(json.loads((gate / (prefix + '.stdin.raw')).read_bytes()),
                  {'image': str(image), 'sha256': observed['builds'][backend]['image']['sha256'],
                   'gcn': str(gate / backend / (label + '.gcn.raw')), 'output': str(directory)},
                  'Actual native probe input differs or supplies an oracle result')
            exact(json.loads((gate / (prefix + '.stdout.raw')).read_bytes()), actual,
                  'Retained native result differs from actual command output')
            required = {'schema': 'trnm.generation-checkpoint-native-observation.v22', 'status': 'OBSERVED',
                        'caller_buffers_unchanged': True, 'sealed_native_image': True,
                        'oracle_result_supplied_to_native': False, 'witness_callback_used': False,
                        'whole_chain_native': False, 'image': observed['builds'][backend]['image']}
            exact({key: actual[key] for key in required}, required, 'Native probe scope differs')
            gcn = fixture_module.gcn(corpus[label], gate / backend / 'live-generation.sqlite')
            inputs.require((directory / 'input.raw').read_bytes() == gcn
                           and (gate / backend / (label + '.gcn.raw')).read_bytes() == gcn,
                           'Actual native physical input changed')
            for index, audit in enumerate(actual['audits']):
                name = 'audit-' + str(index).zfill(2)
                exact(file_identity(directory / (name + '.raw')), audit['body'], 'Actual snapshot/point changed')
                exact(file_identity(directory / (name + '.state.raw')), audit['state'], 'Actual HIA state changed')
            # A payload-root inconsistency terminates the original snapshot
            # machine while it is reading that row. Only the actual completed
            # metadata prefix exists in that refusal observation.
            extent = 172 if label == 'payload_root_mismatch' else len(corpus[label])
            inputs.require((directory / 'audit-00.raw').read_bytes()[4096:4096 + extent]
                           == corpus[label][:extent], 'Actual completed snapshot differs from physical input')
            output = (directory / 'output.raw').read_bytes()
            inputs.require(len(output) == 104 and output[72:] == bytes([0xa5]) * 32,
                           'Actual output guard changed')
            original = observed['original'][label]
            if label in CASES[:4]:
                exact(actual['code'], 0, 'Valid physical history was refused')
                inputs.require(original['status'] == 'PASS' and len(bytes.fromhex(actual['checkpoint'])) == 72,
                               'Original/native success checkpoint missing')
                exact(actual['checkpoint'], original['checkpoint'], 'Complete original/native checkpoint differs')
                inputs.require(output[:72].hex() == actual['checkpoint']
                               and (directory / 'audit-01.raw').read_bytes() == output[:72],
                               'Actual checkpoint publication differs')
                exact([audit['event'] for audit in actual['audits']], [60, 61], 'Successful audit order differs')
            else:
                inputs.require(type(actual['code']) is int and actual['code'] > 0
                               and actual['checkpoint'] is None and original['status'] == 'REFUSED'
                               and output == bytes([0xa5]) * 104, 'Invalid physical history was accepted or wrote output')
                exact([audit['event'] for audit in actual['audits']], [60], 'Refusal audit order differs')
        inputs.require(len({row['observation']['checkpoint'] for row in rows[:4]}) == 4,
                       'Native reader did not observe every later history')
    for offset, label in enumerate(CASES):
        index = 17 + offset
        directory = gate / ('original-' + label)
        exact(commands[index]['argv'], [str(oracle), str(directory / 'generation.sqlite'),
                                        str(directory / 'configuration.borsh')],
              'Original oracle was not run after every native case with independent physical inputs')
        exact(json.loads((gate / ('command-' + str(index).zfill(3) + '.stdout.raw')).read_bytes()),
              observed['original'][label], 'Actual original oracle output differs')
        exact(observed['original'][label]['schema'], 'trnm.generation-checkpoint-original.v22',
              'Wrong original result schema')
    for index in tuple(range(5)) + tuple(range(17, 23)):
        inputs.require((gate / ('command-' + str(index).zfill(3) + '.stdin.raw')).read_bytes() == b'',
                       'Unexpected result input to original build/oracle')
    return evidence


def qualify(input_receipt, expected_head, output, original_root):
    output, original_root = Path(output).resolve(), Path(original_root).resolve(strict=True)
    inputs.require(not output.exists() and not output.is_relative_to(ROOT)
                   and not output.is_relative_to(original_root), 'Fresh external CI evidence required')
    output.mkdir(parents=True)
    result = {'schema': 'trnm.hia-current-profile.generation-checkpoint-v22.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'checkpoint_domain_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              **{flag: False for flag in FALSE_FLAGS}}
    before = lineage_before = original_before = None
    try:
        prepared, env = current_profile.load_inputs('generation-checkpoint-v22', input_receipt, ROOT, expected_head)
        scoped = {'RUSTC': prepared['tools']['rustc']['path'], 'CARGO_PROFILE_DEV_DEBUG': '0'}
        inputs.require(all(prepared['env'][key] == value and env[key] == value for key, value in scoped.items()),
                       'Prepared Rust compilation environment changed')
        for key in scoped:
            del env[key]
        result['prepared_build_only_environment'] = scoped
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        lineage_before = original_lineage.lineage_snapshot()
        inputs.save(output / 'original-lineage-before.json', lineage_before)
        module = importlib.import_module('hia.platform.generation_owned_mutation_v22.checkpoint_qualify')
        original_before = module.original_snapshot(original_root)
        inputs.save(output / 'original-before.json', original_before)
        gate = output / 'qualification'
        process = inputs.run(output, 'native-checkpoint-reads',
            [sys.executable, '-B', '-m', 'hia.platform.generation_owned_mutation_v22.checkpoint_qualify',
             '--original-root', original_root, '--output', gate], cwd=ROOT, env=env, timeout=1800, check=False)
        result['gate_exit_code'] = process.returncode
        observed = None
        if (gate / 'result.json').is_file():
            result['qualification_receipt'] = file_identity(gate / 'result.json')
            observed = json.loads((gate / 'result.json').read_bytes())
            result['gate_status'] = observed.get('status')
        inputs.require(process.returncode == 0 and observed is not None,
                       'Fresh native checkpoint qualification failed: ' +
                       str(observed.get('error') if observed else 'no terminal gate receipt'))
        evidence = validate_observation(gate, observed, original_root)
        source_map = dict(before['sources'])
        source_map.update({name: {key: value[key] for key in ('bytes', 'sha256')}
                           for name, value in lineage_before['formal_inputs'].items()})
        maps = [observed['sources'], *(row['sources'] for row in evidence['builds'].values())]
        for source in maps:
            inputs.require(type(source) is dict and source, 'Missing native source roster')
            for name, identity in source.items():
                path = Path(name)
                inputs.require(path.is_absolute() and path.resolve(strict=True) == path and path.is_relative_to(ROOT),
                               'Native source escaped admitted producer')
                exact(identity, source_map[path.relative_to(ROOT).as_posix()], 'Native source differs from exact head')
                exact(file_identity(path), identity, 'Native source changed after execution')
        result['validated_evidence'] = evidence
        exact(observed['original_source'], original_before, 'Actual original domain differs')
        current_profile.load_inputs('generation-checkpoint-v22', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=COUNTS,
                      native_images={name: row['image'] for name, row in observed['builds'].items()})
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None and lineage_before is not None and original_before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                lineage_after = original_lineage.lineage_snapshot()
                original_after = module.original_snapshot(original_root)
                inputs.save(output / 'producer-after.json', after)
                inputs.save(output / 'original-lineage-after.json', lineage_after)
                inputs.save(output / 'original-after.json', original_after)
                inputs.require(before == after and lineage_before == lineage_after and original_before == original_after,
                               'Actual producer/original source interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', checkpoint_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--original-root', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output, args.original_root)
    summary = {key: result[key] for key in ('status', 'expected_head', 'checkpoint_domain_qualified')}
    if result['status'] != 'PASS':
        summary['failure'] = result.get('failure', result.get('source_interval_failure'))
    print(json.dumps(summary))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
