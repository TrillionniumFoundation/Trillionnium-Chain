#!/usr/bin/env python3
"""Counterexamples to stale profiles and promoted navigation/CI evidence."""
import ast
from copy import deepcopy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from check_applicability import (
    ROOT, REGISTRY, NATIVE_STORAGE_ENTRY, NATIVE_STORAGE_PROFILE, NATIVE_STORAGE_TESTS,
    EVALUATION_QUORUM_PROFILE, EVALUATION_QUORUM_TESTS, validate_evaluation_quorum_profile,
    MODEL_EVOLUTION_PROFILE, MODEL_TASK_WINDOWS_PROFILE, CELL_P2P_PROFILE,
    MODEL_AND_CELL_TESTS, validate_model_and_cell_profile,
    NATIVE_CONTINUATION_PROFILES, validate_native_continuation_profile,
    validate, markdown, profile_table,
)
from report_module_evidence import check_test_selector, python_symbols


class ParserCacheMutationTests(unittest.TestCase):
    """Warm parsing must never turn a previous source binding into authority."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pon-parser-cache-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def replace_same_metadata(self, path, text):
        before = path.stat()
        self.assertEqual(len(text.encode()), before.st_size)
        path.write_text(text)
        os.utime(path, ns=(before.st_atime_ns, before.st_mtime_ns))
        after = path.stat()
        self.assertEqual(after.st_size, before.st_size)
        self.assertEqual(after.st_mtime_ns, before.st_mtime_ns)

    def test_warm_rust_parser_reads_same_size_same_mtime_changes(self):
        path = self.root / 'bound.rs'
        original = '#[test]\nfn test_bound() {}\n'
        path.write_text(original)
        for _ in range(2):
            check_test_selector(self.root, 'bound.rs::test_bound')
        self.replace_same_metadata(path, '#[test]\nfn test_other() {}\n')
        with self.assertRaisesRegex(ValueError, 'missing Rust callable'):
            check_test_selector(self.root, 'bound.rs::test_bound')
        check_test_selector(self.root, 'bound.rs::test_other')
        self.replace_same_metadata(path, original)
        check_test_selector(self.root, 'bound.rs::test_bound')

    def test_warm_python_parser_reads_same_size_same_mtime_changes(self):
        path = self.root / 'bound.py'
        original = 'def test_bound():\n    return 1\n'
        path.write_text(original)
        for _ in range(2):
            check_test_selector(self.root, 'bound.py::test_bound')
        self.replace_same_metadata(path, 'def test_other():\n    return 1\n')
        with self.assertRaisesRegex(ValueError, 'missing Python owner'):
            check_test_selector(self.root, 'bound.py::test_bound')
        check_test_selector(self.root, 'bound.py::test_other')
        self.replace_same_metadata(path, original)
        check_test_selector(self.root, 'bound.py::test_bound')

    def test_warm_rust_parser_refuses_comments_strings_and_unattributed_helpers(self):
        path = self.root / 'bound.rs'
        original = '#[test]\nfn test_bound() {}\n'
        for text in ['// #[test]\n// fn test_bound() {}',
                     '/* outer /* inner */ #[test] fn test_bound() {} */',
                     'const S: &str = r#"#[test] fn test_bound() {}"#;',
                     'fn test_bound() {}']:
            with self.subTest(source=text):
                path.write_text(original)
                check_test_selector(self.root, 'bound.rs::test_bound')
                path.write_text(text)
                with self.assertRaises(ValueError):
                    check_test_selector(self.root, 'bound.rs::test_bound')
                path.write_text(original)
                check_test_selector(self.root, 'bound.rs::test_bound')

    def test_python_symbol_results_cannot_pollute_later_calls(self):
        text = 'class Suite:\n    def test_bound(self):\n        pass\n'
        symbols = python_symbols(text)
        add = getattr(symbols, 'add', None)
        if add is not None:
            add('Suite.test_forged')
        self.assertNotIn('Suite.test_forged', python_symbols(text))
        clear = getattr(symbols, 'clear', None)
        if clear is not None:
            clear()
        self.assertIn('Suite.test_bound', python_symbols(text))

    def test_warm_parser_cache_keeps_missing_and_escaped_path_checks(self):
        path = self.root / 'bound.rs'
        text = '#[test]\nfn test_bound() {}\n'
        path.write_text(text)
        check_test_selector(self.root, 'bound.rs::test_bound')
        path.unlink()
        with self.assertRaisesRegex(ValueError, 'missing evidence'):
            check_test_selector(self.root, 'bound.rs::test_bound')
        with tempfile.TemporaryDirectory(prefix='pon-parser-outside-') as directory:
            outside = Path(directory) / 'bound.rs'
            outside.write_text(text)
            path.symlink_to(outside)
            with self.assertRaisesRegex(ValueError, 'missing evidence'):
                check_test_selector(self.root, 'bound.rs::test_bound')


class RustAttributeScanTests(unittest.TestCase):
    """Current source binding must finish even with ambiguous attribute runs."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='pon-attribute-scan-')
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.path = self.root / 'bound.rs'

    def bind(self, text, symbol='bound'):
        self.path.write_text(text)
        check_test_selector(self.root, 'bound.rs::' + symbol)

    def test_normal_attributes_and_unicode_whitespace_stay_bound(self):
        for text in [
            '#[test]\nfn bound() {}',
            '#[test]#[ignore]#[allow(dead_code)] fn bound() {}',
            '#[test]\n#[ignore]\n#[allow(dead_code)]\nfn bound () {}',
            '#[test]\u2003#[ignore]\r\nfn\u2003bound\u2003() {}',
            '#[test]#[outer[inner]] fn bound() {}',
            '#[test]#[outer] remaining ] fn bound() {}',
        ]:
            with self.subTest(source=text):
                self.bind(text)

    def test_attribute_line_and_exact_callable_boundaries_stay_required(self):
        for text in [
            '#[test] #[attr(\n)] fn bound() {}',
            '#[test] fn bound_extra() {}\nfn bound() {}',
            '#[test] fn bound<T>() {}\nfn bound() {}',
            '#[test] #[ignore] fn other() {}\nfn bound() {}',
        ]:
            with self.subTest(source=text), self.assertRaisesRegex(
                    ValueError, '^not an attributed Rust test selector$'):
                self.bind(text)

    def test_overlapping_literal_symbols_do_not_bind_another_name(self):
        for symbol in ['abababab', 'aaaaa', '\u00e9\u00e9\u00e9']:
            with self.subTest(symbol=symbol):
                self.bind('#[test] fn ' + symbol + 'extra() {}\n#[test] fn ' + symbol + '() {}', symbol)
                with self.assertRaisesRegex(ValueError, '^not an attributed Rust test selector$'):
                    self.bind('#[test] fn ' + symbol + 'extra() {}\nfn ' + symbol + '() {}', symbol)

    def test_source_beyond_parse_cache_limit_keeps_its_final_test(self):
        padding = '/*' + 'x' * (1024 * 1024) + '*/\n'
        self.bind(padding + '#[test]\nfn bound() {}')
        with self.assertRaisesRegex(ValueError, '^not an attributed Rust test selector$'):
            self.bind(padding + 'fn bound() {}')

    def bounded_binding(self, text, expected):
        self.path.write_text(text)
        # This known child only imports the current checker and reads this one
        # fixture. subprocess.run kills and reaps it on timeout; it creates no
        # grandchildren or output files, and the fixture is cleaned afterwards.
        child = '''import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from report_module_evidence import check_test_selector
root = Path(sys.argv[2])
selector = 'bound.rs::bound'
print('BOUND-ENTERED', flush=True)
try:
    check_test_selector(root, selector)
except ValueError as error:
    if sys.argv[3] != 'refuse' or str(error) != 'not an attributed Rust test selector':
        raise
    print('BOUND-REFUSE')
else:
    if sys.argv[3] != 'accept':
        raise AssertionError('unattributed helper was accepted')
    print('BOUND-ACCEPT')
'''
        try:
            result = subprocess.run(
                [sys.executable, '-I', '-B', '-c', child,
                 str(Path(__file__).resolve().parent), str(self.root), expected],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                timeout=3.0, check=False,
            )
        except subprocess.TimeoutExpired:
            self.fail('current attributed-test binding exceeded the 3-second fixture deadline')
        self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))
        self.assertEqual(result.stderr, b'')
        self.assertEqual(result.stdout, ('BOUND-ENTERED\nBOUND-' + expected.upper() + '\n').encode())

    def test_ambiguous_attributes_refuse_unattributed_helper_within_deadline(self):
        prefix = '#[test]' + '#[allow(dead_code)]' * 512 + 'fn other() {}\n'
        self.bounded_binding(prefix + 'fn bound() {}', 'refuse')

    def test_ambiguous_attributes_do_not_block_a_later_real_test(self):
        prefix = '#[test]' + '#[allow(dead_code)]' * 512 + 'fn other() {}\n'
        self.bounded_binding(prefix + '#[test] fn bound() {}', 'accept')


class NativeContinuationApplicabilityTests(unittest.TestCase):
    """Source navigation must not substitute old domains or grant acceptance."""

    def setUp(self):
        profiles = json.loads((ROOT / REGISTRY).read_text())['profiles']
        self.profiles = [row for row in profiles if row['id'] in NATIVE_CONTINUATION_PROFILES]
        self.assertEqual({row['id'] for row in self.profiles}, {
            'native-growth-reference-v2', 'native-local-budget-obligations-v1',
            'native-cell-task-computation-dev-v1',
        })
        self.assertEqual(len(self.profiles), 3)

    def test_actual_owners_and_all_native_recovery_controls_are_bound(self):
        for profile in self.profiles:
            validate_native_continuation_profile(profile)
            for selector in profile['tests']:
                check_test_selector(ROOT, selector)

    def test_cell_task_bridge_literal_ten_original_controls_remain_source_only(self):
        bridge = next(p for p in self.profiles if p['id'] == 'native-cell-task-computation-dev-v1')
        prefix = ('trillionnium/crates/trnm-pon-node/src/store/task_operation_v2/'
                  'reconciliation/cell_task_computation/tests.rs::')
        required = {prefix + name for name in (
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
        )}
        self.assertEqual(set(bridge['tests']), required)
        self.assertEqual(len(bridge['tests']), 10)
        self.assertEqual(bridge['evidence_class'], 'source-binding')
        for field in ('configuration', 'revision_pointer', 'consensus_revision', 'receipt'):
            self.assertIsNone(bridge[field])
        for selector in sorted(required):
            mutation = deepcopy(bridge)
            mutation['tests'].remove(selector)
            with self.subTest(selector=selector), self.assertRaises(ValueError):
                validate_native_continuation_profile(mutation)

    def test_growth_cannot_reuse_old_profile_or_local_budget_claim_consensus(self):
        for original in self.profiles:
            for field, value in (
                ('configuration', 'config/pon/continuity-v1.json'),
                ('consensus_revision', 12), ('modules', ['M07']),
                ('entrypoint', {'path': 'trillionnium/crates/trnm-pon-node/src/store.rs',
                                'symbol': 'Node::open'}),
            ):
                profile = deepcopy(original)
                profile[field] = value
                with self.subTest(profile=original['id'], field=field), self.assertRaises(ValueError):
                    validate_native_continuation_profile(profile)

    def test_no_required_native_control_can_disappear(self):
        for original in self.profiles:
            for selector in NATIVE_CONTINUATION_PROFILES[original['id']]['tests']:
                profile = deepcopy(original)
                profile['tests'].remove(selector)
                with self.subTest(selector=selector), self.assertRaises(ValueError):
                    validate_native_continuation_profile(profile)

    def test_navigation_cannot_be_promoted_to_an_execution_receipt(self):
        for original in self.profiles:
            for field, value in (('evidence_class', 'local-execution'),
                                 ('receipt', {'result': 'PASS'})):
                profile = deepcopy(original)
                profile[field] = value
                with self.subTest(profile=original['id'], field=field), self.assertRaises(ValueError):
                    validate_native_continuation_profile(profile)


class EvaluationQuorumApplicabilityTests(unittest.TestCase):
    """Exercise new profile identity without copying historical receipt trees."""

    def setUp(self):
        profiles = json.loads((ROOT / REGISTRY).read_text())['profiles']
        self.profile = next(row for row in profiles if row['id'] == EVALUATION_QUORUM_PROFILE)

    def test_current_quorum_profile_binds_real_native_and_independent_tests(self):
        validate_evaluation_quorum_profile(self.profile)
        self.assertEqual(self.profile['evidence_class'], 'source-binding')
        self.assertIsNone(self.profile['receipt'])
        for path, names in EVALUATION_QUORUM_TESTS.items():
            for name in names:
                check_test_selector(ROOT, path + '::' + name)

    def test_quorum_profile_cannot_reuse_legacy_configuration_or_claim_another_owner(self):
        for field, value in [
            ('configuration', 'config/pon/public-evaluation-native-v1.json'),
            ('consensus_revision', 6), ('revision_pointer', 'consensus_revision'),
            ('entrypoint', {'path': 'trillionnium/crates/trnm-mvcc-fee/src/public_evaluation.rs',
                            'symbol': 'freeze'}),
            ('document', 'docs/protocol/pon-nakamoto-v1/details/PUBLIC_EVALUATION_LIFECYCLE.md'),
            ('modules', ['M11']),
        ]:
            with self.subTest(field=field):
                profile = deepcopy(self.profile)
                profile[field] = value
                with self.assertRaises(ValueError):
                    validate_evaluation_quorum_profile(profile)

    def test_quorum_profile_cannot_drop_any_native_or_reference_control(self):
        for selector in self.profile['tests']:
            with self.subTest(selector=selector):
                profile = deepcopy(self.profile)
                profile['tests'].remove(selector)
                with self.assertRaisesRegex(ValueError, 'independent oracle controls required'):
                    validate_evaluation_quorum_profile(profile)


class ModelAndCellApplicabilityTests(unittest.TestCase):
    """Preserve actual new owners without relabelling old profiles or receipts."""

    def setUp(self):
        profiles = json.loads((ROOT / REGISTRY).read_text())['profiles']
        self.profiles = {row['id']: row for row in profiles if row['id'] in MODEL_AND_CELL_TESTS}

    def test_explicit_profiles_name_actual_native_and_independent_controls(self):
        for profile in self.profiles.values():
            validate_model_and_cell_profile(profile)
            self.assertEqual(profile['evidence_class'], 'source-binding')
            self.assertIsNone(profile['receipt'])
            for selector in profile['tests']:
                check_test_selector(ROOT, selector)

    def test_evolution_and_task_windows_cannot_inherit_revision15_or_offline_history(self):
        for identifier in (MODEL_EVOLUTION_PROFILE, MODEL_TASK_WINDOWS_PROFILE):
            for field, value in [
                ('configuration', 'config/pon/public-evaluation-quorum-v2.json'),
                ('consensus_revision', 15), ('consensus_revision', None),
                ('revision_pointer', 'genesis_overrides.consensus_revision'),
                ('document', 'docs/protocol/pon-nakamoto-v1/details/MODEL_OPERATIONS_ACCEPTANCE_V1.md'),
                ('entrypoint', {'path': 'formal/pon-nakamoto-v1/model_window_history.py',
                                'symbol': 'verify_window'}),
                ('modules', ['M11']),
            ]:
                with self.subTest(identifier=identifier, field=field):
                    profile = deepcopy(self.profiles[identifier])
                    profile[field] = value
                    with self.assertRaises(ValueError):
                        validate_model_and_cell_profile(profile)

    def test_cell_bytes_cannot_claim_consensus_or_model_installation_owner(self):
        for field, value in [
            ('configuration', 'config/pon/model-evolution-v5.json'),
            ('consensus_revision', 16), ('revision_pointer', 'consensus_revision'),
            ('entrypoint', {'path': 'trillionnium/crates/trnm-pon-node/src/main.rs', 'symbol': 'run'}),
            ('document', 'docs/development/specs/pon/MODEL_EVOLUTION_V5.md'),
            ('modules', ['M09', 'M15']),
        ]:
            with self.subTest(field=field):
                profile = deepcopy(self.profiles[CELL_P2P_PROFILE])
                profile[field] = value
                with self.assertRaises(ValueError):
                    validate_model_and_cell_profile(profile)

    def test_no_parent_no_gain_owner_pin_or_slow_peer_control_can_be_dropped(self):
        for identifier, original in self.profiles.items():
            for selector in original['tests']:
                with self.subTest(identifier=identifier, selector=selector):
                    profile = deepcopy(original)
                    profile['tests'].remove(selector)
                    with self.assertRaisesRegex(ValueError, 'negative and native control coverage'):
                        validate_model_and_cell_profile(profile)


class ApplicabilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix='pon-applicability-')
        cls.root = Path(cls.temp.name) / 'source'
        shutil.copytree(ROOT, cls.root, ignore=shutil.ignore_patterns(
            '.git', 'target', '__pycache__', '.pytest_cache', 'node_modules'))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def reject(self, change, path=REGISTRY):
        p = self.root / path
        raw = p.read_bytes()
        try:
            data = json.loads(raw)
            change(data)
            p.write_text(json.dumps(data))
            with self.assertRaises((ValueError, KeyError)):
                validate(self.root)
        finally:
            p.write_bytes(raw)

    def test_current_table_binds_all_procedures_without_execution(self):
        result = validate(self.root)
        self.assertEqual(len(result['procedures']), 39)
        self.assertEqual({r['module'] for r in result['procedures']}, {f'M{i:02}' for i in range(18)})
        self.assertFalse(result['tests_executed_by_this_checker'])
        self.assertFalse(result['acceptance_granted'])
        self.assertIn('M05.ReconsiderAfterReorg', markdown(result))

    def test_wrong_profile_revision_rejects(self):
        self.reject(lambda d: d['profiles'][3].update(consensus_revision=8))

    def test_missing_profile_rejects(self):
        self.reject(lambda d: d['profiles'].pop())

    def test_duplicate_profile_rejects(self):
        self.reject(lambda d: d['profiles'].append(d['profiles'][0]))

    def test_missing_doc_rejects(self):
        self.reject(lambda d: d['profiles'][0].update(document='docs/missing.md'))

    def test_missing_entry_rejects(self):
        self.reject(lambda d: d['profiles'][0]['entrypoint'].update(symbol='not_an_entry'))

    def test_source_binding_cannot_be_promoted_to_measurement(self):
        self.reject(lambda d: d['profiles'][0].update(evidence_class='local-execution'))

    def test_source_binding_cannot_invent_receipt(self):
        self.reject(lambda d: d['profiles'][0].update(receipt='current-head-pass'))

    def test_claimed_ci_pass_rejects(self):
        self.reject(lambda d: d['delivery'].update(hosted_head_status='PASS'))

    def test_claimed_merge_pass_rejects(self):
        self.reject(lambda d: d['delivery'].update(prospective_merge_status='PASS'))

    def test_stale_snapshot_package_count_rejects(self):
        self.reject(lambda d: d.update(workspace_packages=24), 'docs/development/CURRENT_SNAPSHOT_V1.json')

    def test_local_policy_cannot_claim_consensus_revision(self):
        self.reject(lambda d: d['profiles'][-1].update(consensus_revision=10))

    def reject_native_profile_with_current_table(self, change, message):
        """Regenerating navigation must not conceal a changed storage contract."""
        registry = self.root / REGISTRY
        authority = self.root / 'docs/architecture/TRNM_DOCUMENTATION_AUTHORITY_V1.md'
        original_registry, original_authority = registry.read_bytes(), authority.read_bytes()
        try:
            data = json.loads(original_registry)
            profile = next(p for p in data['profiles'] if p['id'] == NATIVE_STORAGE_PROFILE)
            change(profile, data)
            registry.write_text(json.dumps(data))
            start, end = '<!-- applicability-table:start -->', '<!-- applicability-table:end -->'
            before, rest = original_authority.decode().split(start, 1)
            _, after = rest.split(end, 1)
            authority.write_text(before + start + '\n' + profile_table(data['profiles']) +
                                 '\n' + end + after)
            with self.assertRaisesRegex(ValueError, message):
                validate(self.root)
        finally:
            registry.write_bytes(original_registry)
            authority.write_bytes(original_authority)

    def test_native_authenticated_profile_is_explicit_local_source_navigation(self):
        result = validate(self.root)
        # The current source registry includes the explicitly research-only
        # native Cell/Task bridge. Count the complete exact roster independently.
        self.assertEqual(len(result['profiles']), 25)
        self.assertEqual({p['id'] for p in result['profiles']}, {
            'evaluation-v1', 'lifecycle-v2', 'lifecycle-v3', 'lifecycle-v4',
            'checkpoint-tile-v1', 'local-pool-reconciliation', 'protected-hello-handoff',
            'integer-factor-v2', 'public-intake-v3-r10', 'continuity-v1',
            'model-evidence-v3', 'model-composition-v4', 'native-evaluation-quorum-v2',
            'w1-verifier-equivalence', 'history-state-resource-bounds', 'internal-error-identity',
            'account-archive-research-v1', 'model-window-history-v1',
            'native-authenticated-storage-v1', 'model-evolution-v5', 'model-task-windows-v1',
            'cell-p2p-v1', 'native-growth-reference-v2', 'native-local-budget-obligations-v1',
            'native-cell-task-computation-dev-v1',
        })
        profile = next(p for p in result['profiles'] if p['id'] == NATIVE_STORAGE_PROFILE)
        self.assertEqual(profile['entrypoint'], NATIVE_STORAGE_ENTRY)
        for field in ('configuration', 'revision_pointer', 'consensus_revision', 'receipt'):
            self.assertIsNone(profile[field])
        self.assertEqual(profile['evidence_class'], 'source-binding')
        for path, symbols in NATIVE_STORAGE_TESTS.items():
            self.assertTrue({path + '::' + symbol for symbol in symbols} <= set(profile['tests']))
        self.assertFalse(result['acceptance_granted'])
        self.assertFalse(result['tests_executed_by_this_checker'])

    def test_native_profile_cannot_reuse_existing_consensus_configuration(self):
        def change(profile, data):
            configured = next(p for p in data['profiles'] if p['configuration'] is not None)
            for field in ('configuration', 'revision_pointer', 'consensus_revision'):
                profile[field] = configured[field]
        self.reject_native_profile_with_current_table(change, 'storage is local')

    def test_native_profile_cannot_substitute_valid_legacy_opener(self):
        self.reject_native_profile_with_current_table(
            lambda p, _: p['entrypoint'].update(symbol='Node::open'), 'explicit opener')

    def test_native_profile_requires_cli_migration_and_independent_storage_controls(self):
        for path in NATIVE_STORAGE_TESTS:
            with self.subTest(path=path):
                self.reject_native_profile_with_current_table(
                    lambda p, _, path=path: p.update(
                        tests=[s for s in p['tests'] if not s.startswith(path + '::')]),
                    'control selector coverage')

    def test_native_profile_cannot_substitute_standalone_archive_document(self):
        self.reject_native_profile_with_current_table(
            lambda p, _: p.update(document=
                'docs/protocol/pon-nakamoto-v1/details/AUTHENTICATED_STATE_ARCHIVE_V1.md'),
            'contract identity')

    def test_native_profile_retains_storage_recovery_and_evidence_owners(self):
        self.reject_native_profile_with_current_table(
            lambda p, _: p['modules'].remove('M08'), 'responsibility coverage')

    def test_duplicate_profile_controls_do_not_count_as_additional_coverage(self):
        self.reject_native_profile_with_current_table(
            lambda p, _: p['tests'].append(p['tests'][0]), 'duplicate profile test')

    def test_compact_rejection_and_storage_python_controls_bind_every_real_test(self):
        rows = validate(self.root)['procedures']
        row = next(r for r in rows if r['operation'] == 'M17.QualifyExecutedCampaign')
        selectors = set(row['evidence_selectors'])
        for path, count in [
            ('formal/pon-nakamoto-v1/test_account_multiproof_oracle.py', 28),
            ('formal/pon-nakamoto-v1/test_native_authenticated_storage_oracle.py', 29),
            ('formal/pon-nakamoto-v1/test_obligation_range_oracle.py', 13),
            ('scripts/ci/test_work_rejection_report.py', 92),
        ]:
            tree = ast.parse((self.root / path).read_text())
            expected = {path + '::' + cls.name + '.' + method.name
                        for cls in tree.body if isinstance(cls, ast.ClassDef)
                        for method in cls.body if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
                        and method.name.startswith('test_')}
            self.assertEqual(len(expected), count, path)
            self.assertTrue(expected <= selectors, path)
        for path, symbol in [
            ('formal/pon-nakamoto-v1/native_authenticated_storage_oracle.py', 'compare_migration'),
            ('formal/pon-nakamoto-v1/account_multiproof_oracle.py', 'root_for_updates'),
            ('formal/pon-nakamoto-v1/obligation_range_oracle.py', 'check_observation'),
            ('formal/pon-nakamoto-v1/obligation_range_oracle.py', 'native_negative_controls'),
            ('scripts/pon_work_rejection_report.py', 'verify'),
        ]:
            self.assertIn({'path': path, 'symbol': symbol}, row['runtime_symbols'])
        self.assertIsNone(row['ordinary_product_entrypoint'])

    def test_factor_and_public_queue_bind_real_tests_without_execution(self):
        result = validate(self.root)
        profiles = {p['id']: p for p in result['profiles']}
        self.assertEqual(profiles['integer-factor-v2']['consensus_revision'], 11)
        self.assertIsNone(profiles['public-intake-v3-r10']['consensus_revision'])
        row = next(r for r in result['procedures']
                   if r['operation'] == 'M10.SubmitFactorContribution')
        self.assertEqual(len([s for s in row['evidence_selectors'] if s.startswith(
            'trillionnium/crates/trnm-pon-node/tests/integer_factor_candidate_v2.rs::')]), 4)
        native = {s for s in profiles[MODEL_EVOLUTION_PROFILE]['tests'] if s.startswith((
            'trillionnium/crates/trnm-mvcc-fee/', 'trillionnium/crates/trnm-pon-node/'))}
        self.assertTrue(native <= set(row['evidence_selectors']))
        self.assertEqual(row['evidence_class'], 'source-binding')
        self.assertFalse(result['tests_executed_by_this_checker'])
        self.assertFalse(result['acceptance_granted'])

    def test_helper_is_not_a_test_even_when_callable(self):
        with self.assertRaises(ValueError):
            check_test_selector(self.root, 'trillionnium/crates/trnm-pon-node/tests/local_mempool.rs::signature')

    def test_commented_or_string_literal_test_is_not_executable(self):
        path = self.root / 'fake_test.rs'
        try:
            for text in ['// #[test]\n// fn test_fake() {}',
                         '/* outer /* inner */ #[test] fn test_fake() {} */',
                         'const S: &str = r#"#[test] fn test_fake() {}"#;']:
                path.write_text(text)
                with self.assertRaises(ValueError):
                    check_test_selector(self.root, 'fake_test.rs::test_fake')
        finally:
            path.unlink(missing_ok=True)

    def test_stale_documented_profile_revision_rejects(self):
        path = self.root / 'docs/architecture/TRNM_DOCUMENTATION_AUTHORITY_V1.md'
        original = path.read_text()
        try:
            path.write_text(original.replace(', revision9', ', revision8'))
            with self.assertRaisesRegex(ValueError, 'table drift'):
                validate(self.root)
        finally:
            path.write_text(original)

    def test_native_m06_execution_and_delta_name_actual_node_owner(self):
        rows = validate(self.root)['procedures']
        for operation in ['M06.ExecuteCandidate', 'M06.DeriveBranchDelta']:
            row = next(r for r in rows if r['operation'] == operation)
            self.assertEqual(row['controlled_entrypoint']['symbol'], 'Node::admit')
            self.assertEqual(row['persistence_owner']['symbol'], 'Node::open')
            self.assertIsNone(row['ordinary_product_entrypoint'])
            self.assertTrue(any('derived_commitment.rs::' in t for t in row['evidence_selectors']))

    def test_native_m05_reconciliation_is_explicit_not_ordinary_product(self):
        rows = validate(self.root)['procedures']
        row = next(r for r in rows if r['operation'] == 'M05.ReconsiderAfterReorg')
        self.assertEqual(row['controlled_entrypoint']['symbol'], 'Node::pool_status')
        self.assertEqual(row['runtime_symbols'][0]['symbol'], 'Node::pool_reconcile')
        self.assertIsNone(row['ordinary_product_entrypoint'])
        self.assertEqual(set(row['evidence_selectors']), {
            'trillionnium/crates/trnm-pon-node/tests/local_mempool.rs::queued_facts_reopen_exact_raws_real_typed_gate_and_funding_nonce_dependencies',
            'trillionnium/crates/trnm-pon-node/tests/local_mempool.rs::retained_groups_restore_after_real_heavier_fork_and_terminal_prune_is_monotonic',
            'trillionnium/crates/trnm-pon-node/src/store/mempool.rs::native_reconcile_and_submission_apply_each_retained_transaction_once_per_operation',
            'trillionnium/crates/trnm-pon-node/src/store/mempool.rs::signature_cache_survives_cancellation_and_unwind_without_publishing_suffix',
        })


if __name__ == '__main__':
    unittest.main(verbosity=2)
