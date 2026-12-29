"""Separate precommit data controls from committed current-publication controls."""
from __future__ import annotations
import ast
import copy
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.worker_proc_children_profile_v1 import coexist as c
from hia.platform.worker_proc_children_profile_v1 import qualify as q
from hia.platform.worker_proc_children_consumer_v1 import qualify as original

class ProfileDataControls(unittest.TestCase):
    def test_exact_downstream_source_scope(self):
        expected = {
            "hia/platform/worker_proc_children_profile_v1/__init__.py",
            "hia/platform/worker_proc_children_profile_v1/coexist.py",
            "hia/platform/worker_proc_children_profile_v1/qualify.py",
            "hia/platform/worker_proc_children_profile_v1/CONTRACT.md",
            "hia/tests/test_worker_proc_children_profile.py",
            ".github/workflows/hia-worker-proc-children-profile-v1.yml",
        }
        self.assertEqual(set(c.OWN), expected)
        self.assertEqual(len(c.OWN), 6)
        self.assertFalse(set(c.OWN) & set(c.retained.OUTPUTS))
        self.assertEqual(c.WORKER_HEAD, "92bb1ffc7bae2567ec53fc2da89fb618e920a473")
        self.assertEqual(c.WORKER_TREE, "e80f77025317dffda2c9063089aa94f8569b5d76")

    def test_complete_typed_map_refuses_bool_modes_and_missing_rows(self):
        source = {"hia/example.py": {"bytes": 3, "sha256": "a" * 64}}
        modes = {"hia/example.py": 0o644}
        self.assertEqual(c.exact_map(source, modes),
                         {"hia/example.py": {"bytes": 3, "sha256": "a" * 64, "mode": 0o644}})
        for candidate in ({}, {"hia/example.py": True}, {"hia/example.py": -1},
                          {"hia/example.py": 0o1000}, {**modes, "hia/extra.py": 0o644}):
            with self.subTest(modes=candidate), self.assertRaises(ValueError):
                c.exact_map(source, candidate)
        for key, value in (("bytes", True), ("bytes", -1), ("sha256", "g" * 64),
                           ("extra", "unexpected")):
            changed = copy.deepcopy(source)
            changed["hia/example.py"][key] = value
            with self.assertRaises(ValueError):
                c.exact_map(changed, modes)

    def test_overlap_must_be_the_same_typed_identity(self):
        row = {"bytes": 1, "sha256": "0" * 64, "mode": 0o644}
        result = {"hia/a.py": copy.deepcopy(row)}
        c.merge_rows(result, {"hia/a.py": row})
        for key, value in (("bytes", True), ("sha256", "1" * 64), ("mode", 0o600)):
            changed = dict(row, **{key: value})
            with self.assertRaises(ValueError):
                c.merge_rows(copy.deepcopy(result), {"hia/a.py": changed})
        self.assertEqual(result, {"hia/a.py": row})

    def test_reader_scope_cannot_claim_execution_or_retirement(self):
        self.assertEqual(c.SCOPE, {
            "current_profile_children_sources_verified": True,
            "retained_worker_machine_archives_verified": True,
            "historical_worker_verifier_executed_in_genuine_worktree": True,
            "native_emission_repeated_by_this_reader": False,
            "ordinary_worker_execution_qualified": False,
            "physical_arm64_qualified": False,
            "whole_chain_native": False,
            "production_activation": False,
        })

    def test_actual_original_qualifier_bytes_and_helpers_retained(self):
        path = "hia/platform/worker_proc_children_consumer_v1/qualify.py"
        self.assertEqual((c.ROOT / path).read_bytes(), c.git(c.ROOT, "show", c.WORKER_HEAD + ":" + path))
        for name in ("environment", "command_runner", "compiler_inputs", "anyhow_inputs",
                     "ordinary_binary", "loader_controls", "profile_refusals",
                     "extended_profiles", "unittest_complete"):
            self.assertIs(getattr(q, name), getattr(original, name), name)

    def test_original_command_timeouts_and_test_counts_are_retained(self):
        old = ast.parse(Path(original.__file__).read_bytes())
        new = ast.parse(Path(q.__file__).read_bytes())
        def run(tree):
            return next(node for node in tree.body
                        if isinstance(node, ast.FunctionDef) and node.name == "run")
        def timeouts(node):
            rows = {}
            for call in ast.walk(node):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                        and call.func.id == "command" and call.args
                        and isinstance(call.args[0], ast.Constant)):
                    continue
                rows[call.args[0].value] = [ast.dump(value, include_attributes=False)
                                           for value in call.keywords if value.arg == "timeout"]
            return rows
        before = timeouts(run(old))
        after = timeouts(run(new))
        self.assertEqual(set(after) - set(before), {"profile-source-controls"})
        self.assertEqual({name: after[name] for name in before}, before)
        def counts(node):
            return {call.args[1].value: ast.dump(call.args[2], include_attributes=False)
                    for call in ast.walk(node)
                    if isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
                    and call.func.id == "unittest_complete"}
        before = counts(run(old))
        after = counts(run(new))
        self.assertEqual({name: after[name] for name in before}, before)
        self.assertEqual(set(after) - set(before), {"profile-source-controls"})
        self.assertEqual(q.PROFILE_CONTROL_COUNT, 17)

    def test_current_worktree_cannot_impersonate_historical_worker(self):
        with self.assertRaisesRegex(ValueError, "genuine qualified W"):
            c.historical_snapshot(c.ROOT)
        with patch.dict(os.environ, {"GIT_DIR": "/no-such-redirected-git",
                                     "GIT_WORK_TREE": "/no-such-redirected-tree",
                                     "GIT_INDEX_FILE": "/no-such-redirected-index"}):
            self.assertEqual(c.git(c.ROOT, "rev-parse", "--show-toplevel").decode().strip(), str(c.ROOT))

    def test_symlink_root_is_rejected_before_any_source_execution(self):
        with tempfile.TemporaryDirectory(prefix="trnm-profile-children-root-") as temporary:
            parent = Path(temporary)
            real = parent / "real"
            real.mkdir()
            alias = parent / "alias"
            alias.symlink_to(real, target_is_directory=True)
            self.assertEqual(c.canonical(real), real)
            with self.assertRaises(ValueError):
                c.canonical(alias)

    def test_in_place_change_and_restore_keeps_a_detectable_physical_state(self):
        with tempfile.TemporaryDirectory(prefix="trnm-profile-physical-") as temporary:
            root = Path(temporary)
            path = root / "source.txt"
            original_bytes = b"held original source\n"
            path.write_bytes(original_bytes)
            path.chmod(0o644)
            before = c.physical_rows(root, ("source.txt",))
            old_mtime = path.stat().st_mtime_ns
            path.read_bytes()
            self.assertEqual(c.physical_rows(root, ("source.txt",)), before)
            path.write_bytes(b"temporary altered source\n")
            path.write_bytes(original_bytes)
            os.utime(path, ns=(path.stat().st_atime_ns, old_mtime))
            after = c.physical_rows(root, ("source.txt",))
            for key in ("bytes", "sha256", "mode"):
                self.assertEqual(before["source.txt"][key], after["source.txt"][key])
            self.assertNotEqual(before["source.txt"]["state"], after["source.txt"]["state"])
            self.assertNotEqual(before, after)

    def test_untracked_file_is_refused_with_real_w_objects_before_historical_execution(self):
        # This is a refusal fixture, not a historical source view or a native run.
        # Real W objects/index are retained; absent sources are marked sparse.
        with tempfile.TemporaryDirectory(prefix="trnm-profile-git-refusal-") as temporary:
            root = Path(temporary)
            def command(*args, data=None):
                result = subprocess.run(
                    ["git", "--no-replace-objects", "--no-lazy-fetch", *args],
                    cwd=root, env=c.git_environment(), input=data, capture_output=True, timeout=120)
                self.assertEqual(result.returncode, 0, result.stderr.decode(errors="replace"))
                return result.stdout
            command("init", "--quiet")
            common = Path(c.git(c.ROOT, "rev-parse", "--git-common-dir").decode().strip())
            if not common.is_absolute():
                common = c.ROOT / common
            objects = (common / "objects").resolve(strict=True)
            (root / ".git/objects/info/alternates").write_text(str(objects) + "\n")
            command("symbolic-ref", "HEAD", "refs/heads/refusal-fixture")
            command("update-ref", "refs/heads/refusal-fixture", c.WORKER_HEAD)
            command("read-tree", c.WORKER_HEAD)
            paths = command("ls-files", "-z")
            command("update-index", "--skip-worktree", "-z", "--stdin", data=paths)
            self.assertEqual(command("status", "--porcelain=v1", "-z", "--untracked-files=all"), b"")
            (root / "untracked-caller-proof.py").write_text("# explicit untracked refusal\n")
            self.assertEqual(command("diff", "--name-only", "HEAD", "--"), b"")
            with self.assertRaisesRegex(ValueError, "tracked and untracked"):
                c.historical_snapshot(root)


class ProfileCurrentControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        required = ("TRNM_WORKER_CHILDREN_PROFILE_HEAD",
                    "TRNM_WORKER_CHILDREN_PROFILE_BASELINE_ROOT",
                    "TRNM_WORKER_CHILDREN_PROFILE_WORKER_ROOT")
        if any(not os.environ.get(name) for name in required):
            raise ValueError("committed current head, genuine C1 and genuine W must be supplied")
        cls.head = os.environ[required[0]]
        cls.baseline_root = Path(os.environ[required[1]])
        cls.worker_root = Path(os.environ[required[2]])
        cls.value = c.verify_existing(c.ROOT, cls.head, cls.baseline_root, cls.worker_root)
        cls.source_output_names = set(cls.value["sources"]) | set(cls.value["outputs"])
        cls.captured = c.upstream.capture(c.ROOT, cls.source_output_names)
        cls.worker_snapshot = c.historical_snapshot(cls.worker_root)

    def carrier(self, group):
        manifest, archive, _ = c.retained.output_names(group)
        return ((c.ROOT / manifest).read_bytes(), (c.ROOT / archive).read_bytes(),
                (self.worker_root / archive).read_bytes())

    def test_complete_committed_worker_and_child_publication(self):
        self.assertEqual(self.value["status"], "PASS_CURRENT_PROFILE_CHILDREN_FIVE_CARRIERS")
        self.assertEqual(self.value["head"], self.head)
        self.assertEqual(self.value["file_count"], 58)
        self.assertEqual(len(self.value["outputs"]), 58)
        self.assertEqual(self.value["native_archive_count"], 19)
        self.assertEqual(self.value["coexisting_native_archive_count"], 5)
        self.assertIs(self.value["coexisting_files_are_subset_of_worker_fifty_six"], True)
        self.assertTrue(set(c.OWN) <= set(self.value["sources"]))
        self.assertEqual(self.value["scope"], c.SCOPE)

    def test_all_five_complete_archives_and_members_match_true_w(self):
        for group in c.retained.GROUPS:
            with self.subTest(group=group[0]):
                observed = c.group_machine(group, *self.carrier(group))
                expected = self.value["groups"][group[0]]
                for key, value in observed.items():
                    self.assertEqual(expected[key], value)
                self.assertEqual(tuple(observed["members"]), group[8])
                self.assertEqual(observed["public_symbols"], list(group[9]))

    def test_each_actual_archive_change_is_refused(self):
        for group in c.retained.GROUPS:
            manifest, archive, baseline = self.carrier(group)
            changed = bytes([ord("0") if archive[0] != ord("0") else ord("1")]) + archive[1:]
            for raw in (changed, archive[:-1], archive + b"\n"):
                with self.subTest(group=group[0],extent=len(raw)), self.assertRaises(ValueError):
                    c.group_machine(group, manifest, raw, baseline)

    def test_actual_envelope_schema_scope_and_epoch_are_strict(self):
        for group in c.retained.GROUPS:
            raw, archive, baseline = self.carrier(group)
            original_value = c.upstream.canonical_json(raw)
            changes = []
            old_schema = copy.deepcopy(original_value)
            old_schema["schema"] = group[3]
            changes.append(old_schema)
            wrong_scope = copy.deepcopy(original_value)
            wrong_scope["scope"]["whole_chain_native"] = True
            changes.append(wrong_scope)
            wrong_epoch = copy.deepcopy(original_value)
            wrong_epoch["source_transition"]["sha256"] = "0" * 64
            changes.append(wrong_epoch)
            bool_identity = copy.deepcopy(original_value)
            bool_identity["source_transition"]["bytes"] = True
            changes.append(bool_identity)
            for changed in changes:
                with self.subTest(group=group[0],schema=changed["schema"]), self.assertRaises(ValueError):
                    c.group_machine(group, c.encoded(changed), archive, baseline)

    def test_original_reader_really_uses_the_fixed_worker_checkout(self):
        snapshot = self.worker_snapshot
        self.assertEqual(snapshot["head"], c.WORKER_HEAD)
        self.assertEqual(snapshot["tree"], c.WORKER_TREE)
        self.assertEqual(snapshot["root"], str(self.worker_root))
        command = snapshot["original_reader_command"]
        self.assertEqual(command["cwd"], str(self.worker_root))
        self.assertIn("-I", command["argv"])
        self.assertEqual(command["returncode"], 0)
        self.assertEqual(set(snapshot["verification"]["groups"]),
                         {group[0] for group in c.retained.GROUPS})
        c.verify_historical_interval(snapshot)

    def test_actual_complete_source_union_refuses_overlap_drift(self):
        rows = c.exact_map(self.value["sources"], self.value["source_modes"])
        name = next(iter(rows))
        for key, replacement in (("bytes", rows[name]["bytes"] + 1),
                                 ("sha256", "0" * 64),
                                 ("mode", rows[name]["mode"] ^ 0o100)):
            changed = dict(rows[name], **{key: replacement})
            with self.subTest(field=key), self.assertRaises(ValueError):
                c.merge_rows(copy.deepcopy(rows), {name: changed})

    def test_full_source_output_and_historical_intervals_unchanged(self):
        c.upstream.unchanged(c.ROOT, self.captured)
        c.upstream.committed_files(c.ROOT, self.head, self.captured)
        c.verify_historical_interval(self.worker_snapshot)
        self.assertEqual(c.git(c.ROOT, "rev-parse", "HEAD").decode().strip(), self.head)


if __name__ == "__main__":
    unittest.main(verbosity=2)
