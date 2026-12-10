#!/usr/bin/env python3
"""Read retained evidence and exact source bytes; never import or run the model."""
import ast
import base64
import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def checked(raw, identity, label):
    require(len(raw) == identity['bytes'] and sha(raw) == identity['sha256'], label)
    return raw


def document(raw):
    return json.loads(raw)


def bundle(path, identity):
    raw = checked(gzip.decompress((HERE / path).read_bytes()), identity, path)
    value = document(raw)
    decoded = {}
    for name, entry in value['files'].items():
        require(Path(name).name == name, 'bundle member name')
        decoded[name] = checked(base64.b64decode(entry['base64'], validate=True), entry, name)
    return value, decoded


def test_methods(source):
    tree = ast.parse(source)
    return {
        (node.name, method.name): ast.dump(method, include_attributes=False)
        for node in tree.body if isinstance(node, ast.ClassDef)
        for method in node.body
        if isinstance(method, (ast.FunctionDef, ast.AsyncFunctionDef))
        and method.name.startswith('test_')
    }


class OmitOptionalNone(ast.NodeTransformer):
    removed = 0

    def visit_Call(self, node):
        self.generic_visit(node)
        if (isinstance(node.func, ast.Attribute) and node.func.attr == 'BPE'
                and isinstance(node.func.value, ast.Name) and node.func.value.id == 'models'):
            retained = []
            for keyword in node.keywords:
                if (keyword.arg in ('continuing_subword_prefix', 'end_of_word_suffix')
                        and isinstance(keyword.value, ast.Constant)
                        and keyword.value.value is None):
                    self.removed += 1
                else:
                    retained.append(keyword)
            node.keywords = retained
        return node


def main():
    manifest = document((HERE / 'manifest.json').read_bytes())
    for path, identity in manifest['files'].items():
        require(not Path(path).is_absolute() and '..' not in Path(path).parts, 'manifest path')
        checked((HERE / path).read_bytes(), identity, path)
    require(manifest['qualification'] is False, 'publication qualification')
    cap = document(checked(gzip.decompress((HERE / 'source-capsule.json.gz').read_bytes()),
                           manifest['uncompressed']['source-capsule.json.gz'], 'source capsule'))
    old_cap = document(checked(gzip.decompress((HERE / 'previous/v5-source-capsule.json.gz').read_bytes()),
        manifest['uncompressed']['previous/v5-source-capsule.json.gz'], 'V5 source capsule'))
    require(len(cap['files']) == 14, 'source roster')
    for path, entry in cap['files'].items():
        frozen = checked(base64.b64decode(entry['base64'], validate=True), entry, path)
        require((REPO / path).read_bytes() == frozen, 'publication source: ' + path)
    shared = set(cap['files']) & set(old_cap['files'])
    require(len(shared) == 13 and all(cap['files'][p] == old_cap['files'][p] for p in shared),
            'thirteen unchanged V5 source members')
    old_test = base64.b64decode(old_cap['files']['scripts/test_llm_base_material_527_v3_torch.py']['base64'])
    new_test = base64.b64decode(cap['files']['scripts/test_llm_base_material_527_v3b_torch.py']['base64'])
    require(test_methods(old_test) == test_methods(new_test) and len(test_methods(new_test)) == 24,
            'adapter test methods')
    transform = OmitOptionalNone()
    normalized = transform.visit(ast.parse(old_test))
    require(transform.removed == 2 and ast.dump(normalized, include_attributes=False)
            == ast.dump(ast.parse(new_test), include_attributes=False), 'fixture-only AST difference')
    api = base64.b64decode(cap['files']['scripts/test_model_runtime527_candidate.py']['base64'])
    require(len(test_methods(api)) == 8, 'API probe count')
    for_runner = lambda raw: {
        node.name: ast.dump(node, include_attributes=False)
        for node in ast.parse(raw).body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
    }
    old_runner = (HERE / 'previous/v5-executed-runner.py').read_bytes()
    new_runner = (HERE / 'executed-runner.py').read_bytes()
    require(for_runner(old_runner) == for_runner(new_runner), 'runner functions/classes')
    def test_code(raw):
        return next(ast.literal_eval(n.value) for n in ast.parse(raw).body
                    if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Name) and t.id == 'TEST_CODE' for t in n.targets))
    require(test_code(old_runner) == test_code(new_runner), 'runner TEST_CODE')
    current, members = bundle('runtime527-v6-evidence-bundle.json.gz',
        manifest['uncompressed']['runtime527-v6-evidence-bundle.json.gz'])
    require(len(members) == 29, 'V6 evidence member roster')
    tests = document(members['tests-summary.json'])
    expected = sorted(name + '.' + method for name, methods in cap['expected_tests'].items()
                      for method in methods)
    require(tests['tests_run'] == 32 and tests['passed'] is True
            and tests['failures'] == tests['errors'] == tests['skipped'] == 0,
            'V6 exact control outcome')
    require(tests['expected_test_ids'] == expected
            and sorted(tests['started_test_ids']) == expected
            and len(set(tests['started_test_ids'])) == 32, 'V6 expected/started test identity')
    for name, count in [('final-source-integrity.json', 14), ('final-cache-integrity.json', 47)]:
        value = document(members[name])
        require(value['all_matched'] is True and value['expected_count'] == value['checked_count'] == count,
                'final readback: ' + name)
    for name in ('interpreter-start-integrity.json', 'interpreter-end-integrity.json'):
        value = document(members[name])
        require(value['all_matched'] is True and len(value['files']) == 2, name)
    source_end = document(members['final-source-integrity.json'])
    for entry in source_end['files']:
        expected_entry = cap['files'][entry['path']]
        require(entry['actual_bytes'] == expected_entry['bytes']
                and entry['actual_sha256'] == expected_entry['sha256'], 'final source identity')
    controls = document(members['environment.json'])['resource_controls']
    require(controls['cpu_max'] == '100000 100000' and controls['memory_max'] == '2147483648'
            and controls['affinity'] == [0], 'observed resource boundaries')
    summary = current['summary']
    output = [document(line) for line in (HERE / 'runtime527-v6.stdout.jsonl').read_bytes().splitlines()]
    require(output[-1] == summary and summary['compatibility_passed'] is True
            and summary['archive_end_verified'] is True and summary['within_disk_budget'] is True
            and summary['qualification'] is False, 'V6 summary')
    terminal = document((HERE / 'runtime527-v6-execution-metadata.json').read_bytes())['terminal']
    require(terminal['job_id'] == '1a2602c1ebb-10ced-4047' and terminal['state'] == 'succeeded'
            and terminal['exit_code'] == 0 and terminal['output_complete'] is True
            and terminal['output_durable'] is True and terminal['terminal_publication_confirmed'] is True
            and not any(terminal['log_truncated'].values()), 'authoritative V6 terminal')
    require(terminal['log_bytes']['stdout']['stored'] == 77884
            and terminal['log_bytes']['stderr']['stored'] == 0, 'complete V6 logs')
    history = {}
    for version, counts in [('v4', (28, 1, 0, 0)), ('v5', (32, 0, 24, 0))]:
        path = 'previous/' + version + '-evidence-bundle.json.gz'
        prior, decoded = bundle(path, manifest['uncompressed'][path])
        result = document(decoded['tests-summary.json'])
        require(tuple(result[k] for k in ('tests_run', 'failures', 'errors', 'skipped')) == counts
                and result['passed'] is False and prior['summary']['status'] == 'FAIL'
                and prior['summary']['qualification'] is False, 'original failed ' + version)
        old_terminal = document((HERE / ('previous/' + version + '-terminal.json')).read_bytes())
        require(old_terminal['state'] == 'failed' and old_terminal['exit_code'] == 1,
                'original failed terminal ' + version)
        history[version] = dict(zip(('tests_run', 'failures', 'errors', 'skipped'), counts))
    profile = document((REPO / 'config/pon/model-runtime-transformers527-cpu-candidate-v3.json').read_bytes())
    require(profile['qualification'] is False and profile['active_installation_entrances_migrated'] is False,
            'unchanged candidate boundaries')
    cloud = document((HERE / 'cloud/router-receipt.json').read_bytes())
    require(cloud['state'] == 'COLLECTED' and cloud['receipts']['release']['phase'] == 'released',
            'cloud collection/release')
    inventory = document((HERE / 'cloud/inventory.json').read_bytes())
    require(inventory['model_tests_executed'] is False
            and '/usr/bin/python3.12' in inventory['observed_cpython312_x86_64_paths'], 'cloud scope')
    print(json.dumps({'result': 'PASS', 'verified_files': len(manifest['files']),
        'source_members': 14, 'v6_controls': 32, 'v6_failures': 0, 'v6_errors': 0,
        'v6_skips': 0, 'original_failures_preserved': history, 'model_tests_reexecuted': False,
        'qualification': False}, sort_keys=True))


if __name__ == '__main__':
    main()
