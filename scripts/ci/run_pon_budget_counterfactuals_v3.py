#!/usr/bin/env python3
"""Current-input V3 counterfactuals using the original native component controls.

Historical V2 subjects and their reader remain separate. Source identity is
checked against the V3 exact commits/trees before any compilation. Shared legacy
functions below provide unchanged compiler/transcript predicates only; they do
not substitute a historical source identity or History observation generation.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import sys
import tomllib

sys.dont_write_bytecode = True
import run_pon_budget_controls as original
from run_pon_budget_controls import (
    BUDGET_CONTROLS, COMMON_INPUTS, CONTROL_GROUPS, FALSE_FLAGS, FIXED_ONLY_INPUTS,
    GROUP_INPUTS, HANDOFF_CONTROLS, HISTORY, POOL_CONTROLS, POOL_INTEGRATION,
    POOL_SCAN_CONTROLS, capture, file_record, require, successful, validate_list,
    validate_pass, validate_pool_integration, verify_source, write,
)

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = 'pon-current-input-counterfactual-component-controls-v3'
BASE_COMMIT = '7b84a9b008bd8f2237b8b1edb086b88cbb14e050'
HISTORICAL_COMPARISON_DRIVER_SHA = '5c9f04b048f05d2fb913c4c2a00d0049e752e481'
HISTORICAL_COMPARISON_DRIVER_TREE = 'fabf47e992da991dc9534d3c68d5d730c6bc20db'
BEFORE_SOURCES = {'budget-counterfactual-v3': ('5a3543fdb332f0c5d6c54f58968ab1227ca4fb24',
                              '8aaedd754add07c6c10668cbac0a4c16f0925315'),
 'pool-counterfactual-v3': ('a6125015af22c43b0883e07783889cf119c35803',
                            '619160c1d6f320532fe641c574d295dee3fc2d10'),
 'pool-scan-counterfactual-v3': ('dfeb13521a88ba6d01794e2a96360c66450c6e46',
                                 '5e22043264cf22e9b6dac0744e683f9d41d3fd58')}
MODE_GROUPS = {
    'budget-counterfactual-v3': ('budget',),
    'pool-counterfactual-v3': ('pool',),
    'pool-scan-counterfactual-v3': ('pool-scan',),
    'fixed': ('budget', 'pool', 'history-handoff', 'pool-scan'),
}


def controls_for_mode(mode: str) -> tuple[str, ...]:
    require(mode in MODE_GROUPS, 'EXACT_CONTROL_MODE_REQUIRED')
    return tuple(name for group in MODE_GROUPS[mode] for name in CONTROL_GROUPS[group])


def same_input_groups(mode: str) -> dict[str, tuple[str, ...]]:
    require(mode in MODE_GROUPS, 'EXACT_CONTROL_MODE_REQUIRED')
    return {'common': COMMON_INPUTS, **{group: GROUP_INPUTS[group]
            for group in MODE_GROUPS[mode] if group in GROUP_INPUTS}}


def build_command(mode: str) -> list[str]:
    require(mode in MODE_GROUPS, 'EXACT_CONTROL_MODE_REQUIRED')
    # Every negative group builds the identical original release libtest role.
    # This selects compiler arguments only, never a historical source/observation.
    return original.build_command('fixed' if mode == 'fixed' else 'budget-before-v2')


def select_binaries(raw: str, source: Path, target_dir: Path,
                    mode: str) -> dict[str, tuple[Path, dict]]:
    require(mode in MODE_GROUPS, 'EXACT_CONTROL_MODE_REQUIRED')
    return original.select_binaries(raw, source, target_dir,
                                    'fixed' if mode == 'fixed' else 'budget-before-v2')


def validate_source_pair(mode: str, driver_sha: str, source_sha: str) -> None:
    require(all(re.fullmatch(r'[0-9a-f]{40}', value) for value in (driver_sha, source_sha)),
            'EXACT_EXPECTED_SHA_REQUIRED')
    excluded = {HISTORICAL_COMPARISON_DRIVER_SHA,
                *[sha for sha, _ in (*BEFORE_SOURCES.values(), *original.BEFORE_SOURCES.values())]}
    require(driver_sha not in excluded and (
        (mode in BEFORE_SOURCES and source_sha == BEFORE_SOURCES[mode][0])
        or (mode == 'fixed' and source_sha == driver_sha)),
        'CURRENT_COUNTERFACTUAL_OR_CURRENT_HEAD_REQUIRED')


def history_counterfactual_evidence(raw: str, name: str) -> dict:
    require = original.require
    rows = []
    for line in raw.splitlines():
        if '"schema":"history-detached-' in line:
            rows.append(original.json_load(line[line.index('{'):]))
    require(len(rows) == 1, 'ONE_ACTUAL_HISTORY_RECORD_REQUIRED')
    row = rows[0]
    require(row.get('schema') == 'history-detached-native-completion-control-v3'
            and name in original.HISTORY and row.get('mode') == original.HISTORY[name]
            and row.get('qualification') == 'NativeCommitted'
            and row.get('native_campaign_executed') is False,
            'CURRENT_NATIVE_COMPLETION_COUNTERFACTUAL_SCOPE_REQUIRED')
    replay = row.get('replay')
    require(type(replay) is dict, 'M06_REPLAY_WAS_NOT_REACHED')
    count, cpu, credit = (replay.get(key) for key in
                         ('completed_native_replays', 'actual_thread_cpu_ns',
                          'projected_paid_credit_ns'))
    require(type(count) is int and count > 0 and type(cpu) is int and cpu > 0
            and type(credit) is int and cpu > credit + 25_000_000,
            'ACTUAL_REPLAY_CPU_DEFICIT_REQUIRED')
    before = row.get('before_epoch_close')
    require(type(before) is dict, 'PRE_CLOSE_SETTLEMENT_REQUIRED')
    flow = original.settled_history_flow(before.get('flow'), cpu)
    balance = flow['stored_credit_ns']
    original.history_cpu_observation(before.get('cpu'), balance, False)
    history = row.get('history')
    require(type(history) is dict
            and history.get('schema') == 'pon-local-history-import-observation-v1'
            and history.get('observation_has_consensus_authority') is False
            and type(history.get('measurement_failures')) is int
            and history['measurement_failures'] == 0
            and type(history.get('supplied_packets')) is int
            and history['supplied_packets'] == 2
            and type(history.get('packets')) is list
            and len(history['packets']) == 2
            and all(type(p) is dict for p in history['packets']),
            'EXACT_NATIVE_SUCCESSOR_PAGE_REQUIRED')

    def packet_id(value):
        require(type(value) is list and len(value) == 32
                and all(type(b) is int and 0 <= b <= 255 for b in value),
                'ACTUAL_PACKET_ID_REQUIRED')
        return bytes(value)

    packets = history['packets']
    ids = [packet_id(p.get('packet_id')) for p in packets]
    require(ids[0] != ids[1] and packet_id(history.get('tip')) == ids[1]
            and all(type(p.get('packet_index')) is int and p['packet_index'] == i
                    for i, p in enumerate(packets)), 'ACTUAL_NATIVE_PACKET_IDENTITIES_REQUIRED')
    first = original.history_phase_map(packets[0].get('phases'))
    second = original.history_phase_map(packets[1].get('phases'))
    page = original.history_phase_map(history.get('phases'))
    require(set(first) == set(second), 'COMPLETE_SUCCESSOR_PHASES_REQUIRED')
    require(all(original.completed_phase(first.get(phase, {}), True)
                for phase in ('work', 'execution', 'commit', 'cpu_settle'))
            and original.completed_phase(page.get('cpu_settle', {}), True),
            'REAL_NATIVE_COMMIT_AND_ORIGINAL_SETTLEMENT_REQUIRED')
    require(type(row.get('refill_resource_checks')) is int
            and row['refill_resource_checks'] == 0
            and 'first_refill_credited_ns' in row
            and row['first_refill_credited_ns'] is None,
            'ORIGINAL_REFILL_NOT_REACHED_REQUIRED')
    require(original.completed_phase(first.get('submit_result', {}), False,
                                     'PUBLIC_MUTATION_CPU_BUDGET')
            and original.completed_phase(first.get('history_import', {}), False,
                                         'PUBLIC_MUTATION_CPU_BUDGET')
            and all(original.unstarted_phase(phase) for phase in second.values()),
            'ACTUAL_POST_COMMIT_REFUSAL_AND_UNSTARTED_SUCCESSOR_REQUIRED')
    dirty = balance < 0
    original.history_cpu_observation(row.get('after_epoch_close_cpu'), balance, dirty)
    close = page.get('history_epoch_close', {})
    if dirty:
        require(original.completed_phase(close, False, 'PUBLIC_MUTATION_CPU_UNAVAILABLE')
                and row.get('flow') is None
                and row.get('epoch_marker') == b'active-v1'.hex()
                and row.get('outcome') == {'Err': 'PUBLIC_MUTATION_CPU_UNAVAILABLE'}
                and original.completed_phase(page.get('history_import', {}), False,
                                             'PUBLIC_MUTATION_CPU_UNAVAILABLE'),
                'KNOWN_DEBT_ORIGINAL_CRASH_FENCE_REQUIRED')
    else:
        require(original.completed_phase(close, True)
                and original.settled_history_flow(row.get('flow'), cpu) == flow
                and row.get('epoch_marker') is None
                and row.get('outcome') == {'Err': 'PUBLIC_MUTATION_CPU_BUDGET'}
                and original.completed_phase(page.get('history_import', {}), False,
                                             'PUBLIC_MUTATION_CPU_BUDGET'),
                'CLEAN_CLOSE_ORIGINAL_BUDGET_REFUSAL_REQUIRED')
    return row


def validate_history_counterfactual(name: str, process: dict, stdout: str, stderr: str) -> dict:
    require = original.require
    require(process.get('started') is True and process.get('failure') is None
            and process.get('cleanup_errors') == []
            and type(process.get('exit_code')) is int and process['exit_code'] == 101,
            'NATIVE_PROCESS_OUTCOME')
    original.validate_failed_transcript(stdout, name)
    panics = re.findall(r"thread '([^'\n]+)'(?: \([0-9]+\))? panicked at ([^\n]+):", stderr)
    require(len(panics) == 1 and panics[0][0] == name
            and re.fullmatch(r'[^\n]*crates/trnm-pon-node/src/ingress/'
                             r'history_import_detached_budget_tests\.rs:259:[0-9]+',
                             panics[0][1]) is not None,
            'CURRENT_CONTROL_PANIC_SOURCE_REQUIRED')
    require('complete native continuation missed its original refill control:' in stderr,
            'CURRENT_NATIVE_CONTINUATION_REFUSAL_ASSERTION_REQUIRED')
    return {'test': name, 'group': 'budget', 'expected': 'fail',
            'expected_outcome_observed': True, 'history': history_counterfactual_evidence(stdout, name)}



def validate_control(name: str, mode: str, process: dict,
                     stdout: str, stderr: str) -> dict:
    require(name in controls_for_mode(mode), 'ASSIGNED_CONTROL_REQUIRED')
    if mode == 'fixed':
        return original.validate_control(name, 'fixed', process, stdout, stderr)
    if mode == 'budget-counterfactual-v3':
        if name in HISTORY:
            return validate_history_counterfactual(name, process, stdout, stderr)
        # These preparation test bytes and panic sites are unchanged between
        # the original and current input. Reuse the exact transcript predicate.
        return original.validate_case(name, 'budget-before-v2', process, stdout, stderr)
    if mode == 'pool-counterfactual-v3':
        return original.validate_pool_case(name, 'pool-before-v2', process, stdout, stderr)
    require(mode == 'pool-scan-counterfactual-v3', 'EXACT_POOL_SCAN_CASE_REQUIRED')
    return original.validate_pool_scan_case(name, 'pool-scan-before', process, stdout, stderr)


def run(args: argparse.Namespace) -> dict:
    source, out = args.source.resolve(strict=True), args.out.absolute()
    require(out.resolve() == out and not out.is_relative_to(source)
            and not out.is_relative_to(ROOT), 'OUTPUT_OUTSIDE_BOTH_CHECKOUTS')
    out.mkdir(exist_ok=False)
    selected = controls_for_mode(args.mode)
    failures = {'budget-counterfactual-v3': 6, 'pool-counterfactual-v3': 5,
                'pool-scan-counterfactual-v3': 2, 'fixed': 0}[args.mode]
    report = {'schema': SCHEMA, 'result': 'FAIL', 'scope': 'assigned-native-component-controls-only',
              'mode': args.mode, 'expected_driver': args.driver_sha, 'expected_source': args.source_sha,
              'comparison_generation': 'current-input-v3',
              'historical_v2_subject_executed': False,
              'groups': list(MODE_GROUPS[args.mode]), 'required_lib_tests': list(selected),
              'commands': [], 'cases': [], 'errors': [], 'source_before': {}, 'source_after': {},
              'executables': {}, 'pool_integration': None,
              'old_source_current_corpus_qualification': False,
              'expected_passes': len(selected) - failures, 'expected_failures': failures,
              'expected_integration_passes': len(POOL_INTEGRATION) if args.mode == 'fixed' else 0,
              **dict.fromkeys(FALSE_FLAGS, False)}
    env, executable_paths = dict(os.environ), {}

    def checked(command: list[str], label: str, cwd: Path = source) -> str:
        result = capture(command, cwd, out, label, env)
        report['commands'].append(result)
        require(successful(result), label.upper() + '_FAILED')
        return (out / (label + '.stdout')).read_text()

    try:
        validate_source_pair(args.mode, args.driver_sha, args.source_sha)
        require(source != ROOT and not source.is_relative_to(ROOT) and not ROOT.is_relative_to(source),
                'INDEPENDENT_SOURCE_AND_DRIVER_CHECKOUTS')
        for label, root, sha in (('driver', ROOT, args.driver_sha), ('subject', source, args.source_sha)):
            try:
                identity = verify_source('head', sha, root=root)
            except BaseException as error:
                write(out / (label + '-source-before-error.json'), {
                    'schema': 'pon-component-source-check-failure-v1',
                    'expected_commit': sha, 'verified': False,
                    'error': type(error).__name__ + ': ' + str(error)})
                raise
            report['source_before'][label] = identity
            write(out / (label + '-source-before.json'), identity)
            checked(['bash', 'scripts/project-preflight.sh', '--audit'], label + '-preflight', root)
        if args.mode in BEFORE_SOURCES:
            require(report['source_before']['subject']['tested_tree'] == BEFORE_SOURCES[args.mode][1],
                    'EXACT_GROUP_BEFORE_TREE_REQUIRED')
        inputs = {}
        for group, relatives in same_input_groups(args.mode).items():
            inputs[group] = {}
            for relative in relatives:
                actual, current = file_record(source / relative), file_record(ROOT / relative)
                require(actual['sha256'] == current['sha256'], 'IDENTICAL_GROUP_TESTS_LOCK_AND_PROFILE_REQUIRED')
                inputs[group][relative] = {'subject': actual, 'driver': current}
        report['identical_group_inputs'] = inputs
        if args.mode == 'fixed':
            report['fixed_only_inputs'] = {relative: file_record(source / relative)
                                           for relative in FIXED_ONLY_INPUTS}
        require(tomllib.loads((source / 'rust-toolchain.toml').read_text())['toolchain']['channel']
                == '1.95.0', 'ORIGINAL_TOOLCHAIN_PIN')
        require(platform.system() == 'Linux' and platform.machine() == 'x86_64', 'NATIVE_X64_LINUX_REQUIRED')
        altered = [key for key, value in env.items() if value and (
            key.startswith('CARGO_PROFILE_') or key.endswith('_RUSTFLAGS')
            or key in ('RUSTFLAGS', 'RUSTC_WRAPPER', 'RUSTC_WORKSPACE_WRAPPER', 'CARGO_BUILD_TARGET'))]
        require(not altered, 'BUILD_OVERRIDE_REFUSED:' + ','.join(altered))
        require(env.get('CARGO_BUILD_JOBS') == '1' and env.get('CARGO_INCREMENTAL') == '0',
                'ONE_ORIGINAL_RELEASE_BUILD_WORKER_REQUIRED')
        target = Path(env['CARGO_TARGET_DIR'])
        require(target.is_absolute() and target.resolve() == target and not target.exists()
                and not target.is_relative_to(source) and not target.is_relative_to(ROOT),
                'FRESH_EXTERNAL_TARGET_REQUIRED')
        target.mkdir()
        cargo_home = Path(env['CARGO_HOME'])
        require(cargo_home.is_absolute() and cargo_home.resolve() == cargo_home
                and not cargo_home.is_relative_to(source) and not cargo_home.is_relative_to(ROOT)
                and not any((cargo_home / name).exists() for name in ('config', 'config.toml')),
                'EXTERNAL_CARGO_HOME_WITHOUT_OVERRIDE_REQUIRED')
        rustc = Path(checked(['rustup', 'which', '--toolchain', '1.95.0', 'rustc'], 'rustc-path').strip()).resolve(strict=True)
        env['RUSTC'] = str(rustc)
        rustc_version = checked([str(rustc), '-Vv'], 'rustc-version')
        cargo_version = checked(['cargo', '+1.95.0', '-Vv'], 'cargo-version')
        require(re.findall(r'^release: (.+)$', rustc_version, re.M) == ['1.95.0']
                and re.findall(r'^release: (.+)$', cargo_version, re.M) == ['1.95.0'],
                'ACTUAL_COMPILER_AND_CARGO_195_REQUIRED')
        report['build_environment'] = {key: env.get(key) for key in (
            'CARGO_HOME', 'CARGO_TARGET_DIR', 'CARGO_BUILD_JOBS', 'CARGO_INCREMENTAL',
            'RUSTC', 'RUSTUP_TOOLCHAIN', 'LD_LIBRARY_PATH')}
        report['runner_environment'] = {key: env.get(key) for key in (
            'GITHUB_RUN_ID', 'GITHUB_RUN_ATTEMPT', 'GITHUB_JOB', 'GITHUB_EVENT_NAME',
            'RUNNER_NAME', 'RUNNER_ARCH', 'RUNNER_OS', 'ImageOS', 'ImageVersion')}
        checked(['cargo', '+1.95.0', 'metadata', '--locked', '--manifest-path',
                 'trillionnium/Cargo.toml', '--format-version', '1'], 'cargo-graph')
        build = checked(build_command(args.mode), 'build')
        built_artifacts = select_binaries(build, source, target, args.mode)
        write(out / 'compiler-artifacts.json', {role: artifact
              for role, (_, artifact) in built_artifacts.items()})
        for role, (built, artifact) in built_artifacts.items():
            initial = file_record(built)
            binary = out / ('trnm-pon-node-' + role)
            with built.open('rb') as original, binary.open('xb') as retained:
                shutil.copyfileobj(original, retained)
            binary.chmod(0o500)
            copied = file_record(binary)
            require(copied['sha256'] == initial['sha256'] and copied['bytes'] == initial['bytes'],
                    'BINARY_CAPTURE_CHANGED')
            report['executables'][role] = {'compiler_artifact': artifact,
                'built_before': initial, 'retained_before': copied,
                'execution_path': str(built if role == 'cli' else binary)}
            executable_paths[role] = (built, binary)
        binary = executable_paths['libtest'][1]
        listing = checked([str(binary), '--list', '--format=pretty'], 'libtest-list')
        report['libtest_list'] = validate_list(listing, selected)
        if args.mode == 'fixed':
            integration_binary = executable_paths['pool-integration'][1]
            listing = checked([str(integration_binary), '--list', '--format=pretty'], 'pool-integration-list')
            report['pool_integration_list'] = validate_list(listing, POOL_INTEGRATION, exact=True)
        for index, name in enumerate(selected):
            label = f'test-{index + 1:02d}'
            command = [str(binary), '--exact', name, '--nocapture', '--test-threads=1']
            process = capture(command, source, out, label, env)
            case = {'test': name, 'process': process, 'expected_outcome_observed': False}
            try:
                case.update(validate_control(name, args.mode, process,
                    (out / (label + '.stdout')).read_text(), (out / (label + '.stderr')).read_text()))
            except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
                case['error'] = type(error).__name__ + ': ' + str(error)
                report['errors'].append(name + ': ' + case['error'])
            report['cases'].append(case)
            write(out / 'report.json', report)
        if args.mode == 'fixed':
            label = 'pool-integration'
            command = [str(integration_binary), '--test-threads=1', '--format=pretty']
            process = capture(command, source, out, label, env)
            integration = {'process': process, 'expected_outcome_observed': False}
            try:
                require(successful(process), 'POOL_INTEGRATION_PROCESS_REQUIRED')
                integration.update(validate_pool_integration((out / (label + '.stdout')).read_text()))
                integration['expected_outcome_observed'] = True
            except (OSError, ValueError, KeyError, TypeError, UnicodeError) as error:
                integration['error'] = type(error).__name__ + ': ' + str(error)
                report['errors'].append(label + ': ' + integration['error'])
            report['pool_integration'] = integration
            write(out / 'report.json', report)
        require(len(report['cases']) == len(selected) and all(
            case['expected_outcome_observed'] for case in report['cases']), 'ALL_ASSIGNED_OUTCOMES_REQUIRED')
    except BaseException as error:
        report['errors'].append(type(error).__name__ + ': ' + str(error))
    finally:
        for role, (built, retained) in executable_paths.items():
            try:
                record = report['executables'][role]
                record['built_after'] = file_record(built)
                record['retained_after'] = file_record(retained)
                require(record['built_before'] == record['built_after']
                        and record['retained_before'] == record['retained_after'],
                        'EXECUTED_BINARY_CHANGED:' + role)
            except BaseException as error:
                report['errors'].append(role + '-binary-after: ' + type(error).__name__ + ': ' + str(error))
        report['native_control_processes_started'] = sum(
            case['process'].get('started') is True for case in report['cases'])
        report['matched_pass_controls'] = sum(
            case.get('expected_outcome_observed') is True and case.get('expected') == 'pass'
            for case in report['cases'])
        report['matched_failure_controls'] = sum(
            case.get('expected_outcome_observed') is True and case.get('expected') == 'fail'
            for case in report['cases'])
        report['native_pool_integration_process_started'] = (
            report['pool_integration'] is not None
            and report['pool_integration']['process'].get('started') is True)
        for label, root, sha in (('driver', ROOT, args.driver_sha), ('subject', source, args.source_sha)):
            try:
                identity = verify_source('head', sha, root=root)
                report['source_after'][label] = identity
                write(out / (label + '-source-after.json'), identity)
                require(identity == report['source_before'].get(label), 'SOURCE_CHANGED:' + label)
            except BaseException as error:
                failure = label + '-source-after: ' + type(error).__name__ + ': ' + str(error)
                report['errors'].append(failure)
                write(out / (label + '-source-after-error.json'), {
                    'schema': 'pon-component-source-check-failure-v1',
                    'expected_commit': sha, 'verified': False, 'error': failure})
        if not report['errors']:
            report['result'] = 'PASS'
        write(out / 'report.json', report)
    return report



def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--source-sha', required=True)
    parser.add_argument('--driver-sha', required=True)
    parser.add_argument('--mode', required=True, choices=tuple(MODE_GROUPS))
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    try:
        report = run(args)
    except (OSError, ValueError) as error:
        print(type(error).__name__ + ': ' + str(error), file=sys.stderr)
        return 1
    print(json.dumps({'schema': SCHEMA, 'result': report['result'], 'mode': args.mode,
                      'report': str(args.out / 'report.json'), **dict.fromkeys(FALSE_FLAGS, False)}))
    return 0 if report['result'] == 'PASS' else 1


if __name__ == '__main__':
    raise SystemExit(main())
