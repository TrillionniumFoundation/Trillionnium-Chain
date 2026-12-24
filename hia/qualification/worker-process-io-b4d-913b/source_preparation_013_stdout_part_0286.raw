#!/usr/bin/env python3
"""Exact source/graph/path mutation controls for current V49 metadata only."""
import argparse,copy,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
import hia_exact_ci_graph_v49 as g
ROOT=Path(__file__).resolve().parents[2]

class GraphV49(unittest.TestCase):
    old_root:Path
    head:str
    cargo_home:Path
    @classmethod
    def setUpClass(cls):
        cls.doc,cls.graphs=g.authority(ROOT)

    def test_exact_old_current_rosters_and_registry_nodes(self):
        old,current,report=g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        self.assertEqual((len(old),len(current)),(31,32))
        self.assertEqual(g.registry(old[g.LOCK]),g.registry(current[g.LOCK]))
        self.assertEqual(g.transition_graphs(self.graphs),self.doc["graph_transition"])
        for mode in ("default","all"):
            self.assertEqual(g.graph_summary(self.graphs["old_"+mode])["workspace_members"],29)
            self.assertEqual(g.graph_summary(self.graphs["current_"+mode])["workspace_members"],30)
            self.assertEqual(g.graph_summary(self.graphs["old_"+mode])["active_registry_packages"],157 if mode=="default" else 162)
        self.assertFalse(self.doc["historical_v42_v48_qualify_current"])

    def test_current_and_historical_manifest_mutations_refuse(self):
        old_read=g.read_regular
        for changed in (ROOT/g.LOCK,self.old_root/g.LOCK,ROOT/"trillionnium/crates/trnm-pon-node/Cargo.toml",
                        ROOT/"trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml"):
            def mutated(path,limit=4<<20):
                raw=old_read(path,limit)
                return raw+b"\n" if path==changed else raw
            with self.subTest(changed=changed.name),mock.patch.object(g,"read_regular",side_effect=mutated):
                with self.assertRaises(ValueError):g.verify_documents(ROOT,self.old_root,self.head,self.doc)
        with self.assertRaises(ValueError):g.verify_documents(ROOT,self.old_root,"0"*40,self.doc)

    def test_frozen_authority_archive_and_old_graph_not_relabelled(self):
        old_read=g.read_regular
        for changed in (ROOT/g.AUTHORITY,ROOT/g.GRAPHS):
            def mutated(path,limit=4<<20):
                raw=old_read(path,limit)
                return raw[:-1]+bytes([raw[-1]^1]) if path==changed else raw
            with mock.patch.object(g,"read_regular",side_effect=mutated),self.assertRaises(ValueError):g.authority(ROOT)
        graphs=copy.deepcopy(self.graphs);graphs["current_default"]=graphs["old_default"]
        with self.assertRaises(ValueError):g.transition_graphs(graphs)
        graphs=copy.deepcopy(self.graphs);node=next(x for x in graphs["current_default"]["resolve"]["nodes"] if x["id"].startswith("registry+"))
        node["features"].append("unreviewed")
        with self.assertRaises(ValueError):g.transition_graphs(graphs)
        graphs=copy.deepcopy(self.graphs);node=next(x for x in graphs["current_default"]["resolve"]["nodes"] if x["id"]=="local:crates/trnm-data-availability@0.1.0")
        node["features"].append("hia-pq-public-key-id-native")
        with self.assertRaises(ValueError):g.transition_graphs(graphs)

    def test_actual_metadata_normalization_does_not_hide_extra_or_bad_paths(self):
        raw=subprocess.check_output(["cargo","metadata","--locked","--offline","--manifest-path",
                                    str(ROOT/g.WORKSPACE),"--format-version","1"],cwd=ROOT,
                                    env={**os.environ,"CARGO_HOME":str(self.cargo_home)},timeout=120)
        metadata=g.strict_json(raw)
        self.assertEqual(g.normalize(metadata,ROOT/"trillionnium",self.cargo_home),self.graphs["current_default"])
        for kind in ("duplicate","path","node"):
            changed=copy.deepcopy(metadata)
            if kind=="duplicate":changed["packages"].append(changed["packages"][0])
            elif kind=="path":
                pkg=next(p for p in changed["packages"] if p["source"] is None)
                pkg["targets"][0]["src_path"]="/unrelated/source.rs"
            else:changed["resolve"]["nodes"].append(changed["resolve"]["nodes"][0])
            with self.subTest(kind=kind),self.assertRaises(ValueError):g.normalize(changed,ROOT/"trillionnium",self.cargo_home)

    def test_path_identity_and_hosted_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);actual=p/"actual";actual.write_bytes(b"x");linked=p/"linked";linked.symlink_to(actual)
            with self.assertRaises(ValueError):g.read_regular(linked)
            hard=p/"hard";os.link(actual,hard)
            with self.assertRaises(ValueError):g.read_regular(hard)
        with mock.patch.dict(os.environ,{"GITHUB_ACTIONS":"false"}):
            with self.assertRaises(ValueError):g.hosted_scope(self.head,"hosted")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--historical-root",type=Path,required=True);p.add_argument("--cargo-home",type=Path,required=True)
    p.add_argument("--head",required=True);a=p.parse_args()
    GraphV49.old_root=a.historical_root.resolve(strict=True);GraphV49.cargo_home=a.cargo_home.resolve(strict=True);GraphV49.head=a.head
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GraphV49))
    sys.exit(0 if result.wasSuccessful() else 1)
