"""Current Cell source admission controls; no native qualification is implied."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from hia.tests import current_cell_reference as current_cell
from hia.tests.oracles import rs46_original
from hia.tools import qualify_executor_original, qualify_settings_original

ROOT = Path(__file__).resolve().parents[2]
READERS = (Path(__file__),)
FAMILIES = (
    ("settings", "files", qualify_settings_original, "SOURCE_PINS", "verify_original"),
    ("rs46", "files", rs46_original, "PINS", "verify_pins"),
    ("executor", "sources", qualify_executor_original, "PINS", "verify_original"),
)


class CurrentCellReferenceControls(unittest.TestCase):
    def test_current_source_record_is_not_a_native_or_feature_claim(self):
        record = current_cell.capture(ROOT, readers=READERS)
        self.assertEqual(current_cell.require_record(record, ROOT, readers=READERS), record)
        self.assertEqual(record["rust_subtree"], current_cell.CURRENT_RUST_TREE)
        self.assertFalse(record["compiled_features_attested"])
        self.assertFalse(record["native_or_production_qualification_granted"])
        self.assertNotIn("serde_json_feature_profiles", record)
        for name, identity in current_cell.dependency_profile.LOCKS.items():
            self.assertEqual(record["source_inputs"][name], identity)

    def test_stale_or_promoted_source_records_are_refused(self):
        original = current_cell.capture(ROOT, readers=READERS)
        mutations = (
            ("schema", "trnm.hia.current-cell-rust-reference.v0"),
            ("rust_subtree", current_cell.HISTORICAL_RUST_TREE),
            ("source_set_sha256", "0" * 64),
            ("compiled_features_attested", True),
            ("native_or_production_qualification_granted", True),
        )
        for field, value in mutations:
            changed = deepcopy(original)
            changed[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "differs"):
                current_cell.require_record(changed, ROOT, readers=READERS)
        with self.assertRaisesRegex(ValueError, "differs"):
            current_cell.require_record({}, ROOT, readers=READERS)

    def test_new_source_manifests_preserve_every_historical_nonlock_pin(self):
        for family, field, _, _, _ in FAMILIES:
            with self.subTest(family=family):
                old_path = ROOT / f"hia/tests/oracles/{family}_original_sources.json"
                new_path = ROOT / f"hia/tests/oracles/{family}_current_sources_v2.json"
                raw = old_path.read_bytes()
                old, new = json.loads(raw), json.loads(new_path.read_bytes())
                self.assertEqual(new["historical_source_manifest"], {
                    "path": old_path.relative_to(ROOT).as_posix(),
                    "bytes": len(raw), "sha256": sha256(raw).hexdigest(),
                })
                current_cell.require_source_profile(
                    new, schema=f"trnm.hia.{family}-original-sources.v2")
                expected = deepcopy(old[field])
                matches = [row for row in expected if row["path"] == "trillionnium/Cargo.lock"]
                self.assertEqual(len(matches), 1)
                self.assertEqual(matches[0]["sha256"], current_cell.HISTORICAL_LOCK_SHA256)
                matches[0].update(current_cell.dependency_profile.LOCKS["trillionnium/Cargo.lock"])
                expected.append({"path": "tests/fuzz/Cargo.lock",
                                 **current_cell.dependency_profile.LOCKS["tests/fuzz/Cargo.lock"]})
                self.assertEqual(new[field], expected)
                for key, value in old.items():
                    if key not in ("schema", field):
                        self.assertEqual(new[key], value)
        self.assertNotEqual(current_cell.historical_lock(), (ROOT / "trillionnium/Cargo.lock").read_bytes())

    def test_current_readers_refuse_archived_v1_envelopes_before_execution(self):
        for family, _, reader, pin_name, verify_name in FAMILIES:
            old = ROOT / f"hia/tests/oracles/{family}_original_sources.json"
            with self.subTest(family=family), patch.object(reader, pin_name, old):
                with self.assertRaisesRegex(ValueError, "namespace"):
                    getattr(reader, verify_name)(ROOT)

    def test_profile_changes_do_not_silently_reuse_current_source_envelopes(self):
        for family, _, _, _, _ in FAMILIES:
            path = ROOT / f"hia/tests/oracles/{family}_current_sources_v2.json"
            original = json.loads(path.read_bytes())
            for field, value in (("rust_subtree", current_cell.HISTORICAL_RUST_TREE),
                                 ("historical_results_requalified", True),
                                 ("compiled_features_attested", True)):
                changed = deepcopy(original)
                changed["current_profile"][field] = value
                with self.subTest(family=family, field=field), self.assertRaisesRegex(ValueError, "profile"):
                    current_cell.require_source_profile(
                        changed, schema=f"trnm.hia.{family}-original-sources.v2")


if __name__ == "__main__":
    unittest.main()
