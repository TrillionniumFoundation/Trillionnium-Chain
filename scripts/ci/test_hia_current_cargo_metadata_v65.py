#!/usr/bin/env python3
"""V65 gate role controls; synthetic contexts do not claim hosted execution."""
from __future__ import annotations
import copy
from pathlib import Path
import unittest
import run_current_cargo_metadata_v65 as gate

HEAD = "1" * 40


def hosted_fixture(event="push"):
    environment = {
        "GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY": gate.REPOSITORY,
        "GITHUB_REF": gate.REF, "GITHUB_SHA": HEAD, "GITHUB_WORKFLOW_SHA": HEAD,
        "GITHUB_WORKFLOW_REF": gate.REPOSITORY + "/" + gate.WORKFLOW + "@" + gate.REF,
        "GITHUB_EVENT_NAME": event, "GITHUB_RUN_ID": "1234", "GITHUB_RUN_ATTEMPT": "1",
    }
    payload = {"repository": {"full_name": gate.REPOSITORY}, "ref": gate.REF}
    if event == "push":
        payload.update(after=HEAD, deleted=False)
    return environment, payload


def receipt_fixture():
    return {
        "schema": "trnm.current-cargo-graph-capture.v65", "mode": "replay",
        "status": "PASS_V65_EIGHT_ACTUAL_METADATA_REPLAY_NOT_COMMITTED_QUALIFICATION",
        "metadata_command_count": 8, "input_base_head": HEAD,
        "exact_committed_current_qualified": False, **gate.observed.FALSE_CLAIMS,
        "source_before": {"fixture": "source"}, "source_after": {"fixture": "source"},
        "runner_sources_before": {"fixture": "readers"}, "runner_sources_after": {"fixture": "readers"},
        "tools_before": {"fixture": "tools"}, "tools_after": {"fixture": "tools"},
        "registry_archives_before": {"fixture": "registry"}, "registry_archives_after": {"fixture": "registry"},
        "graph_summaries": {"fixture": "graphs"},
    }


class CurrentGateControls(unittest.TestCase):
    def test_push_and_dispatch_have_explicit_current_workflow_roles(self):
        for name in ("push", "workflow_dispatch"):
            with self.subTest(event=name):
                environment, payload = hosted_fixture(name)
                result = gate.validate_hosted_context(HEAD, environment, payload)
                self.assertEqual(result["head"], HEAD)
                self.assertEqual(result["event"], name)
                self.assertEqual(result["workflow"], gate.WORKFLOW)

    def test_wrong_repository_ref_head_workflow_and_run_are_refused(self):
        for key, value in (
            ("GITHUB_ACTIONS", "false"), ("GITHUB_REPOSITORY", "another/repository"),
            ("GITHUB_REF", "refs/heads/main"), ("GITHUB_SHA", "2" * 40),
            ("GITHUB_WORKFLOW_SHA", "2" * 40),
            ("GITHUB_WORKFLOW_REF", gate.REPOSITORY + "/another.yml@" + gate.REF),
            ("GITHUB_RUN_ID", "0"), ("GITHUB_RUN_ATTEMPT", "0"),
        ):
            with self.subTest(field=key):
                environment, payload = hosted_fixture()
                environment[key] = value
                with self.assertRaises(ValueError):
                    gate.validate_hosted_context(HEAD, environment, payload)

    def test_event_source_disagreement_and_legacy_pr_role_are_refused(self):
        for change in ({"after": "2" * 40}, {"ref": "refs/heads/main"}, {"deleted": True},
                       {"repository": {"full_name": "another/repository"}}):
            with self.subTest(change=change):
                environment, payload = hosted_fixture()
                payload.update(change)
                with self.assertRaises(ValueError):
                    gate.validate_hosted_context(HEAD, environment, payload)
        environment, payload = hosted_fixture()
        environment["GITHUB_EVENT_NAME"] = "pull_request"
        with self.assertRaisesRegex(ValueError, "historical or unrelated event"):
            gate.validate_hosted_context(HEAD, environment, payload)

    def test_complete_current_catalogue_has_26_real_unique_ids(self):
        suite, ids = gate.control_suite(Path(__file__).resolve().parents[2])
        self.assertEqual(len(ids), 26)
        self.assertEqual(len(set(ids)), 26)
        self.assertEqual([case.id() for case in gate._cases(suite)], ids)
        self.assertTrue(all(name.startswith("test_hia_exact_ci_graph_v65.") for name in ids))

    def test_replay_cannot_be_relabelled_as_committed_current(self):
        for key, value in (("mode", "local"), ("exact_committed_current_qualified", True),
                           ("status", "PASS_EXACT_COMMITTED_V65_EIGHT_METADATA_GRAPHS")):
            with self.subTest(field=key):
                first, second = receipt_fixture(), receipt_fixture()
                second[key] = value
                with self.assertRaises(ValueError):
                    gate.validate_pair(first, second, "replay", HEAD)

    def test_another_head_or_old_schema_cannot_supply_second_observation(self):
        for key, value in (("input_base_head", "2" * 40),
                           ("schema", "trnm.current-cargo-graph-capture.v63"),
                           ("metadata_command_count", 7)):
            with self.subTest(field=key):
                first, second = receipt_fixture(), receipt_fixture()
                second[key] = value
                with self.assertRaises(ValueError):
                    gate.validate_pair(first, second, "replay", HEAD)

    def test_source_reader_tool_archive_and_graph_intervals_are_exact(self):
        for key in ("source_before", "source_after", "runner_sources_before", "runner_sources_after",
                    "tools_before", "tools_after", "registry_archives_before", "registry_archives_after",
                    "graph_summaries"):
            with self.subTest(field=key):
                first, second = receipt_fixture(), receipt_fixture()
                second[key] = {"fixture": "different"}
                with self.assertRaises(ValueError):
                    gate.validate_pair(first, second, "replay", HEAD)

    def test_metadata_cannot_gain_native_or_production_claims(self):
        for key in gate.observed.FALSE_CLAIMS:
            with self.subTest(claim=key):
                first, second = receipt_fixture(), receipt_fixture()
                second[key] = True
                with self.assertRaises(ValueError):
                    gate.validate_pair(first, second, "replay", HEAD)

import json
import os
import subprocess
import tempfile
from unittest import mock
import prepare_current_cargo_metadata_v65 as preparation


class EntryAndPreparationControls(unittest.TestCase):
    def test_actual_run_refuses_wrong_hosted_context_before_controls_or_metadata(self):
        root = Path(__file__).resolve().parents[2]
        head = gate.observed.git(root, "rev-parse", "HEAD")
        environment, payload = hosted_fixture()
        environment.update(GITHUB_REPOSITORY="another/repository",
                           GITHUB_SHA=head, GITHUB_WORKFLOW_SHA=head,
                           GITHUB_WORKSPACE=str(root), RUNNER_OS="Linux", RUNNER_ARCH="X64")
        payload["after"] = head
        with tempfile.TemporaryDirectory(prefix="v65-hosted-entry-") as temporary:
            base = Path(temporary).resolve()
            old, home, output = base / "old", base / "cargo", base / "gate"
            old.mkdir()
            home.mkdir()
            event = base / "event.json"
            event.write_text(json.dumps(payload))
            event.chmod(0o644)
            environment["GITHUB_EVENT_PATH"] = str(event)
            with mock.patch.dict(os.environ, environment, clear=True), \
                    mock.patch.object(gate.platform, "system", return_value="Linux"), \
                    mock.patch.object(gate.platform, "machine", return_value="x86_64"), \
                    mock.patch.object(gate.observed, "_roots", return_value=head), \
                    mock.patch.object(gate.observed, "authority") as authority, \
                    mock.patch.object(gate, "run_controls") as controls, \
                    mock.patch.object(gate.observed, "verify") as metadata:
                with self.assertRaisesRegex(ValueError, "exact hosted repository/ref/head/workflow"):
                    gate.run(root, old, home, head, output, "hosted")
                authority.assert_not_called()
                controls.assert_not_called()
                metadata.assert_not_called()
            report = json.loads((output / "gate.json").read_text())
            self.assertEqual(report["status"], "FAILED")
            self.assertNotIn("controls", report)
            self.assertNotIn("observations", report)
            self.assertFalse(report["exact_committed_current_qualified"])

    def test_sparse_names_cannot_be_patterns_aliases_or_duplicates(self):
        for names in (("source", "source"), ("/source",), ("a/../b",), ("a//b",),
                      ("a\nb",), ("a*b",), ("!source",), (".git/config",)):
            with self.subTest(names=names), self.assertRaises(ValueError):
                preparation.paths(names)
        self.assertEqual(preparation.paths(["x/file.py", ".github/workflows/x.yml"]),
                         [".github/workflows/x.yml", "x/file.py"])

    def test_complete_source_and_absence_denominators_are_required(self):
        root = Path(__file__).resolve().parents[2]
        document = preparation.document(root)
        self.assertEqual(len(preparation.source_maps(document)["current"]), 841)
        for change in ("count", "current_absence", "old_absence"):
            candidate = copy.deepcopy(document)
            if change == "count":
                candidate["source_maps"]["current"]["extra"].pop(
                    next(iter(candidate["source_maps"]["current"]["extra"])))
            elif change == "current_absence":
                name = next(iter(candidate["source_maps"]["current"]["extra"]))
                candidate["source_maps"]["current"]["extra"][name] = None
            else:
                old = candidate["source_maps"]["old"]["extra"]
                name = next(name for name, row in old.items() if row is None)
                old[name] = candidate["source_maps"]["current"]["extra"][name]
                candidate["source_modes"]["old"][name] = 0o644
            with self.subTest(change=change), self.assertRaises(ValueError):
                preparation.source_maps(candidate)

    def test_preparation_regular_reads_refuse_aliases_modes_and_hardlinks(self):
        with tempfile.TemporaryDirectory(prefix="v65-prepare-physical-") as temporary:
            root = Path(temporary).resolve()
            source = root / "source"
            source.write_bytes(b"source\n")
            source.chmod(0o644)
            self.assertEqual(preparation.regular(root, "source")[0], b"source\n")
            source.chmod(0o600)
            with self.assertRaises(ValueError):
                preparation.regular(root, "source")
            source.chmod(0o644)
            (root / "alias").symlink_to(source)
            with self.assertRaises(ValueError):
                preparation.regular(root, "alias")
            os.link(source, root / "linked")
            with self.assertRaises(ValueError):
                preparation.regular(root, "source")

    def test_real_partial_clone_sparse_worktrees_and_missing_local_blob_refusal(self):
        with tempfile.TemporaryDirectory(prefix="v65-prepare-git-") as temporary:
            base = Path(temporary).resolve()
            origin, current, historical, evidence = (base / name for name in
                                                      ("origin", "current", "historical", "evidence"))
            origin.mkdir()
            evidence.mkdir()
            environment = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}

            def run(cwd, *arguments):
                return subprocess.check_output(["/usr/bin/git", *arguments], cwd=cwd, env=environment,
                                               stderr=subprocess.PIPE).decode().strip()

            previous_umask = os.umask(0o022)
            try:
                run(origin, "init", "--initial-branch=fixture")
                run(origin, "config", "user.name", "V65 fixture")
                run(origin, "config", "user.email", "v65-fixture@example.invalid")
                (origin / "old.txt").write_bytes(b"historical source\n")
                (origin / "unneeded.txt").write_bytes(b"not selected\n")
                run(origin, "add", ".")
                run(origin, "commit", "-m", "fixture original")
                old = run(origin, "rev-parse", "HEAD")
                (origin / "new.txt").write_bytes(b"current source\n")
                run(origin, "add", "new.txt")
                run(origin, "commit", "-m", "fixture current")
                head = run(origin, "rev-parse", "HEAD")
                server = base / "server.git"
                run(base, "clone", "--bare", str(origin), str(server))
                run(server, "config", "uploadpack.allowFilter", "true")
                run(base, "clone", "--filter=blob:none", "--no-checkout", server.as_uri(), str(current))
                self.assertEqual(run(current, "config", "--get", "remote.origin.partialclonefilter"), "blob:none")
                self.assertEqual(run(current, "config", "--get", "remote.origin.promisor"), "true")
                git = preparation.Git(current, evidence, timeout=60)
                now = preparation.tree(git, current, head, ["new.txt"])
                before = preparation.tree(git, current, old, ["old.txt"])
                unneeded = preparation.tree(git, current, head, ["unneeded.txt"])
                with self.assertRaisesRegex(ValueError, "absent locally"):
                    preparation.local_objects(git, (now, before))
                preparation.materialize(git, current, head, now)
                preparation.materialize(git, historical, old, before, create=True)
                self.assertEqual(set(preparation.files(current, now)), {"new.txt"})
                self.assertEqual(set(preparation.files(historical, before)), {"old.txt"})
                self.assertFalse((current / "unneeded.txt").exists())
                self.assertFalse((historical / "new.txt").exists())
                self.assertEqual(len(preparation.local_objects(git, (now, before))), 2)
                with self.assertRaisesRegex(ValueError, "absent locally"):
                    preparation.local_objects(git, (unneeded,))
                with self.assertRaisesRegex(ValueError, "absent locally"):
                    preparation.local_objects(git, ({"missing": ["100644", "blob", "0" * 40]},))
                self.assertTrue(all(not row["fetch_allowed"] for row in git.commands
                                    if "cat-file" in row["args"]))
            finally:
                os.umask(previous_umask)

    def test_nonancestor_history_has_explicit_finite_fetch_and_offline_missing_refusals(self):
        with tempfile.TemporaryDirectory(prefix="v65-native-history-") as temporary:
            base = Path(temporary).resolve()
            origin, current, evidence = (base / name for name in ("origin", "current", "evidence"))
            origin.mkdir()
            evidence.mkdir()
            environment = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
            environment.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
                               GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")

            def raw(cwd, *args):
                return subprocess.check_output(["/usr/bin/git", *args], cwd=cwd, env=environment,
                                               stderr=subprocess.PIPE)

            def run(cwd, *args):
                return raw(cwd, *args).decode().strip()

            previous_umask = os.umask(0o022)
            try:
                run(origin, "init", "--initial-branch=main")
                run(origin, "config", "user.name", "V65 fixture")
                run(origin, "config", "user.email", "v65-fixture@example.invalid")
                (origin / "old.txt").write_bytes(b"baseline input\n")
                run(origin, "add", ".")
                run(origin, "commit", "-m", "baseline")
                baseline = run(origin, "rev-parse", "HEAD")
                (origin / "current.txt").write_bytes(b"current input\n")
                run(origin, "add", ".")
                run(origin, "commit", "-m", "current")
                head = run(origin, "rev-parse", "HEAD")
                run(origin, "switch", "-c", "donor", baseline)
                (origin / "donor").mkdir()
                (origin / "donor/needed.txt").write_bytes(b"selected nonancestor input\n")
                (origin / "unrelated/deep").mkdir(parents=True)
                (origin / "unrelated/deep/unused.txt").write_bytes(b"unselected donor input\n")
                run(origin, "add", ".")
                run(origin, "commit", "-m", "nonancestor donor")
                donor = run(origin, "rev-parse", "HEAD")

                history = {}
                for commit, role, name in ((baseline, "baseline", "old.txt"),
                                           (donor, "donor", "donor/needed.txt")):
                    commit_raw = raw(origin, "cat-file", "commit", commit)
                    body = raw(origin, "show", commit + ":" + name)
                    pin = {**preparation.identity(body), "mode": 0o644}
                    path_trees = {"": run(origin, "rev-parse", commit + "^{tree}")}
                    for parent in Path(name).parents:
                        if str(parent) != ".":
                            path_trees[str(parent)] = run(origin, "rev-parse", commit + ":" + str(parent))
                    history[commit] = {
                        "role": role, "commit_bytes": len(commit_raw),
                        "commit_sha256": preparation.hashlib.sha256(commit_raw).hexdigest(),
                        "root_tree": path_trees[""], "blobs": {name: pin}, "blob_count": 1,
                        "path_trees": path_trees, "path_tree_count": len(path_trees),
                    }
                server = base / "server.git"
                run(base, "clone", "--bare", str(origin), str(server))
                run(server, "config", "uploadpack.allowFilter", "true")
                run(server, "config", "uploadpack.allowAnySHA1InWant", "true")
                run(base, "clone", "--filter=blob:none", "--no-checkout", "--single-branch",
                    "--branch", "main", server.as_uri(), str(current))
                self.assertEqual(run(current, "rev-parse", "HEAD"), head)
                self.assertEqual(run(current, "rev-parse", "--is-shallow-repository"), "false")
                git = preparation.Git(current, evidence, timeout=60)
                objects = preparation.historical_objects(history)
                missing_by_type = {
                    "commit": donor,
                    "tree": history[donor]["root_tree"],
                    "blob": history[baseline]["blobs"]["old.txt"]["git_blob"],
                }
                for kind, oid in missing_by_type.items():
                    with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "absent locally"):
                        preparation.read_historical_objects(git, {oid: objects[oid]})
                with self.assertRaisesRegex(ValueError, "absent locally"):
                    preparation.prepare_historical_objects(git, history)
                self.assertFalse(any("fetch" in row["args"] for row in git.commands))
                actual = preparation.prepare_historical_objects(git, history, fetch=True)
                self.assertEqual(set(actual), set(objects))
                self.assertEqual(preparation.prepare_historical_objects(git, history), actual)
                fetches = [row for row in git.commands if "fetch" in row["args"]]
                self.assertEqual(len(fetches), 3)
                self.assertIn("--filter=tree:0", fetches[0]["args"])
                self.assertIn("--filter=tree:0", fetches[1]["args"])
                self.assertIn("--filter=blob:none", fetches[2]["args"])
                self.assertTrue(fetches[0]["fetch_allowed"])
                self.assertTrue(all(not row["fetch_allowed"] for row in git.commands
                                    if "cat-file" in row["args"]))
                for spec, kind in (("unrelated", "tree"), ("unrelated/deep/unused.txt", "blob")):
                    oid = run(origin, "rev-parse", donor + ":" + spec)
                    with self.subTest(unselected=spec), self.assertRaisesRegex(ValueError, "absent locally"):
                        preparation.read_historical_objects(
                            git, {oid: {"type": kind, "bytes": None, "sha256": None}})
                with self.assertRaises(subprocess.CalledProcessError):
                    raw(current, "merge-base", "--is-ancestor", donor, head)
                self.assertEqual(run(current, "config", "--get", "remote.origin.partialclonefilter"),
                                 "blob:none")
            finally:
                os.umask(previous_umask)


    def test_declared_support_materializes_every_frozen_v63_v62_reader(self):
        root = Path(__file__).resolve().parents[2]
        source64 = gate.observed.source64
        reader64 = gate.observed.reader64
        relation = source64.load_relation(root)
        frozen = {**relation["retained_readers"], **reader64.FROZEN_V62_CURRENT_READERS}
        self.assertEqual(len(frozen), 9)
        declared = (set(preparation.source_maps(preparation.document(root))["current"])
                    | set(preparation.SUPPORT) | {preparation.SELF})
        self.assertLessEqual(set(frozen) | {source64.RELATION}, declared)
        with tempfile.TemporaryDirectory() as name:
            fixture = Path(name)
            for path in sorted((set(frozen) | {source64.RELATION}) & declared):
                raw, mode = preparation.regular(root, path)
                target = fixture / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(raw)
                target.chmod(mode)
            # Replay the unchanged physical reader guard, independent of the
            # preparer's path list. A warm source tree must not hide an omission.
            reader64.verify_retained_current_readers(fixture)
            for path in sorted(frozen):
                target = fixture / path
                original = target.read_bytes()
                with self.subTest(missing=path):
                    target.unlink()
                    with self.assertRaises((OSError, ValueError)):
                        reader64.verify_retained_current_readers(fixture)
                    target.write_bytes(original)
                    target.chmod(0o644)
                    reader64.verify_retained_current_readers(fixture)
                with self.subTest(changed=path):
                    target.write_bytes(original + b"\n")
                    with self.assertRaises(ValueError):
                        reader64.verify_retained_current_readers(fixture)
                    target.write_bytes(original)
                    target.chmod(0o644)
                    reader64.verify_retained_current_readers(fixture)

    def test_offline_verification_refuses_missing_no_lazy_fetch_contract(self):
        with mock.patch.dict(os.environ, {"GIT_NO_LAZY_FETCH": "0"}):
            with self.assertRaisesRegex(ValueError, "offline Git readback must be explicit"):
                preparation.verify(Path("/unused/current"), Path("/unused/old"), HEAD, Path("/unused/output"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
