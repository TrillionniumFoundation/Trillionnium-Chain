#!/usr/bin/env python3
"""New native31 boundaries over an actual complete source admission.

Mutations are refusal data, not native results or replacements for source
readers. The normal entry admits the genuine checkout before and after tests.
"""
from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
import hia_native31_current_graph_v1 as graph
import hia_native31_current_compat_v1 as compat
import hia_native31_current_join_v1 as join
import hia_native31_current_retained_controls_v1 as retained
import hia_native31_current_test_support_v1 as support


def changed_host(value):
    """Explicit fixture: change locations/full9 only, keeping every byte/mode."""
    current = value["complete_current_admission"]
    for row in current["complete_source_capture"].values():
        for index in (0, 1, 5, 6, 7, 8):
            row["physical"][index] += 100
    finite = current["current_source_transformations"]["finite_static_epoch"]
    for name in finite:
        finite[name] = {key: copy.deepcopy(current["complete_source_capture"][name][key])
                        for key in ("bytes", "sha256", "physical")}
    for name, row in value["namespace_sources"].items():
        if name in graph.NAMESPACE_PYTHON:
            value["namespace_sources"][name] = copy.deepcopy(current["complete_source_capture"][name])
        else:
            for index in (0, 1, 5, 6, 7, 8):
                row["physical"][index] += 100
    for key, git in (("current", current["complete_current_git"]),
                     ("public", current["original_public_v65_admission"]["complete_public_git"])):
        git["index"]["path"] = "/explicit-other-host/" + key + "/.git/index"
        for index in (0, 1, 5, 6, 7, 8):
            git["index"]["physical"][index] += 100
        git["index"]["sha256"] = git["index_bytes"]["sha256"] = "c" * 64
        git["streams"]["refs"]["sha256"] = "d" * 64
    current["original_public_v65_admission"]["original_binding"]["sha256"] = "e" * 64
    return value


class CompleteSourceBinding(unittest.TestCase):
    def setUp(self):
        self.original = support.graph()

    def test_actual_graph_keeps_all_complete_sources_and_full_false_scope(self):
        value = graph.graph_binding(self.original)
        current = self.original["complete_current_admission"]
        self.assertEqual(set(value["current"]["complete_source_capture"]),
                         set(current["complete_source_capture"]))
        self.assertEqual(len(value["current"]["current_source_transformations"]["finite_static_epoch"]), 35)
        self.assertEqual(set(value["namespace_sources"]), set(graph.NAMESPACE_SOURCES))
        for field in ("native_execution_qualified", "historical_execution_qualifies_current", "production_activation"):
            self.assertIs(self.original[field], False)

    def test_explicit_host_fields_preserve_complete_binding(self):
        other = changed_host(copy.deepcopy(self.original))
        self.assertNotEqual(other, self.original)
        self.assertEqual(graph.graph_binding(other), graph.graph_binding(self.original))
        graph.require_same_content(self.original, other)
        finite = graph.graph_binding(other)["current"]["current_source_transformations"]["finite_static_epoch"]
        self.assertTrue(all(set(row) == {"bytes", "sha256", "git_blob", "mode"} for row in finite.values()))

    def test_nested_static_observation_must_match_actual_capture(self):
        name = next(iter(self.original["complete_current_admission"]
                         ["current_source_transformations"]["finite_static_epoch"]))
        for target in ("nested", "capture"):
            other = copy.deepcopy(self.original)
            current = other["complete_current_admission"]
            row = (current["current_source_transformations"]["finite_static_epoch"][name]
                   if target == "nested" else current["complete_source_capture"][name])
            row["physical"][1] += 1
            with self.subTest(target=target), self.assertRaises(ValueError):
                graph.graph_binding(other)

    def test_static_missing_unknown_boolean_mode_and_bytes_refused(self):
        name = next(iter(self.original["complete_current_admission"]
                         ["current_source_transformations"]["finite_static_epoch"]))
        for mutation in ("missing", "unknown", "boolean", "mode", "bytes"):
            other = copy.deepcopy(self.original)
            current = other["complete_current_admission"]
            rows = current["current_source_transformations"]["finite_static_epoch"]
            if mutation == "missing":
                del rows[name]
            elif mutation == "unknown":
                rows[name]["unknown"] = None
            elif mutation == "boolean":
                rows[name]["physical"][0] = True
            else:
                row = current["complete_source_capture"][name]
                if mutation == "mode":
                    row["physical"][2] = 0o100755
                    entry = current["complete_current_git_entries"][name]
                    current["complete_current_git_entries"][name] = type(entry)(("100755", *entry[1:]))
                    if name in current["source_modes"]:
                        current["source_modes"][name] = 0o755
                else:
                    row["bytes"] += 1
                    row["identity"]["bytes"] += 1
                    row["physical"][4] += 1
                    row["sha256"] = row["identity"]["sha256"] = "a" * 64
                    row["identity"]["git_blob"] = "b" * 40
                    entry = current["complete_current_git_entries"][name]
                    current["complete_current_git_entries"][name] = type(entry)((*entry[:2], "b" * 40, *entry[3:]))
                    for source_map in current["source_maps"].values():
                        if name in source_map:
                            source_map[name] = copy.deepcopy(row["identity"])
                rows[name] = {key: copy.deepcopy(row[key]) for key in ("bytes", "sha256", "physical")}
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                graph.graph_binding(other)

    def test_namespace_and_runtime_keep_full_current_capture(self):
        for name in (*graph.NAMESPACE_PYTHON, *graph.RUNTIME_SOURCE_PINS, *graph.DYNAMIC_READER_SOURCES):
            other = copy.deepcopy(self.original)
            del other["complete_current_admission"]["complete_source_capture"][name]
            with self.subTest(missing=name), self.assertRaises(ValueError):
                graph.graph_binding(other)
        other = copy.deepcopy(self.original)
        other["namespace_sources"][graph.SELF]["physical"][1] += 1
        with self.assertRaises(ValueError):
            graph.graph_binding(other)

    def test_workflow_and_readme_have_explicit_byte_mode_bindings(self):
        self.assertEqual(len(graph.NAMESPACE_RESOURCES), 2)
        for name in graph.NAMESPACE_RESOURCES:
            other = copy.deepcopy(self.original)
            other["namespace_sources"][name]["sha256"] = "0" * 64
            with self.subTest(resource=name), self.assertRaises(ValueError):
                graph.graph_binding(other)
        other = copy.deepcopy(self.original)
        other["cross_host_binding"]["current"]["production_source_count"] += 1
        with self.assertRaises(ValueError):
            graph.graph_binding(other)


class CompleteMetadataBinding(unittest.TestCase):
    def setUp(self):
        self.graph = support.graph()
        self.metadata = support.metadata(self.graph)

    def test_complete_actual_graph_accepts_only_complete_metadata_shape(self):
        self.assertEqual(compat.metadata_profile(self.graph, self.metadata), compat.profile(self.graph))
        self.assertFalse(self.metadata["complete_thirty_six_qualified"])
        self.assertFalse(self.metadata["native_execution_qualified"])

    def test_wrong_head_and_every_binding_identity_field_are_refused(self):
        changes = (
            lambda row: row.update(producer_head="0" * 40),
            lambda row: row["complete_source_binding"].update(sha256="0" * 64),
            lambda row: row["complete_source_binding"].update(bytes=row["complete_source_binding"]["bytes"] + 1),
            lambda row: row["normalized_graph"].update(sha256="0" * 64),
            lambda row: row["normalized_graph"].update(bytes=row["normalized_graph"]["bytes"] + 1),
            lambda row: row["normalized_graph"].update(bytes=True),
            lambda row: row["complete_source_binding"].update(unobserved=None),
            lambda row: row.pop("complete_source_binding"),
            lambda row: row.update(unobserved=None),
        )
        for index, change in enumerate(changes):
            value = copy.deepcopy(self.metadata)
            change(value)
            with self.subTest(index=index), self.assertRaises(ValueError):
                compat.metadata_profile(self.graph, value)

    def test_metadata_cannot_promote_native_historical_or_thirty_six_scope(self):
        for field in ("native_feature_default_enabled", "complete_thirty_six_qualified",
                      "historical_execution_qualifies_current", "native_execution_qualified"):
            for value in (True, 0, 1, "false", None):
                row = copy.deepcopy(self.metadata)
                row[field] = value
                with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                    compat.metadata_profile(self.graph, row)

    def test_portable_metadata_removes_only_two_validated_locations(self):
        root = self.metadata["workspace_root"].removesuffix("/trillionnium")
        prepared = {"schema": join.inputs.SCHEMA, "producer_graph": self.graph, "workspace_members": 30,
                    "producer_metadata": self.metadata, "env": {"CARGO_HOME": self.metadata["cargo_home"]}}
        expected = {key: value for key, value in self.metadata.items() if key not in ("workspace_root", "cargo_home")}
        self.assertEqual(join.metadata_domain(prepared, root), expected)
        for field in ("workspace_root", "cargo_home"):
            other = copy.deepcopy(prepared)
            other["producer_metadata"][field] = "/a/different/valid/location"
            with self.subTest(field=field), self.assertRaises(ValueError):
                join.metadata_domain(other, root)

    def test_requested_head_must_match_each_complete_admitted_graph(self):
        head = self.graph["producer_head"]
        prepared = {"status": "PASS", "schema": join.inputs.SCHEMA, "source_unchanged": True,
                    "expected_head": head, "root": str(support.ROOT), "rust_commit": join.inputs.RUST,
                    "producer_graph": self.graph, "workspace_members": 30}
        self.assertIs(join.admit_prepared(prepared, head, str(support.ROOT), self.graph), prepared)
        wrong = "0" * 40
        with self.assertRaises(ValueError):
            join.admit_prepared({**prepared, "expected_head": wrong}, wrong, str(support.ROOT), self.graph)


class InertCommandEvidence:
    """Raw refusal data only; no process or archive qualification is claimed."""
    def __init__(self, payload):
        self.payload = payload
        self.files = {name: graph.identity(raw) for name, raw in payload.items()}

    def read(self, name):
        return self.payload[name]

    def json(self, name):
        return json.loads(self.read(name))


def command_fixture(change=None):
    commands = (("one-original-command", "unchanged-original.py"),)
    root, directory = "/explicit-inert-checkout", "current/inert-controls"
    python = {"path": "/explicit-inert-tool/python3", **graph.identity(b"inert tool identity")}
    label, script = commands[0]
    stdout, stderr = b"inert control output\n", b""
    tool = {key: python[key] for key in ("bytes", "sha256")}
    row = {"argv": [python["path"], "-B", root + "/scripts/ci/" + script, "-v"],
           "cwd": root, "exit_code": 0, "timed_out": False, "timeout_seconds": 180,
           "tool_before": tool, "tool_after": copy.deepcopy(tool),
           "stdout": graph.identity(stdout), "stderr": graph.identity(stderr)}
    if change:
        change(row)
    prefix = directory + "/commands/" + label + "/"
    evidence = InertCommandEvidence({prefix + "command.json": graph.canonical(row),
                                    prefix + "stdout.raw": stdout, prefix + "stderr.raw": stderr})
    proof = {"declared_commands": [list(item) for item in commands],
             "commands": {label: {name: evidence.files[prefix + name]
                                  for name in ("command.json", "stdout.raw", "stderr.raw")}}}
    return evidence, directory, proof, commands, root, python, join.command


class OriginalCommandBoundaries(unittest.TestCase):
    def test_original_twelve_commands_and_four_current_entries_are_explicit(self):
        self.assertEqual(len(retained.COMMANDS), 12)
        self.assertEqual(len({name for name, _ in retained.COMMANDS}), 12)
        self.assertEqual(len({name for _, name in retained.COMMANDS}), 11)
        self.assertEqual(len(retained.CURRENT_COMMANDS), 4)
        retained.check_commands(*command_fixture())

    def test_original_deadlines_and_full_argv_cannot_change(self):
        for limit in (True, False, None, 0, 179, 181, "180"):
            with self.subTest(limit=limit), self.assertRaises(ValueError):
                retained.check_commands(*command_fixture(lambda row: row.update(timeout_seconds=limit)))
        for change in (
            lambda row: row["argv"].append("--filtered"),
            lambda row: row.update(cwd="/another/checkout"),
            lambda row: row.update(exit_code=True),
            lambda row: row.update(timed_out=True),
            lambda row: row["tool_after"].update(sha256="0" * 64),
            lambda row: row["stdout"].update(sha256="0" * 64),
        ):
            with self.assertRaises(ValueError):
                retained.check_commands(*command_fixture(change))

    def test_complete_command_and_raw_stream_domains_cannot_be_truncated(self):
        args = command_fixture()
        del args[2]["commands"]["one-original-command"]
        with self.assertRaises(ValueError):
            retained.check_commands(*args)
        args = command_fixture()
        args[2]["declared_commands"][0][1] = "another-script.py"
        with self.assertRaises(ValueError):
            retained.check_commands(*args)
        args = command_fixture()
        prefix = args[1] + "/commands/one-original-command/"
        args[0].files[prefix + "stdout.raw"] = graph.identity(b"changed raw stream")
        with self.assertRaises(ValueError):
            retained.check_commands(*args)


class RealFileIntervals(unittest.TestCase):
    def test_original_regular_bytes_modes_and_link_refusals(self):
        with tempfile.TemporaryDirectory(prefix="native31-source-control-") as temporary:
            directory = Path(temporary).resolve(strict=True)
            path = directory / "ordinary.py"
            path.write_bytes(b"ordinary complete bytes\n")
            path.chmod(0o644)
            before = retained.streamed_source(path)
            self.assertEqual(before, retained.streamed_source(path))
            linked = directory / "alias.py"
            linked.symlink_to(path)
            with self.assertRaises(ValueError):
                retained.streamed_source(linked)
            linked.unlink()
            os.link(path, linked)
            with self.assertRaises(ValueError):
                retained.streamed_source(path)
            linked.unlink()

    def test_same_value_write_during_real_descriptor_read_is_refused(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory(prefix="native31-source-rewrite-") as temporary:
            path = Path(temporary).resolve(strict=True) / "ordinary.py"
            data = b"same original bytes\n"
            path.write_bytes(data)
            original = retained.streamed_source(path)
            original_fdopen = os.fdopen

            class Reading:
                def __init__(self, fd, mode):
                    self.stream = original_fdopen(fd, mode)
                    self.changed = False

                def __enter__(self):
                    self.stream.__enter__()
                    return self

                def __exit__(self, *args):
                    return self.stream.__exit__(*args)

                def fileno(self):
                    return self.stream.fileno()

                def read(self, count=-1):
                    result = self.stream.read(count)
                    if not self.changed:
                        self.changed = True
                        with path.open("r+b") as target:
                            target.write(data)
                            target.flush()
                            os.fsync(target.fileno())
                        observed = path.stat()
                        os.utime(path, ns=(observed.st_atime_ns, original["physical"][5] + 1))
                    return result

            with patch.object(retained.os, "fdopen", Reading):
                with self.assertRaises(ValueError):
                    retained.streamed_source(path)
            self.assertEqual(path.read_bytes(), data)
            self.assertNotEqual(retained.streamed_source(path)["physical"], original["physical"])


if __name__ == "__main__":
    with support.interval():
        unittest.main()
