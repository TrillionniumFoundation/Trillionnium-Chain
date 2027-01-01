"""Sixteen explicit-root children controls for the admitted public577 source epoch.

The frozen original test module and all old readers are retained unchanged.
Historical manifests are genuine source inputs, never native qualification.
"""
import copy
from pathlib import Path
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from hia.platform.mempool_durable_node_v1 import publish as checked
from hia.platform.worker_proc_source_v1 import source_history as legacy, publish as worker
from hia.platform.worker_proc_children_source_v1 import source_history as history
from hia.platform.worker_proc_arm_source_v1 import publish as arm


from contextlib import contextmanager
import hashlib
import os

from hia.platform.worker_proc_public577_source_v1 import source_history as public
from hia.tools import worker_proc_children_public577_route_v1 as current_route

ROOT = public.ROOT
HISTORICAL_MANIFESTS = {'process': {'path': 'trillionnium/crates/trnm-worker-agent/native/worker_process_aarch64_manifest.json', 'bytes': 156246, 'sha256': '1a6d71bd553f8096cdf83a2a3210549db36f97f0a13dbdb17b6a472034e35e35', 'git_blob': 'd132fea54d5d052d6ccb9630edb0a40317d12dfb'}, 'clock': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_clock_aarch64_manifest.json', 'bytes': 83280, 'sha256': 'ad7e72f19ed276ea596cedfc1a18c5b937ac85a51bc3ee52050ce3377393271e', 'git_blob': 'e7b907e4774c2444889825c72d7bca9e4c1d8a76'}, 'shell_leaf': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/shell_leaf_aarch64_v1/shell_leaf_manifest.json', 'bytes': 87634, 'sha256': '28e4492cea608df8649041d11a18e578cae4ea66733b2843a682f9a024443de2', 'git_blob': '1273f1213b0d7612cdd30cd63c3bb1aa57df8eb7'}, 'decisions': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/worker_decisions_aarch64_manifest.json', 'bytes': 6116480, 'sha256': '72001bc36eaf99219d81333422b6a417e2af828fbafb77889a11c3a2d110d541', 'git_blob': '65cfad8e5106fbbf366df0f77da5266b07e90870'}, 'task': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/task_lock_aarch64_v1/task_lock_source.json', 'bytes': 128984, 'sha256': 'f6554882db04e0d587730fc62ed1e8ab44268d2176da7e59d26b6d90c313fc7b', 'git_blob': '0c7cafe963e31a0e6d97753e1cd74cf6b454949f'}, 'ack': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ack_append_aarch64_v1/ack_append_source.json', 'bytes': 100734, 'sha256': '0af5e60c9d45efc823d75ac95f3cd3e5dd04ad29fca5f0c6a40f2719ab514574', 'git_blob': '184cd9f5be3a7007028dc6c12967775cfb33318a'}, 'log': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/log_append_aarch64_v1/log_append_source.json', 'bytes': 99307, 'sha256': 'a7456fd218ff5dffe9a81a882e88c402b52b195813a98567992f43e0b09d4717', 'git_blob': 'ea68c4856fbb382b8a45a4b0cbec5bc5e41f92ee'}, 'flush': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_flush_update_aarch64_v1/ingress_flush_update_source.json', 'bytes': 157615, 'sha256': '47d5c56eaadc6c5747b440ce3e91dd445ccef96c1f17cecd0adc72f14c54e599', 'git_blob': 'ad1e0d44e3aeb014236ef5233c8c8c4061718915'}, 'snapshot': {'path': 'trillionnium/crates/trnm-worker-task-state-boundary/native/ingress_snapshot_aarch64_v1/ingress_snapshot_source.json', 'bytes': 81292, 'sha256': 'f276f859d09558e64ba4f0851d3887583279a26fa2d4245dea72c1820f725a02', 'git_blob': '6bdee4bbc1982034b59c4b7265ecae0035801278'}}


def _owned_read(path):
    """Bind an owned view file, including Git metadata with its actual mode."""
    path = Path(path)
    public.need(path.is_absolute() and path.resolve(strict=True) == path,
                "canonical owned children-view file required")
    before = path.lstat()
    public.need(stat.S_ISREG(before.st_mode) and before.st_nlink == 1
                and 0 <= before.st_size <= 16 << 20,
                "bounded single-link owned children-view file required")
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        public.need(public.state(os.fstat(fd)) == public.state(before),
                    "owned children-view open identity differs")
        pieces, remaining = [], before.st_size + 1
        while remaining:
            part = os.read(fd, min(remaining, 1 << 20))
            if not part:
                break
            pieces.append(part)
            remaining -= len(part)
        raw = b"".join(pieces)
        public.need(len(raw) == before.st_size
                    and public.state(os.fstat(fd)) == public.state(before)
                    and public.state(path.lstat()) == public.state(before),
                    "owned children-view file changed during complete read")
        return raw, public.state(before)
    finally:
        os.close(fd)


def _owned_tree(view):
    """Retain the complete temporary source and Git tree, not only callers."""
    view = Path(view)
    public.need(view.is_absolute() and view.resolve(strict=True) == view
                and view.is_dir(), "canonical owned children view required")
    directories = {".": public.state(view.lstat())}
    files = {}
    for path in sorted(view.rglob("*")):
        public.need(path.resolve(strict=True) == path and not path.is_symlink(),
                    "linked owned children-view entry refused")
        name = path.relative_to(view).as_posix()
        info = path.lstat()
        if stat.S_ISDIR(info.st_mode):
            directories[name] = public.state(info)
        else:
            raw, stamp = _owned_read(path)
            files[name] = {**public.identity(raw), "physical": stamp}
    return {"directories": directories, "files": files}


def _put_owned(view, name, raw):
    path = view / name
    public.need(type(name) is str and name not in ("", ".")
                and not Path(name).is_absolute() and Path(name).as_posix() == name
                and ".." not in Path(name).parts and "\\" not in name
                and "\0" not in name, "canonical owned source destination required")
    path.parent.mkdir(parents=True, exist_ok=True)
    public.need(path.parent.resolve(strict=True) == path.parent,
                "owned children-view destination parent differs")
    with path.open("xb") as stream:
        stream.write(raw)
    path.chmod(0o644)
    actual, stamp = _owned_read(path)
    public.need(actual == raw and stat.S_IMODE(stamp[2]) == 0o644,
                "owned children-view copy differs")


def _manifest_bytes(profile, tree, raw):
    """Read only a fixed genuine e2ebe manifest, never a current output projection."""
    public.need(profile in HISTORICAL_MANIFESTS,
                "unreviewed historical ARM manifest profile")
    row = HISTORICAL_MANIFESTS[profile]
    expected = b"100644 blob " + row["git_blob"].encode() + b"\t" + row["path"].encode() + b"\0"
    public.need(tree == expected, "genuine historical ARM manifest coordinate differs")
    oid = hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw).hexdigest()
    public.need(public.identity(raw) == {key: row[key] for key in ("bytes", "sha256")}
                and oid == row["git_blob"],
                "complete genuine historical ARM manifest bytes differ")
    return raw


def _historical_manifest(root, profile):
    row = HISTORICAL_MANIFESTS[profile]
    tree = public.git(root, "ls-tree", "-z", public.PREDECESSOR, "--", row["path"])
    raw = public.git(root, "show", public.PREDECESSOR + ":" + row["path"])
    return _manifest_bytes(profile, tree, raw)


@contextmanager
def current_children_view(root=ROOT):
    """Run the original sixteen source controls within an admitted current epoch.

    All imported modules keep their real checkout and their original ROOT.
    The unchanged readers receive the owned view explicitly. The old ARM
    roster checker still reads its original immutable contracts at that real
    checkout; only its historical manifest inputs come from genuine e2ebe.
    """
    root = public.canonical_root(root)
    public.need(root == ROOT == arm.ROOT == worker.ROOT == history.ROOT == legacy.ROOT,
                "children controls belong to different physical checkouts")
    with current_route.source_epoch(root) as epoch:
        public.need(epoch == "public577", "current children scope requires the public577 epoch")
        public.need(set(HISTORICAL_MANIFESTS) == set(arm.PROFILES)
                    and all(row["path"] == arm.PROFILES[profile][0] + arm.PROFILES[profile][1]
                            for profile, row in HISTORICAL_MANIFESTS.items()),
                    "exact independent historical ARM manifest roster differs")
        manifests = {profile: _historical_manifest(root, profile)
                     for profile in HISTORICAL_MANIFESTS}
        additions, _ = public.read_bound(root / history.ARM_ADDITIONS)
        with public.children_view(root) as view:
            _put_owned(view, history.ARM_ADDITIONS, additions)
            for profile, row in HISTORICAL_MANIFESTS.items():
                _put_owned(view, row["path"], manifests[profile])
            history.arm_additions(view, arm.SOURCE_ROSTERS)
            value = history.contract(view)
            complete = {"public577": public.document(root), **value}
            public.validate(complete)
            before = _owned_tree(view)
            evidence = {
                "schema": "trnm.worker-children-public577-source-controls.v1",
                "actual_source_root": str(root),
                "owned_children_root": str(view),
                "current_source_chain": public.proof(complete),
                "historical_manifest_commit": public.PREDECESSOR,
                "historical_manifest_tree": public.PREDECESSOR_TREE,
                "historical_manifest_inputs": HISTORICAL_MANIFESTS,
                "original_methods": list(current_route.METHODS),
                "original_method_count": 16,
                "reader_roots_rebound": False,
                "historical_results_used_as_current_qualification": False,
                "current_native_worker_execution_claimed": False,
                "aarch64_execution_claimed": False,
                "whole_chain_native": False,
            }
            error = None
            try:
                yield view, value, evidence
            except BaseException as exc:
                error = exc
                raise
            finally:
                try:
                    public.need(_owned_tree(view) == before,
                                "complete owned children source/Git interval changed")
                except BaseException as interval_error:
                    if error is None:
                        raise
                    error.add_note("owned children view also changed: " + repr(interval_error))


class WorkerProcChildrenSourceHistory(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.actual_root = ROOT
        cls.current_source_view = current_children_view(ROOT)
        view, value, evidence = cls.current_source_view.__enter__()
        cls.addClassCleanup(cls.current_source_view.__exit__, None, None, None)
        cls.children_root, cls.value = view, value
        cls.current_source_evidence = evidence

    def test_actual_two_stage_git_roundtrip_and_exact_hunk_rosters(self):
        self.assertEqual([len(row["hunks"]) for row in self.value["children"]["files"].values()], [1, 2, 4])
        self.assertEqual([len(row["hunks"]) for row in self.value["identity"]["files"].values()], [1, 2, 5])
        self.assertEqual(tuple(self.value["children"]["files"]), legacy.PATHS)
        for name in history.PATHS:
            with self.subTest(path=name):
                physical = checked.read_file(self.children_root / name)
                intermediate = history.predecessor_blob(self.children_root, name)
                oldest = legacy.blob(self.children_root, name)
                self.assertEqual(history.inverse(name, physical, self.value), oldest)
                self.assertEqual(history.forward(name, oldest, self.value), physical)
                self.assertEqual(legacy.project(physical, self.value["children"]["files"][name], reverse=True),
                                 intermediate)
                self.assertEqual(legacy.inverse(name, intermediate, self.value["identity"]), oldest)

    def test_unchanged_legacy_validator_still_refuses_physical_children(self):
        for path in (legacy.CONTRACT, history.LEGACY_VALIDATOR):
            self.assertEqual(checked.read_file(self.children_root / path),
                             history.predecessor_blob(self.children_root, path))
        with self.assertRaisesRegex(ValueError, "complete current source identity"):
            legacy.contract(self.children_root)
        self.assertEqual(len(self.value["identity"]["original_publishers"]), 10)
        for name, expected in self.value["identity"]["original_publishers"].items():
            self.assertEqual(history.identity(legacy.blob(self.children_root, name)), expected)
            self.assertEqual(history.identity(checked.read_file(self.children_root / name)), expected)

    def test_temporary_identity_view_keeps_physical_source_and_head_unchanged(self):
        before = {name: (checked.read_file(self.children_root / name),
                         stat.S_IMODE((self.children_root / name).stat().st_mode)) for name in history.PATHS}
        head = history.git(self.children_root, "rev-parse", "HEAD")
        with history.identity_view(self.children_root) as view:
            self.assertNotEqual(view, self.children_root)
            self.assertEqual(legacy.contract(view), self.value["identity"])
            for name in history.PATHS:
                self.assertEqual(checked.read_file(view / name), history.predecessor_blob(self.children_root, name))
        self.assertFalse(view.exists())
        self.assertEqual(before, {name: (checked.read_file(self.children_root / name),
                                        stat.S_IMODE((self.children_root / name).stat().st_mode))
                                  for name in history.PATHS})
        self.assertEqual(history.git(self.children_root, "rev-parse", "HEAD"), head)

    def test_unreviewed_current_owner_bytes_refuse(self):
        read = checked.read_file
        for name in history.PATHS:
            raw = read(self.children_root / name)
            for modified in (raw + b"\n", b" " + raw, raw[:-1]):
                def changed(path, *, selected=name, body=modified):
                    return body if Path(path) == self.children_root / selected else read(path)
                with self.subTest(path=name, bytes=len(modified)), \
                        patch.object(checked, "read_file", side_effect=changed), \
                        self.assertRaisesRegex(ValueError, "complete current source identity"):
                    history.contract(self.children_root)

    def test_changed_contracts_validator_and_original_publishers_refuse(self):
        read = checked.read_file
        for name in (history.CONTRACT, legacy.CONTRACT, history.LEGACY_VALIDATOR, *legacy.ORIGINALS):
            def changed(path, *, selected=name):
                raw = read(path)
                return raw + b"\n" if Path(path) == self.children_root / selected else raw
            with self.subTest(path=name), patch.object(checked, "read_file", side_effect=changed), \
                    self.assertRaises(ValueError):
                history.contract(self.children_root)

    def test_actual_predecessor_tree_and_ancestry_are_required(self):
        real_git = history.git
        def wrong_tree(root, *args):
            return b"0" * 40 + b"\n" if args == ("rev-parse", history.PREDECESSOR + "^{tree}") else real_git(root, *args)
        with patch.object(history, "git", side_effect=wrong_tree), \
                self.assertRaisesRegex(ValueError, "actual children predecessor tree"):
            history.contract(self.children_root)
        def unrelated(root, *args):
            if args == ("merge-base", "--is-ancestor", history.PREDECESSOR, "HEAD"):
                raise subprocess.CalledProcessError(1, ["git", *args])
            return real_git(root, *args)
        with patch.object(history, "git", side_effect=unrelated), \
                self.assertRaises(subprocess.CalledProcessError):
            history.contract(self.children_root)

    def test_actual_intermediate_git_blobs_cannot_be_substituted(self):
        original = history.predecessor_blob
        for name in history.PATHS:
            def changed(root, path, *, selected=name):
                raw = original(root, path)
                return raw + b"\n" if path == selected else raw
            with self.subTest(path=name), patch.object(history, "predecessor_blob", side_effect=changed), \
                    self.assertRaisesRegex(ValueError, "exact children source round trip"):
                history.contract(self.children_root)

    def test_co_mutated_chain_or_reordered_stages_cannot_gain_admission(self):
        variants = []
        for stage in ("children", "identity"):
            changed = copy.deepcopy(self.value)
            changed[stage]["files"][history.PATHS[0]]["current"]["sha256"] = "0" * 64
            variants.append(changed)
            changed = copy.deepcopy(self.value)
            changed[stage]["files"][history.PATHS[1]]["hunks"][0]["current_start"] += 1
            variants.append(changed)
        variants.extend(({"identity": self.value["children"], "children": self.value["identity"]},
                         {**self.value, "unreviewed": True}))
        raw = checked.read_file(self.children_root / history.PATHS[0])
        for index, value in enumerate(variants):
            with self.subTest(mutation=index), self.assertRaises(ValueError):
                history.inverse(history.PATHS[0], raw, value)

    def test_intermediate_source_and_unknown_paths_are_not_current_children(self):
        for name in history.PATHS:
            with self.subTest(path=name), self.assertRaisesRegex(ValueError, "complete current source identity"):
                history.inverse(name, history.predecessor_blob(self.children_root, name), self.value)
        for function in (history.inverse, history.forward):
            with self.assertRaisesRegex(ValueError, "unreviewed children"):
                function(legacy.PREFIX + "src/main.rs", b"unreviewed", self.value)
        with self.assertRaisesRegex(ValueError, "unreviewed children predecessor"):
            history.predecessor_blob(self.children_root, "outside.rs")

    def test_owner_mode_changes_and_linked_source_are_refused(self):
        with history.identity_view(self.children_root) as view:
            for name in history.PATHS:
                (view / name).write_bytes(checked.read_file(self.children_root / name))
            target = view / history.PATHS[0]
            target.chmod(0o600)
            with self.assertRaisesRegex(ValueError, "owner mode"):
                history.contract(view)
            target.chmod(0o644)
            target.unlink()
            target.symlink_to(self.children_root / history.PATHS[0])
            with self.assertRaises(ValueError):
                history.contract(view)
        with tempfile.TemporaryDirectory() as folder:
            alias = Path(folder) / "source"
            alias.symlink_to(self.children_root, target_is_directory=True)
            with self.assertRaises(ValueError):
                history.contract(alias)

    def test_physical_source_interval_change_is_refused(self):
        read = checked.read_file
        selected = self.children_root / history.PATHS[0]
        count = 0
        def changed(path):
            nonlocal count
            raw = read(path)
            if Path(path) == selected:
                count += 1
                if count > 1:
                    return raw + b"\n"
            return raw
        with patch.object(checked, "read_file", side_effect=changed), \
                self.assertRaisesRegex(ValueError, "physical children source interval"):
            history.contract(self.children_root)

    def test_successor_proof_keeps_both_frozen_contracts_and_execution_scope(self):
        value = history.proof(self.value)
        self.assertEqual(value["children_contract"]["sha256"], history.CONTRACT_SHA256)
        self.assertEqual(value["identity_contract"]["sha256"], legacy.CONTRACT_SHA256)
        self.assertEqual(value["children_predecessor_commit"], history.PREDECESSOR)
        self.assertEqual(value["historical_source_parent_commit"], legacy.PARENT)
        self.assertIs(value["original_identity_contract_changed"], False)
        self.assertIs(value["historical_results_used_as_current_qualification"], False)

    def test_x64_new_namespace_preserves_original_identity_proof(self):
        before = {"sources": {"prior.rs": history.identity(b"retained")},
                  worker.LEGACY_FIELD: {"schema": "trnm.worker-proc-current-source.v1", "retained": True}}
        old = copy.deepcopy(before)
        physical = {**before["sources"], worker.SELF: history.identity(b"publisher")}
        value = worker.rebound(before, history.encoded(before), physical, self.value, history.identity(b"receipt"))
        self.assertEqual(before, old)
        self.assertEqual(value[worker.LEGACY_FIELD], old[worker.LEGACY_FIELD])
        proof = value[worker.FIELD]
        self.assertEqual(proof["schema"], "trnm.worker-proc-children-current-source.v1")
        self.assertEqual(proof["source_history"], history.proof(self.value))
        self.assertEqual(proof["predecessor_proc_source_binding"], history.identity(history.encoded(old[worker.LEGACY_FIELD])))
        self.assertIs(proof["ordinary_worker_execution_claimed"], False)
        self.assertIs(proof["aarch64_execution_claimed"], False)
        with self.assertRaisesRegex(ValueError, "unexpectedly claims"):
            worker.rebound(value, history.encoded(value), physical, self.value, history.identity(b"receipt"))

    def test_x64_requires_both_ordinary_publications_before_original_production(self):
        for module in (worker.proc, worker.children):
            with self.subTest(publication=module.__name__), \
                    patch.object(worker.history, "contract", return_value=self.value), \
                    patch.object(worker.proc, "verify_existing", return_value={}), \
                    patch.object(worker.children, "verify_existing", return_value={}), \
                    patch.object(module, "verify_existing", side_effect=ValueError("actual ordinary publication absent")), \
                    patch.object(worker.original, "snapshot") as original, \
                    self.assertRaisesRegex(ValueError, "actual ordinary publication absent"):
                worker.snapshot()
            original.assert_not_called()

    def test_each_arm_addition_set_preserves_all_original_roster_pins(self):
        additions = history.arm_additions(self.children_root, arm.SOURCE_ROSTERS)
        self.assertEqual(set(additions), set(arm.PROFILES))
        for profile, (prefix, manifest_name, *unused) in arm.PROFILES.items():
            original = arm.decode(checked.read_file(self.children_root / (prefix + manifest_name)))
            # A previously emitted successor may already contain the declared additions.
            registry_additions = arm.registry.arm_additions(profile, self.actual_root)
            names = sorted(set(original["sources"]) - set(additions[profile]) - registry_additions)
            self.assertEqual({**arm.identity(arm.encoded(names)), "count": len(names)}, arm.SOURCE_ROSTERS[profile])
            current = sorted(set(names) | set(additions[profile]) | registry_additions)
            with self.subTest(profile=profile):
                arm.check_source_roster(profile, current)
                for changed in (current[1:], current + ["hia/undeclared-arm-input.hepta"],
                                [name for name in current if name != additions[profile][0]],
                                [name for name in current if name != names[0]]):
                    with self.assertRaises(ValueError):
                        arm.check_source_roster(profile, changed)

    def test_arm_addition_contract_cannot_rebind_old_rosters(self):
        rosters = copy.deepcopy(arm.SOURCE_ROSTERS)
        rosters["process"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "unchanged independent ARM"):
            history.arm_additions(self.children_root, rosters)
        read = checked.read_file
        def changed(path):
            raw = read(path)
            return raw + b"\n" if Path(path) == self.children_root / history.ARM_ADDITIONS else raw
        with patch.object(checked, "read_file", side_effect=changed), \
                self.assertRaisesRegex(ValueError, "frozen ARM children source additions"):
            history.arm_additions(self.children_root, arm.SOURCE_ROSTERS)


if __name__ == "__main__":
    unittest.main()
