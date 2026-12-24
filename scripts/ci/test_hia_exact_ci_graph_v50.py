#!/usr/bin/env python3
"""Exact V50 graph source/archive/identity mutation controls, metadata only."""
import argparse,copy,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
import hia_exact_ci_graph_v50 as g
ROOT=Path(__file__).resolve().parents[2]

class GraphV50(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.graphs=g.authority(ROOT)

    def test_exact_old_current_rosters_and_registry_transition(self):
        old,current,_=g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        self.assertEqual((len(old),len(current)),(32,32))
        self.assertEqual(g.registry_transition(old[g.LOCK],current[g.LOCK]),self.doc["registry_transition"])
        self.assertFalse(self.doc["historical_v42_v48_v49_qualify_current"])
        self.assertEqual(g.archive_union(old[g.LOCK],current[g.LOCK],self.cargo_home),self.doc["registry_archives"])
        self.assertEqual(g.transition_graphs(self.graphs),self.doc["graph_transition"])

    def test_current_historical_sources_and_old_workflow_archive_refuse(self):
        actual=g.read_regular
        for changed in (ROOT/g.LOCK,self.old_root/g.LOCK,ROOT/g.HISTORICAL_WORKFLOW,
                        ROOT/"trillionnium/crates/trnm-types/Cargo.toml",ROOT/"trillionnium/crates/trnm-worker-agent/Cargo.toml",
                        ROOT/"trillionnium/crates/trnm-worker-task-state-boundary/Cargo.toml"):
            def mutate(path,limit=4<<20):
                b=actual(path,limit);return b+b"\n" if path==changed else b
            with self.subTest(changed=changed.name),mock.patch.object(g,"read_regular",side_effect=mutate),mock.patch.object(g.prior,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
                g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        with self.assertRaises(ValueError):g.verify_documents(ROOT,self.old_root,"0"*40,self.doc)

    def test_authority_archive_and_registry_version_refuse(self):
        actual=g.read_regular
        for changed in (ROOT/g.AUTHORITY,ROOT/g.GRAPHS):
            def mutate(path,limit=4<<20):
                b=actual(path,limit);return b[:-1]+bytes([b[-1]^1]) if path==changed else b
            with mock.patch.object(g,"read_regular",side_effect=mutate),self.assertRaises(ValueError):g.authority(ROOT)
        old=(self.old_root/g.LOCK).read_bytes();current=(ROOT/g.LOCK).read_bytes()
        for changed in (current+b"\n",current.replace(g.SERDE_CHECKSUM.encode(),b"0"*64),current.replace(b'name = "memchr"',b'name = "memchx"')):
            with self.assertRaises(ValueError):g.registry_transition(old,changed)
        # Archive byte/digest controls independently hit both historical and current rows.
        real=g.prior.read_regular
        for name in ("serde_json-1.0.149.crate","memchr-2.8.0.crate"):
            def mutate(path,limit=4<<20):
                b=real(path,limit);return b[:-1]+bytes([b[-1]^1]) if path.name==name else b
            with mock.patch.object(g.prior,"read_regular",side_effect=mutate),self.assertRaises(ValueError):
                g.archive_union(old,current,self.cargo_home)

    def test_default_feature_and_metadata_graph_mutations_refuse(self):
        def row(x,mode,kind,name):
            graph=x["current_"+mode]
            rows=graph["packages"] if kind=="package" else graph["resolve"]["nodes"]
            return next(p for p in rows if p["id"]==name)
        cases=(
            ("default","node","local:crates/trnm-types@0.1.0",lambda p:p["features"].append("hia-request-status-native")),
            ("default","node","local:crates/trnm-worker-task-state-boundary@0.1.0",lambda p:p["features"].append("journal-read-framing-candidate")),
            ("all","package","local:crates/trnm-worker-agent@0.1.0",lambda p:p["features"]["worker-journal-read-framing-candidate"].clear()),
            ("all","node","local:crates/trnm-pon-node@0.1.0",lambda p:p["features"].append("hia-request-status-native")),
            ("all","node",g.SERDE,lambda p:p["deps"].pop()),
            ("all","package",g.SERDE,lambda p:p.update(description="tampered")),
        )
        for mode,kind,name,mutate in cases:
            x=copy.deepcopy(self.graphs);mutate(row(x,mode,kind,name))
            with self.subTest(mode=mode,name=name),self.assertRaises(ValueError):g.transition_graphs(x)
        x=copy.deepcopy(self.graphs);x["current_all"]=x["old_all"]
        with self.assertRaises(ValueError):g.transition_graphs(x)

    def test_actual_metadata_does_not_hide_extra_or_bad_paths(self):
        raw=subprocess.check_output(["cargo","metadata","--locked","--offline","--manifest-path",str(ROOT/g.WORKSPACE),
                                     "--format-version","1"],cwd=ROOT,env={**os.environ,"CARGO_HOME":str(self.cargo_home)},timeout=120)
        metadata=g.strict_json(raw)
        self.assertEqual(g.prior.normalize(metadata,ROOT/"trillionnium",self.cargo_home),self.graphs["current_default"])
        for kind in ("duplicate","path","node"):
            changed=copy.deepcopy(metadata)
            if kind=="duplicate":changed["packages"].append(changed["packages"][0])
            elif kind=="path":next(p for p in changed["packages"] if p["source"] is None)["targets"][0]["src_path"]="/unrelated/source.rs"
            else:changed["resolve"]["nodes"].append(changed["resolve"]["nodes"][0])
            with self.subTest(kind=kind),self.assertRaises(ValueError):g.prior.normalize(changed,ROOT/"trillionnium",self.cargo_home)

    def test_path_identity_and_hosted_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);actual=p/"actual";actual.write_bytes(b"x")
            linked=p/"linked";linked.symlink_to(actual)
            with self.assertRaises(ValueError):g.read_regular(linked)
            hard=p/"hard";os.link(actual,hard)
            with self.assertRaises(ValueError):g.read_regular(hard)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}),self.assertRaises(ValueError):
            g.hosted_binding(ROOT,self.head,"hosted")

    def test_hosted_exact_base_head_merge_parent_control(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            event=Path(tmp)/"event.json"
            base,merge="1"*40,"2"*40
            event.write_text(json.dumps({"pull_request":{"base":{"sha":base},"merge_commit_sha":merge}}))
            env={"GITHUB_EVENT_PATH":str(event),"GITHUB_SHA":merge,"GITHUB_REF":"refs/pull/949/merge","HIA_DIAGNOSTIC_HEAD":self.head}
            parents=("tree "+"3"*40+"\nparent "+base+"\nparent "+self.head+"\n\n").encode()
            with mock.patch.object(g.prior,"hosted_scope",return_value="x86_64"),mock.patch.dict(os.environ,env):
                with mock.patch.object(g,"git",return_value=parents):
                    self.assertEqual(g.hosted_binding(ROOT,self.head,"hosted"),("x86_64",{"head":self.head,"base":base,"merge":merge}))
                with mock.patch.object(g,"git",return_value=parents.replace(self.head.encode(),b"0"*40)),self.assertRaises(ValueError):
                    g.hosted_binding(ROOT,self.head,"hosted")
                with mock.patch.dict(os.environ,{"GITHUB_SHA":"0"*40}),self.assertRaises(ValueError):
                    g.hosted_binding(ROOT,self.head,"hosted")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);a=p.parse_args()
    GraphV50.old_root=a.historical_root.resolve(strict=True);GraphV50.cargo_home=a.cargo_home.resolve(strict=True);GraphV50.head=a.head
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GraphV50))
    sys.exit(0 if result.wasSuccessful() else 1)
