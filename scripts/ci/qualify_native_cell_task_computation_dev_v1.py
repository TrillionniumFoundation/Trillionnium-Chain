#!/usr/bin/env python3
"""Offline native correctness qualification; no worker, payment or efficacy claim."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

from ci_observation import run
from verify_ci_source import verify

ROOT = Path(__file__).resolve().parents[2]
SOURCE = 'dad8dd0f3c000ef935cd30368dee5400478b3a57'
LOCK = '86aa87b12d7299990b368a0c07b1236bce99b1f43c5f58482c2adf0266f9a25e'
BRIDGE_PREFIX = 'store::task_operation_v2::reconciliation::cell_task_computation::tests::'
FUNDING_PREFIX = 'store::funding::tests::'
BRIDGE = frozenset(BRIDGE_PREFIX + name for name in (
    'prior_commitments_and_native_context_match_independent_golden_vectors',
    'computed_task_observation_is_read_only_on_both_backends',
    'same_input_other_task_and_unbound_claim_do_not_cross_namespaces',
    'every_frozen_commitment_and_foreign_owner_are_checked_before_computation',
    'canonical_inputs_and_actual_cell_relation_cannot_be_replaced_by_flags',
    'expired_live_window_does_not_rewrite_historical_computation',
    'changed_parent_or_generation_never_rebinds_original_begin',
    'recovered_pending_cannot_supply_a_later_parent',
    'foreign_m12_append_after_full_replay_refuses_the_exact_postcheck',
    'native_epoch_change_after_full_replay_refuses_the_exact_postcheck',
))
FUNDING = frozenset(FUNDING_PREFIX + name for name in (
    'native_budget_bridge_signed_escrow_anchor_reorg_and_unknown_effect_replay',
    'native_funding_legacy_rejects_late_generation_commit',
    'native_funding_authenticated_rejects_late_generation_commit',
    'native_payment_legacy_rejects_late_generation_commit',
    'native_payment_authenticated_rejects_late_generation_commit',
    'native_funding_rejects_late_context_replacement',
    'native_payment_rejects_late_context_replacement',
    'native_payment_bridge_task_exact_signed_transition_net_balance_and_reorg',
    'native_payment_bridge_quota_exact_consumer_authorized_operations_and_native_fees',
    'native_payment_bridge_evaluated_release_claim_and_individual_reward_maturity',
    'native_payment_bridge_reference_task_requires_confirmed_gsc2_transition',
    'native_no_gain_research_fee_preserves_escrow_source_and_chainwork',
))
CELL = frozenset((
    'seven_python_v2_controls_match_native_complete_values_and_all_five_w1_tiles',
    'owner_pin_and_foreign_task_never_come_from_the_claim',
    'rehashed_intermediate_tensor_and_checkpoint_substitution_fail_after_valid_w1',
    'every_w1_tile_requires_full_material_product_transcript_and_challenge',
    'historical_is_repeatable_after_expiry_but_live_checks_both_clock_cuts',
    'two_real_node_stores_and_cold_recovery_agree_on_history_after_active_tip_changes',
    'malformed_owner_schema_numbers_masks_and_utf8_fail_before_any_proof',
    'state_counter_weight_and_action_rules_refuse_instead_of_saturation_or_fallback',
    'maximum_batch_and_raw_source_token_cap_replay_all_columns_and_reject_one_more',
    'a_following_native_task_really_consumes_the_verified_successor_model_and_state',
    'ordinary_native_cli_uses_separate_owner_input_and_real_node_parent_for_cold_historical_replay',
    'native_cli_refuses_writable_symlinked_missing_owner_inputs_and_new_store_creation',
))
TASK = frozenset((
    'unknown_output_uses_native_once_fence_and_real_delivery_on_both_backends',
    'ordinary_task_cannot_claim_full_contract_v2_admission',
    'real_old_funding_rows_cannot_backfill_a_later_native_begin_or_reservation',
    'current_paid_observation_rechecks_original_receipts_and_settlement_on_both_backends',
))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, indent=2, sort_keys=True)
        stream.write('\n')


def roster(text):
    names = re.findall(r'^([A-Za-z_][A-Za-z0-9_:]*): test$', text, re.M)
    summaries = re.findall(r'^(\d+) tests, (\d+) benchmarks$', text, re.M)
    require(names and len(names) == len(set(names)), 'empty/duplicate executable roster')
    require(summaries == [(str(len(names)), '0')], 'incomplete executable roster')
    return frozenset(names)


def checked_results(text, expected, filtered):
    summaries = re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; '
                           r'(\d+) ignored; (\d+) measured; (\d+) filtered out', text)
    require(summaries == [('ok', str(len(expected)), '0', '0', '0', str(filtered))],
            'actual pass/fail/ignore/filter counts differ')
    names = re.findall(r'^test ([A-Za-z_][A-Za-z0-9_:]*) \.\.\. ok$', text, re.M)
    require(len(names) == len(expected) and set(names) == expected,
            'actual executed success identities differ')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--phase', choices=('native', 'clippy'), required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--target', type=Path, required=True)
    args = parser.parse_args()
    out, target = args.out.resolve(), args.target.resolve()
    require(not out.is_relative_to(ROOT) and not target.is_relative_to(ROOT), 'source/output overlap')
    require(not target.is_relative_to(out) and not out.is_relative_to(target), 'build/archive overlap')
    out.mkdir(parents=True, exist_ok=False)
    target.mkdir(parents=True, exist_ok=False)
    expected = os.environ['TRNM_EXPECTED_SOURCE_SHA']
    report = {'phase': args.phase, 'expected_commit': expected, 'source_epoch': SOURCE,
              'status': 'NOT_COMPLETED', 'commands': [], 'native_cases_passed': 0,
              'elf_bytes_archived': False, 'whole_workspace_tests_executed': False,
              'pressure_execution': False, 'physical_costs_verified': False,
              'worker_execution_verified': False, 'useful_work_qualified': False,
              'payment_authority': False, 'production_activation': False}

    def command(label, argv, timeout=900):
        log = out / (label + '.log')
        save(out / (label + '.intent.json'), {'argv': argv, 'timeout_seconds': timeout})
        result = run(argv, log, timeout=timeout, expected_source=expected)
        result['log_sha256'] = digest(log)
        report['commands'].append(result)
        save(out / (label + '.result.json'), result)
        print(json.dumps({'step': label, **result}, sort_keys=True), flush=True)
        require(result['exit_code'] == 0, label + ' failed')
        return log.read_text()

    try:
        save(out / 'source-before.json', verify('head', expected, root=ROOT))
        require(subprocess.run(['git', 'merge-base', '--is-ancestor', SOURCE, expected], cwd=ROOT).returncode == 0,
                'source epoch is not an ancestor')
        require(subprocess.run(['git', 'diff', '--quiet', SOURCE, expected, '--', 'trillionnium', 'config'], cwd=ROOT).returncode == 0,
                'native source/config changed since the reviewed source epoch')
        require(digest(ROOT / 'trillionnium/Cargo.lock') == LOCK, 'original Cargo lock differs')
        compiler = command('compiler', ['rustc', '-Vv'], 120)
        require('release: 1.95.0\n' in compiler, 'original Rust 1.95 compiler required')
        command('cargo', ['cargo', '-V'], 120)
        cargo = ['cargo', 'test', '--locked', '--manifest-path', 'trillionnium/Cargo.toml',
                 '-p', 'trnm-pon-node', '--target-dir', str(target)]
        if args.phase == 'clippy':
            command('strict-workspace-clippy', ['cargo', 'clippy', '--locked', '--manifest-path',
                    'trillionnium/Cargo.toml', '--workspace', '--all-targets', '--all-features',
                    '--target-dir', str(target), '--', '-D', 'warnings'], 1800)
            report['status'] = 'PASSED_CLIPPY_ONLY'
            return
        command('format', ['cargo', 'fmt', '--manifest-path', 'trillionnium/Cargo.toml', '--all', '--', '--check'])
        command('project-boundary', ['bash', 'scripts/project-preflight.sh', '--audit'])
        command('source-negative', ['python3', '-m', 'unittest', 'discover', '-s', 'scripts/ci', '-p', 'test_ci_source_integrity.py', '-v'])
        command('runner-negative', ['python3', '-m', 'unittest', 'discover', '-s', 'scripts/ci', '-p', 'test_qualify_native_cell_task_computation_dev_v1.py', '-v'])
        command('sole-plan', ['bash', 'scripts/ci/check_canonical_development_plan.sh'], 1800)
        command('embedded-inventory', ['python3', 'scripts/refresh_distributed_source_inventory.py', '--check'])
        encoded = command('encoding-vectors', ['python3', 'scripts/experiments/native_cell_task_computation_dev_v1/encoding_vectors.py'])
        require(encoded.encode() == (ROOT / 'trillionnium/crates/trnm-pon-node/tests/data/native_cell_task_computation_dev_v1.json').read_bytes(),
                'independent vectors differ')
        command('locked-graph', ['cargo', 'metadata', '--locked', '--manifest-path', 'trillionnium/Cargo.toml', '--format-version', '1'])
        raw = command('build', cargo + ['--lib', '--test', 'cell_native_v1', '--test', 'native_task_operation_v2',
                                      '--no-run', '--message-format=json'], 1800)
        wanted = {'trnm_pon_node': 'src/lib.rs', 'cell_native_v1': 'tests/cell_native_v1.rs',
                  'native_task_operation_v2': 'tests/native_task_operation_v2.rs'}
        binaries = {}
        for line in raw.splitlines():
            try:
                item = json.loads(line)
            except json.JSONDecodeError:
                continue  # Complete original mixed stdout/stderr remains retained.
            if item.get('reason') != 'compiler-artifact' or not item.get('executable'):
                continue
            name = item['target']['name']
            if name not in wanted or not item['profile']['test']:
                continue
            source = ROOT / 'trillionnium/crates/trnm-pon-node' / wanted[name]
            require(Path(item['target']['src_path']).resolve() == source.resolve(), 'compiler source identity differs')
            require(item['fresh'] is False and name not in binaries, 'reused/duplicate native executable')
            binary = Path(item['executable']).resolve()
            require(binary.is_relative_to(target) and binary.is_file(), 'native executable escaped target')
            binaries[name] = {'path': str(binary), 'sha256': digest(binary), 'compiler_artifact': item}
        require(set(binaries) == set(wanted), 'missing native artifact')
        save(out / 'native-artifacts.json', binaries)
        lists = {name: roster(command(name + '-list', [value['path'], '--list'])) for name, value in binaries.items()}
        unit = lists['trnm_pon_node']
        require({name for name in unit if name.startswith(BRIDGE_PREFIX)} == BRIDGE, 'new ten-control roster differs')
        require({name for name in unit if name.startswith(FUNDING_PREFIX)} == FUNDING, 'original funding roster differs')
        require(lists['cell_native_v1'] == CELL and lists['native_task_operation_v2'] == TASK, 'original complete integration target differs')
        groups = [('bridge', 'trnm_pon_node', BRIDGE_PREFIX, BRIDGE),
                  ('funding', 'trnm_pon_node', FUNDING_PREFIX, FUNDING),
                  ('cell', 'cell_native_v1', None, CELL), ('task', 'native_task_operation_v2', None, TASK)]
        for label, name, selector, cases in groups:
            argv = [binaries[name]['path']] + ([selector] if selector else []) + ['--show-output', '--test-threads=1']
            result = command(label, argv, 1200)
            checked_results(result, cases, len(lists[name]) - len(cases))
            report['native_cases_passed'] += len(cases)
            require(digest(Path(binaries[name]['path'])) == binaries[name]['sha256'], 'executable changed during tests')
        docs = command('private-type-rustdoc', cargo + ['--doc', 'NativeCellTaskComputationObservationV1'], 900)
        require(re.findall(r'test result: (\w+)\. (\d+) passed; (\d+) failed; (\d+) ignored;', docs) == [('ok', '1', '0', '0')],
                'private-type compile-fail control did not actually run once')
        require('NativeCellTaskComputationObservationV1' in docs and 'compile fail' in docs,
                'private-type rustdoc identity differs')
        report['private_type_compile_fail_passed'] = True
        report['status'] = 'PASSED_SCOPED_NATIVE_CONTROLS'
    except Exception as error:
        report['status'] = 'FAILED'
        report['error'] = type(error).__name__ + ': ' + str(error)
        raise
    finally:
        try:
            save(out / 'source-after.json', verify('head', expected, root=ROOT))
        except Exception as error:
            report['status'] = 'FAILED'
            report['source_after_error'] = type(error).__name__ + ': ' + str(error)
            raise
        finally:
            save(out / 'REPORT.json', report)


if __name__ == '__main__':
    main()
