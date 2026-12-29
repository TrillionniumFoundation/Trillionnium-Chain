"""Control the actual V61 inverse, independent source rosters and atomic installation."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.executor_schedule_source_v1 import publish, source_history as history


class ExecutorSourceHistory(unittest.TestCase):
    def test_actual_two_file_roundtrip_and_three_true_absences(self):
        value = history.contract()
        self.assertEqual(value["parent_commit"], "56eb81595334cead1980e5efc7a1370cd2175728")
        self.assertEqual([len(row["hunks"]) for row in value["files"].values()], [1, 20])
        self.assertEqual(history.absent_paths(value), history.ABSENT)
        for name, row in value["files"].items():
            current = publish.read(publish.ROOT / name)[0]
            actual = history.blob(publish.ROOT, name)
            self.assertEqual(history.inverse(name, current, value), actual)
            self.assertEqual(history.project(actual, row, reverse=False), current)

    def test_complete_bytes_and_exact_twentieth_hunk_are_required(self):
        value = history.contract()
        for name, row in value["files"].items():
            raw = publish.read(publish.ROOT / name)[0]
            for changed in (raw + b"\n", b" " + raw, raw[:-1]):
                with self.subTest(name=name, size=len(changed)), self.assertRaises(ValueError):
                    history.inverse(name, changed, value)
            forged = copy.deepcopy(value)
            forged["files"][name]["hunks"].pop()
            with self.assertRaises(ValueError):
                history.inverse(name, raw, forged)

    def test_forged_authority_and_old_guard_are_not_authorized(self):
        value = history.contract()
        for key in ("parent_commit", "parent_tree"):
            forged = copy.deepcopy(value); forged[key] = "0" * 40
            with self.subTest(key=key), self.assertRaises(ValueError):
                history.authorized(forged)
        forged = copy.deepcopy(value)
        forged["original_publishers"][history.ORIGINALS[0]]["sha256"] = "0" * 64
        with self.assertRaises(ValueError):
            history.authorized(forged)
        with self.assertRaisesRegex(ValueError, "unreviewed inverse"):
            history.inverse("unreviewed.rs", b"x", value)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            history.exact_json(b'{"x": 1, "x": 2}')

    def test_private_view_rejects_each_present_or_dangling_new_cargo_input(self):
        value = history.contract()
        with tempfile.TemporaryDirectory(prefix="executor-history-") as folder:
            root = Path(folder).resolve()
            for name in (*history.PATHS, *history.ORIGINALS):
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(history.blob(publish.ROOT, name)); path.chmod(0o644)
            history.verify_private(root, value)
            for name in history.ABSENT:
                path = root / name; path.parent.mkdir(parents=True, exist_ok=True)
                for dangling in (False, True):
                    if dangling:
                        path.symlink_to(root / "does-not-exist")
                    else:
                        path.write_bytes(b"unreviewed Cargo discovery")
                    with self.subTest(path=name, dangling=dangling), self.assertRaisesRegex(ValueError, "historically absent"):
                        history.verify_private(root, value)
                    path.unlink()
            history.verify_private(root, value)


class CommittedPredecessor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract, cls.outputs, cls.inputs = publish.parent_snapshot()

    def test_true_parent_has_complete_eighteen_and_thirteen_rosters(self):
        self.assertEqual(len(self.outputs), 56)
        self.assertEqual(len(publish.manifest_rows(self.contract)), 13)
        self.assertFalse(set(self.outputs).intersection(self.inputs))
        for _, name, _ in publish.manifest_rows(self.contract):
            value = history.exact_json(self.outputs[name][0])
            self.assertEqual(value["sources"], {path: publish.identity(raw) for path, (raw, _) in self.inputs.items()})

    def test_native_binding_cannot_gain_unreviewed_prefix(self):
        for profile, name, binding in publish.manifest_rows(self.contract):
            raw = self.outputs[name][0]; value = history.exact_json(raw)
            template = self.outputs[binding][0]
            self.assertEqual(publish.expected_binding(profile, template, value, raw, value, raw), template)
            with self.subTest(name=name), self.assertRaises(ValueError):
                publish.expected_binding(profile, template + b"// extra\n", value, raw, value, raw)

    def test_scope_flags_and_native_identities_remain_exact(self):
        _, name, _ = publish.manifest_rows(self.contract)[0]
        value = history.exact_json(self.outputs[name][0])
        before = publish.encoded(publish.invariant_manifest(value))
        changed = copy.deepcopy(value)
        changed["archive"]["sha256"] = "0" * 64
        self.assertNotEqual(before, publish.encoded(publish.invariant_manifest(changed)))
        changed = copy.deepcopy(value)
        changed["proc_current_source_binding"]["ordinary_worker_execution_claimed"] = True
        self.assertNotEqual(before, publish.encoded(publish.invariant_manifest(changed)))
        changed["proc_current_source_binding"]["ordinary_worker_execution_claimed"] = 0
        self.assertNotEqual(before, publish.encoded(publish.invariant_manifest(changed)))

    def test_candidate_manifest_cannot_redefine_prior_source_names(self):
        actual_read = publish.read
        blocked = set(self.outputs)
        def read(path):
            if Path(path).is_relative_to(publish.ROOT) and str(Path(path).relative_to(publish.ROOT)) in blocked:
                raise AssertionError("current candidate outputs must not define historical source names")
            return actual_read(path)
        with patch.object(publish, "read", side_effect=read):
            contract, outputs, inputs = publish.parent_snapshot()
        self.assertEqual((contract, outputs, inputs), (self.contract, self.outputs, self.inputs))

    def test_current_capture_uses_fixed_git_authority_not_mutable_retained_snapshot(self):
        self.assertTrue(set(history.ABSENT).isdisjoint(self.inputs))
        self.assertFalse(set(publish.EXTRA) <= set(self.inputs))
        with patch.object(publish.original, "snapshot",
                          side_effect=AssertionError("mutable retained snapshot is not admission authority")):
            contract, _, captured, parent, _ = publish.snapshot()
        self.assertTrue(set(history.ABSENT) <= set(captured))
        self.assertTrue(set(publish.EXTRA) <= set(captured))
        for name in (*history.PATHS, *history.ABSENT):
            self.assertEqual(captured[name], publish.read(publish.ROOT / name))
        sources = {name: publish.identity(raw) for name, (raw, _) in captured.items()}
        old_files = {name: raw for name, (raw, _) in parent.items()}
        with self.assertRaisesRegex(ValueError, "complete current source closure"):
            publish.check_files(contract, old_files, sources, parent, captured)

    def test_invalid_output_refusal_precedes_execution(self):
        with tempfile.TemporaryDirectory(prefix="executor-output-control-") as folder:
            root = Path(folder).resolve(); alias = root / "alias"
            alias.symlink_to(root, target_is_directory=True)
            for output in (root, root / "output", alias / "output"):
                with self.subTest(path=str(output)), patch.object(publish, "ROOT", root), \
                        patch.object(publish.subprocess, "run") as execute:
                    with self.assertRaisesRegex(ValueError, "fresh canonical external"):
                        publish.build(output, "must-not-run", "must-not-read")
                    execute.assert_not_called()


class InstallationTransactions(unittest.TestCase):
    def fixture(self, folder):
        root = Path(folder).resolve()
        baseline = {}
        for name in ("a", "b", "c"):
            path = root / name; path.write_bytes(("before-" + name).encode()); path.chmod(0o640)
            baseline[name] = publish.read(path)
        return root, baseline, {name: ("after-" + name).encode() for name in baseline}

    def test_final_verification_occurs_inside_transaction(self):
        with tempfile.TemporaryDirectory(prefix="executor-install-") as folder:
            root, before, files = self.fixture(folder)
            def verify():
                self.assertTrue(all(publish.read(root / name)[0] == raw for name, raw in files.items()))
                raise ValueError("final current-source refusal")
            with self.assertRaisesRegex(ValueError, "final current-source refusal"):
                publish.install_files(files, before, {}, verify, root=root)
            self.assertEqual({name: publish.read(root / name) for name in before}, before)
            self.assertEqual({path.name for path in root.iterdir()}, set(before))

    def test_rollback_continues_after_a_concurrent_destination(self):
        with tempfile.TemporaryDirectory(prefix="executor-conflict-") as folder:
            root, before, files = self.fixture(folder)
            def verify():
                (root / "c").write_bytes(b"concurrent owner")
                raise ValueError("final current-source refusal")
            with self.assertRaisesRegex(ValueError, "final current-source refusal") as caught:
                publish.install_files(files, before, {}, verify, root=root)
            self.assertEqual((root / "c").read_bytes(), b"concurrent owner")
            self.assertEqual({name: publish.read(root / name) for name in ("a", "b")}, {name: before[name] for name in ("a", "b")})
            self.assertIn("All safe rollback", "\n".join(caught.exception.__notes__))
            self.assertEqual({path.name for path in root.iterdir()}, set(before))

    def test_source_change_after_final_verification_rolls_back(self):
        with tempfile.TemporaryDirectory(prefix="executor-source-change-") as folder:
            root, before, files = self.fixture(folder)
            path = root / "source"; path.write_bytes(b"before source"); path.chmod(0o644)
            sources = {"source": publish.read(path)}
            def verify():
                path.write_bytes(b"changed source")
            with self.assertRaisesRegex(ValueError, "source interval"):
                publish.install_files(files, before, sources, verify, root=root)
            self.assertEqual({name: publish.read(root / name) for name in before}, before)
            self.assertEqual(path.read_bytes(), b"changed source")

    def test_success_preserves_output_modes_and_returns_verification(self):
        with tempfile.TemporaryDirectory(prefix="executor-success-") as folder:
            root, before, files = self.fixture(folder)
            result = publish.install_files(files, before, {}, lambda: {"verified": True}, root=root)
            self.assertEqual(result, {"verified": True})
            for name, raw in files.items():
                self.assertEqual(publish.read(root / name), (raw, {**publish.identity(raw), "mode": 0o640}))


class CurrentExecutorSourcePublication(unittest.TestCase):
    def test_all_current_carriers_and_complete_physical_source_union(self):
        current = publish.verify_existing()
        self.assertEqual(current["native_archive_count"], 18)
        self.assertEqual(len(current["outputs"]), 56)
        self.assertIs(current["ordinary_worker_execution_claimed"], False)
        self.assertTrue(set(publish.EXTRA) <= set(current["sources"]))
        self.assertTrue(set(publish.scheduler.source_names()) <= set(current["sources"]))
        self.assertFalse(set(current["sources"]).intersection(current["outputs"]))

    def test_manifest_and_binding_omission_cannot_reduce_the_independent_source_union(self):
        contract, _, captured, parent, _ = publish.snapshot()
        sources = {name: publish.identity(raw) for name, (raw, _) in captured.items()}
        files = {name: publish.read(publish.ROOT / name)[0] for name in parent}
        profile, name, binding = publish.manifest_rows(contract)[0]
        raw = files[name]; before = history.exact_json(raw); forged = copy.deepcopy(before)
        del forged["sources"][sorted(forged["sources"])[0]]
        forged_raw = publish.encoded(forged)
        files[binding] = publish.expected_binding(profile, files[binding], before, raw, forged, forged_raw)
        files[name] = forged_raw
        with self.assertRaisesRegex(ValueError, "complete current source closure"):
            publish.check_files(contract, files, sources, parent, captured)

    def test_consistent_changed_archive_and_manifest_still_refused(self):
        contract, _, captured, parent, _ = publish.snapshot()
        sources = {name: publish.identity(raw) for name, (raw, _) in captured.items()}
        files = {name: publish.read(publish.ROOT / name)[0] for name in parent}
        profile = "journal_blank_record"; row = contract["profiles"][profile]
        name = publish.retained.CURRENT + row["archive"]
        decoded = bytearray(bytes.fromhex(files[name].decode())); decoded[-1] ^= 1
        files[name] = bytes(decoded).hex().encode()
        manifest_name = publish.retained.CURRENT + row["manifest"]
        manifest = history.exact_json(files[manifest_name]); manifest["archive"] = publish.identity(bytes(decoded))
        files[manifest_name] = publish.encoded(manifest)
        with self.assertRaisesRegex(ValueError, "native bytes differ"):
            publish.check_files(contract, files, sources, parent, captured)


class ClockOwnerReceipts(unittest.TestCase):
    @staticmethod
    def fixture():
        current = publish.verify_existing()
        name = publish.retained.CURRENT + "worker_clock_source.json"
        manifest = history.exact_json(publish.read(publish.ROOT / name)[0])
        return copy.deepcopy(manifest[publish.PROOF]["actual_clock_owner_build"]["receipt_bundle"]), manifest, current["sources"]

    @staticmethod
    def rebind(bundle, manifest):
        source = publish.identity(publish.encoded(bundle["preflight_sources"]))
        bundle["audit"]["source_before"] = bundle["audit"]["source_after"] = source
        bundle["owner"]["preflight"]["receipt"] = publish.identity(publish.encoded(bundle["audit"]))
        manifest["owner_build"] = publish.identity(publish.encoded(bundle["owner"]))

    def test_complete_real_receipt_chain_preserves_producer_and_native_proof(self):
        bundle, manifest, sources = self.fixture()
        record = publish.clock_owner_record(bundle, manifest, sources)
        self.assertEqual(record["producers"], publish.CLOCK_PRODUCERS)
        self.assertEqual(record["receipt_bundle"], bundle)
        self.assertEqual(record["native_files"]["owner.so"], bundle["owner"]["library"])
        self.assertEqual(record["native_files"]["conversion.o"], bundle["owner"]["genuine_object"])
        self.assertEqual(len(bundle["owner"]["source"]), 86)
        self.assertEqual(len(bundle["preflight_sources"]["source"]), 41)
        self.assertIs(bundle["owner"]["whole_worker_native"], False)
        self.assertIs(bundle["owner"]["shape"]["profile"]["claims"]["native_execution_proven"], False)

    def test_only_consistent_actual_output_and_audit_locators_can_move(self):
        bundle, manifest, sources = self.fixture()
        original = publish.clock_owner_record(bundle, manifest, sources)
        folder = Path("/relocated/retained-production/produced/clock/owner")
        for index, leaf in ((15, "owned.map"), (16, "adapter.o"), (17, "conversion-renamed.o"), (21, "owner.so")):
            bundle["owner"]["link_argv"][index] = ("--version-script=" if index == 15 else "") + str(folder / leaf)
        bundle["audit"]["cwd"] = bundle["preflight_sources"]["root"] = str(folder.parents[2] / "source")
        self.rebind(bundle, manifest)
        moved = publish.clock_owner_record(bundle, manifest, sources)
        self.assertNotEqual(original["receipt_bundle"], moved["receipt_bundle"])
        self.assertEqual(original["native_files"], moved["native_files"])
        self.assertEqual(original["producers"], moved["producers"])

    def test_rehashed_source_native_command_and_scope_mutations_are_refused(self):
        original, manifest, sources = self.fixture()
        owner_name = sorted(original["owner"]["source"])[0]
        audit_name = sorted(original["preflight_sources"]["source"])[0]
        cases = (
            (("owner", "source", owner_name, "sha256"), "0" * 64),
            (("preflight_sources", "source", audit_name, "sha256"), "0" * 64),
            (("audit", "exit_code"), 1), (("audit", "timed_out"), True),
            (("owner", "whole_worker_native"), True),
            (("owner", "shape", "profile", "claims", "native_execution_proven"), True),
            (("owner", "library", "sha256"), "0" * 64),
            (("owner", "genuine_object", "bytes"), 1),
            (("owner", "link_argv", 5), "nodefs"),
            (("owner", "constructor", 0, "status"), 0),
            (("preflight_sources", "packages"), []),
        )
        for keys, replacement in cases:
            bundle, changed = copy.deepcopy(original), copy.deepcopy(manifest)
            cursor = bundle
            for key in keys[:-1]:
                cursor = cursor[key]
            cursor[keys[-1]] = replacement
            self.rebind(bundle, changed)
            with self.subTest(field=keys), self.assertRaises(ValueError):
                publish.clock_owner_record(bundle, changed, sources)

    def test_missing_producer_stale_receipt_and_unrelated_paths_are_refused(self):
        original, manifest, sources = self.fixture()
        for name in publish.CLOCK_PRODUCERS:
            changed = dict(sources); changed.pop(name)
            with self.subTest(producer=name), self.assertRaises(ValueError):
                publish.clock_owner_record(original, manifest, changed)
        bundle = copy.deepcopy(original); bundle.pop("audit")
        with self.assertRaises(ValueError):
            publish.clock_owner_record(bundle, manifest, sources)
        bundle = copy.deepcopy(original)
        bundle["audit"]["source_after"] = {"bytes": 1, "sha256": "0" * 64}
        changed = copy.deepcopy(manifest)
        bundle["owner"]["preflight"]["receipt"] = publish.identity(publish.encoded(bundle["audit"]))
        changed["owner_build"] = publish.identity(publish.encoded(bundle["owner"]))
        with self.assertRaises(ValueError):
            publish.clock_owner_record(bundle, changed, sources)
        for path in ("/foreign/adapter.o", "/same/../produced/clock/owner/adapter.o"):
            bundle, changed = copy.deepcopy(original), copy.deepcopy(manifest)
            bundle["owner"]["link_argv"][16] = path
            self.rebind(bundle, changed)
            with self.subTest(path=path), self.assertRaises(ValueError):
                publish.clock_owner_record(bundle, changed, sources)
        changed = copy.deepcopy(manifest); changed["owner_build"] = {"bytes": 1, "sha256": "0" * 64}
        with self.assertRaises(ValueError):
            publish.clock_owner_record(original, changed, sources)



class PhysicalCarrierReceipts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.contract, _, cls.captured, cls.parent, _ = publish.snapshot()
        cls.files = {name: publish.read(publish.ROOT / name)[0] for name in cls.parent}

    def fixture(self, label):
        _, _, stem = next(row for row in publish.PHYSICAL if row[0] == label)
        name = publish.WORKER + stem + "_manifest.json"
        return name, history.exact_json(self.files[name])

    def changed_files(self, label, value, *, repair_records=True):
        _, _, stem = next(row for row in publish.PHYSICAL if row[0] == label)
        name, binding = (publish.WORKER + stem + suffix for suffix in ("_manifest.json", "_binding.rs"))
        if repair_records:
            for row in value["commands"]:
                record = row.pop("record")
                row["record"] = {**record, **publish.identity(publish.encoded(row))}
        files = dict(self.files)
        raw = publish.encoded(value)
        before_raw = self.parent[name][0]
        files[name] = raw
        files[binding] = publish.original.physical_binding(self.parent[binding][0],
            history.exact_json(before_raw), before_raw, value, raw)
        return files

    def test_all_five_real_manifests_keep_native_identity_and_complete_direct_inputs(self):
        for label, module, stem in publish.PHYSICAL:
            with self.subTest(carrier=label):
                value = publish.physical_files(label, self.files, self.parent, self.captured)
                self.assertIs(value["whole_worker_qualified"], False)
                self.assertEqual(value["status"], "PASS_STATIC_BUILD")
                self.assertEqual(value["archive"]["mode"], 0o644)
                self.assertTrue(all(row["mode"] == 0o644 for row in value["objects"].values()))
                self.assertEqual(self.files[publish.WORKER + stem + "_archive.hex"],
                                 self.parent[publish.WORKER + stem + "_archive.hex"][0])
                self.assertEqual(value["source_map"]["hia/platform/" + module + "/static_build.py"],
                                 self.captured["hia/platform/" + module + "/static_build.py"][1])

    def test_consistent_complete_locator_changes_preserve_all_other_fields(self):
        for label, _, _ in publish.PHYSICAL:
            _, value = self.fixture(label)
            old = Path(value["emission"]["output"]).parent
            previous_source = value["commands"][0]["cwd"]
            folder = Path("/relocated/native/retained-production/physical") / label
            source = str(folder.parents[2] / "prior-source")
            value["emission"]["output"] = str(folder / Path(value["emission"]["output"]).name)
            for row in value["commands"]:
                row["cwd"] = source
                row["argv"] = [str(folder / Path(arg).relative_to(old)) if arg.startswith(str(old) + "/")
                               else source + arg[len(previous_source):] if arg.startswith(previous_source + "/")
                               else arg for arg in row["argv"]]
                for key in ("record", "stdout", "stderr", "stdin"):
                    if key in row:
                        row[key]["path"] = str(folder / Path(row[key]["path"]).name)
            with self.subTest(carrier=label):
                changed = self.changed_files(label, value)
                result = publish.physical_files(label, changed, self.parent, self.captured)
                self.assertEqual(result["objects"], value["objects"])
                self.assertEqual(result["source_map"], value["source_map"])

    def test_rehashed_native_abi_source_command_stream_mode_and_scope_changes_fail(self):
        for label, _, _ in publish.PHYSICAL:
            _, actual = self.fixture(label)
            def altered(case):
                value = copy.deepcopy(actual)
                if case == "archive":
                    value["archive"]["sha256"] = "0" * 64
                elif case == "object":
                    value["objects"][next(iter(value["objects"]))]["sha256"] = "0" * 64
                elif case == "member":
                    value["members"].append("unreviewed.o")
                elif case == "symbol":
                    value["public_symbols"].append("unreviewed_symbol")
                elif case == "compiler":
                    value["compiler"]["sha256"] = "0" * 64
                elif case == "emission":
                    value["emission"]["claims"]["external_linker_used"] = True
                elif case == "source":
                    value["source_map"][next(iter(value["source_map"]))]["sha256"] = "0" * 64
                elif case == "command":
                    value["commands"][0]["argv"].append("--unreviewed")
                elif case == "stream":
                    value["commands"][0]["stdout"]["sha256"] = "0" * 64
                elif case == "native_mode":
                    value["archive"]["mode"] = 0o600
                elif case == "command_mode":
                    value["commands"][0]["stdout"]["mode"] = 0o600
                elif case == "scope":
                    value["whole_worker_qualified"] = True
                elif case == "missing_command":
                    value["commands"].pop()
                return value
            cases = ("archive", "object", "member", "symbol", "compiler", "emission",
                     "source", "command", "stream", "native_mode", "command_mode", "scope", "missing_command")
            for case in cases:
                files = self.changed_files(label, altered(case))
                with self.subTest(carrier=label, case=case), self.assertRaises(ValueError):
                    publish.physical_files(label, files, self.parent, self.captured)

    def test_forged_capture_and_inconsistent_or_traversing_locators_fail(self):
        for label, _, _ in publish.PHYSICAL:
            _, actual = self.fixture(label)
            for case in ("capture", "cwd", "stream_path", "record_hash", "output_path"):
                value = copy.deepcopy(actual)
                captured = copy.deepcopy(self.captured)
                if case == "capture":
                    key = next(iter(value["source_map"]))
                    forged = {**captured[key][1], "sha256": "0" * 64}
                    captured[key] = (captured[key][0], forged)
                    value["source_map"][key] = forged
                elif case == "cwd":
                    value["commands"][0]["cwd"] = "/unrelated/source"
                elif case == "stream_path":
                    value["commands"][0]["stdout"]["path"] = "/unrelated/command-00.stdout.raw"
                elif case == "record_hash":
                    value["commands"][0]["record"]["sha256"] = "0" * 64
                elif case == "output_path":
                    value["emission"]["output"] = str(Path(value["emission"]["output"]).parent / ".." / "forged.o")
                files = self.changed_files(label, value, repair_records=case != "record_hash")
                with self.subTest(carrier=label, case=case), self.assertRaises(ValueError):
                    publish.physical_files(label, files, self.parent, captured)

    def test_real_producer_results_native_files_and_stream_readback_are_required(self):
        # Negative fixtures come only from committed metadata and archive bytes.
        # No build-factory locator is opened, so this control also runs in a new checkout.
        for carrier in publish.PHYSICAL:
            label, module, stem = carrier
            _, value = self.fixture(label)
            folder = Path(value["emission"]["output"]).parent
            production = folder.parents[1]
            names = [publish.WORKER + stem + suffix
                     for suffix in ("_manifest.json", "_binding.rs", "_archive.hex")]
            archive = bytes.fromhex(self.files[names[2]].decode())
            self.assertEqual(archive[:8], b"!<arch>\n")
            offset, long_names, members = 8, b"", {}
            while offset < len(archive):
                header = archive[offset:offset + 60]
                self.assertEqual(header[58:], b"\x60\n")
                size = int(header[48:58].strip())
                member = header[:16].decode("ascii").rstrip()
                offset += 60
                raw = archive[offset:offset + size]
                self.assertEqual(len(raw), size)
                offset += size + size % 2
                if member == "//":
                    long_names = raw
                elif member != "/":
                    if member.startswith("/") and member[1:].isdigit():
                        at = int(member[1:]); member = long_names[at:long_names.index(b"/\n", at)].decode()
                    else:
                        member = member.removesuffix("/")
                    self.assertNotIn(member, members); members[member] = raw
            self.assertEqual(offset, len(archive))
            self.assertEqual(set(members), set(value["objects"]))
            for member, raw in members.items():
                self.assertEqual(publish.identity(raw),
                                 {key: value["objects"][member][key] for key in ("bytes", "sha256")})
            archive_path = folder / ("libtrnm_" + module.removesuffix("_v1") + ".a")
            result = {
                "schema": value["schema"].replace(".static-build.", ".static-artifacts."),
                "status": "PASS", "source_map": value["source_map"],
                "archive": {"path": str(archive_path), **value["archive"]},
                "objects": {name: {"path": str(folder / name), **row} for name, row in value["objects"].items()},
                "metadata": {name: {"path": str(folder / Path(name).name),
                                   **publish.identity(self.files[name]), "mode": 0o644} for name in names},
                **{key: value[key] for key in ("compiler", "emission", "commands", "actual_parent", "whole_worker_qualified")},
            }
            evidence = {folder / "result.json": publish.encoded(result), archive_path: archive,
                        **{folder / name: raw for name, raw in members.items()},
                        **{folder / Path(name).name: self.files[name] for name in names},
                        **{folder / f"command-{index:02}.json":
                           publish.encoded({key: item for key, item in row.items() if key != "record"})
                           for index, row in enumerate(value["commands"])}}
            targets = (folder / "result.json", folder / "command-00.json",
                       folder / Path(names[0]).name, folder / next(iter(members)),
                       archive_path, folder / "command-00.stdout.raw")
            for target in targets:
                seen = []
                def read(path, target=target):
                    path = Path(path)
                    if path == target:
                        seen.append(path)
                        raw = evidence.get(path, b"") + b"unreviewed"
                    else:
                        self.assertIn(path, evidence, "test attempted an unprovided factory read")
                        raw = evidence[path]
                    return raw, {**publish.identity(raw), "mode": 0o644}
                with self.subTest(carrier=label, path=target.name), \
                        patch.object(publish, "PHYSICAL", (carrier,)), \
                        patch.object(publish, "read", side_effect=read):
                    with self.assertRaises((ValueError, UnicodeError)):
                        publish.read_physical(production, self.files, self.parent, self.captured)
                    self.assertEqual(seen, [target])

    def test_retained_node_pipe_guard_accepts_the_exact_current_physical_publication(self):
        from hia.platform.node_integrated_source_v4 import publish as node
        names = node.PIPE_INPUTS + node.PIPE_OUTPUTS
        sources = {name: publish.identity(publish.read(publish.ROOT / name)[0]) for name in names}
        actual_pipe_read = node.physical_worker.read
        from hia.platform.worker_pipe_borrowed_v1 import static_build as pipe
        def read(path):
            relative = str(Path(path).relative_to(publish.ROOT)) if Path(path).is_relative_to(publish.ROOT) else ""
            if relative in self.files:
                raw = self.files[relative]
                return raw, {**publish.identity(raw), "mode": self.parent[relative][1]["mode"]}
            return actual_pipe_read(path)
        with patch.object(pipe, "read", side_effect=read):
            node.pipe_upstream(sources)

if __name__ == "__main__":
    unittest.main()
