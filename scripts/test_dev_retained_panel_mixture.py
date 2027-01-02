#!/usr/bin/env python3
"""Local namespace and backend tests; no native process or utility study."""
from contextlib import closing
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from dev_clustered_usefulness import (
    LocalEvidenceLedger, MixtureEvidenceLedger, MixtureTerms, Terms, pair,
)
from dev_retained_panel_ledger import (
    ALLOCATION_SCHEMA, MIXTURE_PROFILE, PROFILE, RISK_SCHEMA,
    create_mixture_namespace, identity, mixture_namespace, open_join_ledger, save,
)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class MixtureNamespaceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        self.namespace = self.root / "mixture"
        self.allocation = dict(schema=ALLOCATION_SCHEMA,
            declared_owner_scope_sha256=digest("synthetic unit-test owner; not a grant"),
            allocation_id_sha256=digest("synthetic allocation"), alpha=pair(Fraction(1, 40)))

    def tearDown(self):
        self.temp.cleanup()

    def create(self):
        return create_mixture_namespace(self.namespace, self.allocation)

    def manifest(self, binding):
        return dict(profile=MIXTURE_PROFILE, ledger=binding["ledger"], risk_namespace=binding)

    def test_explicit_namespace_reopens_same_retained_budget(self):
        binding = self.create()
        ledger = open_join_ledger(self.manifest(binding))
        try:
            first = ledger.reserve(MixtureTerms(digest("p"), digest("c1"), digest("s"), digest("l")))
            self.assertEqual(ledger.observation(first)["alpha"], pair(Fraction(1, 80)))
        finally:
            ledger.close()
        self.assertEqual(mixture_namespace(self.namespace), binding)
        ledger = open_join_ledger(self.manifest(binding))
        try:
            same = ledger.reserve(MixtureTerms(digest("p"), digest("c1"), digest("s"), digest("l")))
            self.assertEqual(first, same)
            second = ledger.reserve(MixtureTerms(digest("p"), digest("c2"), digest("s"), digest("l")))
            self.assertEqual(ledger.observation(second)["alpha"], pair(Fraction(1, 240)))
            self.assertEqual(ledger.budget_observation()["allocated_candidates"], 2)
        finally:
            ledger.close()
        self.assertFalse(binding["allocation_authenticity_verified"])
        self.assertFalse(binding["global_risk_owner_verified"])

    def test_existing_namespace_cannot_create_or_refund(self):
        binding = self.create()
        with self.assertRaises(FileExistsError):
            self.create()
        self.assertEqual(mixture_namespace(self.namespace), binding)

    def test_interrupted_creation_is_consumed_and_never_repaired(self):
        original_save = save
        def stop_before_ready(path, value):
            if path.name == "READY.json":
                raise OSError("injected ready persistence failure")
            original_save(path, value)
        with patch("dev_retained_panel_ledger.save", side_effect=stop_before_ready):
            with self.assertRaisesRegex(OSError, "injected"):
                self.create()
        self.assertTrue((self.namespace / "ledger.sqlite3").is_file())
        with self.assertRaises(FileNotFoundError):
            mixture_namespace(self.namespace)
        with self.assertRaises(FileExistsError):
            self.create()

    def test_v1_ledger_is_not_migrated_or_opened_as_v2(self):
        binding = self.create()
        v1_path = self.root / "old.sqlite3"
        old = LocalEvidenceLedger.create(v1_path)
        trial = old.reserve(Terms(digest("p"), digest("c"), digest("s"), digest("l")))
        before = old.observation(trial)
        old.close()
        original = v1_path.read_bytes()
        shutil.copyfile(v1_path, Path(binding["ledger"]))
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            mixture_namespace(self.namespace)
        self.assertEqual(v1_path.read_bytes(), original)
        old = LocalEvidenceLedger(v1_path)
        try:
            self.assertEqual(old.observation(trial), before)
        finally:
            old.close()

    def test_foreign_ledger_path_is_rejected(self):
        binding = self.create()
        other = self.root / "other.sqlite3"
        MixtureEvidenceLedger.create(other, Fraction(1, 40)).close()
        manifest = self.manifest(binding)
        manifest["ledger"] = str(other)
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_MANIFEST_BINDING"):
            open_join_ledger(manifest)

    def test_copied_namespace_cannot_claim_original_path(self):
        self.create()
        copy = self.root / "copied"
        shutil.copytree(self.namespace, copy)
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_NAMESPACE_BINDING"):
            mixture_namespace(copy)

    def test_modified_total_alpha_is_rejected(self):
        binding = self.create()
        with closing(sqlite3.connect(binding["ledger"])) as db, db:
            db.execute("UPDATE budget SET alpha=?", (json.dumps(pair(Fraction(1, 20))),))
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_LEDGER_ALPHA"):
            mixture_namespace(self.namespace)

    def test_same_path_changed_allocation_cannot_match_enrolled_manifest(self):
        binding = self.create()
        contract_path = self.namespace / "RISK_NAMESPACE.json"
        contract = json.loads(contract_path.read_bytes())
        contract["allocation"]["allocation_id_sha256"] = digest("replacement allocation")
        contract_path.unlink()
        save(contract_path, contract)
        ready = self.namespace / "READY.json"
        ready.unlink()
        save(ready, dict(schema=RISK_SCHEMA + "/ready", namespace_sha256=identity(contract)))
        with self.assertRaisesRegex(ValueError, "JOIN_RISK_MANIFEST_BINDING"):
            open_join_ledger(self.manifest(binding))

    def test_v1_route_rejects_v2_namespace_and_v2_database(self):
        binding = self.create()
        with self.assertRaisesRegex(ValueError, "JOIN_V1_RISK_NAMESPACE"):
            open_join_ledger(dict(profile=PROFILE, ledger=binding["ledger"], risk_namespace=binding))
        with self.assertRaisesRegex(ValueError, "CLUSTER_LEDGER_SCHEMA"):
            open_join_ledger(dict(profile=PROFILE, ledger=binding["ledger"]))

    def test_unallocated_or_excessive_alpha_cannot_create_namespace(self):
        for alpha in (["0", "1"], ["1", "1"], ["2", "50"]):
            with self.subTest(alpha=alpha):
                value = dict(self.allocation, alpha=alpha)
                with self.assertRaisesRegex(ValueError, "JOIN_RISK_ALPHA"):
                    create_mixture_namespace(self.namespace, value)
                self.assertFalse(self.namespace.exists())


if __name__ == "__main__":
    unittest.main()
