"""Refuse altered ordinary-Worker publications without mocking a successful emission."""
from contextlib import contextmanager
import ast
import inspect
import os
from pathlib import Path
import re
import struct
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_proc_children_consumer_v1 import publish as p
from hia.platform.worker_proc_children_consumer_v1 import qualify as q


class OrdinaryProcPublication(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = p.verify_existing()
        cls.names = (*p.SOURCES, *(p.NATIVE + name for name in p.OUTPUTS))
        cls.files = {name: p.read_file(p.ROOT / name) for name in cls.names}
        cls.modes = {name: (p.ROOT / name).stat().st_mode & 0o7777 for name in cls.names}
        cls.archive = bytes.fromhex(cls.files[p.NATIVE + p.HEX].decode())

    @classmethod
    def tearDownClass(cls):
        if p.verify_existing() != cls.before:
            raise AssertionError("publication tests changed the actual source or native artifact")

    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(prefix="trnm-proc-publication-") as temporary:
            root = Path(temporary)
            for name, raw in self.files.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw); path.chmod(self.modes[name])
            yield root

    def test_actual_publication_has_the_complete_machine_archive_and_sources(self):
        self.assertEqual(len(p.SOURCES), 37)
        self.assertEqual(tuple(self.before["sources"]), p.SOURCES)
        self.assertEqual(p.inspect_archive(self.archive), self.before["native"])
        self.assertEqual(p.identity(self.archive), p.ARCHIVE)
        self.assertEqual(self.before["native"]["text"], {
            "bytes": 54168, "sha256": "5c518828ddb7bc0a7d257e22ab84f2082795899868242980c6b3ce4c6c050f6a"})
        self.assertEqual(p.manifest_bytes(self.before["sources"], self.archive), self.files[p.NATIVE + p.MANIFEST])
        with self.fixture() as root:
            self.assertEqual(p.verify_existing(root), self.before)

    def test_original_scan_retry_deadline_and_pidfd_ownership_are_byte_bound(self):
        raw = self.files[p.CALLER]
        self.assertEqual(p.caller_contract(raw), {
            "original_child_scan_sha256": p.CHILD_SCAN_SHA256,
            "original_ownership_sha256": p.OWNERSHIP_SHA256})
        changes = (
            (b"children.extend(super::super::native_proc_children::parse(&bytes)?);", b"children.clear();"),
            (b"changed_tasks = true;", b"changed_tasks = false;"),
            (b"let (children, changed_tasks) = child_ids(deadline)?;", b"let (children, changed_tasks) = child_ids(Instant::now())?;"),
            (b"error.downcast_ref::<std::num::ParseIntError>().is_some()", b"false"),
            (b"identity(before.pid)? == Some(before)", b"true"),
        )
        for old, new in changes:
            self.assertEqual(raw.count(old), 1)
            with self.subTest(mutation=old), self.assertRaises(ValueError):
                p.caller_contract(raw.replace(old, new))


    def test_loader_roster_refuses_missing_extra_reordered_and_nonliteral_inputs(self):
        raw = self.files[p.LOADER]
        self.assertEqual(p.loader_sources(raw), p.SOURCES)
        first, second = (('"' + name + '",').encode() for name in p.SOURCES[:2])
        bad = [raw.replace(first, b"", 1), raw.replace(first, first + b"\n" + first, 1),
               raw.replace(first, b'"unreviewed/input.rs",', 1),
               raw.replace(first, b'concat!("unreviewed", "/input.rs"),', 1),
               raw.replace(first, b'"../outside.rs",', 1),
               raw.replace(first, b"@FIRST@", 1).replace(second, first, 1).replace(b"@FIRST@", second, 1),
               raw + b'\nconst SOURCES: &[&str] = &["duplicate"];\n']
        for index, changed in enumerate(bad):
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                p.loader_sources(changed)

    def test_every_bound_source_byte_change_is_refused(self):
        for name in p.SOURCES:
            with self.subTest(source=name), self.fixture() as root:
                path = root / name; path.write_bytes(path.read_bytes() + b"\n")
                with self.assertRaises(ValueError):
                    p.verify_existing(root)

    def test_manifest_and_hex_require_the_exact_canonical_encoding(self):
        manifest = self.files[p.NATIVE + p.MANIFEST]
        rows = manifest.splitlines(keepends=True)
        manifests = [manifest.replace(b"\n", b"\r\n"), manifest[:-1], manifest + b"\n",
                     b"unknown\n" + b"".join(rows[1:]), b"".join(rows[:3] + rows[3:][::-1]),
                     b"".join(rows[:3] + [rows[3]] + rows[3:]),
                     manifest.replace(b"archive 55030 ", b"archive 055030 ", 1),
                     manifest.replace(p.COMPILER["sha256"].encode(), b"0" * 64, 1)]
        for index, changed in enumerate(manifests):
            with self.subTest(manifest=index), self.fixture() as root:
                (root / p.NATIVE / p.MANIFEST).write_bytes(changed)
                with self.assertRaises(ValueError):
                    p.verify_existing(root)
        original = self.files[p.NATIVE + p.HEX]
        for changed in (original.upper(), original + b"\n", original[:-1], b" " + original[1:]):
            with self.subTest(hex_prefix=changed[:12]), self.fixture() as root:
                (root / p.NATIVE / p.HEX).write_bytes(changed)
                with self.assertRaises(ValueError):
                    p.verify_existing(root)

    def test_archive_and_manifest_cannot_bless_a_self_consistent_replacement(self):
        changed = bytearray(self.archive); changed[-1] ^= 1
        with self.assertRaises(ValueError):
            p.inspect_archive(changed)
        with self.fixture() as root:
            (root / p.NATIVE / p.HEX).write_bytes(changed.hex().encode())
            manifest = root / p.NATIVE / p.MANIFEST
            raw = manifest.read_bytes().replace(p.ARCHIVE["sha256"].encode(), p.identity(changed)["sha256"].encode(), 1)
            manifest.write_bytes(raw)
            with self.assertRaises(ValueError):
                p.verify_existing(root)

    def test_single_regular_sources_and_git_file_modes_are_required(self):
        for mutation in ("symlink", "hardlink", "private-mode"):
            with self.subTest(mutation=mutation), self.fixture() as root:
                path = root / (p.PREFIX + "qualify.py")
                if mutation == "symlink":
                    moved = root / "moved"; path.rename(moved); path.symlink_to(moved)
                elif mutation == "hardlink":
                    os.link(path, root / "alias")
                else:
                    path.chmod(0o600)
                with self.assertRaises(ValueError):
                    p.verify_existing(root)
        with self.fixture() as root, self.assertRaises(ValueError):
            p.read_file(root / p.CALLER, 1)

    def test_installation_preserves_baselines_on_refusal_and_partial_failure(self):
        files = {p.NATIVE + name: self.files[p.NATIVE + name] for name in p.OUTPUTS}
        with self.fixture() as root:
            baseline = {name: ("previous " + name).encode() for name in files}
            for name, raw in baseline.items():
                (root / name).write_bytes(raw)
            p.install_files(root, files, baseline)
            self.assertEqual(p.previous_files(root, files), files)
            for name, raw in baseline.items():
                (root / name).write_bytes(raw)
            replace = os.replace; failed = []
            last = root / (p.NATIVE + p.HEX)
            def fail_second(source, destination):
                if Path(destination) == last and not failed:
                    failed.append(True)
                    raise OSError("owned installation fault control")
                return replace(source, destination)
            with mock.patch.object(p.os, "replace", side_effect=fail_second), self.assertRaises(OSError):
                p.install_files(root, files, baseline)
            self.assertEqual(failed, [True])
            self.assertEqual(p.previous_files(root, files), baseline)
            self.assertEqual(list((root / p.NATIVE).glob(".worker-proc-*")), [])
            first = next(iter(files)); (root / first).write_bytes(b"concurrent owner")
            with self.assertRaises(ValueError):
                p.install_files(root, files, baseline)
            self.assertEqual((root / first).read_bytes(), b"concurrent owner")
            self.assertEqual((root / p.NATIVE / p.HEX).read_bytes(), baseline[p.NATIVE + p.HEX])

    def test_independent_archive_and_elf_structure_refuse_corruption(self):
        self.assertEqual(len(p.archive_member(self.archive)), 54776)
        index = bytearray(self.archive); index[72:76] = bytes(4)
        names = self.archive.replace((p.native.MEMBER + "/\n").encode(), b"x" + (p.native.MEMBER + "/\n").encode()[1:], 1)
        for raw in (b"invalid", self.archive[:-1], index, names):
            with self.subTest(size=len(raw)), self.assertRaises(ValueError):
                p.archive_member(raw)
        obj = p.archive_member(self.archive)
        target = bytearray(obj); struct.pack_into("<H", target, 18, 183)
        renamed = obj.replace(p.native.SYMBOL.encode(), b"x" + p.native.SYMBOL.encode()[1:], 1)
        for raw in (target, renamed, obj[:63]):
            with self.subTest(elf_size=len(raw)), self.assertRaises(ValueError):
                p.native.elf_object(raw, p.native.SYMBOL)

    def test_worker_cargo_aliases_require_the_exact_complementary_pair(self):
        with tempfile.TemporaryDirectory(prefix="trnm-worker-cargo-alias-") as temporary:
            target = Path(temporary)
            cli = target / "debug/trnm-worker-agent"
            hashed = target / "debug/deps/trnm_worker_agent-0123456789abcdef"
            cli.parent.mkdir(); hashed.parent.mkdir()
            cli.write_bytes(b"owned alias identity fixture"); cli.chmod(0o755); os.link(cli, hashed)
            self.assertEqual(q.cargo_identity(cli, target)["cargo_hardlink_peer"], str(hashed))
            self.assertEqual(q.cargo_identity(hashed, target)["cargo_hardlink_peer"], str(cli))
            with self.assertRaises(ValueError):
                p.read_file(cli)
            unknown = cli.parent / "unknown"; cli.rename(unknown)
            for name in (unknown, hashed):
                with self.subTest(cli_alias=str(name)), self.assertRaises((ValueError, OSError)):
                    q.cargo_identity(name, target)
            unknown.rename(cli)
            third = target / "third"; os.link(cli, third)
            with self.assertRaises(ValueError):
                q.cargo_identity(cli, target)
            third.unlink()
            folder = target / "debug/build/trnm-worker-agent-0123456789abcdef"; folder.mkdir(parents=True)
            plain, numbered = folder / "build-script-build", folder / "build_script_build-0123456789abcdef"
            plain.write_bytes(b"owned build-script alias fixture"); plain.chmod(0o755); os.link(plain, numbered)
            self.assertEqual(q.cargo_identity(plain, target)["cargo_hardlink_peer"], str(numbered))
            self.assertEqual(q.cargo_identity(numbered, target)["cargo_hardlink_peer"], str(plain))
            other = folder / "build_script_build-fedcba9876543210"; plain.rename(other)
            for name in (other, numbered):
                with self.subTest(build_alias=str(name)), self.assertRaises((ValueError, OSError)):
                    q.cargo_identity(name, target)


class PublicationTransactions(unittest.TestCase):
    @contextmanager
    def fixture(self, absent=()):
        with tempfile.TemporaryDirectory(prefix="trnm-child-publication-transaction-") as temporary:
            root = Path(temporary); baseline = {}; files = {}; modes = {}
            for offset, leaf in enumerate(p.OUTPUTS):
                name = p.NATIVE + leaf; path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                modes[name] = 0o600 if offset else 0o644
                baseline[name] = None if leaf in absent else b"prior " + name.encode()
                if baseline[name] is not None:
                    path.write_bytes(baseline[name]); path.chmod(modes[name])
                files[name] = b"candidate " + name.encode()
            yield root, baseline, files, modes

    def assert_restored(self, root, baseline, modes, excluded=()):
        for name, raw in baseline.items():
            if name not in excluded:
                path = root / name
                if raw is None:
                    self.assertFalse(os.path.lexists(path), name)
                else:
                    self.assertEqual((path.read_bytes(), path.stat().st_mode & 0o7777), (raw, modes[name]), name)
        self.assertEqual(list((root / p.NATIVE).glob(".worker-proc-*")), [])

    def test_final_readback_conflict_preserves_foreign_owner_and_restores_other_output(self):
        with self.fixture() as (root, baseline, files, modes):
            names = list(files); foreign = names[-1]; triggered = []; read = p.read_file
            primary = OSError("injected final readback after concurrent owner")
            foreign_state = []
            def read_fault(path, *args, **kwargs):
                if not triggered and Path(path) == root / names[0] and all(
                        (root / name).read_bytes() == files[name] for name in names):
                    triggered.append(True)
                    replacement = root / "foreign"; replacement.write_bytes(b"foreign owner"); replacement.chmod(0o600)
                    os.replace(replacement, root / foreign); foreign_state.append((root / foreign).stat())
                    raise primary
                return read(path, *args, **kwargs)
            with mock.patch.object(p, "read_file", side_effect=read_fault), self.assertRaises(OSError) as caught:
                p.install_files(root, files, baseline)
            self.assertIs(caught.exception, primary)
            self.assertEqual(triggered, [True])
            self.assert_restored(root, baseline, modes, (foreign,))
            path = root / foreign
            self.assertEqual(path.read_bytes(), b"foreign owner")
            self.assertEqual((path.stat().st_dev, path.stat().st_ino, path.stat().st_mode),
                             (foreign_state[0].st_dev, foreign_state[0].st_ino, foreign_state[0].st_mode))
            self.assertEqual(len(primary.__notes__), 1)
            self.assertIn(foreign, primary.__notes__[0])

    def test_rollback_io_failure_does_not_skip_the_other_owned_output(self):
        with self.fixture() as (root, baseline, files, modes):
            foreign = list(files)[-1]; primary = OSError("injected installed verification failure")
            replace = os.replace; attempts = []
            def fail_rollback(source, destination):
                if Path(source).name.startswith(".worker-proc-rollback-"):
                    name = Path(destination).relative_to(root).as_posix(); attempts.append(name)
                    if name == foreign:
                        raise OSError("injected rollback I/O failure")
                return replace(source, destination)
            def final_check():
                raise primary
            with mock.patch.object(p.os, "replace", side_effect=fail_rollback), self.assertRaises(OSError) as caught:
                p.install_files(root, files, baseline, final_check=final_check)
            self.assertIs(caught.exception, primary)
            self.assertEqual(attempts, list(reversed(files)))
            self.assert_restored(root, baseline, modes, (foreign,))
            self.assertEqual((root / foreign).read_bytes(), files[foreign])
            self.assertEqual(len(primary.__notes__), 1)
            self.assertIn("rollback I/O failure", primary.__notes__[0])
            self.assertIn(foreign, primary.__notes__[0])

    def test_final_callback_refusal_restores_bytes_modes_and_prior_absence(self):
        for absent in ((), (p.HEX,), p.OUTPUTS):
            with self.subTest(absent=absent), self.fixture(absent) as (root, baseline, files, modes):
                primary = OSError("injected final child verifier")
                called = []
                def final_check():
                    self.assertEqual({name: (root / name).read_bytes() for name in files}, files)
                    called.append(True); raise primary
                with self.assertRaises(OSError) as caught:
                    p.install_files(root, files, baseline, final_check=final_check)
                self.assertIs(caught.exception, primary)
                self.assertEqual(called, [True])
                self.assertEqual(getattr(primary, "__notes__", []), [])
                self.assert_restored(root, baseline, modes)

    def test_actual_build_installed_verifier_and_full_equality_remain_inside_transaction(self):
        function = ast.parse(inspect.getsource(p.build)).body[0]
        block = next(node for node in ast.walk(function)
                     if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "install")
        code = compile(ast.fix_missing_locations(ast.Module(body=[block], type_ignores=[])), str(Path(p.__file__)), "exec")
        for failure in ("read-error", "sources", "source_modes", "native", "outputs", "toolchain"):
            with self.subTest(failure=failure), self.fixture() as (root, baseline, files, modes):
                primary = OSError("injected build verify_existing error"); calls = []
                result = {"installed": False, "native": {"actual": "native identity"}}
                expected = {"sources": {}, "source_modes": {}, "native": result["native"],
                            "outputs": {name: p.identity(raw) for name, raw in files.items()}}
                def verify():
                    self.assertEqual({name: (root / name).read_bytes() for name in files}, files)
                    calls.append(True)
                    if failure == "read-error":
                        raise primary
                    observed = dict(expected)
                    if failure in observed:
                        observed[failure] = {"changed": "refuse"}
                    return observed
                namespace = {"install": True, "ROOT": root, "files": files, "baseline": baseline,
                             "verify_existing": verify, "require": p.require, "sources": {}, "modes": {},
                             "result": result, "install_files": p.install_files, "identity": p.identity,
                             "compiler": root / "declared-compiler", "compiler_raw": b"compiler",
                             "read_file": lambda path: b"compiler",
                             "toolchain": {"actual": "toolchain"},
                             "toolchain_identity": lambda: {"changed": True} if failure == "toolchain"
                                                           else {"actual": "toolchain"}}
                with self.assertRaises((OSError, ValueError)) as caught:
                    exec(code, namespace)
                if failure == "read-error":
                    self.assertIs(caught.exception, primary)
                self.assertEqual(calls, [True])
                self.assertFalse(result["installed"])
                self.assert_restored(root, baseline, modes)

    def test_same_bytes_from_a_new_inode_are_not_owned_for_rollback(self):
        with self.fixture() as (root, baseline, files, modes):
            name = next(reversed(files)); path = root / name; states = []
            primary = OSError("injected same-content independent replacement")
            def final_check():
                replacement = root / "same-content"
                replacement.write_bytes(files[name]); replacement.chmod(0o644)
                os.replace(replacement, path); states.append(path.stat()); raise primary
            with self.assertRaises(OSError) as caught:
                p.install_files(root, files, baseline, final_check=final_check)
            self.assertIs(caught.exception, primary)
            self.assert_restored(root, baseline, modes, (name,))
            self.assertEqual(path.read_bytes(), files[name])
            self.assertEqual((path.stat().st_dev, path.stat().st_ino), (states[0].st_dev, states[0].st_ino))
            self.assertEqual(len(primary.__notes__), 1)
            self.assertIn(name, primary.__notes__[0])

    def test_success_returns_final_receipt_for_two_actual_output_files(self):
        with self.fixture(p.OUTPUTS) as (root, baseline, files, modes):
            value = {"verified": "actual callback value"}; calls = []
            def final_check():
                self.assertEqual(p.previous_files(root, files), files); calls.append(True); return value
            self.assertIs(p.install_files(root, files, baseline, final_check=final_check), value)
            self.assertEqual(calls, [True])
            self.assertEqual(p.previous_files(root, files), files)
            self.assertEqual({(root / name).stat().st_mode & 0o7777 for name in files}, {0o644})
            self.assertEqual(list((root / p.NATIVE).glob(".worker-proc-*")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
