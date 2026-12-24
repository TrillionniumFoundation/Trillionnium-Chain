"""Pure publication controls. Synthetic metadata is never native execution."""
from __future__ import annotations
import copy
import importlib.util
import json
import os
from pathlib import Path
import re
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).absolute().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "node_init_io_publication_test_subject",
    ROOT / "hia/platform/node_init_io_v1/install_publication.py")
publication = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publication)


def metadata_fixture():
    callers = publication.REQUIRED_CALLERS
    names = sorted(set(publication.NATIVE_SOURCES + publication.SUPPORT_SOURCES
                       + publication.TOOLING_SOURCES + callers))
    sources = {name: publication.identity(("synthetic metadata only: " + name).encode())
               for name in names}
    for name, (size, digest) in {**publication.IMMUTABLE, **publication.REVIEWED}.items():
        if name in sources:
            sources[name] = {"bytes": size, "sha256": digest}
    groups = {
        "source_files": publication.NATIVE_SOURCES,
        "support_files": publication.SUPPORT_SOURCES,
        "tooling_files": publication.TOOLING_SOURCES,
        "caller_sources": callers,
    }
    result = {
        "schema": publication.STATIC_SCHEMA, "status": "EMITTED_NOT_EXECUTED",
        "profile": "selfhost", "target": "x86_64-unknown-linux-gnu",
        "compiler": copy.deepcopy(publication.COMPILER),
        "archive": copy.deepcopy(publication.ARCHIVE),
        "archive_hex": copy.deepcopy(publication.ARCHIVE_HEX),
        "archive_members": copy.deepcopy(publication.MEMBERS),
        "member_order": list(publication.MEMBER_ORDER),
        "public_symbols": list(publication.PUBLIC_SYMBOLS),
        "private_step_symbol": publication.STEP_SYMBOL,
        "transport_call": copy.deepcopy(publication.TRANSPORT_CALL),
        "build_records": {}, "minimum_caller_binding_present": True,
        "source_interval_unchanged": True, "native_io_executed_by_this_build": False,
        "whole_node_qualified": False, "production_activation": False,
        **{key: {name: copy.deepcopy(sources[name]) for name in paths}
           for key, paths in groups.items()},
    }
    for stem, source, symbol in (
        ("node_init_io_step", publication.STEP, publication.STEP_SYMBOL),
        ("node_init_marker_encode", publication.ENCODER, publication.PUBLIC_SYMBOLS[3]),
    ):
        original = publication.ORIGINALS[stem]
        receipt = {
            "schema": "trnm.hia.selfhost-build.v1", "ok": True, "kind": "object",
            "status": "native_emitted_not_executed", "exports": ["f0"],
            "compiler_sha256": publication.COMPILER_SHA256,
            "artifact_bytes": original["bytes"], "artifact_sha256": original["sha256"],
            "object_sha256": original["sha256"],
            "claims": {
                "direct_machine_code": True, "external_linker_used": False,
                "fallback_used": False, "python_emitter_used": False,
                "self_hosted": True, "whole_native_delivery_qualified": False,
            },
            "chain_migration": {
                "backend": "selfhost", "toolchain_revision": publication.TOOLCHAIN_COMMIT,
                "toolchain_repository": "TrillionniumFoundation/Hepta",
                "whole_chain_native": False, "hosted_build_driver": True,
                "source_sha256": sources[source]["sha256"],
                "composed_source_sha256": sources[source]["sha256"],
                "inputs": [
                    {"path": source.removeprefix("hia/"), "sha256": sources[source]["sha256"]},
                    {"path": "components.json", "sha256": sources["hia/components.json"]["sha256"]},
                ],
            },
        }
        result["build_records"][stem] = {
            "original": copy.deepcopy(original),
            "renamed": copy.deepcopy(publication.MEMBERS[stem + ".o"]["object"]),
            "export": symbol, "receipt": receipt,
        }
    return result, sources, callers


def ar_member(name, body):
    header = (name.ljust(16, b" ") + b"0".ljust(12) + b"0".ljust(6)
              + b"0".ljust(6) + b"100644".ljust(8)
              + str(len(body)).encode().ljust(10) + b"\x60\n")
    assert len(header) == 60
    return header + body + (b"\n" if len(body) & 1 else b"")


class NodeInitIoPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        paths = ("hia/components.json", "config/hia-migration-additions-v2.json",
                 *publication.IMMUTABLE)
        cls.registration = {name: (ROOT / name).read_bytes() for name in paths}

    def test_complete_registration_inverse_retains_every_prior_entry(self):
        result = publication.validate_registration(self.registration)
        self.assertEqual(result["prior_include_entries"], 760)
        self.assertEqual(result["current_include_entries"], 761)
        self.assertEqual(result["current_additional_foundations"], 67)
        self.assertEqual(len(result["open_gates"]), 9)
        self.assertTrue(result["encoder_source_owner_unchanged"])
        self.assertTrue(result["source_ownership_file_unchanged"])
        self.assertFalse(result["whole_chain_native"])
        self.assertFalse(result["retirement_accepted"])

    def test_isolated_or_changed_prior_component_graph_is_rejected(self):
        for mode in ("isolated", "prior-entry", "new-includes", "duplicate"):
            raw = dict(self.registration)
            current = json.loads(raw["hia/components.json"])
            if mode == "isolated":
                current["includes"] = {"platform/node_init_io_v1/step.hepta": []}
            elif mode == "prior-entry":
                name = next(name for name in current["includes"]
                            if name != "platform/node_init_io_v1/step.hepta")
                current["includes"][name] = []
            elif mode == "new-includes":
                current["includes"]["platform/node_init_io_v1/step.hepta"] = [{"source": "other.hepta"}]
            else:
                raw["hia/components.json"] = b'{"schema":"a","schema":"b","includes":{}}'
            if mode != "duplicate":
                raw["hia/components.json"] = publication.canonical_json(current)
            with self.subTest(mode=mode), self.assertRaises(publication.PublicationError):
                publication.validate_registration(raw)

    def test_migration_and_owner_controls_do_not_accept_replacing_history(self):
        for mode in ("encoder-duplicate-owner", "prior-foundation", "accepted", "caller-omitted",
                     "base-mutated", "ownership-mutated", "toolchain-mutated"):
            raw = dict(self.registration)
            current = json.loads(raw["config/hia-migration-additions-v2.json"])
            if mode == "encoder-duplicate-owner":
                current["native_foundations"][-1]["sources"].append(publication.ENCODER)
            elif mode == "prior-foundation":
                current["native_foundations"][0]["scope"] += " changed"
            elif mode == "accepted":
                current["native_foundations"][-1]["node_integration_complete"] = True
            elif mode == "caller-omitted":
                current["caller_extensions"][publication.ENCODER_ID].pop()
            else:
                path = {"base-mutated": "config/hia-migration-v1.json",
                        "ownership-mutated": "config/portability-inventory-v1.json",
                        "toolchain-mutated": "hia/toolchain.lock.json"}[mode]
                raw[path] += b" "
            raw["config/hia-migration-additions-v2.json"] = publication.canonical_json(current)
            with self.subTest(mode=mode), self.assertRaises(publication.PublicationError):
                publication.validate_registration(raw)

    def test_caller_closure_contains_nested_production_sources_and_limited_roster(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for directory in (publication.NODE + "src/nested", publication.BOUNDARY + "src"):
                (root / directory).mkdir(parents=True)
            new_path = publication.NODE + "src/nested/actual.rs"
            (root / new_path).write_text("// source identity only\n")
            names = publication.caller_sources(root)
            self.assertEqual(names, tuple(sorted(set(names))))
            self.assertIn(new_path, names)
            self.assertTrue(set(publication.REQUIRED_CALLERS) <= set(names))
            self.assertIn(publication.NODE + "tests/native_node.rs", names)
            self.assertIn(publication.NODE + "tests/support/current_elf_host.rs", names)
            self.assertFalse(any("/examples/" in item for item in names))
            self.assertFalse(any("integer_factor_candidate" in item for item in names))

    def test_source_paths_and_generated_source_cycles_are_rejected(self):
        for name in ("", "/absolute", "a//b", "./a", "a/../b", "a\\b", "x\nz", "x\0z", "x\tz"):
            with self.subTest(name=name), self.assertRaises(publication.PublicationError):
                publication.relative_name(name)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            for directory in (publication.NODE + "src", publication.BOUNDARY + "src"):
                (root / directory).mkdir(parents=True)
            with self.assertRaisesRegex(publication.PublicationError, "own source roster"):
                publication.caller_sources(root, (publication.NATIVE + publication.PUBLICATION_NAMES[2],))
            (root / (publication.NODE + "src/linked")).symlink_to(root, target_is_directory=True)
            with self.assertRaisesRegex(publication.PublicationError, "linked caller"):
                publication.caller_sources(root)

    def test_read_regular_rejects_file_links_without_following_them(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / "original").write_bytes(b"captured bytes")
            self.assertEqual(publication.read_regular(root, "original"), b"captured bytes")
            (root / "symbolic").symlink_to(root / "original")
            with self.assertRaisesRegex(publication.PublicationError, "symlink"):
                publication.read_regular(root, "symbolic")
            os.link(root / "original", root / "hard")
            with self.assertRaisesRegex(publication.PublicationError, "single-link"):
                publication.read_regular(root, "hard")

    def test_complete_synthetic_metadata_is_accepted_without_artifact_execution(self):
        manifest, sources, callers = metadata_fixture()
        self.assertEqual(publication.validate_static_manifest(manifest, sources, callers), sources)
        self.assertFalse(manifest["whole_node_qualified"])
        self.assertFalse(manifest["native_io_executed_by_this_build"])

    def test_manifest_rejects_incomplete_or_conflicting_caller_and_support_maps(self):
        for mode in ("missing-caller", "extra-caller", "conflicting-source", "fixture-registry",
                     "missing-source", "extra-source", "missing-mandatory-caller"):
            manifest, sources, callers = metadata_fixture()
            if mode == "missing-caller":
                manifest["caller_sources"].pop(publication.BOUNDARY + "build_node_init_io.rs")
            elif mode == "extra-caller":
                manifest["caller_sources"]["unreviewed.rs"] = publication.identity(b"unreviewed")
            elif mode == "conflicting-source":
                manifest["source_files"][publication.PREFIX + "static_build.py"]["sha256"] = "0" * 64
            elif mode == "fixture-registry":
                manifest["support_files"]["hia/components.json"] = {
                    "bytes": 67, "sha256": "e5a4c078a58fa733f8972a4b240a7f14de95d7ef455de0c90a0217ff970a814a"}
            elif mode == "missing-source":
                sources.pop(publication.NODE + "src/store.rs")
            elif mode == "extra-source":
                sources["unknown.rs"] = publication.identity(b"unknown")
            else:
                callers = tuple(x for x in callers if x != publication.NODE + "src/store.rs")
            with self.subTest(mode=mode), self.assertRaises(publication.PublicationError):
                publication.validate_static_manifest(manifest, sources, callers)

    def test_manifest_rejects_different_object_scope_and_call_target(self):
        mutations = [
            lambda x: x.update(status="PASS"),
            lambda x: x.update(profile="direct"),
            lambda x: x.update(whole_node_qualified=True),
            lambda x: x.update(native_io_executed_by_this_build=True),
            lambda x: x.update(production_activation=True),
            lambda x: x["member_order"].reverse(),
            lambda x: x["archive"].update(sha256="0" * 64),
            lambda x: x["compiler"].update(sha256="0" * 64),
            lambda x: x["transport_call"].update(target="unrelated"),
            lambda x: x["archive_members"][publication.MEMBER_ORDER[2]]["text"].update(bytes=248),
        ]
        for index, mutate in enumerate(mutations):
            manifest, sources, callers = metadata_fixture()
            mutate(manifest)
            with self.subTest(index=index), self.assertRaises(publication.PublicationError):
                publication.validate_static_manifest(manifest, sources, callers)

    def test_receipts_must_bind_this_registry_selfhost_and_original_objects(self):
        for mode in ("old-registry", "backend", "revision", "fallback", "artifact", "new-input"):
            manifest, sources, callers = metadata_fixture()
            receipt = manifest["build_records"]["node_init_io_step"]["receipt"]
            chain = receipt["chain_migration"]
            if mode == "old-registry":
                chain["inputs"][1]["sha256"] = "e5a4c078a58fa733f8972a4b240a7f14de95d7ef455de0c90a0217ff970a814a"
            elif mode == "backend":
                chain["backend"] = "direct"
            elif mode == "revision":
                chain["toolchain_revision"] = "0" * 40
            elif mode == "fallback":
                receipt["claims"]["fallback_used"] = True
            elif mode == "artifact":
                receipt["artifact_bytes"] -= 1
            else:
                chain["inputs"].append({"path": "undeclared.hepta", "sha256": "0" * 64})
            with self.subTest(mode=mode), self.assertRaises(publication.PublicationError):
                publication.validate_static_manifest(manifest, sources, callers)

    def test_ar_decoder_preserves_long_member_names_order_and_complete_extent(self):
        names = b"first_long_member.o/\nsecond_long_member.o/\n"
        archive = b"!<arch>\n" + ar_member(b"//", names)
        next_name = len(b"first_long_member.o/\n")
        archive += ar_member(b"/0", b"one") + ar_member(b"/" + str(next_name).encode(), b"two")
        decoded = publication.archive_members(archive)
        self.assertEqual(list(decoded), ["first_long_member.o", "second_long_member.o"])
        self.assertEqual(list(decoded.values()), [b"one", b"two"])
        for raw in (archive[:-1], archive + b"x", archive + ar_member(b"/0", b"repeat"),
                    b"!<arch>\n" + ar_member(b"/999", b"x")):
            with self.subTest(bytes=len(raw)), self.assertRaises(publication.PublicationError):
                publication.archive_members(raw)
        with self.assertRaisesRegex(publication.PublicationError, "archive.*bytes differ"):
            publication.validate_archive(archive, (archive.hex() + "\n").encode())

    def test_binding_has_exact_constants_sorted_complete_sources_and_no_cycle(self):
        sources = {"z.rs": publication.identity(b"z"), "a.rs": publication.identity(b"aa")}
        raw = b'{"synthetic":"manifest only"}\n'
        text = publication.render_binding(raw, sources).decode()
        triples = re.findall(r'\(\n        "([^"]+)",\n        ([0-9]+),\n        "([0-9a-f]{64})",\n    \),', text)
        self.assertEqual([name for name, _, _ in triples], ["a.rs", "z.rs"])
        self.assertEqual({name: {"bytes": int(size), "sha256": digest}
                          for name, size, digest in triples}, sources)
        self.assertIn("pub const MANIFEST_BYTES: usize = " + str(len(raw)) + ";", text)
        self.assertIn(hashlib_sha(raw), text)
        for value in (publication.ARCHIVE["sha256"], publication.ARCHIVE_HEX["sha256"],
                      publication.COMPILER_SHA256, publication.TOOLCHAIN_COMMIT):
            self.assertIn(value, text)
        sources[publication.NATIVE + "node_init_io_binding.rs"] = publication.identity(b"")
        with self.assertRaisesRegex(publication.PublicationError, "cycle"):
            publication.render_binding(raw, sources)

    def test_publication_installation_requires_all_three_and_refuses_partial_existing(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / publication.BOUNDARY).mkdir(parents=True)
            files = {key: ("synthetic file " + key).encode() for key in publication.PUBLICATION_NAMES}
            with self.assertRaisesRegex(publication.PublicationError, "roster"):
                publication.install_files(root, {publication.PUBLICATION_NAMES[0]: b"x"})
            target = root / publication.NATIVE
            target.mkdir()
            (target / publication.PUBLICATION_NAMES[0]).write_bytes(b"previous partial")
            with self.assertRaisesRegex(publication.PublicationError, "exact prior receipt"):
                publication.install_files(root, files)
            self.assertEqual((target / publication.PUBLICATION_NAMES[0]).read_bytes(), b"previous partial")
            self.assertFalse((target / publication.PUBLICATION_NAMES[2]).exists())

    def test_publication_installation_commits_binding_last_and_checks_prior_identity(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            (root / publication.BOUNDARY).mkdir(parents=True)
            files = {key: ("synthetic v1 " + key).encode() for key in publication.PUBLICATION_NAMES}
            actual_replace = os.replace
            order = []
            def replace(source, target):
                order.append(Path(target).name)
                return actual_replace(source, target)
            with mock.patch.object(publication.os, "replace", side_effect=replace):
                first = publication.install_files(root, files)
            self.assertEqual(order, list(publication.PUBLICATION_NAMES))
            self.assertTrue(first["changed"])
            self.assertFalse(publication.install_files(root, files)["changed"])
            newer = {key: raw + b" updated" for key, raw in files.items()}
            with self.assertRaises(publication.PublicationError):
                publication.install_files(root, newer, {})
            second = publication.install_files(root, newer, first["after"])
            self.assertEqual(second["before"], first["after"])
            self.assertEqual(second["after"], {key: publication.identity(raw) for key, raw in newer.items()})

    def test_malformed_source_identities_do_not_become_rust_binding(self):
        for entry in ({"bytes": True, "sha256": "0" * 64},
                      {"bytes": -1, "sha256": "0" * 64},
                      {"bytes": 1, "sha256": "A" * 64},
                      {"bytes": 1, "sha256": "0" * 64, "extra": 1}):
            with self.subTest(entry=entry), self.assertRaises(publication.PublicationError):
                publication.render_binding(b"x", {"file.rs": entry})
        with self.assertRaises(publication.PublicationError):
            publication.render_binding(b"x", {})

    def test_build_command_selects_same_roots_selfhost_and_every_caller(self):
        root = Path("/reviewed/source")
        callers = publication.REQUIRED_CALLERS
        command = publication.build_command(root, Path("/new/external/static"),
                                            Path("/pinned/compiler"), callers)
        self.assertEqual(command[1], str(root / (publication.PREFIX + "static_build.py")))
        for option in ("--source-root", "--tooling-root", "--caller-root"):
            self.assertEqual(command[command.index(option) + 1], str(root))
        self.assertEqual(command[command.index("--compiler-sha256") + 1], publication.COMPILER_SHA256)
        observed = tuple(command[i + 1] for i, value in enumerate(command) if value == "--caller-source")
        self.assertEqual(observed, callers)
        self.assertNotIn("cargo", command)


def hashlib_sha(raw):
    return publication.identity(raw)["sha256"]


if __name__ == "__main__":
    unittest.main()
