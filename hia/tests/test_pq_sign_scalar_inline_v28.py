"""Semantic controls for the V28 scalar expansion, using upstream Core."""
from __future__ import annotations

import copy
from itertools import product
from pathlib import Path
import unittest

from hia.platform.pq_sign_scalar_inline_v28.authoring import derive
from hia.tools import toolchain

ROOT = Path(__file__).resolve().parents[2]


class ScalarInlineControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        toolchain.pinned_toolchain()
        from hepta.hia_agent_assembly import assemble_program
        from hepta.hia_program import verify_program
        from hepta.hia_program_runtime import execute_program, HIAProgramTrap
        cls.verify = staticmethod(verify_program)
        cls.execute = staticmethod(execute_program)
        cls.trap = HIAProgramTrap
        cls.base = assemble_program(
            (ROOT / "hia/platform/pq_sign_matrix_cache_v24/auth.hepta").read_bytes()
        ).as_dict()
        cls.functions = {function["name"]: function for function in cls.base["functions"]}

    def wrapper(self, name):
        callee = copy.deepcopy(self.functions[name])
        params = [{"name": "v28_inline_" + str(index), "type": value["type"]}
                  for index, value in enumerate(callee["params"])]
        arguments = [value["name"] for value in params]
        ops = [
            {"op": "const", "args": [], "out": [{"name": "v28_inline_2", "type": "u64"}],
             "attrs": {"value": 17}},
            {"op": "call", "args": arguments,
             "out": [{"name": "v28_inline_3", "type": "u64"}], "attrs": {"function": name}},
            {"op": "call", "args": list(reversed(arguments)),
             "out": [{"name": "v28_inline_4", "type": "u64"}], "attrs": {"function": name}},
        ]
        caller = {
            "name": "f0", "params": params, "returns": ["u64", "u64"],
            "effects": callee["effects"], "entry": "entry",
            "blocks": [{"id": "entry", "params": params, "ops": ops,
                        "term": {"op": "ret", "values": ["v28_inline_3", "v28_inline_4"]}}],
        }
        return {"schema": self.base["schema"], "module": "v28_scalar_semantic_control",
                "functions": [caller, callee]}

    def observation(self, checked, arguments):
        try:
            result = self.execute(checked, "f0", arguments)
            self.assertEqual(result["status"], "returned")
            return ("returned", tuple(result["values"]))
        except self.trap as error:
            return ("trapped", error.code)

    def test_core_runtime_matches_boundaries_and_checked_traps(self):
        edges = [0, 1, 4190208, 4190209, 8380416, 8380417, 8380418, (1 << 64) - 1]
        successful = trapped = compared = 0
        for name in derive.LEAVES:
            original = self.wrapper(name)
            transformed, _ = derive.inline(original, (name,))
            before, after = self.verify(original), self.verify(transformed)
            arity = len(self.functions[name]["params"])
            for values in product(edges, repeat=arity):
                with self.subTest(function=name, values=values):
                    first = self.observation(before, values)
                    second = self.observation(after, values)
                    self.assertEqual(first, second)
                    successful += first[0] == "returned"
                    trapped += first[0] == "trapped"
                    compared += 1
        self.assertEqual(compared, 264)
        self.assertGreater(successful, 0)
        self.assertGreater(trapped, 0)

    def test_alpha_renaming_handles_reserved_caller_names(self):
        original = self.wrapper("mp_sub")
        transformed, report = derive.inline(original, ("mp_sub",))
        self.verify(transformed)
        names = [value["name"] for operation in transformed["functions"][0]["blocks"][0]["ops"]
                 for value in operation["out"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(report["call_sites_expanded"], 2)
        self.assertTrue(any(name.startswith("v28_inline_") and int(name.rsplit("_", 1)[1]) >= 5
                            for name in names))
        self.assertEqual(self.observation(self.verify(original), [123, 45]),
                         self.observation(self.verify(transformed), [123, 45]))

    def test_buffers_are_refused(self):
        function = copy.deepcopy(self.functions["mp_add"])
        function["params"][0]["type"] = "mutbuf"
        function["blocks"][0]["params"][0]["type"] = "mutbuf"
        with self.assertRaisesRegex(ValueError, "buffer or resource"):
            derive.leaf(function)

    def test_multiple_blocks_are_refused(self):
        function = copy.deepcopy(self.functions["mp_add"])
        function["blocks"].append(copy.deepcopy(function["blocks"][0]))
        with self.assertRaisesRegex(ValueError, "one block"):
            derive.leaf(function)

    def test_memory_or_nested_calls_are_refused(self):
        for opcode in ("buffer.load", "call"):
            with self.subTest(opcode=opcode):
                function = copy.deepcopy(self.functions["mp_add"])
                function["blocks"][0]["ops"][0]["op"] = opcode
                with self.assertRaisesRegex(ValueError, "known scalar operations"):
                    derive.leaf(function)

    def test_nonlocal_return_alias_is_refused(self):
        function = copy.deepcopy(self.functions["mp_add"])
        function["blocks"][0]["term"]["values"] = ["a"]
        with self.assertRaisesRegex(ValueError, "final typed definition"):
            derive.leaf(function)

    def test_expansion_cannot_raise_native_operation_budget(self):
        original = self.wrapper("mp_add")
        padding = 8192 - derive.count_operations(original)
        instructions = [
            {"op": "const", "args": [], "out": [{"name": "padding_" + str(index), "type": "u64"}],
             "attrs": {"value": index}}
            for index in range(padding)
        ]
        original["functions"].append({
            "name": "padding", "params": [], "returns": ["u64"], "effects": [],
            "entry": "entry", "blocks": [
                {"id": "entry", "params": [], "ops": instructions,
                 "term": {"op": "ret", "values": ["padding_" + str(padding - 1)]}}
            ],
        })
        self.assertEqual(derive.count_operations(original), 8192)
        with self.assertRaisesRegex(ValueError, "Native compiler operation budget"):
            derive.inline(original, ("mp_add",))
        self.assertEqual(derive.MAX_NATIVE_OPERATIONS, 8192)

    def test_real_authority_preserves_control_flow_and_other_calls(self):
        transformed, report = derive.inline(self.base)
        self.verify(transformed)
        self.assertEqual(report["operations_before"], 7435)
        self.assertEqual(report["operations_after"], 7525)
        self.assertEqual(report["call_sites_expanded"], 37)
        self.assertEqual(len(self.base["functions"]), len(transformed["functions"]))
        for before, after in zip(self.base["functions"], transformed["functions"]):
            self.assertEqual({key: value for key, value in before.items() if key != "blocks"},
                             {key: value for key, value in after.items() if key != "blocks"})
            for old, new in zip(before["blocks"], after["blocks"]):
                self.assertEqual({key: value for key, value in old.items() if key != "ops"},
                                 {key: value for key, value in new.items() if key != "ops"})
                unaffected_old = [op for op in old["ops"] if op["op"] == "call"
                                  and op["attrs"]["function"] not in derive.LEAVES]
                unaffected_new = [op for op in new["ops"] if op["op"] == "call"]
                self.assertEqual(unaffected_old, unaffected_new)
                self.assertEqual([op for op in old["ops"] if op["op"].startswith("buffer.")],
                                 [op for op in new["ops"] if op["op"].startswith("buffer.")])


if __name__ == "__main__":
    unittest.main()
