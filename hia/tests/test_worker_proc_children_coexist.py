"""Reject altered current-profile composition while retaining all five original emitters."""
from contextlib import contextmanager
import ast
import inspect
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from hia.platform.worker_proc_children_consumer_v1 import coexist as c
from hia.platform.worker_proc_children_consumer_v1 import publish as p


class CurrentProcComposition(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.before = c.verify_existing()
        cls.names = tuple(sorted(set(c.source_names()) | set(c.OUTPUTS) |
                                 {p.NATIVE + name for name in p.OUTPUTS}))
        cls.files = {name: p.read_file(p.ROOT / name) for name in cls.names}
        cls.modes = {name: (p.ROOT / name).stat().st_mode & 0o7777 for name in cls.names}

    @classmethod
    def tearDownClass(cls):
        if c.verify_existing() != cls.before:
            raise AssertionError("coexist tests changed current source or actual native products")

    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(prefix="trnm-children-coexist-") as temporary:
            root = Path(temporary)
            for name, raw in self.files.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw); path.chmod(self.modes[name])
            yield root

    def test_actual_complete_five_carriers_and_current_child_domain(self):
        self.assertEqual(len(c.GROUPS), 5)
        self.assertEqual(len(c.OUTPUTS), 15)
        self.assertEqual(set(self.before["sources"]), set(c.source_names()))
        for group in c.GROUPS:
            value = self.before["groups"][group[0]]
            self.assertEqual(value["archive"], {"bytes": group[6], "sha256": group[7]})
            self.assertEqual(tuple(value["members"]), group[8])
            self.assertEqual(value["public_symbols"], list(group[9]))
            self.assertTrue(set(value["sources"]) <= set(self.before["sources"]))
        with self.fixture() as root:
            self.assertEqual(c.verify_existing(root), self.before)

    def test_every_complete_source_byte_change_is_refused(self):
        for name in c.source_names():
            with self.subTest(source=name), self.fixture() as root:
                path = root / name; path.write_bytes(path.read_bytes() + b"\n")
                with self.assertRaises((ValueError, SyntaxError)):
                    c.verify_existing(root)

    def test_every_one_of_fifteen_product_changes_is_refused(self):
        for name in c.OUTPUTS:
            with self.subTest(product=name), self.fixture() as root:
                path = root / name; path.write_bytes(path.read_bytes() + b"\n")
                with self.assertRaises(ValueError):
                    c.verify_existing(root)

    def test_source_roster_and_modes_cannot_be_rebound_by_a_manifest(self):
        group = c.GROUPS[0]
        with self.fixture() as root:
            manifest = root / c.output_names(group)[0]
            original = json.loads(manifest.read_bytes())
            for change in ("omitted", "extra", "mode", "source-byte"):
                with self.subTest(change=change):
                    value = json.loads(json.dumps(original))
                    name = next(iter(value["source_map"]))
                    if change == "omitted":
                        del value["source_map"][name]
                    elif change == "extra":
                        value["source_map"]["unreviewed.rs"] = value["source_map"][name]
                    elif change == "mode":
                        value["source_map"][name]["mode"] = 0o600
                    else:
                        value["source_map"][name]["sha256"] = "0" * 64
                    manifest.write_bytes(p.encoded(value))
                    with self.assertRaises(ValueError):
                        c.verify_carrier(group, root)

    def test_self_consistent_archive_replacement_and_member_claims_are_refused(self):
        for group in c.GROUPS:
            with self.subTest(group=group[0]), self.fixture() as root:
                manifest, encoded, binding = (root / name for name in c.output_names(group))
                value = json.loads(manifest.read_bytes())
                archive = bytearray(bytes.fromhex(encoded.read_text().strip()))
                archive[-1] ^= 1
                new_hex = archive.hex().encode() + b"\n"
                value["archive"].update(p.identity(archive))
                new_manifest = p.encoded(value)
                manifest.write_bytes(new_manifest); encoded.write_bytes(new_hex)
                binding.write_bytes(c.binding_bytes(group, new_manifest, new_hex, value["source_map"], archive))
                with self.assertRaises(ValueError):
                    c.verify_carrier(group, root)
            with self.fixture() as root:
                manifest = root / c.output_names(group)[0]
                value = json.loads(manifest.read_bytes())
                value["objects"][group[8][0]]["sha256"] = "0" * 64
                manifest.write_bytes(p.encoded(value))
                with self.assertRaises(ValueError):
                    c.verify_carrier(group, root)

    def test_native_origin_and_scope_cannot_be_relabelled(self):
        group = c.GROUPS[0]
        for key in ("self_hosted", "python_emitter_used", "fallback_used", "external_linker_used",
                    "actual_parent", "whole_worker_qualified", "command", "archive-mode", "object-mode"):
            with self.subTest(field=key), self.fixture() as root:
                manifest = root / c.output_names(group)[0]
                value = json.loads(manifest.read_bytes())
                if key in value["emission"]["claims"]:
                    value["emission"]["claims"][key] = not value["emission"]["claims"][key]
                elif key == "command":
                    value["commands"][0]["returncode"] = 1
                elif key == "archive-mode":
                    value["archive"]["mode"] = 0o777
                elif key == "object-mode":
                    value["objects"][group[8][0]]["mode"] = 0o777
                elif key == "actual_parent":
                    value[key] = "invented-history"
                else:
                    value[key] = True
                raw = p.encoded(value); manifest.write_bytes(raw)
                encoded = (root / c.output_names(group)[1]).read_bytes()
                archive = bytes.fromhex(encoded[:-1].decode())
                (root / c.output_names(group)[2]).write_bytes(
                    c.binding_bytes(group, raw, encoded, value["source_map"], archive))
                with self.assertRaises(ValueError):
                    c.verify_carrier(group, root)

    def test_regular_file_and_source_mode_requirements_remain_strict(self):
        choices = (c.GROUPS[0], c.GROUPS[1])
        for group in choices:
            for kind in ("source-symlink", "source-hardlink", "source-mode", "output-mode", "output-hardlink"):
                with self.subTest(group=group[0], kind=kind), self.fixture() as root:
                    source = c.producer(group, root).REQUIRED[0]
                    name = c.output_names(group)[0] if kind.startswith("output") else source
                    path = root / name
                    if kind.endswith("symlink"):
                        moved = root / "moved"; path.rename(moved); path.symlink_to(moved)
                    elif kind.endswith("hardlink"):
                        os.link(path, root / "alias")
                    else:
                        path.chmod(0o600)
                    with self.assertRaises((ValueError, OSError)):
                        c.verify_carrier(group, root)

    def test_portable_readback_never_opens_factory_receipt_locators(self):
        with self.fixture() as root:
            original = p.read_file
            allowed = {root / name for name in self.names}
            def bound_read(path, *args, **kwargs):
                self.assertIn(Path(path), allowed, "reader attempted an undeclared factory or temporary path")
                return original(path, *args, **kwargs)
            with mock.patch.object(p, "read_file", side_effect=bound_read):
                self.assertEqual(c.verify_existing(root), self.before)

    def test_fifteen_file_installation_rolls_back_and_refuses_concurrent_changes(self):
        with self.fixture() as root:
            baseline = {name: ((root / name).read_bytes(), self.modes[name]) for name in c.OUTPUTS}
            files = {name: b"owned installation-fault fixture " + name.encode() for name in c.OUTPUTS}
            replace = os.replace; failed = []
            last = root / c.OUTPUTS[-1]
            def fail_last(source, destination):
                if Path(destination) == last and not failed:
                    failed.append(True); raise OSError("owned coexist installation fault")
                return replace(source, destination)
            with mock.patch.object(c.os, "replace", side_effect=fail_last), self.assertRaises(OSError):
                c.install_files(root, files, baseline, lambda: None)
            self.assertEqual(failed, [True])
            self.assertEqual({name: ((root / name).read_bytes(), (root / name).stat().st_mode & 0o7777)
                              for name in c.OUTPUTS}, baseline)
            self.assertEqual(list((root / p.NATIVE).glob(".children-coexist-*")), [])
            first = root / c.OUTPUTS[0]; first.write_bytes(b"concurrent owner")
            with self.assertRaises(ValueError):
                c.install_files(root, files, baseline, lambda: None)
            self.assertEqual(first.read_bytes(), b"concurrent owner")


class InstallationTransactions(unittest.TestCase):
    @contextmanager
    def fixture(self):
        with tempfile.TemporaryDirectory(prefix="trnm-children-transaction-") as temporary:
            root = Path(temporary); baseline = {}; files = {}
            for offset, name in enumerate(c.OUTPUTS):
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                raw = b"prior " + name.encode(); mode = 0o600 if offset % 2 else 0o644
                path.write_bytes(raw); path.chmod(mode)
                baseline[name] = (raw, mode)
                files[name] = b"candidate " + name.encode()
            yield root, baseline, files

    def assert_restored(self, root, baseline, excluded=()):
        for name, expected in baseline.items():
            if name not in excluded:
                path = root / name
                self.assertEqual((path.read_bytes(), path.stat().st_mode & 0o7777), expected, name)
        self.assertEqual(list((root / p.NATIVE).glob(".children-coexist-*")), [])

    def test_post_install_source_refusal_preserves_foreign_owner_and_restores_fourteen(self):
        with self.fixture() as (root, baseline, files):
            foreign = c.OUTPUTS[-2]; foreign_path = root / foreign
            primary = OSError("injected post-install source interval rejection")
            calls = []; foreign_state = []
            def source_check():
                calls.append(len(calls) + 1)
                if len(calls) == 3:
                    replacement = root / "foreign-owner"
                    replacement.write_bytes(b"independent concurrent owner"); replacement.chmod(0o600)
                    os.replace(replacement, foreign_path)
                    foreign_state.append(foreign_path.stat())
                    raise primary
            with self.assertRaises(OSError) as caught:
                c.install_files(root, files, baseline, source_check)
            self.assertIs(caught.exception, primary)
            self.assertEqual(calls, [1, 2, 3])
            self.assert_restored(root, baseline, (foreign,))
            self.assertEqual(foreign_path.read_bytes(), b"independent concurrent owner")
            after = foreign_path.stat()
            self.assertEqual((after.st_dev, after.st_ino, after.st_mode, after.st_uid, after.st_gid),
                             tuple(getattr(foreign_state[0], key) for key in
                                   ("st_dev", "st_ino", "st_mode", "st_uid", "st_gid")))
            self.assertEqual(len(primary.__notes__), 1)
            self.assertIn(foreign, primary.__notes__[0])
            self.assertIn("concurrent owner", primary.__notes__[0])

    def test_two_rollback_io_failures_are_reported_after_all_other_paths_restore(self):
        with self.fixture() as (root, baseline, files):
            refused = {c.OUTPUTS[-2], c.OUTPUTS[-4]}
            primary = OSError("injected final verifier refusal")
            replace = os.replace; attempts = []
            def fail_rollback(source, destination):
                if Path(source).name.startswith(".children-coexist-rollback-"):
                    name = Path(destination).relative_to(root).as_posix(); attempts.append(name)
                    if name in refused:
                        raise OSError("injected rollback write failure: " + name)
                return replace(source, destination)
            def final_check():
                raise primary
            with mock.patch.object(c.os, "replace", side_effect=fail_rollback), self.assertRaises(OSError) as caught:
                c.install_files(root, files, baseline, lambda: None, final_check=final_check)
            self.assertIs(caught.exception, primary)
            self.assertEqual(attempts, list(reversed(c.OUTPUTS)))
            self.assert_restored(root, baseline, refused)
            for name in refused:
                self.assertEqual((root / name).read_bytes(), files[name])
            self.assertEqual(len(primary.__notes__), 2)
            for name in refused:
                self.assertTrue(any(name in value and "rollback write failure" in value
                                    for value in primary.__notes__))

    def test_final_verification_failure_restores_every_output_and_original_mode(self):
        with self.fixture() as (root, baseline, files):
            primary = OSError("injected installed carrier readback failure")
            seen = []
            def final_check():
                seen.append({name: ((root / name).read_bytes(), (root / name).stat().st_mode & 0o7777)
                             for name in c.OUTPUTS})
                raise primary
            with self.assertRaises(OSError) as caught:
                c.install_files(root, files, baseline, lambda: None, final_check=final_check)
            self.assertIs(caught.exception, primary)
            self.assertEqual(seen, [{name: (raw, 0o644) for name, raw in files.items()}])
            self.assertEqual(getattr(primary, "__notes__", []), [])
            self.assert_restored(root, baseline)

    def test_actual_build_install_block_keeps_readback_and_equality_inside_transaction(self):
        function = ast.parse(inspect.getsource(c.build)).body[0]
        block = next(node for node in ast.walk(function)
                     if isinstance(node, ast.If) and isinstance(node.test, ast.Name) and node.test.id == "install")
        code = compile(ast.fix_missing_locations(ast.Module(body=[block], type_ignores=[])),
                       str(Path(c.__file__)), "exec")
        for failure in ("read-error", "outputs", "sources"):
            with self.subTest(failure=failure), self.fixture() as (root, baseline, files):
                primary = OSError("injected actual build installed verifier")
                calls = []
                def verify(root_argument):
                    self.assertEqual(root_argument, root)
                    self.assertEqual({name: (root / name).read_bytes() for name in c.OUTPUTS}, files)
                    calls.append(True)
                    if failure == "read-error":
                        raise primary
                    return {"outputs": {"bad": "pin"} if failure == "outputs" else {},
                            "sources": {"bad": "source"} if failure == "sources" else {}}
                report = {"installed": False}
                namespace = {"install": True, "ROOT": root, "files": files, "baseline": baseline,
                             "unchanged": lambda: None, "verify_carriers": verify, "need": c.need,
                             "verified": {"outputs": {}}, "before": {}, "report": report,
                             "install_files": c.install_files}
                with self.assertRaises((OSError, ValueError)) as caught:
                    exec(code, namespace)
                if failure == "read-error":
                    self.assertIs(caught.exception, primary)
                self.assertEqual(calls, [True])
                self.assertFalse(report["installed"])
                self.assert_restored(root, baseline)

    def test_same_bytes_from_foreign_inode_are_not_replaced_during_rollback(self):
        with self.fixture() as (root, baseline, files):
            foreign = c.OUTPUTS[-2]; path = root / foreign; states = []
            primary = OSError("injected same-content takeover")
            def final_check():
                replacement = root / "same-content-foreign"
                replacement.write_bytes(files[foreign]); replacement.chmod(0o644)
                os.replace(replacement, path); states.append(path.stat())
                raise primary
            with self.assertRaises(OSError) as caught:
                c.install_files(root, files, baseline, lambda: None, final_check=final_check)
            self.assertIs(caught.exception, primary)
            self.assert_restored(root, baseline, (foreign,))
            self.assertEqual(path.read_bytes(), files[foreign])
            self.assertEqual((path.stat().st_dev, path.stat().st_ino), (states[0].st_dev, states[0].st_ino))
            self.assertEqual(len(primary.__notes__), 1)
            self.assertIn(foreign, primary.__notes__[0])

    def test_success_returns_final_verified_value_and_keeps_all_fifteen_outputs(self):
        with self.fixture() as (root, baseline, files):
            result = {"verified": "actual callback value"}; calls = []
            def final_check():
                self.assertEqual({name: (root / name).read_bytes() for name in c.OUTPUTS}, files)
                calls.append("final")
                return result
            self.assertIs(c.install_files(root, files, baseline, lambda: calls.append("source"),
                                          final_check=final_check), result)
            self.assertEqual(calls, ["source", "source", "source", "final", "source"])
            self.assertEqual({name: ((root / name).read_bytes(), (root / name).stat().st_mode & 0o7777)
                              for name in c.OUTPUTS}, {name: (raw, 0o644) for name, raw in files.items()})
            self.assertEqual(list((root / p.NATIVE).glob(".children-coexist-*")), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
