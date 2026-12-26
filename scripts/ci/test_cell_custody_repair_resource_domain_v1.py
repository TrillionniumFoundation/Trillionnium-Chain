import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import cell_custody_repair_resource_domain_v1 as domain
import hash_use_contract as old


class CustodyResourceDomainTest(unittest.TestCase):
    def setUp(self):
        self.source = Path(__file__).resolve().parents[2]
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / domain.DEFAULT_MANIFEST
        self.domain_data = json.loads((self.source / domain.DEFAULT_MANIFEST).read_text())
        self.old_data = json.loads((self.source / old.DEFAULT_MANIFEST).read_text())
        files = {
            domain.DEFAULT_MANIFEST,
            old.DEFAULT_MANIFEST,
            *self.domain_data["source_files"],
            *self.old_data["source_files"],
        }
        for name in files:
            out = self.root / name
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(self.source / name, out)

    def mutate(self, change):
        data = json.loads(self.manifest.read_text())
        change(data)
        self.manifest.write_text(json.dumps(data))
        with self.assertRaises(domain.DomainError):
            domain.inspect(self.root)

    def test_real_source_and_old_nineteen_contract_remain_separately_checked(self):
        result = domain.inspect(self.root)
        self.assertTrue(result["original_19_use_contract_checked"])
        self.assertTrue(result["source_files_checked"])
        self.assertTrue(result["domain_binding_checked"])
        self.assertTrue(result["independent_vector_checked"])
        self.assertEqual(result["original_19_use_semantics_sha256"],
                         domain.ORIGINAL_SEMANTICS_SHA256)
        self.assertEqual(result["declared_source_count"], 7)
        self.assertEqual(result["status"], "HOLD_NO_GO")
        for key in ("whole_chain_pq_qualified", "production_activation", "resource_authority_granted",
                    "source_semantics_refinement_proved", "source_hashes_supply_security_bits",
                    "migration_authorized", "complete_callgraph_coverage_proved"):
            self.assertFalse(result[key], key)

    def test_independent_fixed_vector_is_full_sha256(self):
        vector = domain.independent_vector()
        self.assertTrue(vector.startswith(domain.DOMAIN))
        self.assertEqual(len(vector), 692)
        self.assertEqual(hashlib.sha256(vector).hexdigest(), domain.VECTOR_SHA256)

    def test_wrong_domain_refused(self):
        self.mutate(lambda d: d["domain"].update(domain_tag_hex="00"))

    def test_truncated_output_refused(self):
        self.mutate(lambda d: d["domain"].update(output_bits=128))

    def test_false_authority_refused(self):
        self.mutate(lambda d: d["qualification"].update(resource_authority_granted=True))

    def test_false_production_refused(self):
        self.mutate(lambda d: d["qualification"].update(production_activation=True))

    def test_changed_vector_refused(self):
        self.mutate(lambda d: d["fixed_vector"].update(encoding_bytes=691))

    def test_removed_source_pin_refused(self):
        self.mutate(lambda d: d["source_files"].pop("trillionnium/Cargo.lock"))

    def test_new_domain_source_mutation_cannot_borrow_old_nineteen_use_pass(self):
        path = self.root / "trillionnium/crates/trnm-data-availability/src/cell/custody_resources.rs"
        path.write_bytes(path.read_bytes() + b"\n// changed new domain source\n")
        self.assertTrue(old.inspect(self.root)["source_files_checked"])
        with self.assertRaisesRegex(domain.DomainError, "custody resource source bytes differ"):
            domain.inspect(self.root)

    def test_same_bytes_symlink_is_not_a_regular_current_source(self):
        path = self.root / "trillionnium/crates/trnm-data-availability/src/cell/custody_resources.rs"
        target = path.with_suffix(".copy")
        shutil.copyfile(path, target)
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises(domain.DomainError):
            domain.inspect(self.root)

    def test_old_source_binding_cannot_be_bypassed_by_new_domain(self):
        path = self.root / "trillionnium/crates/trnm-data-availability/src/cell.rs"
        path.write_bytes(path.read_bytes() + b"\n// changed old source\n")
        with self.assertRaises(domain.DomainError):
            domain.inspect(self.root)

    def test_duplicate_key_refused(self):
        raw = self.manifest.read_text()
        self.manifest.write_text(raw.replace("{", '{"status":"HOLD_NO_GO",', 1))
        with self.assertRaises(domain.DomainError):
            domain.inspect(self.root)


if __name__ == "__main__":
    unittest.main()
