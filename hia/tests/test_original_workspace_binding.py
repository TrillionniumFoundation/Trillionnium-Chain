"""Source-boundary regressions for the reviewed original Rust workspace.

These execute real Git checks and the original test-only fixture preparation.
They do not compile or qualify an original/native component; its existing
complete differential remains mandatory after a workspace pin changes.
"""
from __future__ import annotations

from contextlib import ExitStack
from hashlib import sha256
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from hia.tests import current_cell_reference as current_cell
from hia.tests import cell_host_research_frame_held_link as chb1
from hia.tests import test_da_cell_adoption_transition as adoption
from hia.tests import test_da_cell_resident_task_usage as residency
from hia.tests import test_da_cell_sealed_member_copy as sealed
from hia.tests import test_da_cell_selected_cold_guard as cold
from hia.tests import test_m15_protected_owner_binding as m15
from hia.tests import test_cell_model_artifact as model


ROOT = Path(__file__).resolve().parents[2]
PRE_INGRESS_TREE = "07aa0e024e9133f8ea152e0d868e5995ba3a8660"
REVIEWED_TREE = current_cell.CURRENT_RUST_TREE
PREPARERS = (
    (adoption, adoption.prepare),
    (chb1, chb1.prepare),
    (residency, residency.overlay),
    (sealed, sealed.prepare),
    (cold, cold.overlay),
)


def git(root, *arguments, data=None):
    return subprocess.run(
        ["git", "-C", str(root), *arguments], input=data,
        capture_output=True, check=True, timeout=45,
    ).stdout


class OriginalWorkspaceBindingTests(unittest.TestCase):
    def isolated_source(self, directory):
        source = directory / "source"
        source.mkdir()
        git(source, "init", "--quiet")
        # A local clone of a promisor checkout may try to materialize unrelated
        # archived blobs. Share its already available objects read-only, then
        # create an isolated real commit containing exactly the reviewed Rust
        # tree. No native code, hooks, compiler or network is used.
        objects = Path(git(ROOT, "rev-parse", "--git-path", "objects").decode().strip())
        if not objects.is_absolute():
            objects = ROOT / objects
        (source / ".git/objects/info/alternates").write_text(str(objects.resolve(strict=True)) + "\n")
        git(source, "read-tree", "--prefix=trillionnium/", REVIEWED_TREE)
        tree = git(source, "write-tree").strip().decode()
        commit = git(
            source, "-c", "user.name=HIA source binding regression",
            "-c", "user.email=hia-source-binding@example.invalid",
            "commit-tree", tree, "-m", "Isolated reviewed Rust source fixture",
        ).strip().decode()
        git(source, "update-ref", "HEAD", commit)
        git(source, "checkout", "--quiet", "HEAD", "--", "trillionnium")
        self.assertEqual(git(source, "rev-parse", "HEAD:trillionnium").strip().decode(), REVIEWED_TREE)
        return source

    def assert_preparers_refuse_without_output(self, source):
        for module, prepare in PREPARERS:
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory(
                prefix="trnm-refused-original-",
            ) as temporary, patch.object(module, "ROOT", source):
                destination = Path(temporary)
                with self.assertRaises(ValueError):
                    prepare(destination)
                self.assertEqual(list(destination.iterdir()), [])

    def test_current_exact_tree_prepares_all_five_original_fixture_families(self):
        self.assertEqual(git(ROOT, "rev-parse", "HEAD:trillionnium").strip().decode(), REVIEWED_TREE)
        for module, prepare in PREPARERS:
            with self.subTest(module=module.__name__), tempfile.TemporaryDirectory(
                prefix="trnm-current-original-",
            ) as temporary:
                destination = Path(temporary)
                prepared = prepare(destination)
                self.assertTrue(prepared)
                self.assertEqual(
                    (destination / "trillionnium/Cargo.lock").read_bytes(),
                    (ROOT / "trillionnium/Cargo.lock").read_bytes(),
                )
                # The reviewed integration's new optional ingress owner must
                # remain present; qualification must not silently stage old Rust.
                owner = "trillionnium/crates/trnm-pon-node/src/ingress/hia_classical_auth.rs"
                self.assertEqual((destination / owner).read_bytes(), (ROOT / owner).read_bytes())

    def test_old_pin_reproduces_the_refusal_before_fixture_output(self):
        for old_pin in (PRE_INGRESS_TREE,current_cell.HISTORICAL_RUST_TREE):
            for module,prepare in PREPARERS:
                with self.subTest(module=module.__name__,old_pin=old_pin), tempfile.TemporaryDirectory(
                    prefix="trnm-old-original-pin-",
                ) as temporary, patch.object(module,"RUST_TREE",old_pin):
                    destination=Path(temporary)
                    with self.assertRaisesRegex(ValueError,"workspace"):
                        prepare(destination)
                    self.assertEqual(list(destination.iterdir()),[])

    def test_unstaged_and_staged_original_source_changes_are_refused(self):
        with tempfile.TemporaryDirectory(prefix="trnm-original-source-change-") as temporary:
            source = self.isolated_source(Path(temporary))
            lock = source / "trillionnium/Cargo.lock"
            lock.write_bytes(lock.read_bytes() + b"\n# unqualified source change\n")
            self.assert_preparers_refuse_without_output(source)
            git(source, "add", "--", "trillionnium/Cargo.lock")
            self.assert_preparers_refuse_without_output(source)

    def test_different_clean_committed_workspace_is_refused(self):
        with tempfile.TemporaryDirectory(prefix="trnm-original-head-change-") as temporary:
            source = self.isolated_source(Path(temporary))
            lock = source / "trillionnium/Cargo.lock"
            lock.write_bytes(lock.read_bytes() + b"\n# different committed source\n")
            git(source, "add", "--", "trillionnium/Cargo.lock")
            tree = git(source, "write-tree").strip().decode()
            commit = git(
                source, "-c", "user.name=HIA source binding regression",
                "-c", "user.email=hia-source-binding@example.invalid",
                "commit-tree", tree, "-p", "HEAD", "-m", "Isolated source refusal fixture",
            ).strip().decode()
            git(source, "update-ref", "HEAD", commit)
            git(source, "diff", "--quiet", "HEAD", "--", "trillionnium")
            self.assertNotEqual(git(source, "rev-parse", "HEAD:trillionnium").strip().decode(), REVIEWED_TREE)
            self.assert_preparers_refuse_without_output(source)

    def test_original_m15_bodies_and_model_manifest_remain_independently_pinned(self):
        self.assertEqual(set(m15.checked_original()), set(m15.PINS))
        for name, expected in model.PINS.items():
            with self.subTest(path=name):
                self.assertEqual(sha256((ROOT / "trillionnium" / name).read_bytes()).hexdigest(), expected)
        manifest = tomllib.loads((ROOT / "trillionnium/crates/trnm-pon-node/Cargo.toml").read_text())
        self.assertEqual(manifest["features"]["default"], [])
        self.assertEqual(manifest["features"]["hia-classical-auth-native"], [])
        with tempfile.TemporaryDirectory(prefix="trnm-m15-original-change-") as temporary:
            source = self.isolated_source(Path(temporary))
            base = source / "trillionnium"
            bodies = base / "crates/trnm-pon-node/src/release_owner"
            with ExitStack() as stack:
                for name, value in (("ROOT", source), ("BASE", base), ("SRC", bodies)):
                    stack.enter_context(patch.object(m15, name, value))
                self.assertEqual(set(m15.checked_original()), set(m15.PINS))
                for name in m15.PINS:
                    path = bodies / name
                    original = path.read_bytes()
                    try:
                        path.write_bytes(original + b"\n// unqualified binding change\n")
                        with self.subTest(path=name), self.assertRaisesRegex(ValueError, "binding source changed"):
                            m15.checked_original()
                    finally:
                        path.write_bytes(original)
                lock = base / "Cargo.lock"
                lock.write_bytes(lock.read_bytes() + b"\n# unqualified lock change\n")
                with self.assertRaisesRegex(ValueError, "tree or lock changed"):
                    m15.checked_original()


if __name__ == "__main__":
    unittest.main()
