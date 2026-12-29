"""Source-relation controls; current committed checks are a separate class."""
from __future__ import annotations
import copy
import os
from pathlib import Path
import tempfile
import unittest
from hia.platform.executor_profile_source_v1 import source_history as history

ROOT = Path(__file__).resolve().parents[2]


def baseline():
    return Path(os.environ["TRNM_HIA_PROFILE_BASELINE_ROOT"])


def manifest():
    return history.validate_manifest((ROOT / history.CONTRACT).read_bytes())


class RelationDataControls(unittest.TestCase):
    def test_frozen_manifest_has_exact_finite_scope(self):
        value = manifest()
        self.assertEqual(value["baseline_commit"], history.BASELINE_COMMIT)
        self.assertEqual(value["baseline_tree"], history.BASELINE_TREE)
        self.assertEqual(len(value["originals"]), 24)
        self.assertEqual(sum(len(row["hunks"]) for row in value["files"].values()), 6)
        self.assertEqual(value["scope"], history.SCOPE)
        self.assertIs(value["scope"]["native_execution_qualified"], False)

    def test_manifest_rejects_changed_missing_and_coerced_fields(self):
        original = manifest()
        for key in original:
            value = copy.deepcopy(original)
            del value[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                history.authorized(value)
        for key in ("baseline_commit", "baseline_tree", "historical_commit", "historical_tree"):
            for bad in ("0" * 40, None, True):
                value = copy.deepcopy(original)
                value[key] = bad
                with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                    history.authorized(value)
        for key, expected in history.SCOPE.items():
            for bad in (not expected, int(expected), "false", None):
                value = copy.deepcopy(original)
                value["scope"][key] = bad
                with self.subTest(scope=key, bad=bad), self.assertRaises(ValueError):
                    history.authorized(value)

    def test_duplicate_json_and_nonfinite_values_are_refused(self):
        for raw in (b'{"field":1,"field":2}', b'{"field":NaN}', b'{"field":Infinity}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                history.exact_json(raw)

    def test_hunks_and_new_source_rosters_cannot_be_changed(self):
        original = manifest()
        for name in history.PATHS:
            for mutate in ("missing", "literal", "extent"):
                value = copy.deepcopy(original)
                row = value["files"][name]
                if mutate == "missing":
                    row["hunks"].pop()
                elif mutate == "literal":
                    row["hunks"][0]["current"] += " "
                else:
                    row["hunks"][0]["current_start"] = True
                with self.subTest(name=name, mutate=mutate), self.assertRaises(ValueError):
                    history.authorized(value)
        value = copy.deepcopy(original)
        value["added_sources"].pop(history.ADDED[0])
        with self.assertRaises(ValueError):
            history.authorized(value)

    def test_changed_complete_rust_sources_are_refused(self):
        value = manifest()
        for name, row in value["files"].items():
            current = (ROOT / name).read_bytes()
            for changed in (b"", current + b"\n", current[:-1]):
                with self.subTest(name=name, size=len(changed)), self.assertRaises(ValueError):
                    history.prior.project(changed, row, reverse=True)

    def test_source_reader_refuses_links_and_unbounded_inputs(self):
        with tempfile.TemporaryDirectory(prefix="profile-epoch-file-controls-") as temporary:
            root = Path(temporary).resolve()
            source = root / "source.py"
            source.write_bytes(b"source = 1\n")
            self.assertEqual(history.read(root, "source.py")[0], b"source = 1\n")
            os.link(source, root / "alias.py")
            with self.assertRaises(ValueError):
                history.read(root, "source.py")
            (root / "alias.py").unlink()
            (root / "link.py").symlink_to(source)
            with self.assertRaises(ValueError):
                history.read(root, "link.py")
            (root / "empty.py").write_bytes(b"")
            with self.assertRaises(ValueError):
                history.read(root, "empty.py")
            with (root / "huge.py").open("wb") as stream:
                stream.truncate((16 << 20) + 1)
            with self.assertRaises(ValueError):
                history.read(root, "huge.py")

    def test_wrong_actual_head_and_shared_baseline_are_refused(self):
        with self.assertRaises(ValueError):
            history.commit(ROOT, "0" * 40)
        with self.assertRaises(ValueError):
            history.relations(ROOT, ROOT)

    def test_historical_view_rejects_wrong_shape_and_scope_before_execution(self):
        for value in (None, {}, [], {"schema": history.VIEW_SCHEMA}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                history.verify_view(ROOT, "0" * 40, ROOT, value)
        value = {"schema": history.VIEW_SCHEMA, "historical_root": str(ROOT),
                 "source_contract": {}, "file_projection_performed": True}
        with self.assertRaises(ValueError):
            history.verify_view(ROOT, "0" * 40, ROOT, value)


class ActualRelationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = history.relations(ROOT, baseline())

    def test_complete_actual_finite_relation_is_source_only(self):
        row = self.observed
        self.assertEqual(set(row["current_sources"]), set(history.source_names(ROOT)))
        self.assertEqual(row["transition_identity"], history.CONTRACT_IDENTITY)
        self.assertIs(row["file_projection_performed"], False)
        self.assertIs(row["committed_source_verified"], False)
        self.assertIs(row["native_execution_qualified"], False)
        self.assertEqual(row["baseline_root"], str(baseline().resolve()))

    def test_original_schedule_contract_executed_in_genuine_c1(self):
        row = self.observed["prior_history_receipt"]
        self.assertEqual(row["returncode"], 0)
        self.assertEqual(row["cwd"], str(baseline().resolve()))
        self.assertEqual(row["argv"][-1], str(baseline().resolve()))
        self.assertNotEqual(row["cwd"], str(ROOT))
        self.assertEqual(row["contract"]["sha256"],
                         "36277b9ad5844eca7614ab4a362a065687a8c563a41c3f6c26a9f154b2342f2a")
        self.assertIs(row["native_execution_qualified"], False)

    def test_both_actual_source_intervals_remain_unchanged(self):
        for root, key in ((ROOT, "current"), (baseline(), "baseline")):
            wanted = self.observed["interval"][key]
            _, actual = history._capture(root, wanted)
            self.assertEqual(actual, wanted)


class CommittedRelationControls(unittest.TestCase):
    def test_actual_commit_and_historical_view_are_bound(self):
        head = history.git(ROOT, "rev-parse", "HEAD").decode().strip()
        view = history.prepare_view(ROOT, head, baseline())
        self.assertEqual(history.verify_view(ROOT, head, baseline(), view), view)
        row = view["source_contract"]
        self.assertEqual(row["expected_head"], head)
        self.assertIs(row["committed_source_verified"], True)
        self.assertEqual(row["source_tree"], history.commit(ROOT, head))
        self.assertIs(row["native_execution_qualified"], False)


    def test_historical_view_refuses_numeric_boolean_aliases(self):
        head = history.git(ROOT, "rev-parse", "HEAD").decode().strip()
        view = history.prepare_view(ROOT, head, baseline())

        def boolean_paths(value, prefix=()):
            if type(value) is dict:
                for key, item in value.items():
                    yield from boolean_paths(item, (*prefix, key))
            elif type(value) is list:
                for key, item in enumerate(value):
                    yield from boolean_paths(item, (*prefix, key))
            elif type(value) is bool:
                yield prefix

        paths = list(boolean_paths(view["source_contract"], ("source_contract",)))
        self.assertGreaterEqual(len(paths), 9)
        for path in paths:
            changed = copy.deepcopy(view)
            parent = changed
            for key in path[:-1]:
                parent = parent[key]
            parent[path[-1]] = int(parent[path[-1]])
            with self.subTest(path=path):
                self.assertEqual(changed, view)
                self.assertNotEqual(history.encoded(changed), history.encoded(view))
                with self.assertRaisesRegex(ValueError, "historical execution view"):
                    history.verify_view(ROOT, head, baseline(), changed)


if __name__ == "__main__":
    unittest.main()
