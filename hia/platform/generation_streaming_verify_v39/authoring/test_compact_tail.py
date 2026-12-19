"""Data-only admission controls for the restricted V39 authoring transform."""
from pathlib import Path
import ast
import importlib.util
import json
import unittest

PATH = Path(__file__).resolve().with_name("compact_tail.py")
SPEC = importlib.util.spec_from_file_location("v39_exact_tail_controls", PATH)
COMPACT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(COMPACT)


def fixture():
    rows = ["def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:"]
    for index, name in enumerate(COMPACT.EXPECTED):
        rows.extend([f"    if len(r) == {index}:", f"        return {name}(r, c, s)"])
    rows.append("    return 0")
    for name, body in COMPACT.EXPECTED.items():
        rows.append(f"def {name}(r: readbuf, c: mutbuf, s: mutbuf) -> u32:")
        rows.extend("    " + line for line in body.splitlines())
    rows.extend(["def sentinel(x: u64) -> u64:", "    return x + 1"])
    return "\n".join(rows) + "\n"


class ExactTailControls(unittest.TestCase):
    def test_exact_expansion_preserves_order_and_other_functions(self):
        old = fixture()
        new, receipt = COMPACT.compact(old)
        proof = json.loads(receipt)
        functions = {node.name: node for node in ast.parse(new).body}
        self.assertEqual(set(functions), {"f0", "sentinel"})
        self.assertEqual(len(proof["wrappers"]), 10)
        for branch, body in zip(functions["f0"].body, COMPACT.EXPECTED.values()):
            self.assertEqual([COMPACT.shape(n) for n in branch.body],
                             [COMPACT.shape(n) for n in ast.parse(body).body])
        original = {node.name: node for node in ast.parse(old).body}
        self.assertEqual(COMPACT.shape(functions["sentinel"]),
                         COMPACT.shape(original["sentinel"]))

    def reject(self, before, after):
        source = fixture()
        self.assertIn(before, source)
        with self.assertRaises(ValueError):
            COMPACT.compact(source.replace(before, after, 1))

    def test_changed_store_order_rejected(self):
        self.reject("cp_put(c, 88, 1)\n    cp_put(c, 80, 0)",
                    "cp_put(c, 80, 0)\n    cp_put(c, 88, 1)")

    def test_changed_return_rejected(self):
        self.reject("return g39v_fault(c, 48)", "return g39v_fault(c, 49)")

    def test_impure_argument_rejected(self):
        self.reject("return g39v_hash_continue(r, c, s)",
                    "return g39v_hash_continue(next_r(), c, s)")

    def test_swapped_parameter_rejected(self):
        self.reject("return g39v_hash_continue(r, c, s)",
                    "return g39v_hash_continue(c, r, s)")

    def test_non_tail_call_rejected(self):
        self.reject("return g39v_hash_continue(r, c, s)",
                    "return 1 + g39v_hash_continue(r, c, s)")

    def test_second_call_site_rejected(self):
        self.reject("return g39v_hash_continue(r, c, s)",
                    "return g39v_hash_continue(r, c, s)\n"
                    "        return g39v_hash_continue(r, c, s)")

    def test_missing_call_site_rejected(self):
        self.reject("return g39v_hash_continue(r, c, s)", "return 0")

    def test_changed_signature_rejected(self):
        self.reject("def g39v_hash_continue(r: readbuf, c: mutbuf, s: mutbuf)",
                    "def g39v_hash_continue(r: readbuf, c: mutbuf, s: readbuf)")

    def test_decorator_rejected(self):
        self.reject("def g39v_hash_continue(", "@other\ndef g39v_hash_continue(")

    def test_duplicate_definition_rejected(self):
        with self.assertRaises(ValueError):
            COMPACT.compact(fixture() + "def sentinel(x: u64) -> u64:\n    return x\n")


if __name__ == "__main__":
    unittest.main(verbosity=2)
