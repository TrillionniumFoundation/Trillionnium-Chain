"""Explicit composed-registry relationship and unchanged current carrier controls."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_proc_children_consumer_v1 import coexist
from hia.platform.worker_subreaper_current_v2 import source_contract as retained
from hia.platform.worker_subreaper_current_v3 import pidfd, source_epoch
from hia.platform.worker_subreaper_current_v3 import source_contract as source


def fixture():
    before = b'{"components":["retained"]}\n'
    after = b'{"components":["retained","current"]}\n'
    return before, after, {
        "path": source_epoch.REGISTRY,
        "before": source_epoch.blob_identity(before),
        "after": source_epoch.blob_identity(after),
        "patches": [['["retained"]', '["retained","current"]']],
    }


class CurrentSubreaperEpochTests(unittest.TestCase):
    def test_actual_committed_registry_and_current_carrier_relation(self):
        value = source.verify(source.ROOT)
        proof = value["current_registry_epoch"]
        self.assertEqual(value["source_count"], 81)
        self.assertEqual(value["complete_source_roster"], list(source.SOURCES))
        self.assertEqual(proof["business_source_changes"], [source_epoch.REGISTRY])
        self.assertEqual(proof["status"], "PASS_EXACT_REGISTRY_AND_ORIGINAL_CURRENT_PIDFD_READER")
        self.assertTrue(proof["pidfd"]["original_archive_unchanged"])
        self.assertEqual(proof["pidfd"]["reader"],
                         "hia.platform.worker_proc_children_consumer_v1.coexist.verify_carrier")
        self.assertEqual(len(proof["pidfd"]["full_current_reader"]["sources"]), 16)
        self.assertEqual(set(proof["pidfd"]["full_current_reader"]["outputs"]), set(pidfd.OUTPUTS))
        self.assertFalse(proof["scope"]["native_qualified"])
        self.assertFalse(proof["scope"]["ordinary_dispatch_qualified"])
        self.assertFalse(proof["scope"]["whole_chain_native"])

    def test_complete_retained_and_new_source_roster(self):
        self.assertEqual(source.RETAINED_SOURCES, retained.SOURCES)
        self.assertEqual(len(source.RETAINED_SOURCES), 102)
        self.assertEqual(len(source.CURRENT_OWN), 15)
        self.assertEqual(len(set(source.CURRENT_OWN)), 15)
        self.assertEqual(source.SOURCES,
                         tuple(sorted(set(retained.SOURCES) | set(source.CURRENT_OWN))))
        self.assertEqual(len(source.SOURCES), 117)
        self.assertIn(source_epoch.CONTRACT, source.CURRENT_OWN)
        self.assertIn("hia/platform/worker_subreaper_current_v3/source_epoch.py", source.CURRENT_OWN)
        self.assertEqual(set(source.capture()), set(source.SOURCES))

    def test_exact_bidirectional_registry_transition(self):
        before, after, rule = fixture()
        self.assertEqual(source_epoch.transition(before, rule), after)
        reverse = {"path": rule["path"], "before": rule["after"], "after": rule["before"],
                   "patches": [[new, old] for old, new in reversed(rule["patches"])]}
        self.assertEqual(source_epoch.transition(after, reverse), before)
        with self.assertRaisesRegex(ValueError, "preimage"):
            source_epoch.transition(before + b" ", rule)
        with self.assertRaisesRegex(ValueError, "successor"):
            source_epoch.transition(before, {**rule, "after": source_epoch.blob_identity(after + b" ")})

    def test_registry_transition_rejects_other_paths_and_extra_fields(self):
        before, _, rule = fixture()
        for changed in ({**rule, "path": "hia/other.json"}, {**rule, "path": "../components.json"},
                        {**rule, "extra": False}, {key: value for key, value in rule.items()
                                                 if key != "before"}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                source_epoch.transition(before, changed)
        for patches in ([], None, True, [["", "current"]], [["retained", ""]],
                        [["retained", "current", "extra"]], [[True, "current"]]):
            with self.subTest(patches=patches), self.assertRaises(ValueError):
                source_epoch.transition(before, {**rule, "patches": patches})

    def test_typed_registry_identity_rejects_boolean_and_noncanonical_values(self):
        before, _, rule = fixture()
        mutations = (("bytes", True), ("bytes", 0), ("bytes", -1), ("bytes", (16 << 20) + 1),
                     ("mode", True), ("mode", 0o600), ("sha256", "A" * 64),
                     ("sha256", "0" * 63), ("git_blob", "G" * 40), ("git_blob", True))
        for key, value in mutations:
            changed = deepcopy(rule)
            changed["before"][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                source_epoch.transition(before, changed)
        changed = deepcopy(rule)
        changed["before"]["extra"] = False
        with self.assertRaises(ValueError):
            source_epoch.transition(before, changed)

    def test_ambiguous_forward_and_inverse_registry_edits_refuse(self):
        for before, after, patches in (
            (b"x x", b"y x", [["x", "y"]]),
            (b"x y", b"y y", [["x", "y"]]),
        ):
            rule = {"path": source_epoch.REGISTRY,
                    "before": source_epoch.blob_identity(before),
                    "after": source_epoch.blob_identity(after), "patches": patches}
            with self.subTest(before=before), self.assertRaisesRegex(ValueError, "ambiguous"):
                source_epoch.transition(before, rule)

    def test_unbound_epoch_refuses_before_reading(self):
        with mock.patch.object(source_epoch, "CONTRACT_PIN", None):
            with mock.patch.object(source_epoch.provenance, "pin",
                                   side_effect=AssertionError("unbound epoch must not read")):
                with self.assertRaisesRegex(ValueError, "has not been bound"):
                    source_epoch.load(Path("/unbound/fixture"))

    def test_epoch_loader_rejects_noncanonical_and_duplicate_fields(self):
        _, _, rule = fixture()
        value = {"schema": source_epoch.SCHEMA,
                 "baseline": {"commit": "1" * 40, "tree": "2" * 40},
                 "registry": rule, "scope": dict(source_epoch.SCOPE)}
        original = json.dumps(value, sort_keys=True, indent=2).encode() + b"\n"
        variants = [original[:-1], original + b"\n"]
        for key in ("schema", "baseline", "registry", "scope"):
            changed = deepcopy(value)
            del changed[key]
            variants.append(json.dumps(changed, sort_keys=True, indent=2).encode() + b"\n")
        changed = deepcopy(value)
        changed["scope"]["native_qualified"] = 0
        variants.append(json.dumps(changed, sort_keys=True, indent=2).encode() + b"\n")
        changed = deepcopy(value)
        changed["scope"]["native_qualified"] = True
        variants.append(json.dumps(changed, sort_keys=True, indent=2).encode() + b"\n")
        changed = deepcopy(value)
        changed["baseline"]["commit"] = "HEAD"
        variants.append(json.dumps(changed, sort_keys=True, indent=2).encode() + b"\n")
        variants.append(original.replace(b'  "schema":', b'  "schema": "duplicate",\n  "schema":', 1))
        with tempfile.TemporaryDirectory(prefix="subreaper-v3-epoch-loader-") as directory:
            root = Path(directory).resolve()
            path = root / source_epoch.CONTRACT
            path.parent.mkdir(parents=True)
            path.write_bytes(original)
            path.chmod(0o644)
            pin = (len(original), hashlib.sha256(original).hexdigest())
            with mock.patch.object(source_epoch, "CONTRACT_PIN", pin):
                self.assertEqual(source_epoch.load(root), value)
            for raw in variants:
                path.write_bytes(raw)
                pin = (len(raw), hashlib.sha256(raw).hexdigest())
                with self.subTest(sha256=pin[1]), mock.patch.object(source_epoch, "CONTRACT_PIN", pin):
                    with self.assertRaises(ValueError):
                        source_epoch.load(root)

    def test_original_current_pidfd_reader_cannot_be_bypassed(self):
        with mock.patch.object(coexist, "verify_carrier",
                               side_effect=ValueError("original-current-pidfd-refused")) as original:
            with self.assertRaisesRegex(ValueError, "original-current-pidfd-refused"):
                source.verify(source.ROOT)
            original.assert_called_once_with(pidfd.GROUP, source.ROOT)

    def test_original_v2_guard_still_rejects_composed_registry(self):
        epoch = source_epoch.load(source.ROOT)
        self.assertNotEqual(epoch["registry"]["before"], epoch["registry"]["after"])
        with self.assertRaisesRegex(ValueError, "undeclared current source delta"):
            retained.verify(source.ROOT)

    def test_original_native_publisher_qualifier_oracle_bytes_preserved(self):
        for name in ("publish.py", "qualify.py", "oracle.py"):
            with self.subTest(name=name):
                self.assertEqual(
                    (source.ROOT / "hia/platform/worker_subreaper_current_v3" / name).read_bytes(),
                    (source.ROOT / "hia/platform/worker_subreaper_current_v2" / name).read_bytes())


if __name__ == "__main__":
    unittest.main()
