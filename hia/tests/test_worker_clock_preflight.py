"""Named workspace, source-alias and retained clock audit refusal controls."""
from pathlib import Path
import copy
import json
import os
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.platform import qualification_preflight as historical
from hia.platform.worker_clock import preflight

ROOT = Path(__file__).resolve().parents[2]


class WorkerClockPreflight(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="trnm-clock-roster-controls-")
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name).resolve()
        self.current = preflight.capture_roster(ROOT)
        self.serial = 0

    def fixture(self):
        self.serial += 1
        root = self.out / ("tree-" + str(self.serial))
        root.mkdir()
        for name in self.current["source"]:
            target = root / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(preflight.read_source(ROOT, name))
        return root

    def output(self):
        self.serial += 1
        return self.out / ("audit-" + str(self.serial))

    def good_stdout(self, **changes):
        value = {"result": "PASS", "mode": "--audit", "project": "trillionnium-chain",
                 "packages": len(self.current["packages"]), "branch": "fixture-controls",
                 "remote_policy_mutated": False}
        value.update(changes)
        return (json.dumps(value, sort_keys=True) + "\n").encode()

    def controlled_audit(self, root, out=None):
        out = self.output() if out is None else out
        with patch.object(preflight, "_execute", return_value=(self.good_stdout(), b"", 0, False, None)):
            value = preflight.run_audit(root, out)
        return out, value

    @staticmethod
    def rewrite(path, value):
        path.write_text(json.dumps(value, sort_keys=True, indent=2) + "\n")

    def test_current_named_inventory_workspace_and_every_package_match(self):
        value = self.current
        roster = value["roster"]
        self.assertEqual(value["packages"], sorted(row["name"] for row in roster["packages"]))
        self.assertIn("trnm-sqlite-io-boundary", value["packages"])
        self.assertEqual(set(value["source"]), set(preflight.FIXED_SOURCES) | {
            row["path"] + "/Cargo.toml" for row in roster["packages"]})
        for row in roster["packages"]:
            self.assertEqual(row["path"], "trillionnium/crates/" + row["name"])
        self.assertEqual(preflight.identity(preflight.read_source(ROOT, preflight.LEGACY)),
                         preflight.LEGACY_IDENTITY)

    def test_actual_read_only_audit_round_trip_and_old_reader_remains_strict(self):
        out = self.output()
        result = preflight.run_audit(ROOT, out)
        self.assertEqual(result, preflight.require_audit(ROOT, out))
        self.assertEqual(result["packages"], self.current["packages"])
        self.assertEqual(result["package_count"], len(self.current["packages"]))
        receipt = json.loads((out / "receipt.json").read_bytes())
        self.assertEqual((receipt["exit_code"], receipt["timed_out"]), (0, False))
        with self.assertRaisesRegex(ValueError, "Read-only project audit preflight result differs"):
            historical.require_audit(out)

    def test_same_count_substitution_cannot_replace_a_versioned_named_member(self):
        root = self.fixture()
        inventory_path = root / "config/portability-inventory-v1.json"
        inventory = json.loads(inventory_path.read_bytes())
        row = inventory["packages"][0]
        old = row["package"]
        replacement = "trnm-unknown-same-count"
        row["package"], row["path"] = replacement, "trillionnium/crates/" + replacement
        self.rewrite(inventory_path, inventory)
        workspace = root / "trillionnium/Cargo.toml"
        workspace.write_text(workspace.read_text().replace('"crates/' + old + '"', '"crates/' + replacement + '"'))
        new = root / row["path"] / "Cargo.toml"
        new.parent.mkdir()
        new.write_text((root / ("trillionnium/crates/" + old + "/Cargo.toml")).read_text().replace(old, replacement))
        with self.assertRaisesRegex(ValueError, "Named portability inventory differs"):
            preflight.capture_roster(root)
        roster = json.loads((root / preflight.ROSTER).read_bytes())
        for item in roster["packages"]:
            if item["name"] == old:
                item.update(name=replacement, path=row["path"])
        self.rewrite(root / preflight.ROSTER, roster)
        with self.assertRaisesRegex(ValueError, "Versioned clock workspace roster changed"):
            preflight.capture_roster(root)

    def test_duplicate_missing_and_wrong_inventory_entries_are_refused(self):
        for change in ("duplicate", "missing", "path", "parent", "schema"):
            with self.subTest(change=change):
                root = self.fixture()
                path = root / "config/portability-inventory-v1.json"
                value = json.loads(path.read_bytes())
                if change == "duplicate":
                    value["packages"].append(copy.deepcopy(value["packages"][0]))
                elif change == "missing":
                    value["packages"].pop()
                elif change == "schema":
                    value["schema"] = "unversioned"
                else:
                    value["packages"][0]["path"] = "trillionnium/crates/other" if change == "path" else "trillionnium/crates/../other"
                self.rewrite(path, value)
                with self.assertRaises(ValueError):
                    preflight.capture_roster(root)

    def test_workspace_duplicate_exclusion_and_package_identity_are_refused(self):
        for change in ("duplicate", "missing", "exclude", "name", "version", "toml"):
            with self.subTest(change=change):
                root = self.fixture()
                workspace = root / "trillionnium/Cargo.toml"
                row = self.current["roster"]["packages"][0]
                if change == "duplicate":
                    workspace.write_text(workspace.read_text().replace("members = [", 'members = ["crates/' + row["name"] + '",', 1))
                elif change == "missing":
                    workspace.write_text(workspace.read_text().replace('"crates/' + row["name"] + '",', "", 1))
                elif change == "exclude":
                    workspace.write_text(workspace.read_text().replace("[workspace]", '[workspace]\nexclude = ["crates/' + row["name"] + '"]', 1))
                else:
                    package = root / row["path"] / "Cargo.toml"
                    text = package.read_text()
                    if change == "name":
                        text = text.replace('name = "' + row["name"] + '"', 'name = "different-package"', 1)
                    elif change == "version":
                        text = text.replace('version = "' + row["version"] + '"', 'version = "9.9.9"', 1)
                    else:
                        text += '\n[package]\nname = "duplicate-table"\n'
                    package.write_text(text)
                with self.assertRaises(ValueError):
                    preflight.capture_roster(root)

    def test_duplicate_json_keys_and_executing_or_historical_helper_changes_refuse(self):
        root = self.fixture()
        path = root / "config/portability-inventory-v1.json"
        path.write_text(path.read_text().replace("{", '{"schema": "duplicate",', 1))
        with self.assertRaisesRegex(ValueError, "Duplicate clock audit JSON key"):
            preflight.capture_roster(root)
        for name in (preflight.HELPER, preflight.LEGACY):
            with self.subTest(name=name):
                root = self.fixture()
                (root / name).write_bytes((root / name).read_bytes() + b"\n")
                with self.assertRaises(ValueError):
                    preflight.capture_roster(root)

    def test_source_files_parent_directories_and_root_aliases_are_refused(self):
        for kind in ("symlink", "hardlink", "parent", "root"):
            with self.subTest(kind=kind):
                root = self.fixture()
                path = root / "trillionnium/Cargo.toml"
                if kind in ("symlink", "hardlink"):
                    other = self.out / ("other-" + str(self.serial))
                    path.rename(other)
                    if kind == "symlink":
                        path.symlink_to(other)
                    else:
                        os.link(other, path)
                elif kind == "parent":
                    other = root / "renamed-workspace"
                    path.parent.rename(other)
                    (root / "trillionnium").symlink_to(other, target_is_directory=True)
                else:
                    linked = self.out / ("linked-" + str(self.serial))
                    linked.symlink_to(root, target_is_directory=True)
                    root = linked
                with self.assertRaises(ValueError):
                    preflight.capture_roster(root)
        for name in ("../Cargo.toml", "/Cargo.toml", "trillionnium//Cargo.toml", "trillionnium/./Cargo.toml", "bad\\path"):
            with self.subTest(path=name), self.assertRaises(ValueError):
                preflight.read_source(ROOT, name)

    def test_failure_receipts_timeouts_and_stderr_are_preserved(self):
        cases = ((7, False, None, b""), (-9, True, None, b"deadline"),
                 (None, False, "launch refused", b""), (0, False, None, b"unexpected stderr"))
        for code, timeout, error, stderr in cases:
            with self.subTest(code=code, timeout=timeout, error=error, stderr=stderr):
                root, out = self.fixture(), self.output()
                stdout = self.good_stdout()
                with patch.object(preflight, "_execute", return_value=(stdout, stderr, code, timeout, error)):
                    with self.assertRaises(ValueError):
                        preflight.run_audit(root, out)
                receipt = json.loads((out / "receipt.json").read_bytes())
                self.assertEqual((receipt["exit_code"], receipt["timed_out"], receipt["launch_error"]),
                                 (code, timeout, error))
                self.assertEqual((out / "stdout.raw").read_bytes(), stdout)
                self.assertEqual((out / "stderr.raw").read_bytes(), stderr)
                self.assertFalse((out / "validated.json").exists())

    def test_audit_count_type_project_mode_and_policy_are_not_substitutable(self):
        changes = [{"packages": value} for value in (28, 30, "29", 29.0, True)]
        changes += [{"result": "FAIL"}, {"mode": "--dev"}, {"project": "other"},
                    {"remote_policy_mutated": True}, {"remote_policy_mutated": 0}]
        for change in changes:
            with self.subTest(change=change):
                root, out = self.fixture(), self.output()
                with patch.object(preflight, "_execute", return_value=(self.good_stdout(**change), b"", 0, False, None)):
                    with self.assertRaisesRegex(ValueError, "Read-only named clock audit result differs"):
                        preflight.run_audit(root, out)

    def test_source_drift_during_audit_is_retained_and_refused(self):
        for mutation in ("whitespace", "invalid-package", "checker"):
            with self.subTest(mutation=mutation):
                root, out = self.fixture(), self.output()
                def execute(_root):
                    self.assertEqual(_root, root)
                    name = ("scripts/ci/project_boundary.py" if mutation == "checker" else
                            self.current["roster"]["packages"][0]["path"] + "/Cargo.toml")
                    path = root / name
                    suffix = b'\n[package]\nname="altered"\n' if mutation == "invalid-package" else b"\n"
                    path.write_bytes(path.read_bytes() + suffix)
                    return self.good_stdout(), b"", 0, False, None
                with patch.object(preflight, "_execute", side_effect=execute):
                    with self.assertRaisesRegex(ValueError, "Clock audit named source drift"):
                        preflight.run_audit(root, out)
                self.assertTrue((out / "receipt.json").is_file())
                self.assertNotEqual((out / "source-before.json").read_bytes(),
                                    (out / "source-after.json").read_bytes())

    def test_receipt_metadata_stream_binding_and_identity_types_are_strict(self):
        changes = ({"argv": ["true"]}, {"cwd": str(self.out)}, {"exit_code": False},
                   {"exit_code": 0.0}, {"timed_out": 0}, {"timeout_seconds": 30.0},
                   {"timeout_seconds": 31}, {"launch_error": "other"})
        root = self.fixture()
        for change in changes:
            with self.subTest(change=change):
                out, _ = self.controlled_audit(root)
                receipt = json.loads((out / "receipt.json").read_bytes())
                receipt.update(change)
                self.rewrite(out / "receipt.json", receipt)
                with self.assertRaises(ValueError):
                    preflight.require_audit(root, out)
        out, _ = self.controlled_audit(root)
        receipt = json.loads((out / "receipt.json").read_bytes())
        receipt["stdout"]["bytes"] = float(receipt["stdout"]["bytes"])
        self.rewrite(out / "receipt.json", receipt)
        with self.assertRaisesRegex(ValueError, "byte binding differs"):
            preflight.require_audit(root, out)
        for name in ("stdout.raw", "source-before.json", "source-after.json"):
            with self.subTest(name=name):
                out, _ = self.controlled_audit(root)
                (out / name).write_bytes((out / name).read_bytes() + b"\n")
                with self.assertRaisesRegex(ValueError, "byte binding differs"):
                    preflight.require_audit(root, out)

    def test_evidence_aliases_missing_snapshot_and_raw_duplicates_refuse(self):
        root = self.fixture()
        for kind in ("symlink", "hardlink", "snapshot", "duplicate"):
            with self.subTest(kind=kind):
                out, _ = self.controlled_audit(root)
                path = out / "stdout.raw"
                if kind in ("symlink", "hardlink"):
                    other = out / "actual.stdout"
                    path.rename(other)
                    if kind == "symlink":
                        path.symlink_to(other)
                    else:
                        os.link(other, path)
                elif kind == "snapshot":
                    (out / "source" / preflight.ROSTER).unlink()
                else:
                    path.write_bytes(path.read_bytes().replace(b"{", b'{"result":"FAIL",', 1))
                    receipt = json.loads((out / "receipt.json").read_bytes())
                    receipt["stdout"] = preflight.identity(path.read_bytes())
                    self.rewrite(out / "receipt.json", receipt)
                with self.assertRaises(ValueError):
                    preflight.require_audit(root, out)

    def test_execution_deadline_kills_group_and_preserves_output(self):
        process = unittest.mock.Mock(pid=456789, returncode=-9)
        process.communicate.side_effect = [subprocess.TimeoutExpired(preflight.COMMAND, 30), (b"partial", b"timeout")]
        with patch.object(preflight.subprocess, "Popen", return_value=process) as popen:
            with patch.object(preflight.os, "killpg") as kill:
                result = preflight._execute(ROOT)
        self.assertEqual(result, (b"partial", b"timeout", -9, True, None))
        self.assertEqual(popen.call_args.args[0], preflight.COMMAND)
        self.assertEqual(popen.call_args.kwargs["cwd"], ROOT)
        self.assertTrue(popen.call_args.kwargs["start_new_session"])
        self.assertEqual(process.communicate.call_args_list[0].kwargs, {"timeout": 30})
        kill.assert_called_once_with(process.pid, preflight.signal.SIGKILL)


if __name__ == "__main__":
    unittest.main()
