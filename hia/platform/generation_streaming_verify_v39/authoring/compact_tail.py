"""Expand ten exact, uniquely tail-called V39 wrappers at authoring time.

The frozen E3 compiler remains unchanged. This restricted transformation admits
only the listed original bodies, literal/parameter arguments and one tail site
in f0. It preserves each store and call in original order, without evaluating a
host generation decision or executing generated native code.
"""
from __future__ import annotations

import ast
import copy
import hashlib
import json


EXPECTED = {
    "g39v_hash_continue": "return g39v_hash_more(c)",
    "g39v_hash_ready": "return g39v_hash_finished(c)",
    "g39v_codec_factory": "return g39v_fault(c, 48)",
    "g39v_query_dropped": "return g39v_load_continue(c, s)",
    "g39v_scan_started": "return g39v_scan_next(c)",
    "g39v_after_begin": "cp_put(c, 88, 1)\ncp_put(c, 80, 0)\nreturn g39v_load(c, s)",
    "g39v_initial_read_committed": "cp_put(c, 88, 0)\nreturn g39v_lookup(c)",
    "g39v_write_started": "cp_put(c, 88, 1)\ncp_put(c, 80, 0)\nreturn g39v_load(c, s)",
    "g39v_read_started": "cp_put(c, 88, 1)\nreturn g39v_load(c, s)",
    "g39v_write_prepared": "cp_put(c, 320, 1)\nreturn g39v_write_bind(c)",
}


def shape(node):
    return ast.dump(node, annotate_fields=True, include_attributes=False)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def compact(source):
    original = ast.parse(source)
    require(all(isinstance(node, ast.FunctionDef) for node in original.body),
            "V39 authoring expected only function definitions")
    functions = {node.name: node for node in original.body}
    require(len(functions) == len(original.body), "V39 repeated an authoring function")
    require("f0" in functions and set(EXPECTED) <= set(functions),
            "V39 exact tail wrapper roster is absent")
    proof = []
    for name, expected in EXPECTED.items():
        function = functions[name]
        signature = ast.parse(
            "def selected(r: readbuf, c: mutbuf, s: mutbuf) -> u32:\n    return 0\n"
        ).body[0]
        require(shape(function.args) == shape(signature.args)
                and shape(function.returns) == shape(signature.returns)
                and not function.decorator_list, "V39 wrapper signature differs: " + name)
        expected_body = ast.parse(expected).body
        require([shape(node) for node in function.body] == [shape(node) for node in expected_body],
                "V39 wrapper body differs: " + name)
        sites = []
        for caller in original.body:
            parents = {id(child): parent for parent in ast.walk(caller)
                       for child in ast.iter_child_nodes(parent)}
            for node in ast.walk(caller):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                        and node.func.id == name):
                    continue
                require(caller.name == "f0" and isinstance(parents[id(node)], ast.Return),
                        "V39 wrapper is not a unique entry tail call: " + name)
                require(not node.keywords and len(node.args) == 3
                        and all(isinstance(arg, ast.Name) for arg in node.args)
                        and [arg.id for arg in node.args] == ["r", "c", "s"],
                        "V39 wrapper arguments are not the exact pure parameters: " + name)
                sites.append(node)
        require(len(sites) == 1, "V39 wrapper tail site count differs: " + name)
        proof.append({"name": name, "caller": "f0", "tail_call_sites": 1,
                      "arguments": ["r", "c", "s"], "original_body": expected})

    class Expand(ast.NodeTransformer):
        def visit_Return(self, node):
            if (isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name)
                    and node.value.func.id in EXPECTED):
                return copy.deepcopy(functions[node.value.func.id].body)
            return self.generic_visit(node)

    rewritten = copy.deepcopy(original)
    rewritten.body = [node for node in rewritten.body if node.name not in EXPECTED]
    entry = next(node for node in rewritten.body if node.name == "f0")
    Expand().visit(entry)
    ast.fix_missing_locations(rewritten)
    for function in rewritten.body:
        if function.name != "f0":
            require(shape(function) == shape(functions[function.name]),
                    "V39 changed an unrelated function")
    require(not any(isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in EXPECTED for node in ast.walk(rewritten)),
            "V39 retained a call to an expanded wrapper")
    text = ast.unparse(rewritten) + "\n"
    receipt = {"schema": "trnm.v39.exact-tail-expansion.v1", "wrappers": proof,
               "before_sha256": hashlib.sha256(source.encode()).hexdigest(),
               "after_sha256": hashlib.sha256(text.encode()).hexdigest(),
               "unrelated_function_asts_equal": True,
               "effect_and_call_order_preserved_by_exact_expansion": True,
               "compiler_modified": False, "native_execution_qualified": False}
    return text, json.dumps(receipt, indent=2, sort_keys=True) + "\n"
