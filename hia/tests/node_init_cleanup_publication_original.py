"""Pure five-member publication controls; synthetic metadata is not execution."""
from __future__ import annotations
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).absolute().parents[2]
SPEC = importlib.util.spec_from_file_location("cleanup_publication_subject",
    ROOT / "hia/platform/node_init_cleanup_v1/install_publication.py")
publication = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(publication)
PARENT_TEST_SPEC = importlib.util.spec_from_file_location("unchanged_node14_metadata_fixture",
    ROOT / "hia/tests/test_node_init_io_publication.py")
parent_tests = importlib.util.module_from_spec(PARENT_TEST_SPEC)
PARENT_TEST_SPEC.loader.exec_module(parent_tests)

def metadata_fixture():
    prior, old_sources, _ = parent_tests.metadata_fixture()
    callers = publication.REQUIRED_CALLERS
    names = set(publication.NATIVE_SOURCES + publication.SUPPORT_SOURCES
                + publication.TOOLING_SOURCES + callers)
    sources = {name: copy.deepcopy(old_sources.get(name,
        publication.identity(("synthetic metadata only: " + name).encode()))) for name in names}
    for name, (size, sha) in publication.REVIEWED.items():
        if name in sources:sources[name] = {"bytes": size, "sha256": sha}
    prior["caller_sources"] = {name: copy.deepcopy(sources[name]) for name in callers}
    for key in ("source_files", "support_files", "tooling_files"):
        prior[key] = {name: copy.deepcopy(sources[name]) for name in prior[key]}
    result = {key: copy.deepcopy(value) for key, value in prior.items()
              if key not in ("private_step_symbol", "transport_call")}
    result.update({
        "schema": publication.STATIC_SCHEMA,
        "archive": copy.deepcopy(publication.ARCHIVE),
        "archive_hex": copy.deepcopy(publication.ARCHIVE_HEX),
        "member_order": list(publication.MEMBER_ORDER),
        "archive_members": copy.deepcopy(publication.MEMBERS),
        "public_symbols": list(publication.PUBLIC_SYMBOLS),
        "private_step_symbols": list(publication.PRIVATE_STEP_SYMBOLS),
        "transport_calls": copy.deepcopy(publication.TRANSPORT_CALLS),
        "source_files": {name: copy.deepcopy(sources[name]) for name in publication.NATIVE_SOURCES},
        "prior_three_manifest": prior, "prior_three_archive_unchanged": True,
    })
    original = publication.ORIGINALS["node_init_cleanup_step"]
    receipt = copy.deepcopy(prior["build_records"]["node_init_io_step"]["receipt"])
    receipt.update({"artifact_bytes": original["bytes"], "artifact_sha256": original["sha256"],
                    "object_sha256": original["sha256"]})
    receipt["chain_migration"].update({
        "source_sha256": sources[publication.STEP]["sha256"],
        "composed_source_sha256": sources[publication.STEP]["sha256"],
        "inputs": [{"path": publication.STEP.removeprefix("hia/"), "sha256": sources[publication.STEP]["sha256"]},
                   {"path": "components.json", "sha256": sources["hia/components.json"]["sha256"]}]})
    result["build_records"]["node_init_cleanup_step"] = {
        "original": copy.deepcopy(original),
        "renamed": copy.deepcopy(publication.MEMBERS["node_init_cleanup_step.o"]["object"]),
        "export": publication.STEP_SYMBOL, "receipt": receipt,
    }
    return result, sources, callers

class NodeInitCleanupPublicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.registration = {name:(ROOT / name).read_bytes() for name in (
            "hia/components.json", "config/hia-migration-additions-v2.json", *publication.IMMUTABLE)}

    def test_full_registration_restores_exact_fourteenth_then_thirteenth_graph(self):
        result = publication.validate_registration(self.registration)
        self.assertEqual(result["current_include_entries"], 762)
        self.assertEqual(result["current_additional_foundations"], 68)
        self.assertEqual(result["prior_registration_exact"]["current_include_entries"], 761)
        self.assertEqual(result["prior_registration_exact"]["prior_include_entries"], 760)
        self.assertEqual(len(result["open_gates"]), 9)
        self.assertFalse(result["whole_chain_native"])
        self.assertTrue(result["source_ownership_file_unchanged"])

    def test_registration_rejects_partial_graph_prior_mutation_and_duplicate_owners(self):
        for mutation in ("isolated", "prior-entry", "include", "duplicate-owner", "scope",
                         "old-caller", "new-caller", "old-foundation", "base", "ownership"):
            files = dict(self.registration)
            components = json.loads(files["hia/components.json"])
            migration = json.loads(files["config/hia-migration-additions-v2.json"])
            if mutation == "isolated":
                components["includes"] = {"platform/node_init_cleanup_v1/step.hepta":[]}
            elif mutation == "prior-entry":
                key = next(k for k,v in components["includes"].items() if v)
                components["includes"][key] = []
            elif mutation == "include":
                components["includes"]["platform/node_init_cleanup_v1/step.hepta"] = ["unexpected"]
            elif mutation == "duplicate-owner":
                migration["native_foundations"][-1]["sources"].append(publication.BASE.ENCODER)
            elif mutation == "scope":migration["native_foundations"][-1]["retirement_accepted"] = True
            elif mutation == "old-caller":migration["caller_extensions"][publication.BASE.ENCODER_ID].pop(0)
            elif mutation == "new-caller":migration["caller_extensions"][publication.BASE.FOUNDATION_ID].pop()
            elif mutation == "old-foundation":migration["native_foundations"][0]["scope"] += " changed"
            else:files[{"base":"config/hia-migration-v1.json","ownership":"config/portability-inventory-v1.json"}[mutation]] += b" "
            if mutation in ("isolated","prior-entry","include"):
                files["hia/components.json"] = publication.canonical_json(components)
            else:files["config/hia-migration-additions-v2.json"] = publication.canonical_json(migration)
            with self.subTest(mutation=mutation),self.assertRaises(publication.PublicationError):
                publication.validate_registration(files)

    def test_complete_synthetic_composition_preserves_every_prior_record(self):
        manifest,sources,callers = metadata_fixture()
        self.assertEqual(publication.validate_static_manifest(manifest,sources,callers),sources)
        self.assertEqual(manifest["member_order"][:3],list(publication.BASE.MEMBER_ORDER))
        self.assertEqual(len(manifest["member_order"]),5)
        self.assertFalse(manifest["native_io_executed_by_this_build"])

    def test_member_symbol_call_and_scope_changes_are_rejected(self):
        for mutation in ("old-member","new-member","missing-member","order","old-call","new-call",
                         "private","public","old-archive","claim","source-interval","prior-flag"):
            m,s,c = metadata_fixture()
            publication.validate_static_manifest(m,s,c)
            if mutation == "old-member":m["archive_members"][publication.MEMBER_ORDER[0]]["text"]["bytes"] += 1
            elif mutation == "new-member":m["archive_members"][publication.MEMBER_ORDER[3]]["object"]["sha256"] = "0"*64
            elif mutation == "missing-member":m["archive_members"].pop(publication.MEMBER_ORDER[4])
            elif mutation == "order":m["member_order"][-2:] = list(reversed(m["member_order"][-2:]))
            elif mutation in ("old-call","new-call"):
                name = publication.MEMBER_ORDER[2 if mutation=="old-call" else 4]
                m["transport_calls"][name]["target"] = "wrong_step"
            elif mutation == "private":m["private_step_symbols"].pop()
            elif mutation == "public":m["public_symbols"].pop()
            elif mutation == "old-archive":m["prior_three_manifest"]["archive"]["sha256"] = "0"*64
            elif mutation == "claim":m["native_io_executed_by_this_build"] = True
            elif mutation == "source-interval":m["source_interval_unchanged"] = False
            else:m["prior_three_archive_unchanged"] = False
            with self.subTest(mutation=mutation),self.assertRaises(publication.PublicationError):
                publication.validate_static_manifest(m,s,c)

    def test_both_generations_receipts_bind_complete_current_registry(self):
        for owner in ("node_init_io_step","node_init_marker_encode","node_init_cleanup_step"):
            for field in ("registry","backend","object","executed","export","claims"):
                m,s,c = metadata_fixture()
                target = m["build_records"][owner]
                if field == "registry":target["receipt"]["chain_migration"]["inputs"][-1]["sha256"] = "0"*64
                elif field == "backend":target["receipt"]["chain_migration"]["backend"] = "direct"
                elif field == "object":target["original"]["sha256"] = "0"*64
                elif field == "executed":target["receipt"]["status"] = "executed"
                elif field == "export":target["export"] = "f0"
                else:target["receipt"]["claims"]["whole_native_delivery_qualified"] = True
                with self.subTest(owner=owner,field=field),self.assertRaises(publication.PublicationError):
                    publication.validate_static_manifest(m,s,c)

    def test_complete_source_union_and_prior_source_groups_are_required(self):
        for mutation in ("source","prior-source","caller","extra","conflict","generated"):
            m,s,c = metadata_fixture()
            if mutation == "source":m["source_files"].pop(publication.STEP)
            elif mutation == "prior-source":m["prior_three_manifest"]["support_files"].pop("hia/components.json")
            elif mutation == "caller":m["caller_sources"].pop(publication.REQUIRED_CALLERS[-1])
            elif mutation == "extra":m["unreviewed"] = {}
            elif mutation == "conflict":m["caller_sources"][publication.PREFIX+"static_build.py"]["bytes"] += 1
            else:s[publication.NATIVE+publication.PUBLICATION_NAMES[2]] = publication.identity(b"cycle")
            with self.subTest(mutation=mutation),self.assertRaises(publication.PublicationError):
                publication.validate_static_manifest(m,s,c)

    def test_exact_binding_constants_sorted_roster_and_parent_profile_are_retained(self):
        m,s,c = metadata_fixture()
        text = publication.render_binding(publication.canonical_json(m),s).decode()
        self.assertIn('ARCHIVE_BYTES: usize = 47426;',text)
        self.assertIn(publication.ARCHIVE["sha256"],text)
        self.assertIn(publication.ARCHIVE_HEX["sha256"],text)
        self.assertIn(publication.COMPILER_SHA256,text)
        self.assertEqual([name for name in sorted(s) if json.dumps(name) in text],sorted(s))
        self.assertEqual([text.index(json.dumps(name)) for name in sorted(s)],
                         sorted(text.index(json.dumps(name)) for name in sorted(s)))
        args = publication.build_command(Path("/checkout"),Path("/external"),Path("/compiler"),c)
        self.assertEqual(args[1],"/checkout/"+publication.PREFIX+"static_build.py")
        self.assertEqual(args.count("--caller-source"),len(c))
        self.assertIn(publication.COMPILER_SHA256,args)
        self.assertEqual(publication.PUBLICATION_NAMES,publication.BASE.PUBLICATION_NAMES)

    def test_dynamic_caller_closure_and_generated_cycle_rejection(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name)
            for path in (publication.NODE+"src/nested",publication.BOUNDARY+"src"):
                (root/path).mkdir(parents=True)
            extra=publication.NODE+"src/nested/new.rs";(root/extra).write_text("// metadata\n")
            callers=publication.caller_sources(root)
            self.assertIn(extra,callers)
            self.assertTrue(set(publication.REQUIRED_CALLERS)<=set(callers))
            self.assertEqual(callers,tuple(sorted(set(callers))))
            self.assertFalse(any("/examples/" in path for path in callers))
            with self.assertRaises(publication.PublicationError):
                publication.caller_sources(root,(publication.NATIVE+publication.PUBLICATION_NAMES[0],))

    def test_unbound_current_caller_set_refuses_before_build(self):
        with mock.patch.object(publication,"REVIEWED_CURRENT_CALLERS",{}):
            with self.assertRaisesRegex(publication.PublicationError,"consumer has not been bound"):
                publication.capture_sources(Path("/unused"),())

    def test_five_member_archive_rejects_mutation_reordering_and_old_only(self):
        names=publication.MEMBER_ORDER
        payloads={name:("synthetic member: "+name).encode() for name in names}
        members={name:{"object":publication.identity(data)} for name,data in payloads.items()}
        raw=b"!<arch>\n"
        table=b"".join(name.encode()+b"/\n" for name in names)
        raw+=parent_tests.ar_member(b"//",table)
        at=0
        for name in names:
            raw+=parent_tests.ar_member(("/"+str(at)).encode(),payloads[name]);at+=len(name)+2
        encoded=(raw.hex()+"\n").encode()
        with mock.patch.object(publication,"ARCHIVE",publication.identity(raw)), \
             mock.patch.object(publication,"ARCHIVE_HEX",publication.identity(encoded)), \
             mock.patch.object(publication,"MEMBERS",members), \
             mock.patch.object(publication.BASE,"MEMBERS",{name:members[name] for name in names[:3]}):
            self.assertEqual(tuple(publication.validate_archive(raw,encoded)),names)
            with self.assertRaises(publication.PublicationError):
                publication.validate_archive(raw+b"x",encoded)
            with self.assertRaises(publication.PublicationError):
                publication.validate_archive(raw,encoded.upper())
            with mock.patch.object(publication,"MEMBER_ORDER",tuple(reversed(names))):
                with self.assertRaisesRegex(publication.PublicationError,"order"):
                    publication.validate_archive(raw,encoded)

    def test_publication_replacement_requires_exact_complete_prior_set(self):
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);(root/publication.BOUNDARY).mkdir(parents=True)
            original={n:("old "+n).encode() for n in publication.PUBLICATION_NAMES}
            updated={n:("new "+n).encode() for n in publication.PUBLICATION_NAMES}
            prior=publication.install_files(root,original)
            with self.assertRaisesRegex(publication.PublicationError,"prior receipt"):
                publication.install_files(root,updated)
            result=publication.install_files(root,updated,prior["after"])
            self.assertTrue(result["changed"])
            self.assertEqual(result["after"],{n:publication.identity(b) for n,b in updated.items()})
            self.assertFalse(publication.install_files(root,updated)["changed"])
            (root/publication.NATIVE/publication.PUBLICATION_NAMES[0]).unlink()
            with self.assertRaises(publication.PublicationError):
                publication.install_files(root,updated,result["after"])

    def test_predecessor_code_and_initial_native_members_remain_exact(self):
        raw=(ROOT/publication.PARENT_PATH).read_bytes()
        self.assertEqual((len(raw),publication.identity(raw)["sha256"]),publication.PARENT_PIN)
        for name in publication.BASE.MEMBER_ORDER:
            self.assertEqual(publication.MEMBERS[name],publication.BASE.MEMBERS[name])
        spec=importlib.util.spec_from_file_location("cleanup_static_subject",
            ROOT/publication.PREFIX/"static_build.py")
        static=importlib.util.module_from_spec(spec);spec.loader.exec_module(static)
        self.assertEqual(static.load_parent(ROOT).MEMBERS,publication.BASE.MEMBER_ORDER)
        with tempfile.TemporaryDirectory() as name:
            root=Path(name);path=root/static.PARENT_BUILDER;path.parent.mkdir(parents=True)
            path.write_bytes(b"raise AssertionError('must not execute unreviewed source')\n")
            with self.assertRaisesRegex(ValueError,"identity differs"):static.load_parent(root)

if __name__=="__main__":
    unittest.main()
