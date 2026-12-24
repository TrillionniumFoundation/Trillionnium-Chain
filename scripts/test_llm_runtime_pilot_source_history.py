"""The exact historical source and explicitly reviewed registered successor."""
import ast
import hashlib
from pathlib import Path
import unittest

HERE = Path(__file__).resolve().parent
HISTORICAL = '13e4c11d51931d902483372a9a05c7180333893202ecb1d663d57a83111eccc7'
CURRENT = '344b2b03c216b9c928f65bf0f8b0a8ad68fe8500ef7fdc1821ad9ca658cb2fce'
CHANGED = frozenset({'run_components', 'child', 'run', 'main'})


def assert_current_pilot_successor(case):
    old = (HERE / 'fixtures/llm_runtime_pilot_13e4c11d.py.txt').read_bytes()
    current = (HERE / 'llm_runtime_pilot.py').read_bytes()
    case.assertEqual(hashlib.sha256(old).hexdigest(), HISTORICAL)
    case.assertEqual(hashlib.sha256(current).hexdigest(), CURRENT)
    before, after = ast.parse(old).body, ast.parse(current).body
    case.assertEqual(len(before), len(after))
    changed = set()
    for left, right in zip(before, after, strict=True):
        if ast.dump(left) != ast.dump(right):
            case.assertIsInstance(left, ast.FunctionDef)
            case.assertIsInstance(right, ast.FunctionDef)
            case.assertEqual(left.name, right.name)
            case.assertIn(left.name, CHANGED)
            changed.add(left.name)
    case.assertEqual(changed, CHANGED)


class FrozenHistoricalPilotSourceTests(unittest.TestCase):
    def test_exact_original_and_current_successor_only_four_named_functions(self):
        assert_current_pilot_successor(self)


if __name__ == '__main__':
    unittest.main()
