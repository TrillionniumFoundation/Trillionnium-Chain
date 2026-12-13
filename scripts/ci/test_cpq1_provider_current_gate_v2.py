#!/usr/bin/env python3
"""Ordinary migration/identity fixtures, never a provider or native acceptance.

These tests exercise pure transformations and refusal conditions. They do not
call or mock the real V4 provider inspector and cannot yield source qualification.
The actual committed-workflow comparison also runs in each retained historical
workflow contract test and in the real current-provider gate.
"""
from __future__ import annotations

import copy
import fnmatch
from pathlib import Path
import tempfile
import unittest

import cpq1_ci_migration_v2 as migration
import cpq1_provider_current_gate_v2 as gate

ROOT = Path(__file__).resolve().parents[2]


class ExplicitCiMigrationControls(unittest.TestCase):
    def test_every_bound_orchestration_path_triggers_each_workflow(self):
        # This checks the actual workflow triggers against the independently
        # declared execution domain, not against the migration's added list.
        for workflow in migration.WORKFLOWS:
            lines = (ROOT / workflow).read_text(encoding="utf-8").splitlines()
            start = lines.index("  pull_request:") + 1
            patterns = []
            for line in lines[start:]:
                if line.strip() and len(line) - len(line.lstrip()) <= 2:
                    break
                if line.startswith("      - "):
                    patterns.append(line[len("      - "):])
            self.assertTrue(patterns, workflow)
            self.assertEqual(len(patterns), len(set(patterns)), workflow)
            for path in gate.ORCHESTRATION:
                with self.subTest(workflow=workflow, required_input=path):
                    self.assertTrue(any(fnmatch.fnmatchcase(path, pattern)
                                        for pattern in patterns),
                                    "bound input does not trigger current-source inspection")

    def test_unique_transform_preserves_every_other_byte(self):
        original = b"header\nold-gate\nreal-native-command\nbudget: 40\n"
        observed = migration.apply_exact_substitutions(
            original, ((b"old-gate\n", b"fixture-controls\nnew-gate\n"),))
        self.assertEqual(observed,
                         b"header\nfixture-controls\nnew-gate\nreal-native-command\nbudget: 40\n")
        self.assertEqual(original, b"header\nold-gate\nreal-native-command\nbudget: 40\n")

    def test_absent_or_repeated_substitution_is_refused(self):
        for body in (b"nothing\n", b"old\nold\n"):
            with self.subTest(body=body), self.assertRaises(migration.MigrationError):
                migration.apply_exact_substitutions(body, ((b"old\n", b"new\n"),))
        for change in ((b"", b"new"), (b"same", b"same"), ("old", b"new")):
            with self.subTest(change=change), self.assertRaises(migration.MigrationError):
                migration.apply_exact_substitutions(b"same old", (change,))

    def test_changes_are_ordered_and_each_requires_one_match(self):
        self.assertEqual(
            migration.apply_exact_substitutions(b"one\n", ((b"one\n", b"two\n"),
                                                            (b"two\n", b"three\n"))),
            b"three\n")
        with self.assertRaises(migration.MigrationError):
            migration.apply_exact_substitutions(b"one\n", ((b"two\n", b"three\n"),
                                                          (b"one\n", b"two\n")))

    def test_historical_bytes_and_workflow_domain_cannot_be_substituted(self):
        for path in migration.WORKFLOWS:
            with self.subTest(path=path), self.assertRaisesRegex(
                    migration.MigrationError, "fixed reviewed bytes"):
                migration.compare_workflow_bytes(path, b"synthetic history\n", b"candidate\n")
        with self.assertRaisesRegex(migration.MigrationError, "outside migration domain"):
            migration.compare_workflow_bytes(".github/workflows/unlisted.yml", b"", b"")

    def test_head_requires_exact_candidate_and_tested_commit(self):
        candidate, different = "1" * 40, "2" * 40  # Synthetic identities only.
        migration.check_execution_identity(candidate, [], candidate, "head", candidate)
        for actual, expected, wanted in ((different, candidate, candidate),
                                         (candidate, different, candidate),
                                         (candidate, candidate, different)):
            with self.subTest(actual=actual, expected=expected, wanted=wanted):
                with self.assertRaises(migration.MigrationError):
                    migration.check_execution_identity(actual, [], expected, "head", wanted)

    def test_merge_requires_exact_ordered_base_and_candidate_parents(self):
        base, candidate, merged = "1" * 40, "2" * 40, "3" * 40
        migration.check_execution_identity(merged, [base, candidate], merged,
                                           "prospective-merge", candidate, base)
        for parents in ([candidate, base], [base], [base, candidate, merged], [base, merged]):
            with self.subTest(parents=parents), self.assertRaises(migration.MigrationError):
                migration.check_execution_identity(merged, parents, merged,
                                                   "prospective-merge", candidate, base)
        with self.assertRaises(migration.MigrationError):
            migration.check_execution_identity(merged, [base, candidate], merged,
                                               "prospective-merge", candidate, None)

    def test_partial_identity_and_unknown_source_kind_are_refused(self):
        candidate = "1" * 40
        for expected, wanted, kind in (("1" * 7, candidate, "head"),
                                       (candidate, "1" * 7, "head"),
                                       (candidate, candidate, "other")):
            with self.subTest(expected=expected, wanted=wanted, kind=kind):
                with self.assertRaises(migration.MigrationError):
                    migration.check_execution_identity(candidate, [], expected, kind, wanted)

    def test_regular_source_read_and_noncanonical_paths_are_distinct(self):
        with tempfile.TemporaryDirectory(prefix="cpq-migration-fixture-") as temporary:
            root = Path(temporary)
            (root / "plain.txt").write_bytes(b"ordinary local fixture\n")
            self.assertEqual(migration.read_regular(root, "plain.txt"), b"ordinary local fixture\n")
            for path in ("../plain.txt", "./plain.txt", "/plain.txt", "nested//plain.txt"):
                with self.subTest(path=path), self.assertRaises(migration.MigrationError):
                    migration.source_path(path)

    def test_manifest_remains_an_explicit_separate_hold_domain(self):
        manifest = gate.strict_json((ROOT / gate.MANIFEST).read_bytes())
        observed = gate.validate_manifest(copy.deepcopy(manifest))
        self.assertEqual(observed, manifest)
        self.assertEqual(observed["status"], "HOLD")
        self.assertEqual(observed["orchestration_paths"], list(gate.ORCHESTRATION))
        self.assertTrue(all(value is False for value in observed["qualification"].values()))

    def test_manifest_refuses_provider_relabelling_and_qualification(self):
        original = gate.strict_json((ROOT / gate.MANIFEST).read_bytes())
        for field, value in (("historical_provider", "RustCrypto/ml-dsa-0.1.3"),
                             ("candidate_provider", "RustCrypto/ml-dsa-0.1.1"),
                             ("status", "PASS"), ("baseline_commit", "1" * 40)):
            with self.subTest(field=field), self.assertRaises(migration.MigrationError):
                gate.validate_manifest({**copy.deepcopy(original), field: value})
        for key in original["qualification"]:
            for value in (True, 0, None):
                changed = copy.deepcopy(original)
                changed["qualification"][key] = value
                with self.subTest(key=key, value=value), self.assertRaises(migration.MigrationError):
                    gate.validate_manifest(changed)

    def test_manifest_refuses_unlisted_paths_missing_guard_and_incomplete_digest(self):
        original = gate.strict_json((ROOT / gate.MANIFEST).read_bytes())
        changed = copy.deepcopy(original)
        changed["orchestration_paths"].append("scripts/ci/unlisted.py")
        with self.assertRaises(migration.MigrationError):
            gate.validate_manifest(changed)
        first = next(iter(original["preserved_execution_modules_sha256"]))
        changed = copy.deepcopy(original)
        del changed["preserved_execution_modules_sha256"][first]
        with self.assertRaises(migration.MigrationError):
            gate.validate_manifest(changed)
        changed = copy.deepcopy(original)
        changed["preserved_execution_modules_sha256"][first] = "digest-not-materialized"
        with self.assertRaises(migration.MigrationError):
            gate.validate_manifest(changed)

    def test_strict_json_rejects_ambiguous_or_nonfinite_manifest_values(self):
        self.assertEqual(gate.strict_json(b'{"status":"HOLD"}'), {"status": "HOLD"})
        for raw in (b'{"status":"HOLD","status":"HOLD"}', b'{"number":NaN}',
                    b'{"number":Infinity}', b'{"number":-Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(migration.MigrationError):
                gate.strict_json(raw)


if __name__ == "__main__":
    unittest.main()
