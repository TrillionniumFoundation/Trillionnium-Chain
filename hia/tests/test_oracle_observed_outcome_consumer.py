"""Exact ordinary call-path, source-loader and publication transaction controls."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock
from hia.platform.oracle_observed_outcome_consumer_v1 import publish
from hia.platform.oracle_deviation_consumer_v1 import publish as deviation_publish
from hia.platform.oracle_id_consumer_v1 import publish as id_publish
from hia.platform.oracle_policy_consumer_v1 import publish as policy_publish
from hia.platform.oracle_snapshot_guards_consumer_v1 import publish as snapshot_publish


def clone_sources(root):
    for name in (*publish.SOURCES, *(publish.NATIVE + n for n in publish.OUTPUTS)):
        target = root / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(publish.ROOT / name, target)
        target.chmod(0o644)


def output_fixture(root, existing, producer=publish):
    (root / producer.CRATE).mkdir(parents=True)
    files = {producer.NATIVE + name: ("new-" + name).encode() for name in producer.OUTPUTS}
    if existing:
        (root / producer.NATIVE).mkdir()
        for name in files:
            target = root / name
            target.write_bytes(("old-" + name).encode())
            target.chmod(0o644)
    return files, producer.previous_files(root, files)


class OracleObservedOutcomeConsumerControls(unittest.TestCase):
    def test_current_loader_sources_and_complete_original_crate(self):
        observed = publish.verify_existing()
        self.assertEqual(tuple(observed["sources"]), publish.SOURCES)
        self.assertEqual(len(publish.SOURCES), 51)
        original = publish.caller_contract(publish.read_file(publish.ROOT / publish.CALLER))
        self.assertEqual(original["restored_original_crate"], publish.ORIGINAL_CRATE)

    def test_exact_selected_guard_positions_and_original_method_are_frozen(self):
        raw = publish.read_file(publish.ROOT / publish.CALLER)
        changes = (
            (b"mod observed_outcome_hia;", b"mod observed_outcome_hia_other;"),
            (b"#[cfg(not(oracle_observed_outcome_hia))]\n", b""),
            (b"#[cfg(oracle_observed_outcome_hia)]\npub fn validate_snapshot_observed(",
             b"#[cfg(any())]\npub fn validate_snapshot_observed("),
            (b"observed_outcome_hia::classify(&result)", b"observed_outcome_hia::classify(&Ok(()))"),
            (b"let result = policy.validate_snapshot(snapshot, now_ts_ms);",
             b"let result = policy.validate_snapshot(snapshot, now_ts_ms.saturating_add(1));"),
            (b"observation.quorum_reject_total = 1;", b"observation.quorum_reject_total = 2;"),
            (b"Some(err.to_string())", b"Some(String::new())"),
        )
        for original, replacement in changes:
            with self.subTest(source=original):
                self.assertIn(original, raw)
                with self.assertRaises(ValueError):
                    publish.caller_contract(raw.replace(original, replacement, 1))

    def test_loader_roster_refuses_missing_duplicate_and_nonliteral_inputs(self):
        raw = publish.read_file(publish.ROOT / publish.LOADER)
        first = ('    "' + publish.SOURCES[0] + '",\n').encode()
        self.assertEqual(raw.count(first), 1)
        for altered in (raw.replace(first, b"", 1), raw.replace(first, first + first, 1),
                        raw.replace(first, b"    arbitrary_expression(),\n", 1)):
            with self.subTest(size=len(altered)), self.assertRaises(ValueError):
                publish.loader_sources(altered)

    def test_adapter_mutation_and_noncanonical_output_are_refused(self):
        targets = {"adapter": publish.ADAPTER, "manifest": publish.NATIVE + publish.MANIFEST,
                   "archive": publish.NATIVE + publish.HEX,
                   **{name: name for name in publish.REFERENCE_SOURCES}}
        for target, name in targets.items():
            with self.subTest(target=target), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                clone_sources(root)
                path = root / name
                raw = path.read_bytes()
                raw = raw.replace(b"\n", b"\r\n") if target == "manifest" else raw + b"\n"
                path.write_bytes(raw)
                with self.assertRaises(ValueError):
                    publish.verify_existing(root)

    def test_manifest_identity_types_and_archive_are_exact(self):
        sources = publish.capture(publish.ROOT, publish.SOURCES)
        archive = bytes.fromhex((publish.ROOT / publish.NATIVE / publish.HEX).read_text())
        for value in (True, -1, "1"):
            changed = {name: dict(identity) for name, identity in sources.items()}
            changed[publish.SOURCES[0]]["bytes"] = value
            with self.subTest(value=value), self.assertRaises(ValueError):
                publish.manifest_bytes(changed, archive)
        with self.assertRaisesRegex(ValueError, "archive bytes differ"):
            publish.manifest_bytes(sources, archive + b"\0")

    def test_second_replace_failure_restores_existing_pair(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files, baseline = output_fixture(root, True)
            actual_replace = publish.os.replace
            failed = False
            failure = OSError("second replacement control")
            def replace(source, target):
                nonlocal failed
                if Path(target) == root / publish.NATIVE / publish.HEX and not failed:
                    failed = True
                    raise failure
                return actual_replace(source, target)
            with mock.patch.object(publish.os, "replace", side_effect=replace):
                with self.assertRaises(OSError) as observed:
                    publish.install_files(root, files, baseline, lambda: True)
            self.assertIs(observed.exception, failure)
            self.assertEqual(publish.previous_files(root, files), baseline)
            self.assertEqual(set(p.name for p in (root / publish.NATIVE).iterdir()), set(publish.OUTPUTS))

    def test_second_replace_failure_removes_only_new_owned_outputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files, baseline = output_fixture(root, False)
            actual_replace = publish.os.replace
            def replace(source, target):
                if Path(target) == root / publish.NATIVE / publish.HEX:
                    raise OSError("new pair second replacement control")
                return actual_replace(source, target)
            with mock.patch.object(publish.os, "replace", side_effect=replace):
                with self.assertRaisesRegex(OSError, "second replacement"):
                    publish.install_files(root, files, baseline, lambda: True)
            self.assertEqual(publish.previous_files(root, files), baseline)
            self.assertFalse((root / publish.NATIVE).exists())

    def test_complete_validation_failure_restores_pair_and_original_error(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files, baseline = output_fixture(root, True)
            failure = RuntimeError("complete validation control")
            def validate():
                self.assertEqual(publish.previous_files(root, files), files)
                raise failure
            with self.assertRaises(RuntimeError) as observed:
                publish.install_files(root, files, baseline, validate)
            self.assertIs(observed.exception, failure)
            self.assertEqual(publish.previous_files(root, files), baseline)

    def test_concurrent_replacement_survives_while_other_owned_file_rolls_back(self):
        for producer in (publish, id_publish, policy_publish, snapshot_publish, deviation_publish):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                files, baseline = output_fixture(root, True, producer)
                first = producer.NATIVE + producer.MANIFEST
                external = b"external concurrent publication"
                failure = RuntimeError("validation concurrent replacement control")
                def validate():
                    (root / first).write_bytes(external)
                    raise failure
                with self.assertRaises(RuntimeError) as observed:
                    producer.install_files(root, files, baseline, validate)
                self.assertIs(observed.exception, failure)
                self.assertTrue(any("concurrent publication change" in note
                                    for note in getattr(failure, "__notes__", ())))
                after = producer.previous_files(root, files)
                self.assertEqual(after[first], external)
                other = producer.NATIVE + producer.HEX
                self.assertEqual(after[other], baseline[other])

    def test_same_bytes_concurrent_rewrite_and_replacement_are_preserved(self):
        for producer in (publish, id_publish, policy_publish, snapshot_publish, deviation_publish):
            for kind in ("same-inode", "replacement"):
                with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary)
                    files, baseline = output_fixture(root, True, producer)
                    first = producer.NATIVE + producer.MANIFEST
                    failure = RuntimeError("same bytes concurrent publication control")
                    changed = {}
                    def validate():
                        path = root / first
                        initial = producer.file_state(path.lstat())
                        if kind == "same-inode":
                            path.write_bytes(files[first])
                            current = path.stat()
                            producer.os.utime(path, ns=(current.st_atime_ns, current.st_mtime_ns + 1000000))
                        else:
                            concurrent = path.with_name("external-publication")
                            concurrent.write_bytes(files[first])
                            concurrent.chmod(0o644)
                            producer.os.replace(concurrent, path)
                        changed["state"] = producer.file_state(path.lstat())
                        self.assertNotEqual(initial, changed["state"])
                        raise failure
                    with self.assertRaises(RuntimeError) as observed:
                        producer.install_files(root, files, baseline, validate)
                    self.assertIs(observed.exception, failure)
                    self.assertEqual((root / first).read_bytes(), files[first])
                    self.assertEqual(producer.file_state((root / first).lstat()), changed["state"])
                    self.assertEqual((root / (producer.NATIVE + producer.HEX)).read_bytes(),
                                     baseline[producer.NATIVE + producer.HEX])
                    self.assertTrue(any("concurrent publication change" in note
                                        for note in getattr(failure, "__notes__", ())))

    def test_same_bytes_change_during_staging_refuses_installation(self):
        for producer in (publish, id_publish, policy_publish, snapshot_publish, deviation_publish):
            with tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                files, baseline = output_fixture(root, True, producer)
                first = producer.NATIVE + producer.MANIFEST
                actual_mkstemp = producer.tempfile.mkstemp
                changed = {}
                def stage(*args, **kwargs):
                    result = actual_mkstemp(*args, **kwargs)
                    if not changed:
                        path = root / first
                        path.write_bytes(baseline[first])
                        current = path.stat()
                        producer.os.utime(path, ns=(current.st_atime_ns, current.st_mtime_ns + 1000000))
                        changed["state"] = producer.file_state(path.lstat())
                    return result
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage):
                    with self.assertRaisesRegex(ValueError, "changed while staging"):
                        producer.install_files(root, files, baseline, lambda: True)
                self.assertEqual(producer.previous_files(root, files), baseline)
                self.assertEqual(producer.file_state((root / first).lstat()), changed["state"])
                self.assertEqual(set(path.name for path in (root / producer.NATIVE).iterdir()),
                                 set(producer.OUTPUTS))

    def test_preexisting_concurrent_change_and_incomplete_pair_are_refused(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            files, baseline = output_fixture(root, True)
            first = publish.NATIVE + publish.MANIFEST
            (root / first).write_bytes(b"external before installation")
            observed = publish.previous_files(root, files)
            with self.assertRaisesRegex(ValueError, "changed before installation"):
                publish.install_files(root, files, baseline, lambda: True)
            self.assertEqual(publish.previous_files(root, files), observed)
            with self.assertRaisesRegex(ValueError, "output roster"):
                publish.install_files(root, {first: files[first]}, baseline, lambda: True)


class OraclePreparedTemporaryControls(unittest.TestCase):
    producers = (publish, id_publish, policy_publish, snapshot_publish, deviation_publish)

    def mutate(self, producer, path, kind):
        before = producer.file_state(path.lstat())
        raw = path.read_bytes()
        if kind == "replacement":
            replacement = path.with_name(path.name + ".foreign")
            replacement.write_bytes(raw)
            replacement.chmod(0o644)
            producer.os.replace(replacement, path)
        elif kind == "mode":
            path.chmod(0o600)
        else:
            path.write_bytes(raw[:-1] if kind == "truncated" else raw)
            current = path.stat()
            producer.os.utime(path, ns=(current.st_atime_ns, current.st_mtime_ns + 1000000))
        changed = producer.file_state(path.lstat())
        self.assertNotEqual(before, changed)
        if kind == "same-inode":
            self.assertEqual(before[:7], changed[:7])
            self.assertEqual(path.read_bytes(), raw)
        return path.read_bytes(), changed

    def assert_foreign(self, producer, path, expected):
        self.assertEqual(path.read_bytes(), expected[0])
        self.assertEqual(producer.file_state(path.lstat()), expected[1])

    def test_foreign_prepared_bytes_inode_extent_and_mode_are_preserved(self):
        for producer in self.producers:
            for kind in ("same-inode", "replacement", "truncated", "mode"):
                with self.subTest(producer=producer.__name__, kind=kind), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    files, baseline = output_fixture(root, True, producer)
                    initial = {name: producer.file_state((root / name).lstat()) for name in files}
                    actual_stage, actual_previous = producer.tempfile.mkstemp, producer.previous_files
                    staged, calls, foreign = [], 0, {}
                    def stage(*args, **kwargs):
                        descriptor, path = actual_stage(*args, **kwargs)
                        staged.append(Path(path))
                        return descriptor, path
                    def previous(*args, **kwargs):
                        nonlocal calls
                        calls += 1
                        if calls == 3:
                            self.assertEqual(len(staged), 2)
                            foreign["expected"] = self.mutate(producer, staged[0], kind)
                        return actual_previous(*args, **kwargs)
                    with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                         mock.patch.object(producer, "previous_files", side_effect=previous):
                        with self.assertRaisesRegex(ValueError, "staged publication ownership changed") as caught:
                            producer.install_files(root, files, baseline, lambda: True)
                    self.assert_foreign(producer, staged[0], foreign["expected"])
                    self.assertFalse(staged[1].exists())
                    self.assertEqual(producer.previous_files(root, files), baseline)
                    self.assertEqual({name: producer.file_state((root / name).lstat()) for name in files}, initial)
                    self.assertTrue(any("temporary cleanup refused" in note
                                        for note in getattr(caught.exception, "__notes__", ())))

    def test_unobserved_prepared_file_and_original_write_error_are_preserved(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage, actual_sync = producer.tempfile.mkstemp, producer.os.fsync
                staged, foreign = [], {}
                failure = OSError("prepared fsync control")
                def stage(*args, **kwargs):
                    descriptor, path = actual_stage(*args, **kwargs)
                    staged.append(Path(path))
                    return descriptor, path
                def sync(descriptor):
                    actual_sync(descriptor)
                    if not foreign:
                        foreign["expected"] = self.mutate(producer, staged[0], "same-inode")
                        raise failure
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                     mock.patch.object(producer.os, "fsync", side_effect=sync):
                    with self.assertRaises(OSError) as caught:
                        producer.install_files(root, files, baseline, lambda: True)
                self.assertIs(caught.exception, failure)
                self.assertEqual(len(staged), 1)
                self.assert_foreign(producer, staged[0], foreign["expected"])
                self.assertEqual(producer.previous_files(root, files), baseline)
                self.assertTrue(any("owner was not captured" in note
                                    for note in getattr(failure, "__notes__", ())))

    def test_owned_prepared_file_is_cleaned_after_later_staging_failure(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage = producer.tempfile.mkstemp
                staged = []
                failure = OSError("second prepared creation control")
                def stage(*args, **kwargs):
                    if staged:
                        raise failure
                    descriptor, path = actual_stage(*args, **kwargs)
                    staged.append(Path(path))
                    return descriptor, path
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage):
                    with self.assertRaises(OSError) as caught:
                        producer.install_files(root, files, baseline, lambda: True)
                self.assertIs(caught.exception, failure)
                self.assertFalse(staged[0].exists())
                self.assertEqual(producer.previous_files(root, files), baseline)
                self.assertEqual(set(path.name for path in (root / producer.NATIVE).iterdir()),
                                 set(producer.OUTPUTS))

    def test_foreign_rollback_prepared_file_is_neither_installed_nor_deleted(self):
        for producer in self.producers:
            for kind in ("same-inode", "replacement", "truncated", "mode"):
                with self.subTest(producer=producer.__name__, kind=kind), tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    files, baseline = output_fixture(root, True, producer)
                    actual_stage, actual_previous = producer.tempfile.mkstemp, producer.previous_files
                    rollback, foreign = [], {}
                    primary = RuntimeError("validation rollback prepared control")
                    def stage(*args, **kwargs):
                        descriptor, path = actual_stage(*args, **kwargs)
                        if "-rollback-" in kwargs.get("prefix", ""):
                            rollback.append(Path(path))
                        return descriptor, path
                    def previous(*args, **kwargs):
                        if rollback and not foreign:
                            foreign["expected"] = self.mutate(producer, rollback[0], kind)
                        return actual_previous(*args, **kwargs)
                    def validate():
                        raise primary
                    with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                         mock.patch.object(producer, "previous_files", side_effect=previous):
                        with self.assertRaises(RuntimeError) as caught:
                            producer.install_files(root, files, baseline, validate)
                    self.assertIs(caught.exception, primary)
                    self.assert_foreign(producer, rollback[0], foreign["expected"])
                    self.assertEqual(len(rollback), 2)
                    self.assertFalse(rollback[1].exists())
                    last = list(files)[-1]
                    observed = producer.previous_files(root, files)
                    self.assertEqual(observed[last], files[last])
                    self.assertEqual(observed[list(files)[0]], baseline[list(files)[0]])
                    self.assertTrue(any("rollback temporary publication ownership changed" in note
                                        for note in getattr(primary, "__notes__", ())))

    def test_unknown_rollback_file_survives_write_failure_and_primary_error_is_retained(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage, actual_sync = producer.tempfile.mkstemp, producer.os.fsync
                rollback, foreign = [], {}
                primary = RuntimeError("original complete validation control")
                secondary = OSError("rollback fsync control")
                def stage(*args, **kwargs):
                    descriptor, path = actual_stage(*args, **kwargs)
                    if "-rollback-" in kwargs.get("prefix", ""):
                        rollback.append(Path(path))
                    return descriptor, path
                def sync(descriptor):
                    actual_sync(descriptor)
                    if rollback and not foreign:
                        foreign["expected"] = self.mutate(producer, rollback[0], "same-inode")
                        raise secondary
                def validate():
                    raise primary
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                     mock.patch.object(producer.os, "fsync", side_effect=sync):
                    with self.assertRaises(RuntimeError) as caught:
                        producer.install_files(root, files, baseline, validate)
                self.assertIs(caught.exception, primary)
                self.assert_foreign(producer, rollback[0], foreign["expected"])
                self.assertFalse(rollback[1].exists())
                last = list(files)[-1]
                observed = producer.previous_files(root, files)
                self.assertEqual(observed[last], files[last])
                self.assertEqual(observed[list(files)[0]], baseline[list(files)[0]])
                notes = getattr(primary, "__notes__", ())
                self.assertTrue(any("rollback fsync control" in note for note in notes))
                self.assertTrue(any("owner was not captured" in note for note in notes))

    def test_owned_rollback_temporary_is_cleaned_when_destination_changes(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage, actual_previous = producer.tempfile.mkstemp, producer.previous_files
                rollback, foreign = [], {}
                primary = RuntimeError("rollback destination change control")
                last = list(files)[-1]
                def stage(*args, **kwargs):
                    descriptor, path = actual_stage(*args, **kwargs)
                    if "-rollback-" in kwargs.get("prefix", ""):
                        rollback.append(Path(path))
                    return descriptor, path
                def previous(*args, **kwargs):
                    if rollback and not foreign:
                        foreign["expected"] = self.mutate(producer, root / last, "same-inode")
                    return actual_previous(*args, **kwargs)
                def validate():
                    raise primary
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                     mock.patch.object(producer, "previous_files", side_effect=previous):
                    with self.assertRaises(RuntimeError) as caught:
                        producer.install_files(root, files, baseline, validate)
                self.assertIs(caught.exception, primary)
                self.assert_foreign(producer, root / last, foreign["expected"])
                self.assertTrue(all(not path.exists() for path in rollback))
                self.assertEqual((root / list(files)[0]).read_bytes(), baseline[list(files)[0]])

    def test_cleanup_failure_does_not_replace_original_staging_exception(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage, actual_unlink = producer.tempfile.mkstemp, Path.unlink
                staged = []
                primary = OSError("original second staging failure")
                def stage(*args, **kwargs):
                    if staged:
                        raise primary
                    descriptor, path = actual_stage(*args, **kwargs)
                    staged.append(Path(path))
                    return descriptor, path
                def unlink(path, *args, **kwargs):
                    if staged and path == staged[0]:
                        raise PermissionError("temporary cleanup control")
                    return actual_unlink(path, *args, **kwargs)
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage), \
                     mock.patch.object(Path, "unlink", unlink):
                    with self.assertRaises(OSError) as caught:
                        producer.install_files(root, files, baseline, lambda: True)
                self.assertIs(caught.exception, primary)
                self.assertTrue(staged[0].is_file())
                self.assertEqual(producer.previous_files(root, files), baseline)
                self.assertTrue(any("temporary cleanup control" in note
                                    for note in getattr(primary, "__notes__", ())))

    def test_foreign_recreated_temporary_after_validation_is_preserved_and_reported(self):
        for producer in self.producers:
            with self.subTest(producer=producer.__name__), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                files, baseline = output_fixture(root, True, producer)
                actual_stage = producer.tempfile.mkstemp
                staged, foreign = [], {}
                def stage(*args, **kwargs):
                    descriptor, path = actual_stage(*args, **kwargs)
                    staged.append(Path(path))
                    return descriptor, path
                def validate():
                    self.assertFalse(staged[0].exists())
                    raw = b"foreign recreated prepared pathname"
                    staged[0].write_bytes(raw)
                    staged[0].chmod(0o644)
                    foreign["expected"] = (raw, producer.file_state(staged[0].lstat()))
                    return True
                with mock.patch.object(producer.tempfile, "mkstemp", side_effect=stage):
                    with self.assertRaisesRegex(ValueError, "publication temporary cleanup refused"):
                        producer.install_files(root, files, baseline, validate)
                self.assert_foreign(producer, staged[0], foreign["expected"])
                self.assertEqual(producer.previous_files(root, files), files)


if __name__ == "__main__":
    unittest.main()
