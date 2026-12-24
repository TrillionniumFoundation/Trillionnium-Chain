"""Exact public DA/bridge current lock transition, no source or archive authority relaxation."""
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = "config/pon/da-public-crypto-lock-transition-v2.json"
HISTORICAL = "b11af5de1032a6aa6f5b3e8ff42b56c5e4ef4c41"
OLD = "1dc203690b40add73f5cb5a518d4a539af5394e2fe71d8371823947017d40af2"
CURRENT = "7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
ROLES = ("trillionnium/crates/trnm-data-availability/build.rs",
         "trillionnium/crates/trnm-pq-public-verify-bridge/build.rs")

def identity(raw):
    return {"bytes": len(raw), "sha256": sha256(raw).hexdigest()}

def row(name, info):
    return ('    (\n        "'+name+'",\n        '+str(info["bytes"])+',\n        "'+info["sha256"]+'",\n    ),\n').encode()

class DaPublicCryptoCurrentLockTransition(unittest.TestCase):
    def test_actual_exact_old_current_and_single_package_row_change(self):
        doc = json.loads((ROOT/AUTHORITY).read_bytes())
        old,current = doc["historical_lock"],doc["current_lock"]
        self.assertEqual(doc["schema"],"trnm.da-public-crypto-lock-transition.v2")
        self.assertEqual(doc["historical_parent"],HISTORICAL)
        self.assertEqual((old["sha256"], current["sha256"]),(OLD,CURRENT))
        before,after = (ROOT/old["path"]).read_bytes(),(ROOT/current["path"]).read_bytes()
        self.assertEqual(identity(before),{"bytes":old["bytes"],"sha256":OLD})
        self.assertEqual(identity(after),{"bytes":current["bytes"],"sha256":CURRENT})
        a,b = tomllib.loads(before.decode()),tomllib.loads(after.decode())
        self.assertEqual([x for x in a["package"] if x["name"]=="serde_json"],[old["serde_json"]])
        self.assertEqual([x for x in b["package"] if x["name"]=="serde_json"],[current["serde_json"]])
        self.assertEqual((old["serde_json"]["version"],current["serde_json"]["version"]),("1.0.149","1.0.157"))
        self.assertEqual([x for x in a["package"] if x["name"]!="serde_json"],[x for x in b["package"] if x["name"]!="serde_json"])
        self.assertEqual({k:v for k,v in old["serde_json"].items() if k not in ("version","checksum")},
                         {k:v for k,v in current["serde_json"].items() if k not in ("version","checksum")})

    def test_actual_both_build_role_sources_only_exact_transition_rows(self):
        doc_raw = (ROOT/AUTHORITY).read_bytes()
        doc = json.loads(doc_raw)
        old,current = doc["historical_lock"],doc["current_lock"]
        self.assertEqual(set(doc["build_roles"]),set(ROLES))
        for name in ROLES:
            prior = subprocess.check_output(["git","-C",str(ROOT),"show",HISTORICAL+":"+name],timeout=15)
            role=doc["build_roles"][name]
            self.assertEqual(identity(prior),role["historical_source"])
            old_row = row(current["path"],old)
            self.assertEqual(prior.count(old_row),1)
            replacement = row(current["path"],current)+row(old["path"],old)+row(AUTHORITY,identity(doc_raw))
            actual=(ROOT/name).read_bytes()
            self.assertEqual(actual,prior.replace(old_row,replacement,1))
            pins=re.findall(rb'\(\s*"([^"]+)",\s*(\d+),\s*"([0-9a-f]{64})",?\s*\)',actual)
            self.assertEqual(len(pins),role["nonlock_pin_rows"]+3)
            for path,extent,digest in pins:
                data=(ROOT/path.decode()).read_bytes()
                self.assertEqual(identity(data),{"bytes":int(extent),"sha256":digest.decode()})
        self.assertIsNone(doc["qualification"])
