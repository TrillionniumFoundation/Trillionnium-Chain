#!/usr/bin/env python3
'Execute retained generation-sqlite-fenced-prepare-v21 native observations under genuine current V48/V64 admission.\n\nThe separately versioned source route preserves the historical driver. Native\ncommands, deadlines, observers, comparison counts and refusal gates are retained.\nHistorical execution is not current qualification.'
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
PROFILE = 'hia/platform/generation_sqlite_fenced_prepare_v21'
CI_FILES = ('scripts/ci/run_generation_sqlite_fenced_prepare_v21.py',
            '.github/workflows/generation-sqlite-fenced-prepare-v21.yml')
CI_FILES = (*CI_FILES, *current_profile.source_files('generation-sqlite-fenced-prepare-v21'))
PROFILES = ('selfhost-plain', 'selfhost-observed', 'direct-plain', 'direct-observed')
COUNTS = {'normal_cases_per_profile': 8, 'profile_case_executions': 32,
          'refusal_cases_per_profile': 7, 'refusal_native_owner_calls': 28,
          'native_owner_calls': 32, 'native_validation_calls': 32,
          'normal_native_calls': 64, 'native_calls': 92,
          'original_public_prepare_calls': 32, 'actual_node_owner_calls': 56,
          'complete_original_fields': 9, 'provider_traces': 16,
          'observed_node_callback_prefixes': 28}
TRUE_FLAGS = ('fresh_original_public_reference', 'source_unchanged',
              'original_with_recovery_fence_v3', 'physical_held_transaction_fence_qualified',
              'plain_observed_hia_text_equal', 'sqlite_physical_carrier_migrated',
              'profiles_use_independent_fresh_normal_fixtures',
              'raw_clock_bytes_compared_to_each_actual_owner_observation')
FALSE_FLAGS = ('all_error_equivalence', 'caller_expected_is_authentication',
               'durable_witness_cas_integrated', 'fault_injection', 'full_public_api_migrated',
               'host_prepare_decision_proxy', 'live_recovery_fence_qualified',
               'node_owner_migrated', 'production_activation', 'stress_or_fuzz')
UNITS = {'frame': (3, 166), 'fence': (17, 849), 'step': (128, 6353),
         'replay_commit': (14, 403), 'owner': (76, 4323),
         'snapshot': (81, 4140), 'append': (62, 3277)}


def exact(actual, expected, message):
    inputs.require(json.dumps(actual, sort_keys=True, allow_nan=False) ==
                   json.dumps(expected, sort_keys=True, allow_nan=False), message)


def file_identity(path):
    path = Path(path)
    info = path.lstat()
    inputs.require(path.is_absolute() and path.resolve(strict=True) == path
                   and stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
                   'Ordinary canonical evidence file required: ' + str(path))
    return inputs.identity(path)


def check_commands(gate, commands, root):
    inputs.require(type(commands) is list and len(commands) == 19,
                   'Actual original/native command roster differs')
    streams = []
    for index, row in enumerate(commands):
        inputs.require(row['cwd'] == str(root) and row['returncode'] == 0
                       and type(row['returncode']) is int and row['timed_out'] is False,
                       'Original/native command failed or changed its source domain')
        exact(json.loads((gate / 'commands' / (str(index).zfill(3) + '.json')).read_bytes()),
              row, 'Retained command receipt differs')
        record = {}
        for stream in ('stdout', 'stderr'):
            name = 'commands/' + str(index).zfill(3) + '.' + stream + '.raw'
            exact(row[stream + '_path'], name, 'Retained command stream path differs')
            record[stream] = file_identity(gate / name)
            exact(record[stream], row[stream], 'Actual original/native stream changed')
        streams.append(record)
    exact(commands[0]['argv'], ['bash', str(root / 'scripts/project-preflight.sh'), '--dev'],
          'Actual project preflight differs')
    frozen = [
        ['git', 'rev-parse', 'HEAD:trillionnium'],
        ['git', 'diff', '--quiet', '02242d87035de1b0bdb971821e99dad3074e55b6', '--',
         'trillionnium', 'rust-toolchain.toml', '.cargo'],
        ['git', 'ls-files', '-z', '--', 'trillionnium', 'rust-toolchain.toml', '.cargo'],
        ['git', 'ls-files', '--others', '--exclude-standard', '--', 'trillionnium', '.cargo'],
    ]
    exact([row['argv'] for row in commands[1:5]], frozen, 'Original Rust admission differs')
    exact([row['argv'] for row in commands[14:18]], frozen, 'Original Rust recheck differs')
    for index in (1, 14):
        exact((gate / commands[index]['stdout_path']).read_text().strip(),
              original_lineage.RUST_TREE, 'Actual original Rust tree differs')
    for index in (2, 4, 15, 17):
        inputs.require((gate / commands[index]['stdout_path']).read_bytes() == b'',
                       'Original Rust guard emitted changed/untracked source')
    for index in (5, 18):
        exact(commands[index]['argv'], ['git', 'rev-parse', 'HEAD', 'HEAD^{tree}'],
              'Actual source head observation differs')
    return streams


def check_original(gate, observed, root):
    original, commands = observed['original'], observed['commands']
    required = {'fresh_original_node_build': True, 'cargo_locked': True, 'cargo_offline': True,
                'cargo_build_jobs': 1, 'cargo_incremental': False, 'dev_debuginfo': 0,
                'target_removed_after_reference_link': True}
    exact({key: original[key] for key in required}, required, 'Original reference build scope differs')
    reference = gate / 'original-node-prepare-reference'
    exact(original['reference_path'], reference.name, 'Original executable path differs')
    exact(file_identity(reference), original['reference'], 'Original reference executable changed')
    target = gate / 'cargo-target'
    inputs.require(not target.exists(), 'Original temporary target was not removed after linking')
    for name in ('rustc', 'cargo'):
        tool = original['tools'][name]
        exact(file_identity(tool['path']), {key: tool[key] for key in ('bytes', 'sha256')},
              'Original selected tool changed')
    for path, identity in original['cargo_configuration_inputs'].items():
        exact(file_identity(path), identity, 'Original Cargo configuration changed')
    for index, name, suffix in ((6, 'rustc', ['--version', '--verbose']), (7, 'cargo', ['--version'])):
        inputs.require(commands[index]['argv'][0] in (name, original['tools'][name]['path']),
                       'Original tool invocation differs')
        exact(commands[index]['argv'][1:], suffix, 'Original tool version command differs')
        exact((gate / commands[index]['stdout_path']).read_text(), original[name + '_version'],
              'Original tool version observation differs')
    inputs.require('commit-hash: ' + inputs.RUST + '\n' in original['rustc_version']
                   and original['cargo_version'].split()[1] == '1.95.0',
                   'Original pinned compiler identity differs')
    argv = commands[8]['argv']
    inputs.require(argv[0] in ('cargo', original['tools']['cargo']['path']), 'Original Cargo differs')
    exact(argv[1:], ['build', '--locked', '--offline', '--manifest-path', str(root / 'trillionnium/Cargo.toml'),
          '--target-dir', str(target), '--lib', '-p', 'trnm-pon-node', '--message-format=json'],
          'Fresh original Node build command differs')
    events = [json.loads(line) for line in (gate / commands[8]['stdout_path']).read_bytes().splitlines()]
    inputs.require(events[-1].get('reason') == 'build-finished' and events[-1].get('success') is True,
                   'Actual original Cargo build did not complete')
    nodes = [row for row in events if row.get('reason') == 'compiler-artifact'
             and row.get('target', {}).get('name') == 'trnm_pon_node'
             and row.get('target', {}).get('kind') == ['lib']]
    inputs.require(len(nodes) == 1 and nodes[0]['fresh'] is False
                   and nodes[0]['features'] == ['default']
                   and nodes[0]['target']['src_path'] == str(root / 'trillionnium/crates/trnm-pon-node/src/lib.rs'),
                   'Original Node was substituted or reused')
    sqlite = [row for row in events if row.get('reason') == 'build-script-executed'
              and 'libsqlite3-sys' in row.get('package_id', '')]
    inputs.require(len(sqlite) == 1 and sqlite[0]['linked_libs'] == ['static=sqlite3'],
                   'Actual locked bundled SQLite was not linked')
    argv = commands[9]['argv']
    inputs.require(argv[0] in ('rustc', original['tools']['rustc']['path']), 'Original rustc differs')
    exact(argv[1:5], ['--edition=2024', '-Dwarnings', '-C', 'debuginfo=0'],
          'Original observer compilation flags differ')
    exact(argv[-3:], [str(root / 'hia/tests/rust_generation_sqlite_fenced_prepare_v21_reference.rs'),
                     '-o', str(reference)], 'Original observer source/output differs')
    inputs.require((gate / commands[9]['stderr_path']).read_bytes() == b'',
                   'Original observer compiled with diagnostics')
    return file_identity(reference)


def check_build(gate, name, row, root):
    from hia.platform.generation_sqlite_fenced_prepare_v21.link_readback import check_carrier
    from hia.platform.generation_sqlite_owner_v2.link_readback import check_linked_provider
    from hia.platform.generation_sqlite_fenced_prepare_v21.observer_readback import check_observer

    directory = gate / name
    exact(row['build_path'], name + '/build.json', 'Build receipt path differs')
    exact(file_identity(directory / 'build.json'), row['build'], 'Actual build receipt changed')
    build = json.loads((directory / 'build.json').read_bytes())
    backend, mode = name.split('-')
    observed = mode == 'observed'
    expected = {'schema': 'trnm.hia.generation-fenced-prepare-linked.v21', 'status': 'PASS',
                'backend': backend, 'observed': observed, 'private_protocol': 'GP21-v1',
                'physical_held_snapshot_fence': True, 'private_rename_text_equal': True,
                'provider_machine_bytes_checked': True, 'frozen_v4_unit_sources': True,
                'held_write_transaction': True, 'exact_precommit_readback': True,
                'native_postcommit_prefix_and_suffix_replay': True,
                'expected_checkpoint_is_authentication': False, 'durable_witness_cas_integrated': False,
                'production_node_qualified': False, 'rust_owner_retired': False,
                'runtime_c_carrier': False, 'runtime_rust_sqlite_transaction_carrier': False,
                'external_acceptance_input': False, 'normal_execution_qualified': False,
                'database_initialization_qualified': False}
    exact({key: build[key] for key in expected}, expected, 'Actual V21 build scope differs')
    image = directory / 'generation-owner.so'
    exact(row['native_image_path'], name + '/' + image.name, 'Native image path differs')
    exact(file_identity(image), row['native_image'], 'Actual native image changed')
    exact(build['artifact_sha256'], row['native_image']['sha256'], 'Native image digest differs')
    exact(build['public_exports'], ['trnm_generation_sqlite_fenced_prepare_v21'], 'Native exports differ')
    inputs.require(set(build['units']) == set(UNITS), 'Independent HIA unit roster differs')
    for role, (functions, operations) in UNITS.items():
        unit = build['units'][role]
        exact((unit['functions'], unit['operations']), (functions, operations), 'Frozen/native unit shape differs')
        prefix = 'trnm_generation_fenced_prepare_v21_' if role in ('frame', 'fence') else 'trnm_generation_prepare_v12_'
        exact(unit['symbol'], prefix + role, 'Independent HIA unit symbol differs')
        exact(file_identity(directory / (role + '-private.o'))['sha256'], unit['private_sha256'],
              'Private HIA unit object changed')
        text = directory / (role + '-before.text')
        exact(file_identity(text)['sha256'], unit['text_sha256'], 'HIA text observation changed')
        inputs.require(text.read_bytes() == (directory / (role + '-after.text')).read_bytes()
                       and unit['receipt']['claims']['fallback_used'] is False,
                       'Native rename changed instructions or used fallback')
    carrier = directory / 'carrier.o'
    emission = build['carrier_emitter']
    inputs.require(emission['actual_native_execution'] is True
                   and emission['reference_object_linked'] is False
                   and emission['native_execution']['status'] == 'PASS'
                   and emission['native_execution']['host_compiler_modules_loaded'] == []
                   and emission['native_execution']['input_and_output_guards'] is True,
                   'Actual HIA carrier emission is missing')
    digest = file_identity(carrier)['sha256']
    exact(digest, emission['emitted_object_sha256'], 'Emitted carrier object changed')
    exact(digest, emission['reference_object_sha256'], 'Reference carrier object differs')
    inputs.require(carrier.read_bytes() == (directory / 'carrier-reference.o').read_bytes(),
                   'Independent assembler and executed HIA emitter disagree')
    raw = image.read_bytes()
    exact(check_carrier(raw, carrier.read_bytes(), observed=observed), build['carrier_machine_readback'],
          'Complete linked carrier/relocations changed')
    exact(check_observer(raw, (directory / 'observer.o').read_bytes()) if observed else None,
          build['observer_machine_readback'], 'Actual linked observation hook differs')
    provider = gate / 'provider'
    exact(check_linked_provider(raw, (provider / 'provider.o').read_bytes(),
          (provider / 'witness.o').read_bytes(), (provider / 'sqlite.o').read_bytes()),
          build['sqlite_direct_targets'], 'Actual linked provider machine instructions changed')
    exact(file_identity(provider / 'build.json')['sha256'], build['provider_report_sha256'],
          'Native build was bound to another provider')
    for stage in build['stages']:
        inputs.require(stage.get('returncode', stage.get('exit_code')) == 0
                       and stage.get('timed_out', False) is False, 'Actual native build stage failed')
        label = stage['name']
        extension = '.raw' if label.startswith('platform-') else ''
        for stream in ('stdout', 'stderr'):
            exact(file_identity(directory / (label + '.' + stream + extension))['sha256'],
                  stage[stream + '_sha256'], 'Retained native build stream changed')
    return {'image': file_identity(image),
            'units': {key: value['text_sha256'] for key, value in build['units'].items()},
            'carrier_machine_readback': build['carrier_machine_readback']}


def validate_observation(gate, observed, producer_root=ROOT):
    """Read actual retained streams and artifacts; this is not a CI replay mode."""
    gate, root = Path(gate), Path(producer_root)
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    runtime = importlib.import_module('hia.platform.generation_sqlite_fenced_prepare_v21.qualify')
    inputs.require(runtime.ROOT == root, 'Runtime evidence reader came from another producer')
    from hia.platform.task_kernel.readback_provider import Reader, check_provider
    expected_keys = {'commands', 'compiler', 'git_after', 'git_before', 'original', 'profiles',
                     'provider', 'publication_order', 'schema', 'scope', 'seconds',
                     'source_after', 'source_before', 'status', *COUNTS, *TRUE_FLAGS, *FALSE_FLAGS}
    inputs.require(set(observed) == expected_keys, 'Physical fence qualification schema keys differ')
    exact(observed['schema'], 'trnm.generation-fenced-prepare-gate.v21', 'Wrong qualification schema')
    exact(observed['status'], 'FENCED_PREPARE_PASS', 'Actual physical recovery fence did not pass')
    exact(observed['scope'], 'physical-fenced-hia-prepare-with-actual-external-node',
          'Physical fence qualification scope differs')
    exact({key: observed[key] for key in COUNTS}, COUNTS, 'Actual native/original call census differs')
    for flag in TRUE_FLAGS:
        inputs.require(observed[flag] is True, 'Missing physical fence observation: ' + flag)
    for flag in FALSE_FLAGS:
        inputs.require(observed[flag] is False, 'Physical fence qualification scope changed: ' + flag)
    exact(observed['git_after'], observed['git_before'], 'Actual producer head changed')
    exact(observed['source_after'], observed['source_before'], 'Actual source interval changed')
    inputs.require(set(observed['profiles']) == set(PROFILES), 'All four independent profiles required')
    streams = check_commands(gate, observed['commands'], root)
    original = check_original(gate, observed, root)
    check_provider(Reader().read, gate / 'provider', root)
    exact(observed['provider'], {'origin': 'fresh_build',
          'image': file_identity(gate / 'provider/provider.so'),
          'build': file_identity(gate / 'provider/build.json')}, 'Fresh provider identity differs')
    builds, texts = {}, {}
    for index, name in enumerate(PROFILES):
        row = observed['profiles'][name]
        backend, mode = name.split('-')
        is_observed = mode == 'observed'
        exact((row['backend'], row['observed']), (backend, is_observed), 'Profile identity differs')
        builds[name] = check_build(gate, name, row, root)
        if backend in texts:
            exact(texts[backend], builds[name]['units'], 'Observed/plain changed HIA machine code')
        texts[backend] = builds[name]['units']
        history = gate / (backend + '-history.so')
        exact(row['history_image_path'], history.name, 'Independent history image path differs')
        exact(file_identity(history), row['history_image'], 'Independent history image changed')
        directory = gate / (name + '-normal')
        exact(row['normal_result_path'], name + '-normal/result.json', 'Actual observer result path differs')
        exact(file_identity(directory / 'result.json'), row['normal_result'], 'Actual observer receipt changed')
        actual = json.loads((directory / 'result.json').read_bytes())
        exact(actual, row['result'], 'Embedded/runtime evidence differs')
        command = observed['commands'][10 + index]
        exact(command['argv'], [str(gate / 'original-node-prepare-reference'),
              str(gate / row['native_image_path']), row['native_image']['sha256'],
              str(history), row['history_image']['sha256'], str(directory), mode],
              'Actual original/native observer invoked another image or fixture')
        exact(json.loads((gate / command['stdout_path']).read_bytes()), actual,
              'Actual observer stdout differs from durable evidence')
        inputs.require((gate / command['stderr_path']).read_bytes() == b'',
                       'Actual observer emitted diagnostics')
        runtime.validate_report(actual, is_observed)
        physical = runtime.validate_runtime(directory, is_observed)
        physical['refusals'] = runtime.validate_refusals(directory, actual, is_observed)
        exact(physical, row['physical_observations'], 'Physical lock/Node/refusal observation differs')
        for case in range(8):
            native = directory / ('native-' + str(case).zfill(2))
            reference = directory / ('original-' + str(case).zfill(2))
            inputs.require((native / 'native-readback.body').read_bytes()
                           == (reference / 'public-readback.body').read_bytes(),
                           'All nine actual original public fields differ')
    return {'command_streams': streams, 'original_reference': original,
            'builds': builds, 'native_calls': 92, 'physical_refusal_calls': 28,
            'refused_node_callbacks': 0, 'all_refused_writers_reacquired': True}


def qualify(input_receipt, expected_head, output):
    output = Path(output).resolve()
    inputs.require(not output.exists() and not output.is_relative_to(ROOT), 'Fresh external CI evidence required')
    inputs.require(original_lineage.ROOT == ROOT, 'Original lineage helper location differs')
    output.mkdir(parents=True)
    result = {'schema': 'trnm.hia-current-profile.generation-sqlite-fenced-prepare-v21.v48-v64', 'status': 'FAIL',
              'expected_head': expected_head, 'physical_fence_domain_qualified': False,
              'old_results_reused': False, 'source_unchanged': False,
              'whole_chain_native': False, **{flag: False for flag in FALSE_FLAGS}}
    before = lineage_before = None
    try:
        _, env = current_profile.load_inputs('generation-sqlite-fenced-prepare-v21', input_receipt, ROOT, expected_head)
        before = inputs.source_snapshot(ROOT, expected_head)
        inputs.save(output / 'producer-before.json', before)
        result['ci_sources'] = {name: before['sources'][name] for name in CI_FILES}
        lineage_before = original_lineage.lineage_snapshot()
        inputs.save(output / 'original-lineage-before.json', lineage_before)
        observer_tests = inputs.run(output, 'reviewed-observer-machine-profiles',
            [sys.executable, '-B', '-m', 'unittest',
             'hia.tests.test_generation_fenced_prepare_v21_observer_readback', '-v'],
            cwd=ROOT, env=env, timeout=60, check=False)
        inputs.require(observer_tests.returncode == 0 and b'Ran 4 tests in ' in observer_tests.stderr
                       and observer_tests.stderr.endswith(b'\nOK\n') and b'skipped' not in observer_tests.stderr,
                       'Reviewed observer object/linked machine profile checks failed')
        result['observer_machine_profile_review'] = {'focused_test_methods': 4,
            'actual_public_gcc13_fixture': True, 'complete_text_bytes_bound': 597,
            'machine_byte_mutations_rejected': 597, 'option_mutations_rejected': 6,
            'guard_retargets_rejected': 2, 'linked_mutations_rejected': 6,
            'frozen_v7_reader_unchanged': True, 'stack_protector_disabled': False}
        core = inputs.run(output, 'native-frame-and-complete-checkpoint-units',
            [sys.executable, '-B', '-m', 'unittest',
             'hia.tests.test_settlement_generation_fenced_prepare_v21_units', '-v'],
            cwd=ROOT, env=env, timeout=600, check=False)
        inputs.require(core.returncode == 0 and b'Ran 2 tests in ' in core.stderr
                       and core.stderr.endswith(b'\nOK\n') and b'skipped' not in core.stderr,
                       'Fresh two-backend frame/checkpoint execution did not pass')
        gate = output / 'qualification'
        process = inputs.run(output, 'native-fenced-prepare-original-and-physical-gate',
            [sys.executable, '-B', '-m', 'hia.platform.generation_sqlite_fenced_prepare_v21.qualify',
             '--output', gate], cwd=ROOT, env=env, timeout=1800, check=False)
        result['gate_exit_code'] = process.returncode
        inputs.require(process.returncode == 0, 'Fresh physical fenced prepare qualification failed')
        observed = json.loads((gate / 'result.json').read_bytes())
        exact(observed['git_before'][0], expected_head, 'Native gate ran another source head')
        result['qualification_receipt'] = file_identity(gate / 'result.json')
        result['validated_evidence'] = validate_observation(gate, observed)
        exact(json.loads(process.stdout), {key: observed[key] for key in (
              'status', 'normal_cases_per_profile', 'profile_case_executions', 'native_calls')},
              'Native gate stdout differs from retained evidence')
        source_map = dict(before['sources'])
        source_map.update({name: {key: value[key] for key in ('bytes', 'sha256')}
                           for name, value in lineage_before['formal_inputs'].items()})
        for name, identity in observed['source_before'].items():
            inputs.require(name in source_map, 'Native source escaped exact-head admission: ' + name)
            exact(identity, source_map[name], 'Native source differs from admitted producer')
            exact(file_identity(ROOT / name), identity, 'Native source changed after execution')
        current_profile.load_inputs('generation-sqlite-fenced-prepare-v21', input_receipt, ROOT, expected_head)
        result.update(status='PENDING_SOURCE_INTERVAL', actual_counts=COUNTS,
                      core_native_calls=236, native_images={name: row['native_image']
                      for name, row in observed['profiles'].items()})
    except Exception as error:
        result.update(status='FAIL', failure=repr(error))
        (output / 'failure.txt').write_text(traceback.format_exc())
    finally:
        if before is not None:
            try:
                after = inputs.source_snapshot(ROOT, expected_head)
                inputs.save(output / 'producer-after.json', after)
                lineage_after = original_lineage.lineage_snapshot()
                inputs.save(output / 'original-lineage-after.json', lineage_after)
                inputs.require(before == after and lineage_before == lineage_after,
                               'Actual producer/original lineage interval changed')
                result['source_unchanged'] = True
            except Exception as error:
                result.update(status='FAIL', source_interval_failure=repr(error))
                (output / 'source-interval-failure.txt').write_text(traceback.format_exc())
        if result['status'] == 'PENDING_SOURCE_INTERVAL' and result['source_unchanged']:
            result.update(status='PASS', physical_fence_domain_qualified=True)
        inputs.save(output / 'result.json', result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inputs', type=Path, required=True)
    parser.add_argument('--expected-head', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = qualify(args.inputs, args.expected_head, args.output)
    print(json.dumps({key: result[key] for key in ('status', 'expected_head', 'physical_fence_domain_qualified')}))
    raise SystemExit(0 if result['status'] == 'PASS' else 1)


if __name__ == '__main__':
    main()
