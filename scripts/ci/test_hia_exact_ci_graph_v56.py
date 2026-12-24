#!/usr/bin/env python3
"""Exact workspace/fuzz graph current source, archive and path controls."""
import argparse,copy,json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
import hia_exact_ci_graph_v56 as g
ROOT=Path(__file__).resolve().parents[2]

class GraphV56(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.doc,cls.graphs=g.authority(ROOT)

    def test_exact_old_current_workspaces_fuzz_archives_and_registry_transition(self):
        old,current,_=g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        self.assertEqual((len(old),len(current)),(34,34))
        self.assertEqual(g.lock_transition(old[g.LOCK],current[g.LOCK],162),self.doc["registry_transition"]["workspace"])
        self.assertEqual(g.lock_transition(old[g.FUZZ_LOCK],current[g.FUZZ_LOCK],142),self.doc["registry_transition"]["fuzz"])
        archives=g.archive_union(old,current,self.cargo_home)
        self.assertEqual(archives,self.doc["registry_archives"]);self.assertEqual(len(archives["union"]),165)
        self.assertEqual(g.graph_transition(self.graphs),self.doc["graph_transition"])
        self.assertFalse(self.doc["historical_v42_v48_v49_v50_v51_v52_v53_v54_v55_qualify_current"])

    def test_exact_current_old_manifest_lock_archive_source_mutations_refuse(self):
        real=g.read_regular
        for changed in (ROOT/g.LOCK,self.old_root/g.LOCK,ROOT/g.FUZZ_LOCK,self.old_root/g.FUZZ_LOCK,
                        ROOT/g.FUZZ_MANIFEST,self.old_root/g.FUZZ_MANIFEST,ROOT/g.HISTORICAL_WORKFLOW,
                        ROOT/g.BENCH_MANIFEST,self.old_root/g.BENCH_MANIFEST,ROOT/"trillionnium/crates/trnm-pon-node/Cargo.toml"):
            def mutate(path,limit=4<<20):
                b=real(path,limit);return b+b"\n" if path==changed else b
            with self.subTest(path=changed.name),mock.patch.object(g,"read_regular",side_effect=mutate),\
                    mock.patch.object(g.v49,"read_regular",side_effect=mutate),mock.patch.object(g.prior,"read_regular",side_effect=mutate),mock.patch.object(g.previous,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        with self.assertRaises(ValueError):g.verify_documents(ROOT,self.old_root,"0"*40,self.doc)

    def test_authority_and_both_registry_version_and_archive_refusals(self):
        real=g.read_regular
        for changed in (ROOT/g.AUTHORITY,ROOT/g.GRAPHS):
            def mutate(path,limit=4<<20):
                b=real(path,limit);return b[:-1]+bytes([b[-1]^1]) if path==changed else b
            with mock.patch.object(g,"read_regular",side_effect=mutate),self.assertRaises(ValueError):g.authority(ROOT)
        old,_=g.docs(self.old_root);current,_=g.docs(ROOT)
        for p,count in ((g.LOCK,162),(g.FUZZ_LOCK,142)):
            for changed in (current[p]+b"\n",current[p].replace(g.previous.NEW_CHECKSUM.encode(),g.previous.OLD_CHECKSUM.encode())):
                with self.assertRaises(ValueError):g.lock_transition(old[p],changed,count)
        for name in ("serde_json-1.0.157.crate","libfuzzer-sys-0.4.10.crate","sha2-0.10.9.crate"):
            def mutate(path,limit=4<<20):
                b=real(path,limit);return b[:-1]+bytes([b[-1]^1]) if path.name==name else b
            with mock.patch.object(g.previous,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
                g.archive_union(old,current,self.cargo_home)

    def test_workspace_and_fuzz_graph_mutations_refuse(self):
        def find(gra,kind,name):
            rows=gra["packages"] if kind=="package" else gra["resolve"]["nodes"]
            return next(r for r in rows if r["id"]==name)
        cases=(
            ("workspace_default","node",g.BENCH,lambda p:p["features"].append("hia-profile-report-native")),
            ("workspace_all","package",g.BENCH,lambda p:p["targets"].pop()),
            ("workspace_all","package",g.BENCH,lambda p:p["features"].update(default=["hia-profile-epoch-text-native"])),
            ("workspace_all","node",g.BENCH,lambda p:next(d for d in p["deps"] if d["name"]=="sha2")["dep_kinds"].pop()),
            ("workspace_default","node","local:crates/trnm-types@0.1.0",lambda p:p["features"].append("hia-request-status-native")),
            ("fuzz_default","package",g.FUZZ_ID,lambda p:next(d for d in p["dependencies"] if d["name"]=="serde_json").update(req="=1.0.149")),
            ("fuzz_all","node","local:trillionnium/crates/trnm-pon-node@0.1.0",lambda p:p["features"].append("hia-classical-auth-native")),
            ("workspace_all","package",g.previous.NEW_SERDE,lambda p:p.update(description="tampered")),
            ("fuzz_all","node",g.previous.NEW_SERDE,lambda p:p["deps"].pop()),
        )
        for family,kind,name,mutate in cases:
            q=copy.deepcopy(self.graphs);mutate(find(q["current_"+family],kind,name))
            with self.subTest(family=family,kind=kind),self.assertRaises(ValueError):g.graph_transition(q)
        q=copy.deepcopy(self.graphs);q["current_workspace_default"]=q["old_workspace_all"]
        with self.assertRaises(ValueError):g.graph_transition(q)

    def test_exact_single_target_source_transition_and_mutations(self):
        old,current,_=g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        self.assertEqual(old,current)
        self.assertEqual(g.verify_target_transition(ROOT,self.old_root,self.head,self.graphs),self.doc["target_transition"])
        self.assertEqual(set(self.doc["target_transition"]),{"trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs"})
        self.assertNotIn("trillionnium/crates/trnm-pon-node/src/store/growth.rs",self.doc["target_transition"])
        self.assertNotIn("trillionnium/crates/trnm-pon-node/src/store/growth/capacity_report.rs",self.doc["target_transition"])
        self.assertEqual(g.v49.verify_target_bytes(ROOT,ROOT,self.head,self.graphs["current_workspace_default"]),479)
        self.assertEqual(g.v49.verify_target_bytes(ROOT,self.old_root,g.OLD,self.graphs["old_workspace_default"]),479)
        real=g.read_regular
        for path in (ROOT/"trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs",self.old_root/"trillionnium/crates/trnm-pon-node/tests/native_growth_cli.rs",ROOT/"trillionnium/crates/trnm-bench/src/main.rs"):
            def mutate(p,limit=4<<20):
                b=real(p,limit);return b+b"\n" if p==path else b
            with self.subTest(path=path.name),mock.patch.object(g,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_target_transition(ROOT,self.old_root,self.head,self.graphs)

    def test_actual_fuzz_and_workspace_metadata_do_not_hide_bad_paths_or_rosters(self):
        for family,path in (("fuzz",g.FUZZ_MANIFEST),("workspace",g.WORKSPACE)):
            raw=subprocess.check_output(["cargo","metadata","--locked","--offline","--manifest-path",str(ROOT/path),
                                         "--format-version","1"],cwd=ROOT,
                                        env={**os.environ,"CARGO_HOME":str(self.cargo_home)},timeout=120)
            metadata=g.strict_json(raw)
            norm=(lambda x:g.normalize_fuzz(x,ROOT,self.cargo_home)) if family=="fuzz" else (lambda x:g.v49.normalize(x,ROOT/"trillionnium",self.cargo_home))
            self.assertEqual(norm(metadata),self.graphs["current_"+family+"_default"])
            for kind in ("duplicate","local_target","node","member"):
                changed=copy.deepcopy(metadata)
                if kind=="duplicate":changed["packages"].append(changed["packages"][0])
                elif kind=="local_target":next(p for p in changed["packages"] if p["source"] is None)["targets"][0]["src_path"]="/unrelated/source.rs"
                elif kind=="node":changed["resolve"]["nodes"].append(changed["resolve"]["nodes"][0])
                else:changed["workspace_members"].clear()
                with self.subTest(family=family,kind=kind),self.assertRaises(ValueError):norm(changed)

    def test_actual_fuzz_target_binding_and_mutation(self):
        gra=self.graphs["current_fuzz_default"]
        self.assertEqual(g.verify_fuzz_targets(ROOT,ROOT,self.head,gra),416)
        self.assertEqual(g.verify_fuzz_targets(ROOT,self.old_root,g.OLD,self.graphs["old_fuzz_default"]),416)
        q=copy.deepcopy(gra)
        p=next(p for p in q["packages"] if p["id"]==g.FUZZ_ID)
        p["targets"][0]["src_path"]="@repository/trillionnium/Cargo.toml.outside"
        with self.assertRaises(ValueError):g.verify_fuzz_targets(ROOT,ROOT,self.head,q)
        actual=g.read_regular;path=ROOT/"tests/fuzz/fuzz_targets/canonical_wire.rs"
        def mutate(p,limit=4<<20):
            b=actual(p,limit);return b+b"\n" if p==path else b
        with mock.patch.object(g,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
            g.verify_fuzz_targets(ROOT,ROOT,self.head,gra)

    def test_local_path_and_hosted_exact_tuple_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);actual=p/"actual";actual.write_bytes(b"x")
            linked=p/"linked";linked.symlink_to(actual)
            with self.assertRaises(ValueError):g.read_regular(linked)
            hard=p/"hard";os.link(actual,hard)
            with self.assertRaises(ValueError):g.read_regular(hard)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}),self.assertRaises(ValueError):
            g.prior.hosted_binding(ROOT,self.head,"hosted")
        with tempfile.TemporaryDirectory() as tmp:
            event=Path(tmp)/"event.json";base,merge="1"*40,"2"*40
            event.write_text(json.dumps({"pull_request":{"base":{"sha":base},"merge_commit_sha":merge}}))
            env={"GITHUB_EVENT_PATH":str(event),"GITHUB_SHA":merge,"GITHUB_REF":"refs/pull/949/merge","HIA_DIAGNOSTIC_HEAD":self.head}
            parents=("tree "+"3"*40+"\nparent "+base+"\nparent "+self.head+"\n\n").encode()
            with mock.patch.object(g.prior.prior,"hosted_scope",return_value="x86_64"),mock.patch.dict(os.environ,env):
                with mock.patch.object(g.prior,"git",return_value=parents):
                    self.assertEqual(g.prior.hosted_binding(ROOT,self.head,"hosted"),("x86_64",{"head":self.head,"base":base,"merge":merge}))
                with mock.patch.object(g.prior,"git",return_value=parents.replace(self.head.encode(),b"0"*40)),self.assertRaises(ValueError):
                    g.prior.hosted_binding(ROOT,self.head,"hosted")
                with mock.patch.dict(os.environ,{"GITHUB_SHA":"0"*40}),self.assertRaises(ValueError):
                    g.prior.hosted_binding(ROOT,self.head,"hosted")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);a=p.parse_args()
    GraphV56.old_root=a.historical_root.resolve(strict=True);GraphV56.cargo_home=a.cargo_home.resolve(strict=True);GraphV56.head=a.head
    outcome=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GraphV56))
    sys.exit(0 if outcome.wasSuccessful() else 1)
