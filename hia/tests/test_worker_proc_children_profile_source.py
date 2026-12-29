"""Controls for the finite combined source relation; production remains separate."""
from __future__ import annotations
import copy
import os
from pathlib import Path
import unittest

from hia.platform.worker_proc_children_profile_source_v1 import source_history as history

ROOT = Path(__file__).resolve().parents[2]


def baseline():
    return Path(os.environ["TRNM_HIA_PROFILE_BASELINE_ROOT"])


def manifest():
    return history.validate_manifest((ROOT / history.CONTRACT).read_bytes())


def registry_values():
    before = history.blob(ROOT, history.PROFILE_PARENT, history.REGISTRY)
    current = (ROOT / history.REGISTRY).read_bytes()
    return before, current


class RelationDataControls(unittest.TestCase):
    def test_contract_keeps_both_real_parents_and_the_original_profile_relation(self):
        value = manifest()
        self.assertEqual(value["profile_parent"]["commit"], history.PROFILE_PARENT)
        self.assertEqual(value["worker_parent"]["commit"], history.WORKER_PARENT)
        self.assertEqual(value["profile_contract"],
                         {"path": history.profile.CONTRACT, **history.profile.CONTRACT_IDENTITY})
        self.assertEqual(len(history.CALLERS), 14)
        self.assertEqual(len(set(history.CALLERS)), 14)
        self.assertEqual(len(value["preserved_profile_sources"]), 10)
        self.assertEqual(len(value["registry_inputs"]), 5)
        self.assertIs(value["scope"]["file_projection_performed"], False)
        self.assertIs(value["scope"]["ordinary_worker_execution_qualified"], False)

    def test_missing_changed_and_boolean_aliased_contract_fields_are_refused(self):
        original = manifest()
        for name in original:
            value = copy.deepcopy(original)
            del value[name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                history.authorized(value)
        for name in ("profile_parent", "worker_parent"):
            for field in ("commit", "tree"):
                value = copy.deepcopy(original)
                value[name][field] = "0" * 40
                with self.subTest(parent=name, field=field), self.assertRaises(ValueError):
                    history.authorized(value)
        for name, flag in history.SCOPE.items():
            for replacement in (not flag, int(flag), None):
                value = copy.deepcopy(original)
                value["scope"][name] = replacement
                with self.subTest(scope=name, replacement=replacement), self.assertRaises(ValueError):
                    history.authorized(value)
        for field in ("registry_inputs", "preserved_profile_sources"):
            value = copy.deepcopy(original)
            value[field].pop(next(iter(value[field])))
            with self.subTest(roster=field), self.assertRaises(ValueError):
                history.authorized(value)

    def test_actual_registry_accepts_only_the_complete_fourteen_caller_append(self):
        before, current = registry_values()
        relation = history.registry_append_relation(before, current)
        self.assertEqual(relation["caller_extensions"], list(history.CALLERS))
        self.assertEqual(len(relation["retained_callers"]), 7)
        self.assertFalse(set(relation["retained_callers"]).intersection(history.CALLERS))

    def test_registry_omission_reordering_duplicates_and_extras_are_refused(self):
        before, raw = registry_values()
        original = history.exact_json(raw)
        owner = "worker-agent/proc-children"
        for name in history.CALLERS:
            value = copy.deepcopy(original)
            value["caller_extensions"][owner].remove(name)
            with self.subTest(omitted=name), self.assertRaises(ValueError):
                history.registry_append_relation(before, history.encoded(value))
        mutations = (
            lambda rows: rows.reverse(),
            lambda rows: rows.append(history.CALLERS[0]),
            lambda rows: rows.append("trillionnium/crates/trnm-worker-agent/src/foreign.rs"),
            lambda rows: rows.__setitem__(0, history.CALLERS[0]),
        )
        for index, mutate in enumerate(mutations):
            value = copy.deepcopy(original)
            mutate(value["caller_extensions"][owner])
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                history.registry_append_relation(before, history.encoded(value))

    def test_registry_changes_outside_the_caller_append_and_numeric_flags_are_refused(self):
        before, raw = registry_values()
        original = history.exact_json(raw)
        variants = []
        value = copy.deepcopy(original)
        value["caller_extensions"]["foreign-owner"] = ["hia/tests/foreign.py"]
        variants.append(value)
        value = copy.deepcopy(original)
        value["extra"] = True
        variants.append(value)
        for field in ("whole_chain_native", "production_activation"):
            for replacement in (True, 0):
                value = copy.deepcopy(original)
                value[field] = replacement
                variants.append(value)
        for index, value in enumerate(variants):
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                history.registry_append_relation(before, history.encoded(value))

    def test_preceding_profile_publishers_and_controls_keep_their_actual_git_bytes(self):
        value = manifest()
        for name, pin in value["preserved_profile_sources"].items():
            raw = (ROOT / name).read_bytes()
            with self.subTest(source=name):
                self.assertEqual(history.identity(raw), pin)
                self.assertEqual(raw, history.blob(ROOT, history.PROFILE_PARENT, name))
        history.profile.validate_manifest((ROOT / history.profile.CONTRACT).read_bytes())


class ActualRelationControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.observed = history.relations(ROOT, baseline())

    def test_complete_actual_worker_delta_and_all_fourteen_callers_are_bound(self):
        row = self.observed
        self.assertEqual(set(row["current_sources"]), set(history.source_names(ROOT)))
        self.assertEqual(len(row["actual_worker_source_delta"]["added"]), 10)
        self.assertEqual(len(row["actual_worker_source_delta"]["changed"]), 3)
        self.assertEqual(row["actual_worker_source_delta"]["retained"],
                         ["trillionnium/crates/trnm-worker-agent/src/main.rs"])
        self.assertEqual(row["registry_relation"]["caller_extensions"], list(history.CALLERS))
        self.assertIs(row["committed_source_verified"], False)
        self.assertIs(row["native_execution_qualified"], False)

    def test_original_profile_relation_and_genuine_c1_remain_separate(self):
        row = self.observed["prior_profile_relation"]
        self.assertEqual(row["transition_identity"], history.profile.CONTRACT_IDENTITY)
        self.assertEqual(row["baseline_root"], str(baseline().resolve()))
        self.assertEqual(row["prior_history_receipt"]["returncode"], 0)
        self.assertEqual(row["prior_history_receipt"]["cwd"], str(baseline().resolve()))
        self.assertIs(row["file_projection_performed"], False)
        self.assertIs(row["native_execution_qualified"], False)

    def test_complete_current_and_baseline_physical_intervals_are_unchanged(self):
        for root, key in ((ROOT, "current"), (baseline(), "baseline")):
            expected = self.observed["interval"][key]
            _, actual = history.profile._capture(root, expected)
            self.assertEqual(actual, expected)


class CommittedRelationControls(unittest.TestCase):
    def test_actual_commit_and_both_source_parent_ancestries_are_bound(self):
        head = history.git(ROOT, "rev-parse", "HEAD").decode().strip()
        view = history.prepare_view(ROOT, head, baseline())
        self.assertEqual(history.verify_view(ROOT, head, baseline(), view), view)
        row = view["source_contract"]
        self.assertEqual(row["expected_head"], head)
        self.assertIs(row["committed_source_verified"], True)
        self.assertIs(row["source_parent_ancestry_verified"], True)
        self.assertIs(row["prior_profile_relation"]["committed_source_verified"], True)

    def test_view_refuses_shape_scope_and_boolean_aliases(self):
        for value in (None, {}, [], {"schema": history.VIEW_SCHEMA}):
            with self.subTest(value=value), self.assertRaises(ValueError):
                history.verify_view(ROOT, "0" * 40, baseline(), value)
        head = history.git(ROOT, "rev-parse", "HEAD").decode().strip()
        view = history.prepare_view(ROOT, head, baseline())
        changed = copy.deepcopy(view)
        changed["source_contract"]["source_parent_ancestry_verified"] = 1
        self.assertEqual(view, changed)
        self.assertNotEqual(history.encoded(view), history.encoded(changed))
        with self.assertRaisesRegex(ValueError, "combined source view"):
            history.verify_view(ROOT, head, baseline(), changed)



class ChildPublicationModeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from hia.platform.worker_proc_children_profile_source_v1 import publish
        cls.publish = publish
        cls.actual = publish.children.verify_existing(ROOT)
        cls.captured = publish.capture(ROOT, cls.actual["sources"])
        cls.rows = publish.portable(cls.captured)

    def test_actual_child_reader_has_the_complete_integer_mode_map(self):
        self.publish.current_source_modes(self.publish.children.__name__, self.actual, self.rows)
        self.assertEqual(set(self.actual["source_modes"]), set(self.actual["sources"]))
        self.assertTrue(all(type(value) is int for value in self.actual["source_modes"].values()))
        self.publish.unchanged(ROOT, self.captured)

    def test_child_mode_missing_extra_boolean_text_and_wrong_values_are_refused(self):
        name = next(iter(self.actual["source_modes"]))
        cases = []
        value = copy.deepcopy(self.actual)
        del value["source_modes"]
        cases.append(value)
        value = copy.deepcopy(self.actual)
        del value["source_modes"][name]
        cases.append(value)
        value = copy.deepcopy(self.actual)
        value["source_modes"]["hia/tests/foreign.py"] = 0o644
        cases.append(value)
        for replacement in (True, False, "0644", 0o600, None, -1, 0o1000):
            value = copy.deepcopy(self.actual)
            if replacement == value["source_modes"][name] and type(replacement) is int:
                replacement = 0o644 if replacement != 0o644 else 0o600
            value["source_modes"][name] = replacement
            cases.append(value)
        for index, value in enumerate(cases):
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                self.publish.current_source_modes(self.publish.children.__name__, value, self.rows)

    def test_old_mode_reader_remains_strict_and_unknown_protocol_is_refused(self):
        with self.assertRaisesRegex(ValueError, "unknown current publication mode protocol"):
            self.publish.core.current_source_modes(self.publish.children.__name__,
                                                   self.actual, self.rows)
        with self.assertRaisesRegex(ValueError, "unknown current publication mode protocol"):
            self.publish.current_source_modes("hia.platform.foreign.publish", self.actual, self.rows)

    def test_actual_child_publication_requires_both_outputs_and_complete_source_readback(self):
        outputs = tuple(self.publish.children.NATIVE + name
                        for name in self.publish.children.OUTPUTS)
        actual = self.publish.current_publication(self.publish.children, ROOT, outputs)
        self.assertEqual(actual["sources"], self.actual["sources"])
        self.assertEqual(actual["outputs"], self.actual["outputs"])
        self.assertEqual(set(actual["captured"]), set(self.actual["sources"]) | set(outputs))
        for wrong in (outputs[:-1], outputs[::-1], outputs + outputs[:1]):
            with self.subTest(outputs=wrong), self.assertRaises(ValueError):
                self.publish.current_publication(self.publish.children, ROOT, wrong)
        self.publish.unchanged(ROOT, actual["captured"])



class CommittedSourceModeControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual = history.relations(ROOT, baseline())

    def test_three_inherited_private_leaves_keep_genuine_c1_modes_and_git_bytes(self):
        modes = history.verify_current_modes(self.actual)
        private = {name for name, mode in modes.items() if mode == "0600"}
        self.assertEqual(private, {
            "hia/platform/mempool_durable_node_v1/publish.py",
            "hia/platform/node_integrated_source_v1/publish.py",
            "hia/platform/node_integrated_source_v2/publish.py",
        })
        self.assertEqual(set(modes), set(self.actual["current_sources"]))
        head = history.git(ROOT, "rev-parse", "HEAD").decode().strip()
        for name in private:
            with self.subTest(source=name):
                current = (ROOT / name).read_bytes()
                self.assertEqual(current, (baseline() / name).read_bytes())
                self.assertEqual(current, history.blob(ROOT, head, name))
                self.assertEqual(self.actual["baseline_sources"][name]["mode"], "0600")
        for name in set(modes) - set(self.actual["baseline_sources"]):
            with self.subTest(new_source=name):
                self.assertEqual(modes[name], "0644")
        for root, key in ((ROOT, "current"), (baseline(), "baseline")):
            unused, physical = history.profile._capture(root, self.actual["interval"][key])
            self.assertEqual(physical, self.actual["interval"][key])

    def test_each_inherited_and_new_source_mode_mutation_is_refused(self):
        for name, row in self.actual["current_sources"].items():
            changed = copy.deepcopy(self.actual)
            changed["current_sources"][name]["mode"] = (
                "0644" if row["mode"] == "0600" else "0600")
            with self.subTest(source=name), self.assertRaises(ValueError):
                history.verify_current_modes(changed)

    def test_missing_mode_roster_and_numeric_or_executable_modes_are_refused(self):
        original = self.actual
        first = next(iter(original["baseline_sources"]))
        changed = copy.deepcopy(original)
        del changed["baseline_sources"][first]
        with self.assertRaises(ValueError):
            history.verify_current_modes(changed)
        changed = copy.deepcopy(original)
        del changed["current_sources"][first]
        with self.assertRaises(ValueError):
            history.verify_current_modes(changed)
        for name in (first, history.MODULE):
            for replacement in (None, True, 384, 420, "600", "644", "0660", "0755", "1600"):
                changed = copy.deepcopy(original)
                changed["current_sources"][name]["mode"] = replacement
                with self.subTest(source=name, mode=replacement), self.assertRaises(ValueError):
                    history.verify_current_modes(changed)
            changed = copy.deepcopy(original)
            del changed["current_sources"][name]["mode"]
            with self.subTest(missing_mode=name), self.assertRaises(ValueError):
                history.verify_current_modes(changed)
        for replacement in (None, True, 384, "600", "0660", "0755"):
            changed = copy.deepcopy(original)
            changed["baseline_sources"][first]["mode"] = replacement
            changed["prior_profile_relation"]["baseline_sources"][first]["mode"] = replacement
            with self.subTest(baseline_mode=replacement), self.assertRaises(ValueError):
                history.verify_current_modes(changed)


if __name__ == "__main__":
    unittest.main()
