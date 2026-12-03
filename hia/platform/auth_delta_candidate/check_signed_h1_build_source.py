"""Focused controls for source identity on the actual normal signed-h1 build roots."""
from io import BytesIO
import os
from pathlib import Path
import tarfile
import tempfile
import unittest

from .bind_prepared_node import ROSTER
from .build import git
from .prepare_node import BASE
from .run_signed_h1 import SIGNED_SPLICES, call, check_cargo_context, sha, verify_build_source
from .verify_dual_source import ROOTS, expected


class SignedH1BuildSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.frozen = expected(BASE)
        cls.archive = git("archive", BASE, *ROOTS)

    def unit(self, *, candidate=False, stock=b"direct"):
        temp = tempfile.TemporaryDirectory(prefix="trnm-signed-h1-tree-", dir="/tmp")
        self.addCleanup(temp.cleanup)
        tree = Path(temp.name)
        with tarfile.open(fileobj=BytesIO(self.archive), mode="r:") as archive:
            archive.extractall(tree, filter="data")

        def install(names, role):
            changes = {}
            for name in sorted(names):
                path = tree / name
                path.parent.mkdir(parents=True, exist_ok=True)
                raw = role + b":" + name.encode() + b"\n"
                path.write_bytes(raw)
                if name not in self.frozen:
                    path.chmod(0o644)
                changes[name] = sha(raw)
            return changes

        prep = install(map(str, ROSTER), stock) if candidate else {}
        return tree, prep, install(SIGNED_SPLICES, b"signed")

    def check(self, tree, prep, signed, *, candidate=False):
        return verify_build_source(tree, self.frozen, prep, signed, candidate=candidate)

    def test_four_roles_bind_real_frozen_inventory(self):
        original = self.unit()
        direct = self.unit(candidate=True)
        selfhost = self.unit(candidate=True, stock=b"selfhost")
        original_id = self.check(*original)
        self.assertEqual(original_id, self.check(*original))
        direct_id = self.check(*direct, candidate=True)
        self.assertEqual(direct_id, self.check(*direct, candidate=True))  # candidate-default uses this source too
        self.assertEqual(3, len({original_id, direct_id, self.check(*selfhost, candidate=True)}))
        with self.assertRaisesRegex(ValueError, "wrong exact build source splice roster"):
            self.check(*direct)
        with self.assertRaisesRegex(ValueError, "authored build source drift"):
            self.check(direct[0], selfhost[1], direct[2], candidate=True)

    def test_changed_missing_extra_and_linked_frozen_inputs_fail(self):
        tree, prep, signed = self.unit()
        entry = tree / "trillionnium/Cargo.lock"
        raw = entry.read_bytes()
        entry.write_bytes(raw + b"\n")
        with self.assertRaisesRegex(ValueError, "source byte/mode differs"):
            self.check(tree, prep, signed)
        entry.unlink()
        with self.assertRaisesRegex(ValueError, "missing source inventory"):
            self.check(tree, prep, signed)
        entry.write_bytes(raw)
        entry.chmod(0o755)
        with self.assertRaisesRegex(ValueError, "source byte/mode differs"):
            self.check(tree, prep, signed)
        entry.chmod(0o644)
        other = self.unit()[0] / "trillionnium/Cargo.lock"
        entry.unlink()
        os.link(other, entry)
        with self.assertRaisesRegex(ValueError, "linked or nonregular"):
            self.check(tree, prep, signed)

    def test_cargo_configuration_and_wrong_splices_fail(self):
        tree, prep, signed = self.unit()
        for parent, diagnostic in ((tree, "unexpected build source root entries"),
                                   (tree / "trillionnium", "unexpected, linked or nonregular source entry")):
            with self.subTest(parent=parent.name):
                directory = parent / ".cargo"
                directory.mkdir()
                path = directory / "config.toml"
                path.write_text("[build]\njobs = 1\n")
                with self.assertRaisesRegex(ValueError, diagnostic):
                    self.check(tree, prep, signed)
                path.unlink()
                directory.rmdir()
        signed_path = min(signed)
        with self.assertRaisesRegex(ValueError, "wrong exact build source splice roster"):
            self.check(tree, prep, {**signed, "trillionnium/Cargo.lock": "wrong"})
        (tree / signed_path).write_bytes(b"changed signed source")
        with self.assertRaisesRegex(ValueError, "authored build source drift"):
            self.check(tree, prep, signed)


    def test_cargo_uses_only_verified_workdir_and_cache(self):
        with tempfile.TemporaryDirectory(prefix="trnm-auth-cargo-scope-", dir="/tmp") as tmp:
            root = Path(tmp)
            cwd, sibling, home = (root / p for p in ("profile", "release", "cache"))
            for path in (cwd, sibling, home):
                path.mkdir()
            stale = sibling / ".cargo"
            stale.mkdir()
            (stale / "config.toml").write_text('[build]\ninvalid = true\n')
            env = {"CARGO_HOME": str(home)}
            check_cargo_context(cwd, env)
            out = call(["pwd"], cwd=cwd, env=env, timeout=10).stdout
            self.assertEqual(Path(out.decode().strip()), cwd)
            for where, name in ((home, "config"), (root / ".cargo", "config.toml"),
                                (cwd / ".cargo", "config.toml")):
                where.mkdir(exist_ok=True)
                conf = where / name
                conf.symlink_to(root / "absent")
                with self.assertRaisesRegex(ValueError, "ambient Cargo configuration"):
                    check_cargo_context(cwd, env)
                conf.unlink()
            for key in ("RUSTFLAGS", "RUSTC_WRAPPER", "CARGO_BUILD_RUSTC",
                        "CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_LINKER", "CARGO_PROFILE_DEV_OPT_LEVEL"):
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "unqualified Cargo override"):
                    check_cargo_context(cwd, {**env, key: "nonempty"})
            check_cargo_context(cwd, {**env, "CARGO_PROFILE_DEV_DEBUG": "0"})


if __name__ == "__main__":
    unittest.main()
