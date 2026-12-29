#!/usr/bin/env python3
"""Real-file v3 controls; all original 56 method bodies remain unchanged."""
from __future__ import annotations
import contextlib
import fcntl
import hashlib
import importlib.util
import io
import json
import os
from pathlib import Path
import signal
import stat
import subprocess
import sys
import time
import unittest
from unittest.mock import patch

HERE = Path(__file__).absolute().parent
DEFAULT_TOOL = HERE / "checkout_source_permissions_v3.py"
if not DEFAULT_TOOL.is_file():
    DEFAULT_TOOL = HERE.parent / "checkout_source_permissions_v3.py"
TOOL = Path(os.environ.get("TRNM_PERMISSION_TOOL", str(DEFAULT_TOOL)))
spec = importlib.util.spec_from_file_location("checked_permissions", TOOL)
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
DEFAULT_MANIFEST = HERE / M.MANIFEST_NAME
if not DEFAULT_MANIFEST.is_file():
    DEFAULT_MANIFEST = TOOL.parents[2] / "config/hia" / M.MANIFEST_NAME
MANIFEST = Path(os.environ.get("TRNM_PERMISSION_MANIFEST", str(DEFAULT_MANIFEST)))
REPO = Path(os.environ["TRNM_PERMISSION_SOURCE_REPO"]).absolute()
CONTROL = Path(os.environ["TRNM_PERMISSION_CONTROL_ROOT"]).absolute()
RESULTS = []


def git(root, *args, data=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null", GIT_NO_REPLACE_OBJECTS="1",
               GIT_OPTIONAL_LOCKS="0", GIT_AUTHOR_NAME="Permission control",
               GIT_AUTHOR_EMAIL="permission-control@example.invalid",
               GIT_COMMITTER_NAME="Permission control",
               GIT_COMMITTER_EMAIL="permission-control@example.invalid")
    return subprocess.run(["/usr/bin/git", "--no-replace-objects", "-C", str(root), *args],
                          input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, env=env).stdout


def pin(path):
    raw = path.read_bytes()
    return dict(path=str(path), bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def physical(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        return M.read_state(fd)[1]
    finally:
        os.close(fd)


class PermissionMaterializerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        CONTROL.mkdir(mode=0o700, parents=False, exist_ok=False)
        cls.manifest = json.loads(MANIFEST.read_text())
        cls.authorities = {row["path"]: row for source in cls.manifest["paths"].values() for row in source["authorities"]}
        cls.data = {p: git(REPO, "cat-file", "blob", row["git_blob"])
                    for p, row in {**cls.manifest["paths"], **cls.authorities}.items()}
        common = git(REPO, "rev-parse", "--path-format=absolute", "--git-common-dir").decode().strip()
        cls.objects = str(Path(common) / "objects")
        assert git(REPO, "rev-parse", M.BASE_COMMIT + "^{commit}").decode().strip() == M.BASE_COMMIT
        cls.source_head = git(REPO, "rev-parse", "HEAD").decode().strip()
        assert cls.manifest["publication_authorities_frozen"] is True

    def setUp(self):
        self.case = CONTROL / self._testMethodName
        self.case.mkdir(mode=0o700)
        self.root = self.case / "checkout"
        self.root.mkdir()
        git(self.root, "init", "--quiet")
        (self.root / ".git/objects/info/alternates").write_text(self.objects + "\n")
        git(self.root, "update-ref", "HEAD", self.source_head)
        self.paths = list(M.EXPECTED_PATHS)
        for i, path in enumerate(self.data):
            target = self.root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(self.data[path])
            target.chmod(0o644)
            os.utime(target, ns=(1700000000000000000 + i, 1700000000000000000 + i))
            os.setxattr(target, "user.trnm_permission_fixture", b"preserve exact xattr")
        self.sequence = 0

    def invoke(self, apply=True, manifest=None, root=None, cli=False, output=None, default_manifest=False):
        self.sequence += 1
        output = Path(output) if output else self.case / ("result-" + str(self.sequence))
        args = ["--root", str(root or self.root), "--output", str(output), "--apply" if apply else "--check"]
        if not default_manifest:
            args.extend(["--manifest", str(manifest or MANIFEST)])
        if cli:
            p = subprocess.run([sys.executable, "-B", str(TOOL), *args],
                               stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False, timeout=45)
            (self.case / ("call-" + str(self.sequence) + ".stdout")).write_bytes(p.stdout)
            (self.case / ("call-" + str(self.sequence) + ".stderr")).write_bytes(p.stderr)
            code = p.returncode
            value = json.loads(p.stdout)
        else:
            code, value = M.run(str(root or self.root), str(manifest or MANIFEST), str(output), apply)
        report = json.loads(Path(value["report"]["path"]).read_text()) if value.get("report") else None
        RESULTS.append(dict(case=self._testMethodName, call=self.sequence, exit_code=code,
                            result=value, source_root=str(root or self.root), cli=cli))
        return code, value, report

    def all_states(self):
        return {p: physical(self.root / p) for p in self.paths}

    def unchanged(self, before, modes=None):
        for path, expected in before.items():
            actual = physical(self.root / path)
            M.stable(expected, actual, mode=(modes or {}).get(path, expected["mode"]),
                     permit_ctime=bool(modes and path in modes))

    def rejection(self, substring, **kwargs):
        with patch.object(M.os, "fchmod", wraps=os.fchmod) as operation:
            code, value, report = self.invoke(**kwargs)
            self.assertEqual(code, 2, value)
            self.assertIn(substring, value["error"]["message"])
            self.assertEqual(operation.call_count, 0)
            if report is not None:
                self.assertFalse(report["native_execution_qualified"])
        return report

    def test_root_alias_cannot_create_evidence_inside_actual_source_root(self):
        alias = self.case / "checkout-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        output = self.root / "forbidden-evidence"
        self.rejection("Not a directory", root=alias, output=output)
        self.assertFalse(output.exists())

    def test_current_git_authority_blob_change_is_rejected(self):
        path = sorted(self.authorities)[-1]
        oid = git(self.root, "hash-object", "-w", "--stdin", data=b"changed authority\n").decode().strip()
        self.descendant_head(blob=oid, path=path)
        self.rejection("current_git_authority_mismatch")

    def test_current_authority_content_change_is_rejected(self):
        path = self.root / sorted(self.authorities)[-1]
        data = bytearray(path.read_bytes())
        data[0] ^= 1
        path.write_bytes(data)
        self.rejection("current_authority_bytes_mismatch")

    def test_current_authority_missing_is_rejected(self):
        (self.root / sorted(self.authorities)[-1]).unlink()
        self.rejection("No such file")

    def test_current_authority_symlink_is_rejected(self):
        path = self.root / sorted(self.authorities)[-1]
        target = self.case / "authority-target"
        path.rename(target)
        path.symlink_to(target)
        self.rejection("Too many levels")

    def test_current_authority_hardlink_is_rejected(self):
        os.link(self.root / sorted(self.authorities)[-1], self.case / "authority-alias")
        self.rejection("not_single_link_regular_file")

    def test_authority_replacement_during_apply_is_detected_and_source_mode_restored(self):
        original = os.fchmod
        source = self.root / sorted(self.authorities)[-1]
        moved = source.with_name(source.name + ".original")
        fired = False
        def swap(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                source.rename(moved)
                source.write_bytes(moved.read_bytes())
                source.chmod(0o640)
            return result
        with patch.object(M.os, "fchmod", side_effect=swap):
            code, value, report = self.invoke()
        self.assertEqual(code, 4, value)
        self.assertIn("file_path_identity_changed", report["error"]["message"])
        self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o640)
        self.assertEqual(stat.S_IMODE((self.root / self.paths[0]).stat().st_mode), 0o644)
        self.assertFalse(report["permissions_materialized"])

    def test_cli_default_manifest_path_uses_the_requested_root(self):
        manifest = self.root / "config/hia" / M.MANIFEST_NAME
        manifest.parent.mkdir(parents=True)
        manifest.write_bytes(MANIFEST.read_bytes())
        manifest.chmod(0o644)
        code, value, report = self.invoke(cli=True, default_manifest=True)
        self.assertEqual(code, 0, value)
        self.assertEqual(report["manifest"]["path"], str(manifest))
        self.assertEqual(report["changed_count"], 18)

    def test_cli_check_requires_materialization_without_changes(self):
        before = self.all_states()
        code, value, report = self.invoke(apply=False, cli=True)
        self.assertEqual(code, 3, value)
        self.assertEqual(report["required_change_count"], 18)
        self.assertEqual(report["changed_count"], 0)
        self.unchanged(before)

    def test_cli_apply_check_and_idempotent_apply(self):
        before = self.all_states()
        code, value, report = self.invoke(cli=True)
        self.assertEqual(code, 0, value)
        self.assertEqual(report["changed_count"], 18)
        self.unchanged(before, dict.fromkeys(self.paths, 0o600))
        applied = self.all_states()
        self.assertEqual(self.invoke(apply=False, cli=True)[0], 0)
        code, value, report = self.invoke(cli=True)
        self.assertEqual(code, 0, value)
        self.assertEqual(report["changed_count"], 0)
        self.unchanged(applied)

    def test_mixed_existing_modes_preserve_already_materialized_ctime(self):
        for path in self.paths[::2]:
            (self.root / path).chmod(0o600)
        before = self.all_states()
        code, value, report = self.invoke()
        self.assertEqual(code, 0, value)
        self.assertEqual(report["changed_count"], 9)
        self.unchanged(before, dict.fromkeys(self.paths[1::2], 0o600))

    def test_content_change_same_length_is_rejected_before_any_chmod(self):
        path = self.root / self.paths[-1]
        data = bytearray(path.read_bytes())
        data[0] ^= 1
        path.write_bytes(data)
        before = self.all_states()
        self.rejection("working_source_bytes_mismatch")
        self.unchanged(before)

    def test_size_change_is_rejected_before_any_chmod(self):
        path = self.root / self.paths[-1]
        path.write_bytes(path.read_bytes() + b"\n")
        before = self.all_states()
        self.rejection("file_size_mismatch")
        self.unchanged(before)

    def changed_manifest(self, change):
        value = json.loads(MANIFEST.read_text())
        change(value)
        path = self.case / "modified-manifest.json"
        path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
        return path

    def test_unknown_path_is_rejected(self):
        def change(value):
            value["paths"]["unknown/source.py"] = value["paths"].pop(self.paths[-1])
        self.rejection("unknown_or_missing_source_path", manifest=self.changed_manifest(change))

    def test_parent_traversal_path_is_rejected(self):
        def change(value):
            value["paths"]["../outside"] = value["paths"].pop(self.paths[-1])
        self.rejection("unknown_or_missing_source_path", manifest=self.changed_manifest(change))

    def test_manifest_execution_class_change_is_rejected(self):
        self.rejection("source_permission_contract_mismatch",
                       manifest=self.changed_manifest(lambda value: value["paths"][self.paths[0]].update(git_mode="100755", exec_class="executable")))

    def test_manifest_numeric_bool_alias_is_rejected(self):
        self.rejection("source_permission_contract_mismatch",
                       manifest=self.changed_manifest(lambda value: value["paths"][self.paths[0]].update(bytes=True)))

    def test_manifest_digest_change_is_rejected(self):
        candidate = self.case / "reformatted-manifest.json"
        candidate.write_text(json.dumps(json.loads(MANIFEST.read_text())))
        self.rejection("unrecognized_manifest_bytes", manifest=candidate)

    def test_duplicate_json_key_is_rejected(self):
        candidate = self.case / "duplicate-key.json"
        candidate.write_text('{"base_commit":"a","base_commit":"b"}')
        self.rejection("duplicate_json_key", manifest=candidate)

    def test_unknown_current_modes_and_execution_bits_are_rejected(self):
        path = self.root / self.paths[-1]
        for mode in (0o640, 0o664, 0o666, 0o700, 0o755, 0o4644):
            path.chmod(mode)
            self.rejection("source_mode_not_0644_or_0600")
        path.chmod(0o644)

    def test_source_hardlink_is_rejected(self):
        os.link(self.root / self.paths[-1], self.case / "external-alias")
        self.rejection("not_single_link_regular_file")

    def test_source_symlink_is_rejected(self):
        path = self.root / self.paths[-1]
        target = self.case / "alias-target"
        path.rename(target)
        path.symlink_to(target)
        self.rejection("Too many levels")

    def test_parent_directory_symlink_is_rejected(self):
        parent = (self.root / self.paths[0]).parent
        moved = parent.with_name(parent.name + "-original")
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
        self.rejection("Not a directory")

    def test_root_symlink_is_rejected(self):
        alias = self.case / "checkout-alias"
        alias.symlink_to(self.root, target_is_directory=True)
        self.rejection("Not a directory", root=alias)

    def test_fifo_is_rejected_without_blocking(self):
        path = self.root / self.paths[-1]
        path.unlink()
        os.mkfifo(path, 0o644)
        self.rejection("not_single_link_regular_file")

    def test_directory_leaf_is_rejected(self):
        path = self.root / self.paths[-1]
        path.unlink()
        path.mkdir()
        self.rejection("not_single_link_regular_file")

    def test_missing_file_is_rejected(self):
        (self.root / self.paths[-1]).unlink()
        self.rejection("No such file")

    def test_manifest_symlink_is_rejected(self):
        alias = self.case / "manifest-link"
        alias.symlink_to(MANIFEST)
        self.rejection("Too many levels", manifest=alias)

    def test_manifest_hardlink_is_rejected(self):
        candidate = self.case / "manifest-copy"
        candidate.write_bytes(MANIFEST.read_bytes())
        os.link(candidate, self.case / "manifest-alias")
        self.rejection("not_single_link_regular_file", manifest=candidate)

    def test_source_lock_conflict_is_rejected(self):
        fd = os.open(self.root / self.paths[0], os.O_RDONLY)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.rejection("Resource temporarily unavailable")
        finally:
            os.close(fd)

    def descendant_head(self, mode="100644", blob=None, path=None):
        git(self.root, "read-tree", self.source_head)
        path = path or self.paths[-1]
        oid = blob or self.manifest["paths"][path]["git_blob"]
        git(self.root, "update-index", "--cacheinfo", mode + "," + oid + "," + path)
        tree = git(self.root, "write-tree").decode().strip()
        commit = git(self.root, "commit-tree", tree, "-p", self.source_head,
                     data=b"Finite permission negative-control commit\n").decode().strip()
        git(self.root, "update-ref", "HEAD", commit)
        return commit

    def test_current_git_execution_class_change_is_rejected(self):
        self.descendant_head(mode="100755")
        self.rejection("current_git_source_mismatch")

    def test_current_git_blob_change_is_rejected(self):
        oid = git(self.root, "hash-object", "-w", "--stdin", data=b"controlled alternate source\n").decode().strip()
        self.descendant_head(blob=oid)
        self.rejection("current_git_source_mismatch")

    def test_baseline_must_be_real_ancestor(self):
        ancestor = git(self.root, "rev-parse", M.BASE_COMMIT + "^").decode().strip()
        git(self.root, "update-ref", "HEAD", ancestor)
        self.rejection("git_failed:merge-base")

    def test_grafts_are_rejected(self):
        (self.root / ".git/info/grafts").write_text(M.BASE_COMMIT + "\n")
        self.rejection("git_grafts_not_allowed")

    def test_existing_output_is_not_overwritten(self):
        output = self.case / "existing-output"
        output.mkdir()
        retained = output / "unknown.txt"
        retained.write_bytes(b"retain this evidence")
        self.rejection("File exists", output=output)
        self.assertEqual(retained.read_bytes(), b"retain this evidence")

    def test_report_inside_source_root_is_rejected(self):
        self.rejection("evidence_directory_must_be_outside_root", output=self.root / "report")
        self.assertFalse((self.root / "report").exists())

    def test_failure_before_third_chmod_rolls_back_all_prior_changes(self):
        before = self.all_states()
        original = os.fchmod
        calls = 0
        def fail(fd, mode):
            nonlocal calls
            if mode == 0o600:
                calls += 1
                if calls == 3:
                    raise OSError("injected third descriptor chmod failure")
            return original(fd, mode)
        with patch.object(M.os, "fchmod", side_effect=fail):
            code, value, report = self.invoke()
        self.assertEqual(code, 2, value)
        self.assertEqual(report["status"], "REJECTED_AND_ROLLED_BACK")
        self.assertTrue(report["rollback_complete"])
        self.unchanged(before, dict.fromkeys(self.paths, 0o644))

    def test_failure_after_third_chmod_also_rolls_back_that_descriptor(self):
        before = self.all_states()
        original = os.fchmod
        calls = 0
        def fail(fd, mode):
            nonlocal calls
            result = original(fd, mode)
            if mode == 0o600:
                calls += 1
                if calls == 3:
                    raise OSError("injected failure after real third chmod")
            return result
        with patch.object(M.os, "fchmod", side_effect=fail):
            code, value, report = self.invoke()
        self.assertEqual(code, 2, value)
        self.assertTrue(report["rollback_complete"])
        self.assertEqual(len(report["rollback_states"]), 3)
        self.unchanged(before, dict.fromkeys(self.paths, 0o644))

    def test_real_sigterm_is_recorded_and_rolled_back(self):
        before = self.all_states()
        original = os.fchmod
        fired = False
        def stop(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                os.kill(os.getpid(), signal.SIGTERM)
            return result
        output = self.case / "signal-result"
        with patch.object(M.os, "fchmod", side_effect=stop), contextlib.redirect_stdout(io.StringIO()) as stream:
            code = M.main(["--root", str(self.root), "--manifest", str(MANIFEST), "--output", str(output), "--apply"])
        value = json.loads(stream.getvalue())
        report = json.loads(Path(value["report"]["path"]).read_text())
        RESULTS.append(dict(case=self._testMethodName, exit_code=code, result=value, actual_sigterm=True))
        self.assertEqual(code, 2, value)
        self.assertIn("signal:15", report["error"]["message"])
        self.assertTrue(report["rollback_complete"])
        self.unchanged(before, dict.fromkeys(self.paths, 0o644))

    def test_head_changes_during_operation_force_rollback(self):
        before = self.all_states()
        original = os.fchmod
        ancestor = git(self.root, "rev-parse", M.BASE_COMMIT + "^").decode().strip()
        fired = False
        def move_head(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                git(self.root, "update-ref", "HEAD", ancestor)
            return result
        with patch.object(M.os, "fchmod", side_effect=move_head):
            code, value, report = self.invoke()
        self.assertEqual(code, 2, value)
        self.assertIn("git_head_changed", report["error"]["message"])
        self.assertTrue(report["rollback_complete"])
        self.unchanged(before, dict.fromkeys(self.paths, 0o644))

    def test_leaf_replacement_never_chmods_replacement_and_reports_incomplete_interval(self):
        original = os.fchmod
        source = self.root / self.paths[0]
        moved = source.with_name(source.name + ".original")
        fired = False
        def swap(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                source.rename(moved)
                source.write_bytes(self.data[self.paths[0]])
                source.chmod(0o640)
            return result
        with patch.object(M.os, "fchmod", side_effect=swap):
            code, value, report = self.invoke()
        self.assertEqual(code, 4, value)
        self.assertEqual(report["status"], "ROLLBACK_INCOMPLETE")
        self.assertEqual(stat.S_IMODE(source.stat().st_mode), 0o640)
        self.assertEqual(stat.S_IMODE(moved.stat().st_mode), 0o644)
        self.assertFalse(report["permissions_materialized"])

    def test_parent_replacement_is_rejected_and_only_held_original_is_restored(self):
        original = os.fchmod
        parent = (self.root / self.paths[0]).parent
        moved = parent.with_name(parent.name + ".original")
        source_name = (self.root / self.paths[0]).name
        fired = False
        def swap(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                parent.rename(moved)
                parent.mkdir()
                (parent / source_name).write_bytes(self.data[self.paths[0]])
                (parent / source_name).chmod(0o640)
            return result
        with patch.object(M.os, "fchmod", side_effect=swap):
            code, value, report = self.invoke()
        self.assertEqual(code, 4, value)
        self.assertIn("parent_path_identity_changed", report["error"]["message"])
        self.assertEqual(stat.S_IMODE((parent / source_name).stat().st_mode), 0o640)
        self.assertEqual(stat.S_IMODE((moved / source_name).stat().st_mode), 0o644)

    def test_external_xattr_mutation_cannot_be_misreported_as_full_rollback(self):
        original = os.fchmod
        fired = False
        def change(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                os.setxattr(fd, "user.external_change", b"must remain separately visible")
            return result
        with patch.object(M.os, "fchmod", side_effect=change):
            code, value, report = self.invoke()
        self.assertEqual(code, 4, value)
        self.assertEqual(report["status"], "ROLLBACK_INCOMPLETE")
        self.assertFalse(report["rollback_complete"])
        self.assertEqual(stat.S_IMODE((self.root / self.paths[0]).stat().st_mode), 0o644)
        self.assertEqual(os.getxattr(self.root / self.paths[0], "user.external_change"), b"must remain separately visible")


    def test_unfrozen_current_authorities_refuse_before_chmod(self):
        self.rejection("current_publication_authorities_unfrozen",
                       manifest=self.changed_manifest(lambda v: v.update(publication_authorities_frozen=False)))

    def test_current_authority_count_bool_alias_refuses(self):
        self.rejection("manifest_contract_mismatch",
                       manifest=self.changed_manifest(lambda v: v.update(current_authority_count=True)))

    def test_fixed_eighteen_source_hash_cannot_change(self):
        self.rejection("fixed_eighteen_source_identity_changed",
                       manifest=self.changed_manifest(lambda v: v["paths"][self.paths[0]].update(sha256="0" * 64)))

    def test_historical_manifest_typed_identity_cannot_change(self):
        self.rejection("historical_manifest_identity_mismatch",
                       manifest=self.changed_manifest(lambda v: v["historical_manifest"].update(bytes=True)))

    def test_unknown_current_authority_locator_refuses(self):
        def change(v):
            v["paths"][self.paths[0]]["authorities"][0]["path"] = "unknown/current-authority.json"
        self.rejection("current_authority_roster_changed", manifest=self.changed_manifest(change))

    def test_duplicate_current_authority_locator_refuses(self):
        def change(v):
            rows = v["paths"][self.paths[0]]["authorities"]
            rows.append(dict(rows[0]))
        self.rejection("current_authority_roster_changed", manifest=self.changed_manifest(change))

    def test_current_authority_bool_size_refuses(self):
        def change(v):
            v["paths"][self.paths[0]]["authorities"][0]["bytes"] = True
        self.rejection("authority_contract_mismatch", manifest=self.changed_manifest(change))

    def test_repeated_current_authority_identity_must_agree(self):
        def change(v):
            v["paths"][self.paths[0]]["authorities"][0]["bytes"] += 1
        self.rejection("inconsistent_current_authority_identity", manifest=self.changed_manifest(change))

    def test_current_permission_manifest_git_blob_is_required(self):
        oid = git(self.root, "hash-object", "-w", "--stdin", data=b"changed v2 permission manifest\n").decode().strip()
        self.descendant_head(blob=oid, path="config/hia/" + M.MANIFEST_NAME)
        self.rejection("current_git_permission_manifest_mismatch")

    def test_executing_tool_source_must_match_current_head(self):
        oid = git(self.root, "hash-object", "-w", "--stdin", data=b"changed tool source\n").decode().strip()
        self.descendant_head(blob=oid, path=M.RELATIVE)
        self.rejection("executing_tool_not_exact_current_git_source")

    def test_tool_source_replacement_during_apply_refuses_and_restores_source_modes(self):
        before = self.all_states()
        tool = self.case / "controlled-tool-copy.py"
        tool.write_bytes(TOOL.read_bytes())
        tool.chmod(0o644)
        moved = self.case / "retained-tool-source.py"
        original = os.fchmod
        fired = False
        def replace(fd, mode):
            nonlocal fired
            result = original(fd, mode)
            if mode == 0o600 and not fired:
                fired = True
                tool.rename(moved)
                tool.write_bytes(b"foreign replacement must remain\n")
            return result
        with patch.object(M, "__file__", str(tool)), patch.object(M.os, "fchmod", side_effect=replace):
            code, value, report = self.invoke()
        self.assertEqual(code, 4, value)
        self.assertIn("file_path_identity_changed", report["error"]["message"])
        self.assertEqual(tool.read_bytes(), b"foreign replacement must remain\n")
        self.unchanged(before, dict.fromkeys(self.paths, 0o644))

    def test_historical_authority_cannot_be_relabelled_current(self):
        value = json.loads(MANIFEST.read_text())
        retained = json.loads(git(self.root, "show", M.BASE_COMMIT + ":" + M.HISTORICAL_MANIFEST["path"]))
        for path in self.paths:
            value["paths"][path]["authorities"] = retained["paths"][path]["authorities"]
        with self.assertRaisesRegex(M.Refusal, "historical_authority_relabelled_as_current"):
            M.Git(str(self.root)).verify(value)

    def test_rehashed_current_authority_must_still_bind_exact_source_mode(self):
        value = json.loads(MANIFEST.read_text())
        source = self.paths[0]
        selected = value["paths"][source]["authorities"][0]
        name, field = selected["path"], selected["field"]
        authority = json.loads(self.data[name])
        authority[field][source]["mode"] = True
        raw = (json.dumps(authority, sort_keys=True, indent=2) + "\n").encode()
        oid = git(self.root, "hash-object", "-w", "--stdin", data=raw).decode().strip()
        self.descendant_head(blob=oid, path=name)
        for row in value["paths"].values():
            for item in row["authorities"]:
                if item["path"] == name:
                    item.update(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(), git_blob=oid)
        with self.assertRaisesRegex(M.Refusal, "current_declared_source_pin_mismatch"):
            M.Git(str(self.root)).verify(value)


if __name__ == "__main__":
    started = time.time_ns()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PermissionMaterializerTests)
    outcome = unittest.TextTestRunner(verbosity=2).run(suite)
    report = dict(schema="trnm.checkout-permission-tool-controls.v3",
                  status="PASS" if outcome.wasSuccessful() else "FAIL",
                  tests_run=outcome.testsRun, failures=len(outcome.failures), errors=len(outcome.errors),
                  skipped=len(outcome.skipped), calls=RESULTS, tool=pin(TOOL), manifest=pin(MANIFEST),
                  base_commit=M.BASE_COMMIT, fixture_kind="isolated18_sources_and10_current_authorities_from_explicit_source_repo_head",
                  native_execution_qualified=False, production_root_mutated=False,
                  started_ns=started, finished_ns=time.time_ns())
    target = CONTROL / "report.json"
    target.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
    print(json.dumps(dict(report=pin(target), status=report["status"], tests_run=outcome.testsRun), sort_keys=True))
    raise SystemExit(0 if outcome.wasSuccessful() else 1)
