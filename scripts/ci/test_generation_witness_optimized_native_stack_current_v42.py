#!/usr/bin/env python3
'Current-route source controls with explicit retained historical workflow scope.\n\nNative input/refusal controls are unchanged. Only the archived original\nworkflow read uses the versioned historical path; current adapter and\nworkflow obligations are independently checked by V42 source controls.'
import argparse
import ast
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
RETAINED_ROOT = ROOT
BASE = '572ef32d18687bc8300dfa240da09997879292f3'
DRIVER = 'scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py'
OLD_DRIVER = 'scripts/ci/run_generation_witness_optimized_native_stack_v30.py'
WORKFLOW = '.github/workflows/generation-witness-optimized-native-stack-v30.yml'
OLD_WORKFLOW_IDENTITY = {'bytes': 8305,
    'sha256': 'c3f59bcfbca386924d9612c563d9013c5438427da7ccb9fca8c0a4cf4c0e64d3'}
PINS = json.loads("{\"scripts/ci/run_generation_witness_optimized_native_stack_v30.py\":{\"bytes\":14802,\"sha256\":\"85a483414409477369c8293dd93cd57176f9f385bebb1ab29fb02da91f38ab42\"},\"hia/platform/generation_witness_optimized_native_stack_v30/qualify.py\":{\"bytes\":16090,\"sha256\":\"e2592ab522be9849b9eefe932bfad2c6bb3b3158fdaadbe80ecc696fc0f2a399\"},\"hia/platform/generation_witness_optimized_native_stack_v30/build.py\":{\"bytes\":12445,\"sha256\":\"0f34a3949304b4e7075d89095f2ae40ec36330c9c0b7b7845ef970aec7892b06\"},\"hia/platform/generation_witness_optimized_native_stack_v30/original_build.py\":{\"bytes\":8468,\"sha256\":\"c474baf6d5f72451d3a2fa9b793398bc0de0e1f03a638975017c2339606c0c11\"},\"hia/platform/generation_witness_optimized_native_stack_v30/authoring/derive_reference.py\":{\"bytes\":4195,\"sha256\":\"31aeb6a9c45cc7cafd5a3e042c1a56b2addc63d9515231e0c8a39b8b95ed59e7\"}}")
DRIVER_EDITS = json.loads('[["\\"\\"\\"Qualify the explicit V28 optimized authority, typed transport and Linux I/O composition at the immutable triggering source.\\"\\"\\"", "\\"\\"\\"Qualify the retained V30 optimized native profile on independent current V33 inputs.\\n\\nThe original V25 failure and the V24/V28/V30 source authorities remain separate.\\nNo runtime authority, original 250 ms deadline or retained scenario is changed.\\n\\"\\"\\"", 1], ["from pathlib import Path\\nimport sys\\n", "from pathlib import Path\\nimport stat\\nimport sys\\n", 1], ["import hia_exact_ci_inputs as inputs\\n", "import hia_exact_ci_inputs_v32 as inputs\\ninputs.require(Path(inputs.__file__).resolve(strict=True) == CI_ROOT / \'hia_exact_ci_inputs_v32.py\',\\n               \'Current input admission belongs to another producer\')\\n", 1], ["CI_FILES = (\'scripts/ci/run_generation_witness_optimized_native_stack_v30.py\',\\n            \'.github/workflows/generation-witness-optimized-native-stack-v30.yml\',\\n            \'scripts/ci/hia_exact_ci_python.py\',\\n            \'scripts/ci/test_hia_exact_ci_python.py\')", "SCHEMA = \'trnm.generation-witness-optimized-native-stack-current-public-ci.v1\'\\nINPUT_SCHEMA = \'trnm.hia-public-exact-ci-inputs.v3\'\\nGRAPH_SCHEMA = \'trnm.generation-local-mutation-producer-graph.v33\'\\nRETAINED_DRIVER = \'scripts/ci/run_generation_witness_optimized_native_stack_v30.py\'\\nRETAINED_DRIVER_IDENTITY = {\'bytes\': 14802,\\n    \'sha256\': \'85a483414409477369c8293dd93cd57176f9f385bebb1ab29fb02da91f38ab42\'}\\nCI_FILES = (\\n    \'scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py\',\\n    RETAINED_DRIVER,\\n    \'.github/workflows/generation-witness-optimized-native-stack-v30.yml\',\\n    \'scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py\',\\n    \'scripts/ci/run_generation_witness_request_v16.py\',\\n    \'scripts/ci/hia_exact_ci_inputs.py\',\\n    \'scripts/ci/hia_exact_ci_inputs_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/test_hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/hia_exact_ci_python.py\',\\n    \'scripts/ci/test_hia_exact_ci_python.py\',\\n)\\n\\n\\ndef retained_driver_identity():\\n    path = ROOT / RETAINED_DRIVER\\n    info = path.lstat()\\n    inputs.require(path.resolve(strict=True) == path and stat.S_ISREG(info.st_mode)\\n                   and info.st_nlink == 1 and inputs.identity(path) == RETAINED_DRIVER_IDENTITY,\\n                   \'The complete retained V30 driver source changed\')\\n    return inputs.identity(path)\\n\\n\\ndef load_current_inputs(path, expected_head):\\n    \\"\\"\\"Invoke the complete official current validator, then bind this consumer namespace.\\"\\"\\"\\n    retained_driver_identity()\\n    prepared, env = inputs.load_inputs(path, ROOT, expected_head)\\n    inputs.require(prepared[\'schema\'] == INPUT_SCHEMA\\n                   and prepared[\'producer_graph\'][\'schema\'] == GRAPH_SCHEMA\\n                   and prepared[\'workspace_members\'] == prepared[\'producer_graph\'][\'workspace_members\'] == 29\\n                   and prepared[\'producer_graph\'][\'registry_packages\'] == 162,\\n                   \'This independent consumer requires exact current V33 inputs\')\\n    return prepared, env", 1], ["\'schema\': \'trnm.generation-witness-optimized-native-stack-public-ci.v30\', \'status\': \'FAIL\'", "\'schema\': SCHEMA, \'status\': \'FAIL\'", 1], ["              \'old_results_reused\': False, \'source_unchanged\': False,\\n", "              \'old_results_reused\': False, \'source_unchanged\': False,\\n              \'native_profile\': \'hia.platform.generation_witness_optimized_native_stack_v30.qualify\',\\n              \'original_v25_failure_superseded\': False,\\n", 1], ["        prepared, env = inputs.load_inputs(input_receipt, ROOT, expected_head)\\n", "        prepared, env = load_current_inputs(input_receipt, expected_head)\\n        result[\'current_input_receipt\'] = {\'schema\': prepared[\'schema\'],\\n            \'producer_graph_schema\': prepared[\'producer_graph\'][\'schema\'],\\n            **inputs.identity(input_receipt)}\\n        result[\'retained_driver_source\'] = retained_driver_identity()\\n", 1], ["        inputs.load_inputs(input_receipt, ROOT, expected_head)\\n", "        load_current_inputs(input_receipt, expected_head)\\n", 1], ["import hia_exact_ci_inputs_v32 as inputs\\n", "import hia_exact_ci_inputs_v32 as inputs\\nimport hia_current_graph_compat_v37 as compat\\nif Path(compat.__file__).resolve(strict=True) != CI_ROOT / \'hia_current_graph_compat_v37.py\':\\n    raise RuntimeError(\'Current graph pair reader belongs to another producer\')\\n", 1], ["CI_FILES = (\\n    \'scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py\',\\n    RETAINED_DRIVER,\\n    \'.github/workflows/generation-witness-optimized-native-stack-v30.yml\',\\n    \'scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py\',\\n    \'scripts/ci/run_generation_witness_request_v16.py\',\\n    \'scripts/ci/hia_exact_ci_inputs.py\',\\n    \'scripts/ci/hia_exact_ci_inputs_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/test_hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/hia_exact_ci_python.py\',\\n    \'scripts/ci/test_hia_exact_ci_python.py\',\\n)", "CI_FILES = (\\n    \'scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py\',\\n    RETAINED_DRIVER,\\n    \'.github/workflows/generation-witness-optimized-native-stack-v30.yml\',\\n    \'scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py\',\\n    \'scripts/ci/run_generation_witness_request_v16.py\',\\n    \'scripts/ci/hia_exact_ci_inputs.py\',\\n    \'scripts/ci/hia_exact_ci_inputs_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v32.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/test_hia_exact_ci_graph_v33.py\',\\n    \'scripts/ci/hia_exact_ci_python.py\',\\n    \'scripts/ci/test_hia_exact_ci_python.py\',\\n    \'scripts/ci/hia_current_graph_compat_v37.py\',\\n    \'scripts/ci/test_hia_current_graph_compat_v37.py\',\\n    \'scripts/ci/hia_exact_ci_graph_v37.py\',\\n    \'scripts/ci/test_hia_exact_ci_graph_v37.py\',\\n    \'scripts/ci/test_hia_exact_ci_inputs_v37.py\',\\n)", 1], ["def load_current_inputs(path, expected_head):\\n    \\"\\"\\"Invoke the complete official current validator, then bind this consumer namespace.\\"\\"\\"\\n    retained_driver_identity()\\n    prepared, env = inputs.load_inputs(path, ROOT, expected_head)\\n    inputs.require(prepared[\'schema\'] == INPUT_SCHEMA\\n                   and prepared[\'producer_graph\'][\'schema\'] == GRAPH_SCHEMA\\n                   and prepared[\'workspace_members\'] == prepared[\'producer_graph\'][\'workspace_members\'] == 29\\n                   and prepared[\'producer_graph\'][\'registry_packages\'] == 162,\\n                   \'This independent consumer requires exact current V33 inputs\')\\n    return prepared, env", "def load_current_inputs(path, expected_head):\\n    \\"\\"\\"Validate the complete official input, then its exact V33/V37 namespace pair.\\"\\"\\"\\n    retained_driver_identity()\\n    prepared, env = inputs.load_inputs(path, ROOT, expected_head)\\n    compat.input_profile(prepared)\\n    return prepared, env", 1], ["current V33 inputs", "current V33/V37 inputs", 1], ["    prepared, env = inputs.load_inputs(path, ROOT, expected_head)\\n    compat.input_profile(prepared)", "    reader = compat.load_reader(ROOT, expected_head)\\n    prepared, env = reader.load_inputs(path, ROOT, expected_head)\\n    compat.input_profile(prepared)", 1]]')
WORKFLOW_EDITS = json.loads('[["name: Optimized native signing and Linux Witness composition\\n", "name: Current V33 optimized native signing and Linux Witness composition\\n", 1], ["      - scripts/ci/run_generation_witness_optimized_native_stack_v30.py\\n", "      - scripts/ci/run_generation_witness_optimized_native_stack_v30.py\\n      - scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py\\n      - scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py\\n", 1], ["generation-witness-optimized-native-stack-v30-", "generation-witness-optimized-native-stack-current-v1-", 5], ["      - name: Prepare exact Rust, original registry and ordinary compiler fixed point\\n", "      - name: Verify complete current graph and retained V30 adapter source before preparation\\n        run: |\\n          set -euo pipefail\\n          test -z \\"${TRNM_V33_GRAPH_TEST_BASELINE-}\\"\\n          python3 -B scripts/ci/test_hia_exact_ci_graph_v33.py V33Documents -v > \\"$EVIDENCE/current-graph-documents.stdout.raw\\" 2> \\"$EVIDENCE/current-graph-documents.stderr.raw\\"\\n          python3 -B scripts/ci/test_generation_witness_optimized_native_stack_current_v1.py -v > \\"$EVIDENCE/current-adapter-source.stdout.raw\\" 2> \\"$EVIDENCE/current-adapter-source.stderr.raw\\"\\n      - name: Prepare exact current graph Rust registry and ordinary compiler fixed point\\n", 1], ["python3 -B scripts/ci/hia_exact_ci_inputs.py prepare", "python3 -B scripts/ci/hia_exact_ci_inputs_v32.py prepare", 1], ["python3 -B scripts/ci/run_generation_witness_optimized_native_stack_v30.py \\\\", "python3 -B scripts/ci/run_generation_witness_optimized_native_stack_current_v1.py \\\\", 1], ["python3 -B scripts/ci/test_hia_exact_ci_graph_v33.py V33Documents -v", "python3 -B scripts/ci/test_hia_current_graph_compat_v37.py --graph-documents -v", 1], ["      - scripts/ci/hia_exact_ci_*.py\\n", "      - scripts/ci/hia_exact_ci_*.py\\n      - scripts/ci/hia_current_graph_compat_v37.py\\n      - scripts/ci/test_hia_current_graph_compat_v37.py\\n      - scripts/ci/test_hia_exact_ci_graph_v37.py\\n      - scripts/ci/test_hia_exact_ci_inputs_v37.py\\n", 1], ["Current V33 ", "Current V33/V37 ", 1], ["      - scripts/ci/test_hia_exact_ci_inputs_v37.py\\n", "      - scripts/ci/test_hia_exact_ci_inputs_v37.py\\n      - scripts/ci/test_hia_exact_ci_graph_v39.py\\n      - scripts/ci/test_hia_exact_ci_inputs_v39.py\\n", 1]]')


def identity(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def reverse(text, edits):
    for old, new, count in reversed(edits):
        if text.count(new) != count:
            raise ValueError('Ambiguous independent adapter source inverse')
        text = text.replace(new, old)
    return text.encode('utf-8')


class CurrentV30SourceControls(unittest.TestCase):
    def test_complete_driver_has_only_declared_current_admission_changes(self):
        old = (RETAINED_ROOT / OLD_DRIVER).read_bytes()
        self.assertEqual(identity(old), PINS[OLD_DRIVER])
        new = (ROOT / DRIVER).read_text(encoding='utf-8')
        ast.parse(new, filename=DRIVER)
        self.assertEqual(reverse(new, DRIVER_EDITS), old)
        before = ast.parse(old, filename=OLD_DRIVER)
        after = ast.parse(new, filename=DRIVER)
        names = ('exact', 'reader_environment', 'validate_observation',
                 'validate_receipt_rejections', 'main')
        for name in names:
            left = next(node for node in before.body if isinstance(node, ast.FunctionDef) and node.name == name)
            right = next(node for node in after.body if isinstance(node, ast.FunctionDef) and node.name == name)
            self.assertEqual(ast.dump(left, include_attributes=False), ast.dump(right, include_attributes=False))

    def test_complete_workflow_preserves_all_original_qualification_commands(self):
        old = subprocess.check_output(
            ['/usr/bin/git', '--no-replace-objects', '-C', str(RETAINED_ROOT),
             'show', BASE + ':' + WORKFLOW], stderr=subprocess.PIPE, timeout=30)
        self.assertEqual(identity(old), OLD_WORKFLOW_IDENTITY)
        new = (ROOT / ".github/workflow-history/exact-source-v1" / Path(WORKFLOW).name).read_text(encoding='utf-8')
        self.assertEqual(reverse(new, WORKFLOW_EDITS), old)

    def test_original_v30_program_and_observer_remain_separately_bound(self):
        for name, expected in PINS.items():
            self.assertEqual(identity((RETAINED_ROOT / name).read_bytes()), expected, name)
        folder = RETAINED_ROOT / 'hia/platform/generation_witness_optimized_native_stack_v30'
        record = json.loads((folder / 'observer-source-derivation.json').read_bytes())
        frozen = (RETAINED_ROOT / record['frozen_source']['path']).read_bytes()
        actual = (RETAINED_ROOT / record['derived_source']['path']).read_bytes()
        self.assertEqual(identity(frozen), {key: record['frozen_source'][key] for key in ('bytes', 'sha256')})
        self.assertEqual(identity(frozen), {'bytes': 85327,
            'sha256': '304be12fc17d0488f7b9c75ff42b7b96b819b790e9028e20e0d4391c8591bf70'})
        self.assertEqual(identity(actual), {'bytes': 85321,
            'sha256': '35f2d3e509bbcf9be6f4c676dd879e69f83b045a57dc344df3c28bab38d3acc6'})
        generated = frozen
        for change in record['replacements']:
            left, right = change['old'].encode(), change['new'].encode()
            self.assertEqual(generated.count(left), change['occurrences'])
            self.assertNotIn(right, generated)
            generated = generated.replace(left, right)
        self.assertEqual(generated, actual)
        self.assertEqual(sum(change['occurrences'] for change in record['replacements']), 6)
        for change in reversed(record['replacements']):
            left, right = change['old'].encode(), change['new'].encode()
            self.assertEqual(generated.count(right), change['occurrences'])
            generated = generated.replace(right, left)
        self.assertEqual(generated, frozen)
        self.assertEqual(record['original_exchange_budget_ns'], 250_000_000)
        for field in ('ordinary_cases_changed', 'fixed_fourteen_error_cases_changed',
                      'message_seed_or_randomness_changed', 'syscall_lifecycle_changed',
                      'qualification_claimed_by_derivation'):
            self.assertIs(record[field], False)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument('--retained-root', type=Path)
    options, remaining = parser.parse_known_args()
    if options.retained_root is not None:
        # Isolated source review only; the real workflow supplies no override.
        RETAINED_ROOT = options.retained_root.resolve(strict=True)
    unittest.main(argv=[sys.argv[0], *remaining])
