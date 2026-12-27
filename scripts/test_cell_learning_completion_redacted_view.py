"""Exact positive and negative controls for the explicit redacted fixture view."""
import copy
import hashlib
import json
from pathlib import Path
import unittest

import cell_learning_completion_redacted_view as view

FIXTURES = Path(__file__).resolve().parents[1] / "evidence/cell-learning-completion-20261108/native-readbacks"


class RedactedCompletionFixtureTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = (FIXTURES / "native.stdout").read_bytes()
        cls.manifest_raw = (FIXTURES / "fixture-manifest.json").read_bytes()
        cls.manifest = json.loads(cls.manifest_raw)

    def review(self, log=None, manifest=None):
        return view.review_redacted_completion_log(
            self.log if log is None else log,
            self.manifest_raw if manifest is None else manifest,
            view_schema=view.SCHEMA)

    def test_exact_public_view_keeps_all_ten_original_json_exports(self):
        result = self.review()
        count = 0
        for phase, records in result["captures"].items():
            for kind, point in records.items():
                start, size = point["byte_offset"], point["byte_length"]
                path = FIXTURES / (phase + view.SUFFIX[kind])
                self.assertEqual(self.log[start:start + size], path.read_bytes())
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                                 self.manifest["exports"][phase]["files"][path.name])
                original = self.manifest["exports"][phase]["captures"][kind]
                self.assertEqual(original["byte_offset"] - start, 8435)
                self.assertEqual(original["byte_length"], size)
                count += 1
        self.assertEqual(count, 10)
        self.assertEqual(result["original_json_exports_verified"], 10)
        self.assertEqual(result["qualification"], "HOLD_NO_GO")
        for name in ("served_log_is_original_stdout", "original_log_available_to_this_reader",
                     "native_tests_reexecuted", "native_origin_authenticated",
                     "independent_control_accepted", "actual_model_execution_accepted",
                     "production_activation"):
            self.assertIs(result[name], False, name)

    def test_original_manifest_is_preserved_and_public_log_is_not_original_stdout(self):
        self.assertEqual(self.manifest["source_log_sha256"],
                         "dd87a08e99c8fd1f9d4aa3fff7032d71f8b429574cc8e590098af22245f4003e")
        self.assertNotEqual(hashlib.sha256(self.log).hexdigest(),
                            self.manifest["source_log_sha256"])
        self.assertEqual((FIXTURES / "fixture-manifest.json").read_bytes(), self.manifest_raw)

    def test_profile_selection_is_explicit_and_unknown_namespace_is_refused(self):
        with self.assertRaises(TypeError):
            view.review_redacted_completion_log(self.log, self.manifest_raw)
        for schema in ("", view.SCHEMA + "-v2", None, True):
            with self.subTest(schema=schema), self.assertRaisesRegex(view.FixtureViewRefusal, "VIEW_SCHEMA"):
                view.review_redacted_completion_log(self.log, self.manifest_raw, view_schema=schema)

    def test_wrong_projection_digest_and_trailing_or_missing_bytes_are_refused(self):
        changed = self.log.replace(b"host-path-", b"host-path_", 1)
        for raw in (changed, self.log + b"\n", self.log[:-1]):
            with self.subTest(length=len(raw)), self.assertRaisesRegex(
                    view.FixtureViewRefusal, "VIEW_PROJECTION_PIN|VIEW_LOG_BYTES"):
                self.review(log=raw)

    def test_private_path_material_cannot_be_reintroduced(self):
        offset = self.log.index(b"/redacted/")
        for prefix in (b"/Users/private/", b"/home/private/", b"/root/private/"):
            raw = self.log[:offset] + prefix + self.log[offset + len(prefix):]
            with self.subTest(prefix=prefix), self.assertRaisesRegex(view.FixtureViewRefusal, "VIEW_PRIVATE_PATH"):
                self.review(log=raw)

    def export(self):
        point = self.review()["captures"]["adopted_acked"]["READBACK_V1"]
        start, end = point["byte_offset"], point["byte_offset"] + point["byte_length"]
        return start, end, self.log[start:end]

    def test_json_numeric_alias_and_field_order_changes_are_refused(self):
        start, end, raw = self.export()
        original = json.loads(raw)
        changed = copy.deepcopy(original)

        def replace_integer(value):
            if isinstance(value, dict):
                for key, item in value.items():
                    if type(item) is int:
                        value[key] = True
                        return True
                    if replace_integer(item):
                        return True
            elif isinstance(value, list):
                for index, item in enumerate(value):
                    if type(item) is int:
                        value[index] = True
                        return True
                    if replace_integer(item):
                        return True
            return False

        self.assertTrue(replace_integer(changed), "fixture must exercise an original integer")
        reordered = dict(reversed(list(original.items())))
        for value in (changed, reordered):
            encoded = json.dumps(value, separators=(",", ":"), ensure_ascii=False).encode()
            self.assertNotEqual(encoded, raw)
            with self.assertRaisesRegex(view.FixtureViewRefusal, "VIEW_PROJECTION_PIN|VIEW_LOG_BYTES"):
                self.review(log=self.log[:start] + encoded + self.log[end:])

    def test_missing_duplicate_or_duplicate_key_exports_are_refused(self):
        start, end, raw = self.export()
        marker = b"HEPTA_LEARNING_READBACK_V1 adopted_acked "
        variants = (
            self.log[:start - len(marker)] + self.log[end + 1:],
            self.log + marker + raw + b"\n",
            self.log[:start] + b'{"schema":"duplicate",' + raw[1:] + self.log[end:],
        )
        for changed in variants:
            with self.subTest(length=len(changed)), self.assertRaisesRegex(
                    view.FixtureViewRefusal, "VIEW_PROJECTION_PIN|VIEW_LOG_BYTES"):
                self.review(log=changed)

    def test_repinning_or_reinterpreting_original_manifest_is_refused(self):
        variants = []
        changed = copy.deepcopy(self.manifest)
        changed["source_log_sha256"] = hashlib.sha256(self.log).hexdigest()
        variants.append(changed)
        changed = copy.deepcopy(self.manifest)
        changed["exports"]["adopted_acked"]["captures"]["READBACK_V1"]["byte_offset"] = True
        variants.append(changed)
        changed = copy.deepcopy(self.manifest)
        changed["production_activation"] = True
        variants.append(changed)
        for value in variants:
            raw = (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()
            with self.assertRaisesRegex(view.FixtureViewRefusal, "VIEW_MANIFEST_PIN|VIEW_MANIFEST_BYTES"):
                self.review(manifest=raw)

    def test_nonbyte_inputs_are_refused_without_coercion(self):
        for raw in (bytearray(self.log), self.log.decode(), None, True):
            with self.subTest(kind=type(raw).__name__), self.assertRaisesRegex(
                    view.FixtureViewRefusal, "VIEW_LOG_BYTES"):
                view.review_redacted_completion_log(raw, self.manifest_raw, view_schema=view.SCHEMA)
        for raw in (bytearray(self.manifest_raw), self.manifest, None, True):
            with self.subTest(kind=type(raw).__name__), self.assertRaisesRegex(
                    view.FixtureViewRefusal, "VIEW_MANIFEST_BYTES"):
                view.review_redacted_completion_log(self.log, raw, view_schema=view.SCHEMA)

    def test_results_are_fresh_and_caller_changes_cannot_promote_next_review(self):
        changed = self.review()
        changed["captures"]["adopted_acked"]["READBACK_V1"]["byte_offset"] = 0
        changed["production_activation"] = True
        fresh = self.review()
        self.assertEqual(fresh["captures"]["adopted_acked"]["READBACK_V1"]["byte_offset"], 74898)
        self.assertIs(fresh["production_activation"], False)


if __name__ == "__main__":
    unittest.main()
