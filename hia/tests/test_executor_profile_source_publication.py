"""Finite envelope and transaction controls; these do not execute native producers."""
from __future__ import annotations
import copy
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from hia.platform.executor_profile_source_v1 import publish as p


def file_row(raw, mode=0o644):
    return {**p.identity(raw), "mode": mode}


def committed_outputs(names):
    captured, entries = {}, {}
    environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                       GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0", LC_ALL="C")
    for name in sorted(set(names)):
        raw_entry = p.history.git(p.ROOT, "ls-tree", "-z", p.history.BASELINE_COMMIT, "--", name)
        rows = raw_entry.split(b"\0")
        assert len(rows) == 2 and not rows[-1]
        metadata, actual_name = rows[0].split(b"\t", 1)
        mode, kind, oid = metadata.split()
        assert mode == b"100644" and kind == b"blob" and actual_name.decode() == name
        size = int(p.history.git(p.ROOT, "cat-file", "-s", oid.decode()))
        assert 0 <= size <= p.MAX_FILE_BYTES
        result = subprocess.run(["git", "--no-replace-objects", "cat-file", "blob", oid.decode()],
                                cwd=p.ROOT, env=environment, capture_output=True, timeout=30)
        assert result.returncode == 0 and len(result.stdout) == size
        raw = result.stdout
        assert p.history.object_id("blob", raw) == oid.decode()
        captured[name] = (raw, file_row(raw))
        entries[name] = {"git_blob": oid.decode(), "git_mode": "100644"}
    return captured, entries


def reference():
    value = {"native": "unchanged genuine receipt", "count": 1}
    raw = p.encoded(value)
    return {"path": "fixture/native.json", "identity": p.identity(raw),
            "git_blob": p.history.object_id("blob", raw), "git_mode": "100644",
            "physical_mode": 0o644, "content": value}


def arguments():
    sources = {"fixture/input.py": file_row(b"actual input"),
               p.SELF: file_row(b"actual publisher")}
    return ("worker", "fixture", reference(), sources, sources,
            {"fixture/archive.hex": file_row(b"213c617263683e0a\n")}, {},
            {"path": p.SELF, **sources[p.SELF]})


class ProfileSourceEnvelopeDataControls(unittest.TestCase):
    def test_full_native_receipt_and_current_sources_are_separate(self):
        args = arguments()
        value = p.envelope(*args)
        self.assertEqual(value["baseline_manifest"], args[2])
        self.assertEqual(value["sources"], args[3])
        self.assertEqual(value["baseline_commit"], p.history.BASELINE_COMMIT)
        self.assertIs(value["scope"]["current_native_emission_claimed"], False)
        self.assertIs(value["scope"]["ordinary_node_execution_claimed"], False)
        value["baseline_manifest"]["content"]["count"] = 2
        value["sources"]["fixture/input.py"]["bytes"] = 0
        self.assertEqual(args[2]["content"]["count"], 1)
        self.assertNotEqual(args[3]["fixture/input.py"]["bytes"], 0)

    def test_pin_shape_and_paths_reject_coercions_or_aliases(self):
        original = file_row(b"input")
        changes = ({"bytes": True}, {"bytes": -1}, {"mode": True}, {"mode": 0o100644},
                   {"sha256": "0" * 63}, {"sha256": "G" * 64}, {"extra": 1})
        for change in changes:
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.pin_shape({**original, **change})
        for name in ("../escape", "/absolute", "a//b", "./a", "a/../b", ""):
            with self.subTest(name=name), self.assertRaises(ValueError):
                p.relative(name)

    def test_group_binding_publisher_and_native_cycle_rejections(self):
        for kind in ("source", "missing", "publisher", "cycle"):
            args = list(copy.deepcopy(arguments()))
            if kind == "source":
                args[3] = copy.deepcopy(args[3]); args[3]["fixture/input.py"]["bytes"] += 1
            elif kind == "missing":
                args[4] = {p.SELF: args[4][p.SELF]}
            elif kind == "publisher":
                args[7]["sha256"] = "0" * 64
            else:
                args[5] = {"fixture/input.py": args[3]["fixture/input.py"]}
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                p.envelope(*args)

    def test_canonical_c1_reference_and_exact_json_rejections(self):
        for change in ({"git_blob": "0" * 40}, {"git_mode": "100755"},
                       {"physical_mode": 0o600}, {"identity": p.identity(b"wrong")}, {"extra": 1}):
            args = list(arguments()); args[2] = {**args[2], **change}
            with self.subTest(change=change), self.assertRaises(ValueError):
                p.envelope(*args)
        for raw in (b'{"a":1,"a":2}', b'{"a":NaN}', b'{"a":1}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                p.canonical_json(raw)
        self.assertFalse(p.same_value({"value": True}, {"value": 1}))

    def test_exact_manifest_constant_projection(self):
        before, after = b"native receipt\n", b"new full source envelope\n"
        binding = ('// original\npub const MANIFEST_SHA256: &str =\n    "' +
                   p.identity(before)["sha256"] + '";\npub const MANIFEST_BYTES: usize = ' +
                   str(len(before)) + ';\npub const ABI: u32 = 7;\n').encode()
        result = p.manifest_constants(binding, before, after)
        self.assertIn(p.identity(after)["sha256"].encode(), result)
        self.assertIn(("MANIFEST_BYTES: usize = " + str(len(after))).encode(), result)
        self.assertTrue(result.endswith(b"pub const ABI: u32 = 7;\n"))
        invalid = (binding.replace(b"MANIFEST_SHA256", b"OTHER_SHA256"), binding + binding,
                   binding.replace(("= " + str(len(before)) + ";").encode(), b"= 999;"))
        for raw in invalid:
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                p.manifest_constants(raw, before, after)

    def test_read_rejects_hardlinks_and_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / "source"; source.write_bytes(b"source"); source.chmod(0o644)
            os.link(source, root / "hard")
            with self.assertRaises(ValueError): p.read(root, "source")
            (root / "hard").unlink()
            (root / "sym").symlink_to(source)
            with self.assertRaises(ValueError): p.read(root, "sym")

    def transaction(self, callback):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            for name, raw in {"a": b"old a", "b": b"old b", "input": b"input"}.items():
                path = root / name; path.write_bytes(raw); path.chmod(0o644)
            old = p.capture(root, ("a", "b")); inputs = p.capture(root, ("input",))
            callback(root, old, inputs)
            self.assertEqual(p.read(root, "input"), inputs["input"])
            self.assertFalse(list(root.glob(".profile-epoch-*")))

    def test_owned_install_verifies_both_outputs(self):
        def run(root, old, inputs):
            result = p.install_files(root, {"a": b"new a", "b": b"new b"}, old, inputs,
                                     lambda: {"verified": True})
            self.assertEqual(result, {"verified": True})
            self.assertEqual((root / "a").read_bytes(), b"new a")
            self.assertEqual((root / "b").read_bytes(), b"new b")
        self.transaction(run)

    def test_final_refusal_restores_every_owned_output(self):
        def run(root, old, inputs):
            def refuse(): raise ValueError("actual final refusal")
            with self.assertRaisesRegex(ValueError, "actual final refusal"):
                p.install_files(root, {"a": b"new a", "b": b"new b"}, old, inputs, refuse)
            for name, (raw, row) in old.items():
                self.assertEqual(p.read(root, name)[0], raw)
                self.assertEqual(p.read(root, name)[1]["mode"], row["mode"])
        self.transaction(run)

    def test_concurrent_destination_is_preserved_and_other_restore_attempted(self):
        def run(root, old, inputs):
            def refuse():
                (root / "b").write_bytes(b"external concurrent edit")
                raise ValueError("refuse after external edit")
            with self.assertRaisesRegex(ValueError, "refuse after external edit") as caught:
                p.install_files(root, {"a": b"new a", "b": b"new b"}, old, inputs, refuse)
            self.assertEqual((root / "a").read_bytes(), old["a"][0])
            self.assertEqual((root / "b").read_bytes(), b"external concurrent edit")
            self.assertTrue(any("conflicting destinations preserved" in text
                                for text in caught.exception.__notes__))
        self.transaction(run)



class ProfileCurrentReaderModeControls(unittest.TestCase):
    def readers(self):
        return (
            (p.scheduler, p.scheduler.OUTPUTS, str),
            (p.profile_native, p.profile_native.OUTPUTS, str),
            (p.proc, tuple(p.proc.NATIVE + name for name in p.proc.OUTPUTS), int),
        )

    def test_three_actual_original_readers_and_complete_physical_capture(self):
        for module, outputs, value_type in self.readers():
            with self.subTest(reader=module.__name__):
                original_file = Path(module.__file__).resolve().relative_to(p.ROOT).as_posix()
                original_before = p.read(p.ROOT, original_file)
                actual = module.verify_existing(p.ROOT)
                self.assertTrue(actual["sources"])
                self.assertEqual(set(actual["source_modes"]), set(actual["sources"]))
                self.assertTrue(all(type(value) is value_type
                                    for value in actual["source_modes"].values()))
                captured = p.capture(p.ROOT, set(actual["sources"]) | set(outputs))
                p.current_source_modes(module.__name__, actual, p.portable(captured))
                selected = p.current_publication(module, p.ROOT, outputs)
                self.assertEqual(selected["sources"], actual["sources"])
                self.assertEqual(selected["outputs"], actual["outputs"])
                self.assertEqual(selected["captured"], captured)
                p.unchanged(p.ROOT, captured)
                self.assertEqual(p.read(p.ROOT, original_file), original_before)

    def test_actual_reader_mode_maps_reject_unknown_missing_extra_and_coercions(self):
        for module, unused_outputs, value_type in self.readers():
            actual = module.verify_existing(p.ROOT)
            captured = p.capture(p.ROOT, actual["sources"])
            rows = p.portable(captured)
            first = sorted(actual["sources"])[0]
            physical = rows[first]["mode"]
            invalid = (True, False, None, float(physical), "644", "0o644",
                       format(physical ^ 0o040, "04o"), physical if value_type is str
                       else format(physical, "04o"), physical ^ 0o040)
            for value in invalid:
                changed = copy.deepcopy(actual)
                changed["source_modes"][first] = value
                with self.subTest(reader=module.__name__, value=value), self.assertRaises(ValueError):
                    p.current_source_modes(module.__name__, changed, rows)
            for kind in ("field-missing", "entry-missing", "entry-extra", "wrong-container"):
                changed = copy.deepcopy(actual)
                if kind == "field-missing":
                    del changed["source_modes"]
                elif kind == "entry-missing":
                    del changed["source_modes"][first]
                elif kind == "entry-extra":
                    changed["source_modes"]["fixture/undeclared-source"] = actual["source_modes"][first]
                else:
                    changed["source_modes"] = list(changed["source_modes"].items())
                with self.subTest(reader=module.__name__, kind=kind), self.assertRaises(ValueError):
                    p.current_source_modes(module.__name__, changed, rows)
            for unknown in ("unknown.publisher", True, None):
                with self.subTest(reader=module.__name__, unknown=unknown), self.assertRaises(ValueError):
                    p.current_source_modes(unknown, actual, rows)
            p.unchanged(p.ROOT, captured)

class ProfileWorkerCommittedTemplateControls(unittest.TestCase):
    def test_all_eighteen_genuine_c1_templates_and_fifty_six_outputs(self):
        roster = p.history.blob(p.ROOT, p.history.BASELINE_COMMIT, p.legacy.retained.ROSTER)
        contract = p.canonical_json(roster)
        names = p.legacy.output_names(contract)
        captured, entries = committed_outputs((*names, p.legacy.retained.ROSTER))
        baseline = {"captured": captured, "entries": entries,
                    "verification": {"outputs": {name: p.identity(captured[name][0]) for name in names}}}
        layout = p.worker_layout(baseline)
        source_names = {p.SELF}
        for row in layout:
            before = p.canonical_json(captured[row["manifest"]][0])
            source_names.update(before["source_map"] if row["physical"] else before["sources"])
        current = {name: (b"finite source fixture", file_row(b"finite source fixture"))
                   for name in sorted(source_names)}
        files = p.render_files(baseline, current, {p.SELF})
        self.assertEqual(len(layout), 18)
        self.assertEqual(set(files), set(names))
        self.assertEqual(len(files), 56)
        for row in layout:
            manifest = p.canonical_json(files[row["manifest"]])
            self.assertEqual(manifest["baseline_manifest"]["content"],
                             p.canonical_json(captured[row["manifest"]][0]))
            self.assertIn(p.identity(files[row["manifest"]])["sha256"].encode(), files[row["binding"]])
            self.assertEqual(files[row["archive"]], captured[row["archive"]][0])
            self.assertIs(manifest["scope"]["whole_chain_native"], False)
        for name in names:
            if name.endswith((".hex", ".ld")): self.assertEqual(files[name], captured[name][0])


class ProfileCommittedGitControls(unittest.TestCase):
    def repository(self, callback):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            environment.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL="/dev/null",
                               GIT_NO_REPLACE_OBJECTS="1", LC_ALL="C")
            def git(*args):
                value = subprocess.run(["git", "-c", "user.name=Profile fixture",
                                        "-c", "user.email=profile-fixture@example.invalid", *args],
                                       cwd=root, env=environment, capture_output=True, timeout=30)
                self.assertEqual(value.returncode, 0, value.stderr)
                return value.stdout
            git("init", "--initial-branch=fixture")
            originals = {"fixture/outside-history-input.rs": b"input outside the finite history contract",
                         p.SELF: b"actual committed publisher fixture",
                         "fixture/generated.json": b'{"committed":true}\n'}
            for name, raw in originals.items():
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(raw); path.chmod(0o644)
            git("add", "--", *originals); git("commit", "-m", "actual finite Git fixture")
            head = git("rev-parse", "HEAD").decode().strip()
            callback(root, head, originals)

    def test_all_current_files_bind_to_actual_commit(self):
        def run(root, head, originals):
            actual = p.capture(root, originals)
            result = p.committed_files(root, head, actual)
            self.assertEqual(result["file_count"], len(originals))
            self.assertEqual(set(result["entries"]), set(originals))
        self.repository(run)

    def test_changed_input_outside_history_and_new_publisher_are_rejected(self):
        def run(root, head, originals):
            for name in ("fixture/outside-history-input.rs", p.SELF):
                self.assertNotIn(name, p.history.PATHS)
                (root / name).write_bytes(b"uncommitted changed actual bytes")
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, "HEAD blob"):
                    p.committed_files(root, head, p.capture(root, originals))
                (root / name).write_bytes(originals[name])
            (root / p.SELF).chmod(0o755)
            with self.assertRaisesRegex(ValueError, "executable class"):
                p.committed_files(root, head, p.capture(root, originals))
        self.repository(run)

    def test_uncommitted_generated_output_is_rejected(self):
        def run(root, head, originals):
            name = "fixture/generated.json"
            (root / name).write_bytes(b'{"new_output":true}\n')
            with self.assertRaisesRegex(ValueError, "HEAD blob"):
                p.committed_files(root, head, p.capture(root, (name,)))
        self.repository(run)


if __name__ == "__main__":
    unittest.main()
