#!/usr/bin/env python3
"""Local real-Git controls for the hosted source recovery boundary.

These tests do not run or qualify the original nine native producer groups.
"""
import base64
import copy
import hashlib
import json
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import host


def blob_id(raw):
    return hashlib.sha1(b"blob " + str(len(raw)).encode() + b"\0" + raw,
                        usedforsecurity=False).hexdigest()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.helper = self.root / "helper"
        self.helper.mkdir()
        self.here = patch.object(host, "HERE", self.helper)
        self.here.start()
        self.addCleanup(self.here.stop)
        self.raw = b"# Archived chain source integration\n"
        self.oid = blob_id(self.raw)
        self.admission = {
            "head": "1" * 40,
            "tree": "2" * 40,
            "git_required_present_objects": [[self.oid, "blob", len(self.raw)]],
        }
        self.config = {
            "admission": {"bytes": 123, "sha256": "3" * 64},
            "git_object_recovery_file": "recovery.json",
        }
        self.bundle = {
            "schema": "trnm.worker-arm9-required-git-blob-recovery.v1",
            "source_checkpoint": self.admission["head"],
            "source_tree": self.admission["tree"],
            "admission": self.config["admission"],
            "objects": [self.row(self.raw)],
        }

    def row(self, raw):
        return {"oid": blob_id(raw), "type": "blob", **host.ident(raw),
                "base64": base64.b64encode(raw).decode(),
                "description": "Reviewed chain development document."}

    def write_bundle(self, bundle=None, raw=None):
        if raw is None:
            raw = host.encoded(self.bundle if bundle is None else bundle)
        (self.helper / "recovery.json").write_bytes(raw)
        self.config["git_object_recovery"] = host.ident(raw)

    def load(self):
        return host.recovery_objects(self.config, self.admission)

    def git(self, repository, *args, data=None, check=True):
        return subprocess.run(["git", *map(str, args)], cwd=repository,
                              env=host.clean_environment(), input=data,
                              capture_output=True, check=check)

    def new_repository(self, name):
        root = self.root / name
        root.mkdir()
        self.git(root, "init", "--quiet", "--initial-branch=fixture")
        return root

    def test_absent_optional_recovery_keeps_original_route(self):
        self.assertEqual(host.recovery_objects({}, self.admission), ())
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.load()

    def test_exact_blob_restored_and_read_back_by_real_git(self):
        self.write_bundle()
        admitted = self.load()
        self.assertEqual(admitted, ((self.oid, self.raw),))
        repository = self.new_repository("repository")
        evidence = self.root / "evidence"
        evidence.mkdir()
        host.restore_required_objects(admitted, repository, host.Commands(evidence))
        self.assertEqual(self.git(repository, "cat-file", "blob", self.oid).stdout, self.raw)
        receipt = json.loads((evidence / "required-object-recovery.json").read_bytes())
        self.assertTrue(receipt["all_original_requirements_retained"])
        self.assertFalse(receipt["native_execution"])
        self.assertEqual(receipt["objects"], [
            {"oid": self.oid, "type": "blob", **host.ident(self.raw)}])

    def test_recovery_file_has_a_descriptor_bound_size_limit(self):
        self.write_bundle()
        path = self.helper / "recovery.json"
        raw = path.read_bytes()
        self.assertEqual(host.read(path, maximum_bytes=len(raw))[0], raw)
        with self.assertRaisesRegex(ValueError, "maximum bytes"):
            host.read(path, maximum_bytes=len(raw) - 1)
        with path.open("wb") as stream:
            stream.truncate(8 * 1024 * 1024 + 1)
        with self.assertRaisesRegex(ValueError, "maximum bytes"):
            self.load()

    def test_wrong_file_pin_rejected(self):
        self.write_bundle()
        self.config["git_object_recovery"]["sha256"] = "0" * 64
        with self.assertRaisesRegex(ValueError, "recovery bytes"):
            self.load()

    def test_duplicate_json_fields_rejected(self):
        raw = host.encoded(self.bundle)
        raw = raw.replace(b'"objects": [', b'"objects": [], "objects": [', 1)
        self.write_bundle(raw=raw)
        with self.assertRaisesRegex(ValueError, "duplicate JSON"):
            self.load()

    def test_checkpoint_tree_and_admission_must_match(self):
        for field in ("source_checkpoint", "source_tree", "admission", "schema"):
            with self.subTest(field=field):
                bundle = copy.deepcopy(self.bundle)
                bundle[field] = "wrong"
                self.write_bundle(bundle)
                with self.assertRaisesRegex(ValueError, "checkpoint"):
                    self.load()

    def test_recovery_paths_are_sibling_files(self):
        self.write_bundle()
        for name in ("../recovery.json", "/recovery.json", "nested/recovery.json",
                     "./recovery.json", "recovery\\name.json"):
            with self.subTest(name=name):
                self.config["git_object_recovery_file"] = name
                with self.assertRaises(ValueError):
                    self.load()

    def test_symbolic_and_hard_link_inputs_rejected(self):
        self.write_bundle()
        path = self.helper / "recovery.json"
        saved = self.helper / "saved.json"
        path.rename(saved)
        path.symlink_to(saved)
        with self.assertRaisesRegex(ValueError, "single-link"):
            self.load()
        path.unlink()
        path.hardlink_to(saved)
        with self.assertRaisesRegex(ValueError, "single-link"):
            self.load()

    def test_foreign_duplicate_or_nonblob_objects_rejected(self):
        for variant in ("foreign", "duplicate", "nonblob"):
            with self.subTest(variant=variant):
                bundle = copy.deepcopy(self.bundle)
                if variant == "foreign":
                    bundle["objects"][0]["oid"] = "a" * 40
                elif variant == "duplicate":
                    bundle["objects"].append(bundle["objects"][0])
                else:
                    bundle["objects"][0]["type"] = "tree"
                self.write_bundle(bundle)
                with self.assertRaises(ValueError):
                    self.load()

    def test_required_metadata_is_not_rewritten_to_match_recovery(self):
        self.write_bundle()
        original = copy.deepcopy(self.admission)
        for row in ([self.oid, "blob", len(self.raw) + 1],
                    [self.oid, "tree", len(self.raw)],
                    [self.oid, "blob", True]):
            with self.subTest(row=row):
                self.admission["git_required_present_objects"] = [row]
                with self.assertRaises(ValueError):
                    self.load()
        self.admission = original
        self.admission["git_required_present_objects"] *= 2
        with self.assertRaisesRegex(ValueError, "duplicate required"):
            self.load()

    def test_payload_size_sha256_and_git_identity_are_independent_checks(self):
        for variant in ("size", "sha256", "git_oid"):
            with self.subTest(variant=variant):
                bundle = copy.deepcopy(self.bundle)
                row = bundle["objects"][0]
                if variant == "size":
                    row["bytes"] += 1
                elif variant == "sha256":
                    row["sha256"] = "0" * 64
                else:
                    wrong = b"x" * len(self.raw)
                    row.update(host.ident(wrong),
                               base64=base64.b64encode(wrong).decode())
                self.write_bundle(bundle)
                with self.assertRaises(ValueError):
                    self.load()

    def test_base64_must_be_strict_and_canonical(self):
        for encoded in ("!invalid", base64.b64encode(self.raw).decode() + "\n"):
            with self.subTest(encoded=encoded):
                bundle = copy.deepcopy(self.bundle)
                bundle["objects"][0]["base64"] = encoded
                self.write_bundle(bundle)
                with self.assertRaises(ValueError):
                    self.load()
        raw = b"a"
        oid = blob_id(raw)
        self.admission["git_required_present_objects"] = [[oid, "blob", 1]]
        bundle = copy.deepcopy(self.bundle)
        bundle["objects"] = [self.row(raw)]
        bundle["objects"][0]["base64"] = "YR=="  # Same decoded byte, nonzero padding bits.
        self.write_bundle(bundle)
        with self.assertRaisesRegex(ValueError, "noncanonical"):
            self.load()

    def test_complete_bundle_validation_precedes_object_database_writes(self):
        second = b"# Another archived integration document\n"
        self.admission["git_required_present_objects"].append(
            [blob_id(second), "blob", len(second)])
        self.bundle["objects"].append(self.row(second))
        self.bundle["objects"][1]["sha256"] = "0" * 64
        self.write_bundle()
        repository = self.new_repository("rejected")
        evidence = self.root / "rejected-evidence"
        evidence.mkdir()
        with self.assertRaises(ValueError):
            admitted = self.load()
            host.restore_required_objects(admitted, repository, host.Commands(evidence))
        self.assertNotEqual(self.git(repository, "cat-file", "-e", self.oid,
                                     check=False).returncode, 0)
        self.assertEqual(list(evidence.iterdir()), [])

    def test_wrong_git_write_identity_and_readback_are_rejected(self):
        self.write_bundle()
        admitted = self.load()
        for variant in ("write", "readback"):
            with self.subTest(variant=variant):
                repository = self.new_repository("wrong-" + variant)
                evidence = self.root / ("wrong-evidence-" + variant)
                evidence.mkdir()
                commands = host.Commands(evidence)
                real_run = commands.run

                def altered(label, argv, **kwargs):
                    raw = real_run(label, argv, **kwargs)
                    if (variant == "write" and argv[1] == "hash-object"):
                        return b"0" * 40 + b"\n"
                    if variant == "readback" and argv[1] == "cat-file":
                        return raw + b"changed"
                    return raw

                with patch.object(commands, "run", side_effect=altered):
                    with self.assertRaisesRegex(ValueError, "recovered Git object"):
                        host.restore_required_objects(admitted, repository, commands)
                self.assertFalse((evidence / "required-object-recovery.json").exists())

    def test_real_git_preparation_preserves_roster_and_fails_without_recovery(self):
        seed = self.new_repository("seed")
        source_raw = b"original source fixture\n"
        (seed / "source.txt").write_bytes(source_raw)
        self.git(seed, "add", "source.txt")
        self.git(seed, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                 "commit", "--quiet", "-m", "source fixture")
        head = self.git(seed, "rev-parse", "HEAD").stdout.decode().strip()
        tree = self.git(seed, "rev-parse", "HEAD^{tree}").stdout.decode().strip()
        source_blob = self.git(seed, "rev-parse", "HEAD:source.txt").stdout.decode().strip()
        remote = self.root / "public.git"
        self.git(seed, "clone", "--bare", "--no-hardlinks", seed, remote)
        self.git(remote, "config", "uploadpack.allowFilter", "true")
        self.git(remote, "config", "uploadpack.allowAnySHA1InWant", "true")
        # This required historical blob never enters the public repository.
        self.git(seed, "hash-object", "-w", "--stdin", data=self.raw)
        oids = sorted([head, tree, source_blob, self.oid])
        rows = self.git(seed, "cat-file", "--batch-check",
                        data=("\n".join(oids) + "\n").encode()).stdout.splitlines()
        wanted = [[a.decode(), b.decode(), int(c)] for a, b, c in
                  (row.split() for row in rows)]
        admission = {
            "head": head, "tree": tree, "git_history_roots": [head],
            "git_required_present_objects": wanted,
            "source_files": {"source.txt": {
                **host.ident(source_raw), "mode": 0o644,
                "git_mode": "100644", "git_blob": source_blob}},
            "arm_bound_inputs": {"source.txt": host.ident(source_raw)},
            "x64_bound_inputs": {"source.txt": host.ident(source_raw)},
        }
        frozen = copy.deepcopy(admission)
        self.bundle.update(source_checkpoint=head, source_tree=tree)
        self.admission = admission
        self.write_bundle()
        with patch.object(host, "REPOSITORY", remote.as_uri()):
            work = self.root / "without-recovery"
            evidence = self.root / "without-recovery-evidence"
            work.mkdir()
            evidence.mkdir()
            with self.assertRaisesRegex(ValueError, "actual command failed"):
                host.prepare_source(admission, work, host.Commands(evidence))
            failures = list(evidence.glob("fetch-required-*-failure.json"))
            self.assertEqual(len(failures), 1)
            failure = json.loads(failures[0].read_bytes())
            self.assertEqual(failure["status"], "FAIL_REQUIRED_OBJECT_FETCH")
            self.assertTrue(failure["all_original_requirements_retained"])
            self.assertFalse(failure["native_execution"])
            self.assertIn([self.oid, "blob", len(self.raw)], failure["request"]["objects"])
            self.assertIn([self.oid, "blob", len(self.raw)],
                          failure["remote_unavailable_objects"])
            work = self.root / "with-recovery"
            evidence = self.root / "with-recovery-evidence"
            work.mkdir()
            evidence.mkdir()
            source, _ = host.prepare_source(
                admission, work, host.Commands(evidence), self.load())
        self.assertEqual(admission, frozen)
        self.assertEqual((source / "source.txt").read_bytes(), source_raw)
        self.assertEqual(self.git(source, "cat-file", "blob", self.oid).stdout, self.raw)
        actual = self.git(source, "cat-file", "--batch-check",
                          data=("\n".join(oids) + "\n").encode()).stdout
        self.assertEqual(actual, b"".join(b" ".join(row.split()) + b"\n" for row in rows))
        self.assertEqual(self.git(source, "status", "--porcelain").stdout, b"")


    def route_base(self):
        return {
            "schema": "trnm.worker-arm9-hosted-route-config.v1",
            "source_checkpoint": "1" * 40, "source_tree": "2" * 40,
            "admission_file": "source-admission-old.json.gz",
            "admission": {"bytes": 123, "sha256": "3" * 64},
            "git_object_recovery_file": "recovery-old.json",
            "git_object_recovery": {"bytes": 456, "sha256": "4" * 64},
            "fixtures": {"bytes": 9198, "sha256": "5" * 64},
            "ubuntu_base": "ubuntu@sha256:" + "6" * 64,
            "original_image_identity_claimed": False,
            "rust_archives": {"rustc": {"url": "https://example.invalid/pinned-rust",
                                        "sha256": "7" * 64}},
        }

    def test_default_route_remains_independent_of_current_route(self):
        config = self.route_base()
        raw = host.encoded(config)
        (self.helper / "route-config.json").write_bytes(raw)
        selected, pin = host.route_configuration("route-config.json")
        self.assertEqual(selected, config)
        self.assertEqual(pin, host.ident(raw))
        self.assertFalse((self.helper / "route-current.json").exists())

    def test_current_route_changes_only_exact_source_checkpoint_inputs(self):
        original = self.route_base()
        baseline = host.encoded(original)
        (self.helper / "route-config.json").write_bytes(baseline)
        current = copy.deepcopy(original)
        current.update(source_checkpoint="a" * 40, source_tree="b" * 40,
                       admission_file="source-admission-current.json.gz",
                       admission={"bytes": 321, "sha256": "c" * 64},
                       git_object_recovery_file="recovery-current.json",
                       git_object_recovery={"bytes": 654, "sha256": "d" * 64})
        raw = host.encoded(current)
        (self.helper / "route-current.json").write_bytes(raw)
        selected, pin = host.route_configuration("route-current.json")
        self.assertEqual(selected, current)
        self.assertEqual(pin, host.ident(raw))
        self.assertEqual((self.helper / "route-config.json").read_bytes(), baseline)

    def test_current_route_rejects_image_fixture_schema_or_roster_drift(self):
        original = self.route_base()
        (self.helper / "route-config.json").write_bytes(host.encoded(original))
        for field in ("schema", "fixtures", "ubuntu_base", "rust_archives",
                      "original_image_identity_claimed", "extra", "missing"):
            with self.subTest(field=field):
                current = copy.deepcopy(original)
                if field == "extra":
                    current["extra"] = "undeclared"
                elif field == "missing":
                    current.pop("fixtures")
                else:
                    current[field] = "changed"
                (self.helper / "route-current.json").write_bytes(host.encoded(current))
                with self.assertRaises(ValueError):
                    host.route_configuration("route-current.json")

    def test_route_configuration_requires_a_bounded_regular_sibling(self):
        original = host.encoded(self.route_base())
        (self.helper / "route-config.json").write_bytes(original)
        for name in ("../route-config.json", "/route-config.json", "nested/route-config.json"):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    host.route_configuration(name)
        with (self.helper / "oversized.json").open("wb") as stream:
            stream.truncate(65537)
        with self.assertRaisesRegex(ValueError, "maximum bytes"):
            host.route_configuration("oversized.json")



    def test_image_pythonpath_is_limited_to_the_tool_setup_process(self):
        dockerfile = Path(__file__).with_name("Dockerfile").read_text()
        image_environment = {}
        setup = []
        for line in dockerfile.splitlines():
            if line.startswith("ENV "):
                for assignment in shlex.split(line[4:]):
                    key, value = assignment.split("=", 1)
                    image_environment[key] = value
            if line.startswith("RUN ") and "/opt/trnm-hosted-tools/guest.py tools" in line:
                setup.append(shlex.split(line[4:]))
        self.assertNotIn("PYTHONPATH", image_environment)
        self.assertNotIn("PYTHONHOME", image_environment)
        self.assertEqual(len(setup), 1)
        self.assertEqual(setup[0][0], "PYTHONPATH=/opt/trnm/hepta-62649")
        self.assertEqual(setup[0][1:],
                         ["python3", "-B", "/opt/trnm-hosted-tools/guest.py", "tools"])
        probe = "import json,os;print(json.dumps(os.environ.get('PYTHONPATH')))"
        child = shlex.quote(sys.executable) + " -c " + shlex.quote(probe)
        key, value = setup[0][0].split("=", 1)
        script = key + "=" + shlex.quote(value) + " " + child + "\n" + child
        environment = host.clean_environment()
        environment.update(image_environment)
        observed = subprocess.run(["/bin/sh", "-c", script], env=environment,
                                  capture_output=True, text=True, check=True, timeout=10)
        self.assertEqual([json.loads(row) for row in observed.stdout.splitlines()],
                         ["/opt/trnm/hepta-62649", None])
        self.assertEqual(observed.stderr, "")



if __name__ == "__main__":
    unittest.main()
