"""Exact owner admission for the five ordinary Observed Rust witnesses."""
import json
from pathlib import Path
import unittest
from unittest import mock

from hia.platform.oracle_observed_outcome_callable_v1 import static_build as native


class OracleObservedOutcomeOwnerControls(unittest.TestCase):
    def foundation(self):
        value = json.loads(native.read(native.ROOT / "config/hia-migration-additions-v2.json"))
        rows = [row for row in value["native_foundations"]
                if row["id"] == "oracle/observed-outcome-callable-v1"]
        self.assertEqual(len(rows), 1)
        return value, rows[0]

    def observe(self, value):
        original = native.read
        path = native.ROOT / "config/hia-migration-additions-v2.json"
        def read(candidate, *args, **kwargs):
            if Path(candidate) == path:
                return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
            return original(candidate, *args, **kwargs)
        with mock.patch.object(native, "read", side_effect=read):
            return native.registered_owner(native.ROOT)

    def test_exact_five_rust_witnesses_are_admitted(self):
        value, row = self.foundation()
        self.assertEqual(self.observe(value), row)
        self.assertEqual(len(native.RUST_WITNESSES), 5)
        self.assertTrue(set(native.RUST_WITNESSES) <= set(row["tests"]))

    def test_each_missing_required_witness_is_refused(self):
        for name in native.RUST_WITNESSES:
            value, row = self.foundation()
            row["tests"].remove(name)
            with self.subTest(path=name), self.assertRaises((ValueError, SystemExit)):
                self.observe(value)

    def test_foreign_rust_paths_cannot_join_the_owner(self):
        for name in ("trillionnium/crates/trnm-oracle/src/id_hia.rs",
                     "trillionnium/crates/trnm-protocol/src/lib.rs",
                     "trillionnium/crates/trnm-oracle/../trnm-protocol/src/lib.rs"):
            value, row = self.foundation()
            row["tests"].append(name)
            with self.subTest(path=name), self.assertRaises((ValueError, SystemExit)):
                self.observe(value)

    def test_another_owner_cannot_borrow_observed_authority(self):
        value, row = self.foundation()
        row["id"] = "oracle/unrelated-callable-v1"
        with self.assertRaises((ValueError, SystemExit)):
            self.observe(value)

    def test_rust_witness_cannot_replace_the_hia_entry(self):
        for name in native.RUST_WITNESSES:
            value, row = self.foundation()
            row["sources"] = [name]
            with self.subTest(path=name), self.assertRaises((ValueError, SystemExit)):
                self.observe(value)

    def test_completion_and_activation_flags_remain_false(self):
        for key in ("node_integration_complete", "retirement_accepted",
                    "whole_chain_native", "production_activation"):
            value, row = self.foundation()
            if key in row:
                row[key] = True
            else:
                value[key] = True
            with self.subTest(flag=key), self.assertRaises((ValueError, SystemExit)):
                self.observe(value)


if __name__ == "__main__":
    unittest.main()
