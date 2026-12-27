"""Cross-check control key, reader states, receipt equivalence, source and public vector bytes."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys
import unittest
from build import HERE,PATHS,NAMES,REV,STREAM,sha,encode,generated
from exercise import KEY,SPLIT
from verify_public import reconstruct,verify
SOURCE=None
VERIFY=False


def read(name):
    return json.loads((HERE/name).read_bytes())


class RoleLifecycle(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doc=read("observed.json")
        cls.public=read("public.json")
        cls.third=read("independent.json")
        cls.journal=reconstruct()

    def test_build(self):
        meta=self.doc["build"]
        self.assertEqual((meta["source"],meta["cargo"]),(REV,STREAM))
        self.assertEqual(set(meta["inputs"]),set(PATHS))
        self.assertEqual({name[3:].split("-")[0]for name in meta["libs"]},NAMES)
        self.assertEqual(set(meta["bins"]),{"issue","consumer"})
        self.assertEqual(len(set(meta["bins"].values())),2)
        for k in ("consumer.rs","issue.rs"):
            self.assertEqual(meta["drivers"][k],sha(HERE/k))
        data=(HERE/"consumer.rs").read_bytes().split(b"\n",1)[1]
        self.assertEqual(meta["drivers"]["common.inc"],sha256(data).hexdigest())
        if SOURCE:
            self.assertEqual({k:sha(SOURCE/k)for k in PATHS},meta["inputs"])
            text=generated((SOURCE/PATHS[1]).read_text())
            self.assertEqual(meta["drivers"]["fixtures.inc"],sha256(text.encode()).hexdigest())

    def test_checkpoints(self):
        self.assertEqual(encode(self.doc),(HERE/"observed.json").read_bytes())
        self.assertEqual(len(self.doc["trials"]),2)
        self.assertEqual(self.third["events"],self.journal)
        self.assertEqual(self.third["verified"],12)
        self.assertEqual(sum(r["signatures"]for r in self.journal),12)
        self.assertFalse(any(self.doc[k]for k in ("authority","installed","production")))
        if VERIFY:
            self.assertEqual(verify(),self.third)
        for trial in self.doc["trials"]:
            self.assertEqual([x["step"]for x in trial],list(range(6)))
            self.assertEqual(sum(x["journal"][0]for x in trial),160718)
            for x,event,wire in zip(trial,self.journal,self.public,strict=True):
                blob=encode(wire)
                self.assertEqual(x["journal"],[len(blob),sha256(blob).hexdigest()])
                self.assertGreater(x["issue_ns"],0)
                for y,ns in x["views"]:
                    self.assertGreater(ns,0)
                    self.assertEqual((y["root"],y["checkpoint"],y["key"],y["n"]),
                        (event["root"],event["checkpoint"],KEY,x["step"]))

    def test_releases(self):
        initial=["absent","absent"]
        publish=["current","absent"]
        accept=["current","current"]
        old=["prior root","prior root"]
        refresh=["current","prior root"]
        states=[[initial],[publish],[accept],[old],[refresh],[accept,accept,
            ["expired","manifest unavailable"],["expired","expired"]]]
        versions=[[0,0],[1,0],[1,1],[1,1],[2,1],[2,2]]
        for trial in self.doc["trials"]:
            for i,x in enumerate(trial):
                self.assertEqual([a["current"]for a,_ in x["views"]],states[i])
                self.assertEqual([a["at"]for a,_ in x["views"]],
                                 [32,799,800,900]if i==5 else[self.journal[i]["at"]])
                for a,_ in x["views"]:
                    self.assertEqual(a["generation"],1+(i>=3))
                    self.assertEqual(a["versions"],versions[i])

    def test_replica(self):
        sys.path.insert(0,str(SPLIT))
        import bundle
        raw,offers=bundle.materialize(SPLIT.parent/"cell_v10b_passive_replica")
        self.assertEqual(bundle.content_id(raw),KEY)
        previous=json.loads((SPLIT/"receipt.json").read_bytes())
        self.assertEqual(previous["key"],KEY)
        self.assertEqual(len(previous["trials"]),6)
        for trial in self.doc["trials"]:
            self.assertEqual([x["step"]for x in trial if "native"in x],[1,4])
            for index in (1,4):
                x=trial[index]
                self.assertEqual(x["normalized"],sha(SPLIT/"receipt.json"))
                self.assertEqual(x["after"][0],x["views"][0][0])
                self.assertGreater(x["after"][1],0)
                self.assertEqual([len(a)for a in x["native"]],[4]*6)
                times=[z for t in x["native"]for z in t]
                self.assertTrue(all(t>0 for t in times))
                self.assertGreater(x["fetch_ns"],sum(times))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",type=Path)
    p.add_argument("--verify",action="store_true")
    args,tail=p.parse_known_args()
    SOURCE,VERIFY=args.source,args.verify
    unittest.main(argv=[sys.argv[0]]+tail)
