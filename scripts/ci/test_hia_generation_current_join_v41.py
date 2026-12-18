#!/usr/bin/env python3
"""Refusal controls for the V41 evidence join; no native execution is simulated."""
from __future__ import annotations

import copy
import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import join_generation_current_consumers_v41 as join
import test_hia_generation_current_consumers_v41 as contexts


def groups():
    complete = contexts.synthetic_contexts()
    for name, _, mode in join.runner.CONTEXTS:
        for kind, suite in complete[name]["suites"].items():
            suite.update(ignored_registry=["retained::ignored"],
                         features=contexts.feature_closure(mode, kind),
                         original_test_profile={"test": True, "debug_assertions": True,
                             "overflow_checks": True, "opt_level": "3" if kind == "node" else "0"})
    result = {}
    for group, short in join.GROUP_KEYS.items():
        requested = [name for name, _, _ in join.runner.contexts_for_group(group)]
        report = {"schema": "trnm.generation-current-consumers-public-ci.v41", "status": join.runner.GROUP_SUCCESS,
            "group": group, "output_root": "/tmp/gc41-123-1-" + short + "/current", "expected_head": "a" * 40,
            "requested_contexts": requested, "requested_contexts_qualified": True,
            "source_and_registry_intervals_unchanged": True, **{name: False for name in join.FALSE_FLAGS},
            "contexts": {name: copy.deepcopy(complete[name]) for name in requested}}
        result[group] = {"report": report, **{name: {"control_data_only": True}
                            for name in ("registry", "extra", "metadata", "tools")}}
    return result


class GroupAdmission(unittest.TestCase):
    def test_only_the_exact_two_groups_cover_fifteen_unique_contexts(self):
        value = groups()
        for group, short in join.GROUP_KEYS.items():
            join.admit_group(value[group]["report"], group, "a" * 40, "gc41-123-1-" + short)
        self.assertEqual(len(join.merge_groups(value)), 15)
        self.assertEqual(sum(len(item["report"]["contexts"]) for item in value.values()), 16)
        self.assertEqual(len(join.runner.contexts_for_group("singletons")), 7)
        self.assertEqual(len(join.runner.contexts_for_group("combinations")), 9)

    def test_failed_incomplete_or_globally_promoted_groups_are_refused(self):
        report = groups()["singletons"]["report"]
        changes = {"status": ("FAIL", join.runner.SUCCESS, None), "group": ("all", "combinations"),
                   "expected_head": ("b" * 40,), "output_root": ("/tmp/foreign/current",)}
        for key, values in changes.items():
            for value in values:
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    join.admit_group({**report, key: value}, "singletons", "a" * 40, "gc41-123-1-s")
        for missing in report["requested_contexts"]:
            changed = copy.deepcopy(report)
            del changed["contexts"][missing]
            with self.subTest(missing=missing), self.assertRaises(ValueError):
                join.admit_group(changed, "singletons", "a" * 40, "gc41-123-1-s")

    def test_final_boolean_flags_require_literal_values_and_fields(self):
        report = groups()["singletons"]["report"]
        for key in (*join.FALSE_FLAGS, "requested_contexts_qualified", "source_and_registry_intervals_unchanged"):
            for value in (None, "true", "false", 0, 1, 0.0, 1.0, [], {}):
                with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                    join.admit_group({**report, key: value}, "singletons", "a" * 40, "gc41-123-1-s")
            changed = dict(report)
            del changed[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                join.admit_group(changed, "singletons", "a" * 40, "gc41-123-1-s")

    def test_a_missing_group_or_different_registry_tools_or_source_is_refused(self):
        value = groups()
        for missing in value:
            with self.assertRaises(ValueError):
                join.merge_groups({key: item for key, item in value.items() if key != missing})
        for key in ("registry", "extra", "metadata", "tools"):
            changed = groups()
            changed["combinations"][key]["changed"] = True
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "domains"):
                join.merge_groups(changed)

    def test_every_pair_and_triple_requires_the_exact_singleton_registry_union(self):
        for mode, roles in join.runner.MODES.items():
            if len(roles) < 2:
                continue
            for kind in join.runner.PACKAGES:
                changed = groups()
                for backend in ("direct", "selfhost"):
                    suite = changed["combinations"]["report"]["contexts"][backend + "-" + mode]["suites"][kind]
                    suite["registry"].append("unreviewed::combined_only")
                    suite["registry"].sort()
                    suite["executed"]["registered"] += 1
                    suite["executed"]["passed"] += 1
                    suite["executed"]["tests"].append("unreviewed::combined_only")
                with self.subTest(mode=mode, kind=kind), self.assertRaisesRegex(ValueError, "singleton union"):
                    join.merge_groups(changed)

    def test_repeated_default_and_backend_observations_must_match(self):
        changed = groups()
        changed["combinations"]["report"]["contexts"]["current-default"]["suites"]["node"]["features"] = ["foreign"]
        with self.assertRaisesRegex(ValueError, "Repeated"):
            join.merge_groups(changed)
        changed = groups()
        changed["combinations"]["report"]["contexts"]["selfhost-verify-dispatch-payment"]["suites"]["node"]["registry"][0] = "other::test"
        with self.assertRaisesRegex(ValueError, "registries differ"):
            join.merge_groups(changed)

    def test_source_normalization_removes_only_the_checked_host_location(self):
        source = {"context": {"root": "/first", "head": "a" * 40, "tree": "b" * 40, "clean_worktree": True},
                  "all_active_sources_match_genuine_git_blobs": True,
                  "sources": {"source.rs": join.identity(b"actual-source-control")},
                  "git_bindings": {"source.rs": {"blob": "c" * 40, "mode": "100644"}}}
        other = copy.deepcopy(source)
        other["context"]["root"] = "/second"
        self.assertEqual(join.source_domain(source, "a" * 40, "/first"), join.source_domain(other, "a" * 40, "/second"))
        with self.assertRaises(ValueError):
            join.source_domain(source, "b" * 40, "/first")
        with self.assertRaises(ValueError):
            join.source_domain(source, "a" * 40, "/second")
        other["sources"]["source.rs"] = join.identity(b"changed")
        self.assertNotEqual(join.source_domain(source, "a" * 40, "/first"), join.source_domain(other, "a" * 40, "/second"))


class ArchiveAndCommandAdmission(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="v41-join-controls-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name).resolve()
        self.stem = "gc41-123-1-s"
        self.serial = 0

    def archive(self, payloads, *, extra=(), inventory_change=None):
        self.serial += 1
        path = self.root / ("control-" + str(self.serial) + ".tar.gz")
        inventory = {name: {"kind": "file", **join.identity(raw)} for name, raw in payloads.items()}
        if inventory_change:
            inventory_change(inventory)
        rows = [(self.stem + "/" + name, raw) for name, raw in payloads.items()]
        rows.append((self.stem + "/artifact-members.json", json.dumps(inventory).encode()))
        with tarfile.open(path, "w:gz") as archive:
            for name, raw in rows:
                item = tarfile.TarInfo(name)
                item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw))
            for name, kind, raw in extra:
                item = tarfile.TarInfo(name)
                item.type = kind
                if kind == tarfile.SYMTYPE:
                    item.linkname = "/outside/evidence"
                else:
                    item.size = len(raw)
                archive.addfile(item, io.BytesIO(raw) if item.size else None)
        Path(str(path) + ".sha256").write_text(join.runner.ordinary(path)["sha256"] + "  " + path.name + "\n")
        return path

    def test_regular_data_is_read_without_extracting_any_archive_path(self):
        path = self.archive({"current/result.json": b'{"control_data_only":true}'})
        checked = join.ArchiveEvidence(path, self.stem)
        self.assertEqual(checked.json("current/result.json"), {"control_data_only": True})
        self.assertFalse((self.root / self.stem).exists())
        self.assertEqual(checked.absolute("/tmp/" + self.stem + "/current/result.json"), "current/result.json")
        for foreign in ("/outside/evidence", "/tmp/" + self.stem + "/../other", "current/result.json"):
            with self.assertRaises(ValueError):
                checked.absolute(foreign)

    def test_inventory_sidecar_and_raw_stream_mutations_are_refused(self):
        path = self.archive({"current/result.json": b"{}"}, inventory_change=lambda value: value.clear())
        with self.assertRaisesRegex(ValueError, "inventory"):
            join.ArchiveEvidence(path, self.stem)
        path = self.archive({"current/result.json": b"{}"})
        Path(str(path) + ".sha256").write_text("0" * 64 + "  " + path.name + "\n")
        with self.assertRaisesRegex(ValueError, "sidecar"):
            join.ArchiveEvidence(path, self.stem)

    def test_final_reader_source_archive_or_python_interval_invalidates_prior_claims(self):
        path = self.archive({"current/result.json": b"{}"})
        archive = join.ArchiveEvidence(path, self.stem)
        python = self.root / "inert-reader-identity"
        python.write_bytes(b"control only, never executed")
        python_before = {"path": str(python), **join.runner.ordinary(python)}
        before = {"source_control_only": {"reader.py": join.identity(b"reviewed-reader")}}
        def claimed():
            return {"status": join.runner.SUCCESS, "source_and_registry_intervals_unchanged": False,
                    "current_complete_active_libraries_qualified": True,
                    "current_verify_dispatch_payment_composition_qualified": True}
        for changed in ({"source_control_only": {}}, None):
            result = claimed()
            with patch.object(join.inputs, "source_snapshot", return_value=changed):
                join.finish_intervals(result, "a" * 40, self.root, before, {"control": archive}, python_before)
            self.assertEqual(result["status"], "FAIL")
            self.assertIs(result["current_complete_active_libraries_qualified"], False)
            self.assertIs(result["current_verify_dispatch_payment_composition_qualified"], False)
        python.write_bytes(b"changed reader binary")
        result = claimed()
        with patch.object(join.inputs, "source_snapshot", return_value=before):
            join.finish_intervals(result, "a" * 40, self.root, before, {"control": archive}, python_before)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("Python changed", result["interval_failure"])
        path.write_bytes(path.read_bytes() + b"changed archive")
        result = claimed()
        join.finish_intervals(result, "a" * 40, self.root, None, {"control": archive}, None)
        self.assertEqual(result["status"], "FAIL")
        self.assertIn("archive changed", result["interval_failure"])
        result = claimed()
        join.finish_intervals(result, "a" * 40, self.root, None, {}, None)
        self.assertEqual(result["status"], "FAIL")
        self.assertIs(result["source_and_registry_intervals_unchanged"], False)

    def test_duplicate_foreign_escaping_and_linked_archive_members_are_refused(self):
        for name, kind in ((self.stem + "/current/result.json", tarfile.REGTYPE),
                           ("other/result.json", tarfile.REGTYPE), (self.stem + "/../other.json", tarfile.REGTYPE),
                           (self.stem + "/linked", tarfile.SYMTYPE)):
            path = self.archive({"current/result.json": b"{}"}, extra=[(name, kind, b"{}")])
            with self.subTest(name=name), self.assertRaises(ValueError):
                join.ArchiveEvidence(path, self.stem)

    def test_unique_json_rejects_duplicates_and_nonfinite_numbers(self):
        for raw in (b'{"status":"FAIL","status":"PASS"}', b'{"value":NaN}', b'{"value":Infinity}'):
            with self.assertRaises(ValueError):
                join.unique_json(raw)

    def test_a_coherently_rehashed_fake_elf_is_still_refused_by_actual_machine_reader(self):
        name = "current/control/retained-target/debug/deps/inert"
        path = self.archive({name: b"this is inert data, not an ELF"})
        checked = join.ArchiveEvidence(path, self.stem)
        with self.assertRaises(ValueError):
            checked.replay_images({name: {"mode": "payment", "objects": []}})
        with self.assertRaisesRegex(ValueError, "missing"):
            checked.replay_images({name + "-missing": {"mode": "default", "objects": []}})

    def test_raw_command_requires_success_exact_arguments_and_unchanged_actual_tool(self):
        prefix = "current/control/commands/execute/"
        stdout, stderr = b"control: ordinary raw text", b""
        tool = join.identity(b"inert executable identity")
        row = {"argv": ["/captured/executable", "--test-threads=1", "--format", "pretty"], "cwd": "/captured/source",
               "exit_code": 0, "timed_out": False, "tool_before": tool, "tool_after": tool,
               "stdout": join.identity(stdout), "stderr": join.identity(stderr)}
        def evidence(value):
            path = self.archive({prefix + "command.json": json.dumps(value).encode(),
                                 prefix + "stdout.raw": stdout, prefix + "stderr.raw": stderr})
            return join.ArchiveEvidence(path, self.stem)
        self.assertEqual(join.command(evidence(row), "current/control", "execute", row["argv"], row["cwd"], tool), stdout)
        for key, value in (("exit_code", 1), ("exit_code", False), ("exit_code", "0"), ("timed_out", 0),
                           ("timed_out", True), ("argv", row["argv"] + ["selected::test"]), ("cwd", "/other"),
                           ("tool_after", join.identity(b"changed")), ("stdout", join.identity(b"changed"))):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                join.command(evidence({**row, key: value}), "current/control", "execute", row["argv"], row["cwd"], tool)


if __name__ == "__main__":
    unittest.main()
