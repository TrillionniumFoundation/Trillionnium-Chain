"""Complete-source and retained-method controls for current full Node owners."""
import ast
import copy
from contextlib import contextmanager
from hashlib import sha1, sha256
from io import BytesIO
import os
from pathlib import Path
import subprocess
import tempfile
import tarfile
import unittest
from unittest.mock import patch

from hia.tests import node_history_full_owner_current_reference_v2 as reference

ROOT = Path(__file__).resolve().parents[2]


def documents():
    return {name: (ROOT / name).read_bytes() for name in reference.SOURCES}


@contextmanager
def fixture():
    with tempfile.TemporaryDirectory(prefix="trnm-full-owner-tree-control-") as temporary:
        root = Path(temporary).resolve()
        env = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
        def git(*args, input=None):
            return subprocess.run(["git", "--no-optional-locks", *args], cwd=root,
                                  env=env, input=input, check=True, capture_output=True,
                                  timeout=30).stdout
        git("init", "-q", "--object-format=sha1")
        (root / "trillionnium/crates").mkdir(parents=True)
        (root / "trillionnium/Cargo.lock").write_bytes(b"explicit source-only fixture lock\n")
        (root / "trillionnium/crates/owner.rs").write_bytes(b"fn retained_owner() {}\n")
        for path in (root / "trillionnium/Cargo.lock", root / "trillionnium/crates/owner.rs"):
            path.chmod(0o644)
        git("add", "trillionnium")
        git("-c", "user.name=Source fixture", "-c", "user.email=fixture@example.invalid",
            "commit", "-qm", "Complete source fixture")
        yield root, git


class NodeHistoryFullOwnerCurrentScopeV2(unittest.TestCase):
    def test_all_three_complete_original_method_and_helper_bodies_are_preserved(self):
        source = documents()
        self.assertEqual(set(reference.validate_documents(source)), reference.SOURCES)
        for name in reference.CALLERS:
            old_path, new_path = reference.caller_paths(name)
            old, new = (ast.parse(source[path]) for path in (old_path, new_path))
            old_functions = [node for node in old.body if isinstance(node, ast.FunctionDef)]
            new_functions = [node for node in new.body if isinstance(node, ast.FunctionDef)]
            self.assertEqual([ast.dump(node) for node in old_functions],
                             [ast.dump(node) for node in new_functions])
            old_class = next(node for node in old.body if isinstance(node, ast.ClassDef))
            new_class = next(node for node in new.body if isinstance(node, ast.ClassDef))
            self.assertEqual(len(old_class.body), len(new_class.body))
            for before, after in zip(old_class.body, new_class.body, strict=True):
                self.assertEqual(ast.dump(ast.Module(body=before.body, type_ignores=[])),
                                 ast.dump(ast.Module(body=after.body, type_ignores=[])))


    def test_complete_declared_current_build_inputs_extend_the_original_roster(self):
        original = documents()
        expected = reference.declared_build_inputs(original[reference.INVENTORY])
        self.assertEqual(len(expected), 397)
        self.assertEqual(expected, reference.CURRENT_BUILD_INPUTS)
        old_path = reference.caller_paths("persistent_full_owner")[0]
        tree = ast.parse(original[old_path])
        [binding] = [node.value for node in tree.body if isinstance(node, ast.Assign)
                     and any(isinstance(target, ast.Name) and target.id == "BUILD_INPUTS"
                             for target in node.targets)]
        self.assertEqual(ast.literal_eval(binding), reference.ORIGINAL_BUILD_INPUTS)
        self.assertFalse(set(expected) & set(reference.ORIGINAL_BUILD_INPUTS))
        self.assertFalse(any(name.startswith(("trillionnium/", "config/pon/")) for name in expected))
        for changed in (expected[:-1], (*expected, "unreviewed.py"), expected[::-1]):
            with patch.object(reference, "CURRENT_BUILD_INPUTS", changed):
                with self.assertRaisesRegex(ValueError, "auxiliary input roster differs"):
                    reference.validate_documents(original)

    def test_changed_lifecycle_backends_deadlines_and_assertions_refuse(self):
        original = documents()
        changes = {
            "persistent_full_owner": ((b"timeout=420", b"timeout=421"),
                                      (b"self.assertEqual(live[\"cases\"], [expected])",
                                       b"self.assertTrue(live[\"cases\"])")),
            "reorg_lifecycle_selection": ((b"timeout=90", b"timeout=91"),
                                          (b"self.assertEqual(states, {0, 1, 2})",
                                           b"self.assertTrue(states)")),
            "reorg_lifecycle_live": ((b"timeout=45", b"timeout=46"),
                                     (b'("ok", "wrong", "eof", "timeout")', b'("ok",)')),
        }
        for name, mutations in changes.items():
            current = reference.caller_paths(name)[1]
            for before, after in mutations:
                with self.subTest(name=name, change=before.decode()):
                    self.assertEqual(original[current].count(before), 1)
                    changed = {**original, current: original[current].replace(before, after, 1)}
                    with self.assertRaisesRegex(ValueError, "reviewed relation"):
                        reference.validate_documents(changed)

    def test_changed_historical_callers_and_all_unchanged_owner_inputs_refuse(self):
        original = documents()
        names = set(reference.PINNED) | {reference.caller_paths(name)[0] for name in reference.CALLERS}
        for name in names:
            with self.subTest(path=name), self.assertRaises(ValueError):
                reference.validate_documents({**original, name: original[name] + b"\n"})

    def test_missing_extra_or_nonbyte_source_documents_refuse(self):
        original = documents()
        for name in reference.SOURCES:
            changed = dict(original)
            del changed[name]
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "roster differs"):
                reference.validate_documents(changed)
        with self.assertRaisesRegex(ValueError, "roster differs"):
            reference.validate_documents({**original, "unbound": b""})
        name = reference.caller_paths("persistent_full_owner")[1]
        with self.assertRaisesRegex(ValueError, "complete input bytes"):
            reference.validate_documents({**original, name: original[name].decode()})



    def test_finite_rust_epoch_preserves_complete_candidate_and_committed_source(self):
        self.assertEqual(len(reference.validate_rust_epoch(reference.RUST_EPOCH)["changes"]), 21)
        self.assertEqual(len(reference.RUST_EPOCH["companion_sources"]), 11)
        with fixture() as (root, git):
            parent = git("rev-parse", "HEAD").decode().strip()
            base = git("rev-parse", "HEAD:trillionnium").decode().strip()
            before = reference.tree_roster(root, base)
            retained_lock = (root / "trillionnium/Cargo.lock").read_bytes()
            changes = []
            for name, raw in (("crates/owner.rs", b"fn current_owner() {}\n"),
                              ("crates/current.rs", b"fn current_extension() {}\n")):
                path = root / "trillionnium" / name
                path.write_bytes(raw)
                path.chmod(0o644)
                changes.append({"path": name, "before": before.get(name),
                                "after": {"mode": 0o644, "bytes": len(raw),
                                          "git_blob": sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest(),
                                          "sha256": sha256(raw).hexdigest()}})
            git("add", "trillionnium")
            complete_root = git("write-tree").decode().strip()
            tree = git("rev-parse", complete_root + ":trillionnium").decode().strip()
            git("read-tree", "HEAD")
            epoch = {"schema": "trnm.node-full-owner-current-rust-epoch.v2",
                     "baseline_parent": parent, "baseline_tree": base, "current_tree": tree,
                     "changes": changes, "companion_sources": []}
            status = git("status", "--porcelain=v1")
            candidate = reference.current_snapshot(root, epoch=epoch)
            self.assertEqual((candidate["source_state"], candidate["workspace_tree"]), ("candidate", tree))
            self.assertEqual(len(candidate["files"]), 3)
            self.assertEqual(git("rev-parse", "HEAD").decode().strip(), parent)
            self.assertEqual(git("status", "--porcelain=v1"), status)
            bad = copy.deepcopy(epoch)
            bad["changes"][0]["before"]["git_blob"] = "0" * 40
            with self.assertRaisesRegex(ValueError, "baseline entry differs"):
                reference.current_snapshot(root, epoch=bad)
            missing = copy.deepcopy(epoch)
            missing["changes"].pop()
            with self.assertRaisesRegex(ValueError, "finite Rust tree differs"):
                reference.current_snapshot(root, epoch=missing)
            lock_change = copy.deepcopy(epoch)
            lock_change["changes"][0]["path"] = "Cargo.lock"
            with self.assertRaisesRegex(ValueError, "Rust epoch path"):
                reference.current_snapshot(root, epoch=lock_change)
            extra = root / "trillionnium/unreviewed.rs"
            extra.write_bytes(b"not admitted\n")
            with self.assertRaisesRegex(ValueError, "roster differs"):
                reference.current_snapshot(root, epoch=epoch)
            extra.unlink()
            git("add", "trillionnium")
            git("-c", "user.name=Source fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "Explicit current source fixture")
            committed = reference.current_snapshot(root, epoch=epoch)
            self.assertEqual((committed["source_state"], committed["workspace_tree"]), ("committed", tree))
            self.assertEqual(len(committed["files"]), 3)
            self.assertNotEqual(committed["parent"], parent)
            self.assertEqual((root / "trillionnium/Cargo.lock").read_bytes(), retained_lock)

    def test_policy_archive_requires_complete_head_bytes_modes_and_membership(self):
        with fixture() as (root, git):
            policy = root / "config/pon/first.txt"
            script = root / "config/pon/nested/run.sh"
            script.parent.mkdir(parents=True)
            policy.write_bytes(b"source-only fixture $Format:%H$\n")
            script.write_bytes(b"#!/bin/sh\nexit 0\n")
            policy.chmod(0o644)
            script.chmod(0o755)
            git("add", "config/pon")
            git("-c", "user.name=Source fixture", "-c", "user.email=fixture@example.invalid",
                "commit", "-qm", "Complete policy source fixture")
            parent = git("rev-parse", "HEAD").decode().strip()
            original = git("archive", "--format=tar", parent, "config/pon")
            selected = git("archive", "--worktree-attributes", "--format=tar", parent, "config/pon")
            self.assertEqual(selected, original)
            records = reference.verify_policy_archive(root, parent, selected)
            self.assertEqual(set(records), {"config/pon/first.txt", "config/pon/nested/run.sh"})
            self.assertEqual(records["config/pon/nested/run.sh"]["mode"], 0o755)
            for attributes in (b"config/pon/first.txt export-ignore\n",
                               b"config/pon/first.txt export-subst\n"):
                (root / ".gitattributes").write_bytes(attributes)
                changed = git("archive", "--worktree-attributes", "--format=tar", parent, "config/pon")
                with self.subTest(attributes=attributes), self.assertRaises(ValueError):
                    reference.verify_policy_archive(root, parent, changed)
            output = BytesIO()
            with tarfile.open(fileobj=BytesIO(selected), mode="r:") as before:
                with tarfile.open(fileobj=output, mode="w:") as after:
                    for member in before.getmembers():
                        data = before.extractfile(member).read() if member.isfile() else None
                        if member.name == "config/pon/first.txt":
                            member.mode |= 0o111
                        after.addfile(member, None if data is None else BytesIO(data))
            with self.assertRaisesRegex(ValueError, "bytes or mode differs"):
                reference.verify_policy_archive(root, parent, output.getvalue())
            with self.assertRaisesRegex(ValueError, "deadline"):
                reference.verify_policy_archive(root, parent, selected, deadline=0)

    def test_complete_tree_capture_checks_every_file_byte_mode_and_membership(self):
        mutations = (
            lambda root: (root / "trillionnium/crates/owner.rs").write_bytes(b"changed\n"),
            lambda root: (root / "trillionnium/crates/owner.rs").chmod(0o755),
            lambda root: (root / "trillionnium/crates/owner.rs").unlink(),
            lambda root: (root / "trillionnium/extra.rs").write_bytes(b"not tracked\n"),
        )
        for change in mutations:
            with fixture() as (root, git):
                tree = git("rev-parse", "HEAD:trillionnium").decode().strip()
                roster = reference.tree_roster(root, tree)
                before = reference.capture_tree(root / "trillionnium", roster)
                self.assertEqual(set(before), {"Cargo.lock", "crates/owner.rs"})
                change(root)
                with self.assertRaises(ValueError):
                    reference.capture_tree(root / "trillionnium", roster)

    def test_complete_tree_refuses_symlink_hardlink_and_root_alias(self):
        with fixture() as (root, git):
            tree = git("rev-parse", "HEAD:trillionnium").decode().strip()
            roster = reference.tree_roster(root, tree)
            path = root / "trillionnium/crates/owner.rs"
            saved = root / "saved"
            path.rename(saved)
            path.symlink_to(saved)
            with self.assertRaisesRegex(ValueError, "linked"):
                reference.capture_tree(root / "trillionnium", roster)
            path.unlink()
            os.link(saved, path)
            with self.assertRaisesRegex(ValueError, "linked"):
                reference.capture_tree(root / "trillionnium", roster)
            path.unlink()
            saved.rename(path)
            alias = root / "alias"
            alias.symlink_to(root / "trillionnium", target_is_directory=True)
            with self.assertRaisesRegex(ValueError, "aliased"):
                reference.capture_tree(alias, roster)

    def test_git_replacements_do_not_change_original_tree_or_blob_reads(self):
        with fixture() as (root, git):
            tree = git("rev-parse", "HEAD:trillionnium").decode().strip()
            original = git("rev-parse", "HEAD:trillionnium/crates/owner.rs").decode().strip()
            replaced = git("hash-object", "-w", "--stdin", input=b"replaced source\n").decode().strip()
            git("replace", original, replaced)
            self.assertEqual(git("cat-file", "blob", original), b"replaced source\n")
            self.assertEqual(reference.git(root, "cat-file", "blob", original), b"fn retained_owner() {}\n")
            self.assertEqual(reference.git_environment()["GIT_NO_REPLACE_OBJECTS"], "1")
            roster = reference.tree_roster(root, tree)
            self.assertEqual(reference.capture_tree(root / "trillionnium", roster)["crates/owner.rs"]["git_blob"],
                             original)

    def test_current_snapshot_records_the_complete_actual_tree_without_changing_it(self):
        with fixture() as (root, git):
            before = git("status", "--porcelain=v1")
            first = reference.current_snapshot(root)
            self.assertEqual(first["parent"], git("rev-parse", "HEAD").decode().strip())
            self.assertEqual(first["workspace_tree"], git("rev-parse", "HEAD:trillionnium").decode().strip())
            self.assertEqual(len(first["files"]), 2)
            self.assertEqual(reference.current_snapshot(root), first)
            self.assertEqual(git("status", "--porcelain=v1"), before)


if __name__ == "__main__":
    unittest.main()
