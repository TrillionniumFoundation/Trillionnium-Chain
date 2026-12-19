"""Exercise the complete V47 metadata admission without executing native code."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from hia.platform.generation_recovery_digests_v47 import build_static as producer

ABI = HERE / 'native-abi.json'
REGISTRY = ROOT / 'hia/components.json'


def alternatives(value):
    if type(value) is bool:
        return (not value, int(value), str(value), None)
    if type(value) is int:
        return (value + 1, float(value), bool(value), str(value), None)
    if type(value) is str:
        return (value + 'changed', False, None)
    if value is None:
        return (0, False, 'null')
    if isinstance(value, list):
        values = [value + [None], value[:-1]]
        if len(value) > 1:
            values.append(list(reversed(value)))
        return values
    return ()


def mutations(value, path=()):
    if isinstance(value, dict):
        yield path, 'replace', {**value, '__unrecognized_field__': None}
        for key, child in value.items():
            yield path + (key,), 'delete', None
            yield from mutations(child, path + (key,))
    elif isinstance(value, list):
        for wrong in alternatives(value):
            yield path, 'replace', wrong
        for index, child in enumerate(value):
            yield from mutations(child, path + (index,))
    else:
        for wrong in alternatives(value):
            yield path, 'replace', wrong


def change(value, path, action, replacement):
    if not path:
        return deepcopy(replacement)
    result = deepcopy(value)
    parent = result
    for key in path[:-1]:
        parent = parent[key]
    if action == 'delete':
        del parent[path[-1]]
    else:
        parent[path[-1]] = deepcopy(replacement)
    return result


class AdmissionTests(unittest.TestCase):
    rejected = 0

    def test_complete_typed_contract_and_registry_admission(self):
        ordinary = producer.ordinary
        original = {path: ordinary(path) for path in (ABI, REGISTRY)}
        authority = json.loads(original[ABI])
        registry = json.loads(original[REGISTRY])

        def attempt(path, raw, rejected, label):
            read = lambda candidate: raw if Path(candidate) == path else ordinary(candidate)
            for role in producer.ROLE_NAMES:
                with self.subTest(label=label, selected=role):
                    with patch.object(producer, 'ordinary', read):
                        if rejected:
                            with self.assertRaises(ValueError):
                                producer.bind(ROOT, role)
                            type(self).rejected += 1
                        else:
                            declaration, captured = producer.bind(ROOT, role)
                            self.assertEqual(declaration, authority['roles'][role])
                            self.assertEqual(captured[path], raw)

        attempt(ABI, original[ABI], False, 'actual authority')
        for path, action, value in mutations(authority):
            candidate = change(authority, path, action, value)
            self.assertFalse(producer.same_typed(candidate, authority))
            attempt(ABI, json.dumps(candidate).encode(), True, (path, action, repr(value)))
        text = original[ABI].decode().rstrip()
        for key, value in (('success_code', 0), ('minimum_work_bytes', 133120)):
            token = json.dumps(key) + ': ' + str(value)
            candidate = text.replace(token, token + ', ' + token, 1)
            self.assertNotEqual(candidate, text)
            attempt(ABI, candidate.encode(), True, ('duplicate role field', key))
        candidate = text[:-1] + ', "schema": ' + json.dumps(authority['schema']) + '}'
        attempt(ABI, candidate.encode(), True, 'duplicate top-level field')
        text = original[REGISTRY].decode().rstrip()
        candidate = text[:-1] + ', "includes": ' + json.dumps(registry['includes']) + '}'
        attempt(REGISTRY, candidate.encode(), True, 'duplicate registry field')
        for profile in authority['component_fragment']:
            for action in ('missing', 'order', 'source', 'function'):
                candidate = deepcopy(registry)
                rows = candidate['includes'][profile]
                if action == 'missing':
                    del candidate['includes'][profile]
                elif action == 'order':
                    rows[0]['functions'].reverse()
                elif action == 'source':
                    rows[0]['source'] += '.changed'
                else:
                    rows[0]['functions'][-1] += '_changed'
                attempt(REGISTRY, json.dumps(candidate).encode(), True, (profile, action))
        candidate = deepcopy(registry)
        candidate['includes']['src/unrelated_v47_admission_control.hepta'] = []
        attempt(REGISTRY, json.dumps(candidate).encode(), False, 'unrelated addition captured')
        for role in ('', 'CONTEXT', '../context', None, True, 11, ['context']):
            with self.assertRaises(ValueError):
                producer.bind(ROOT, role)
            type(self).rejected += 1
        for path, raw in original.items():
            self.assertEqual(ordinary(path), raw)


if __name__ == '__main__':
    result = unittest.TextTestRunner(verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(AdmissionTests))
    print(json.dumps({'status': 'PASS' if result.wasSuccessful() else 'FAIL',
        'rejected_invocations': AdmissionTests.rejected,
        'native_compilation_started': False, 'source_files_mutated': False}, sort_keys=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
