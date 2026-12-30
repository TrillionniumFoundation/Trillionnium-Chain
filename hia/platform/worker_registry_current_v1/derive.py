"""Verify every finite successor derivation against unchanged actual Git sources."""
from __future__ import annotations

import ast
from pathlib import Path

from . import source_history as history

ROOT = Path(__file__).resolve().parents[3]


def transformed(raw, operations):
    text = raw.decode("utf-8")
    for operation in operations:
        history.need(isinstance(operation, dict) and set(operation) == {"old", "new", "count"}
                     and isinstance(operation["old"], str) and operation["old"]
                     and isinstance(operation["new"], str)
                     and type(operation["count"]) is int and 0 < operation["count"] <= 16,
                     "bounded exact derivation operation required")
        history.need(text.count(operation["old"]) == operation["count"],
                     "complete original derivation seam differs")
        text = text.replace(operation["old"], operation["new"], operation["count"])
    return text.encode("utf-8")


def verify(root=ROOT, value=None):
    root = history.canonical_root(root)
    value = history.contract(root) if value is None else value
    history.need(root == ROOT, "executing derivation reader belongs to another root")
    report = {}
    for target, row in value["derivations"].items():
        history.need(set(row) == {"original", "operations"} and row["original"] in value["original_readers"],
                     "exact successor derivation fields required")
        original = history.read(root / row["original"])[0]
        history.need(history.identity(original) == value["original_readers"][row["original"]],
                     "unchanged original source differs before derivation")
        expected = transformed(original, row["operations"])
        actual, pin = history.read(root / target)
        history.need(actual == expected and pin["mode"] == 0o644,
                     "actual finite successor derivation differs: " + target)
        before = {node.name: node for node in ast.parse(original).body
                  if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        after = {node.name: node for node in ast.parse(actual).body
                 if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))}
        history.need(set(before) == set(after)
                     and all(ast.dump(before[name].args) == ast.dump(after[name].args) for name in before),
                     "original method/signature roster changed in successor")
        report[target] = {
            "original": {"path": row["original"], **history.identity(original)},
            "successor": history.identity(actual),
            "methods": sorted(before),
            "unchanged_method_bodies": sorted(name for name in before
                if ast.dump(before[name]) == ast.dump(after[name])),
            "changed_method_bodies": sorted(name for name in before
                if ast.dump(before[name]) != ast.dump(after[name])),
            "exact_literal_operations": len(row["operations"]),
        }
    return report
