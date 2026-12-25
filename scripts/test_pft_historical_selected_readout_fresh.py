"""Run exact PFT research CLI with only independently authored fresh inputs."""
import hashlib
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest

EXE = Path(sys.argv.pop(1)).resolve(strict=True)
FIXTURE = Path(sys.argv.pop(1)).resolve(strict=True)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pin(tag):
    return sha(("fresh-cli-only:" + tag).encode())


class FreshPftCliTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="fresh-pft-cli-")
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.bundle = self.root / "bundle"
        self.bundle.mkdir(mode=0o700)
        chunks = self.bundle / "chunks"
        chunks.mkdir(mode=0o700)
        candidate = (FIXTURE / "fresh-candidate.json").read_bytes()
        environment = b"fresh-pft-authorized-synthetic-environment-v1"
        for raw in (candidate, environment):
            for at in range(0, len(raw), 16384):
                chunk = raw[at:at+16384]
                (chunks / sha(chunk)).write_bytes(chunk)
        wire_meta = json.loads((FIXTURE / "fresh-readout-wire.json").read_bytes())
        wire = bytes.fromhex(wire_meta["wire_hex"])
        self.assertEqual(sha(wire), wire_meta["wire_sha256"])
        version = hashlib.sha512(b"TRNM/Cell/CompleteVersion/v1\0" + wire).hexdigest()
        self.assertEqual(version, wire_meta["commitment_sha512"])
        (self.bundle / "version.tcv1").write_bytes(wire)
        (self.bundle / "features.json").write_bytes((FIXTURE / "fresh-first.json").read_bytes())
        self.expected = json.loads((FIXTURE / "fresh-first-expected.json").read_bytes())
        self.expected.update(
            schema="trnm-pft-historical-selected-bridge-v1", research_only=True,
            dimension=2, outputs=2, rows=2,
            numeric_profile="trnm.pft.binary64-rounded-products-exact-sum-rne.v1",
            loader_profile="trnm.pft.native-pinned-json-loader.v1",
            version_wire_sha256=sha(wire), version_commitment_sha512=version,
            execution={**{key: pin(key) for key in ("network","consensus","fees","root_authority","protocol_configuration")},
                       "node_software":sha(EXE.read_bytes())},
            policy={key:pin("policy-"+key) for key in ("node","policy","scope")},
            research_review_sha512=hashlib.sha512(b"fresh-cli-only:research-review-not-authority").hexdigest(),
        )
        raw=json.dumps(self.expected,sort_keys=True,separators=(",",":")).encode()
        (self.bundle / "expectations.json").write_bytes(raw)
        self.pin=sha(raw)
        self.state=self.root / "state"
        init=self.call("init",self.bundle,self.state,self.pin)
        self.assertEqual(init["phase"],"init")
        self.assertEqual(init["verified_content_manifests"],2)
        self.assertFalse(init["native_selected_readout_executed"])
        self.floor=init["external_recovery_floor_hex"]
        self.init_pid=init["pid"]

    def call(self,*args,error=None):
        response=subprocess.run([str(EXE),*map(str,args)],capture_output=True,timeout=35)
        if error is not None:
            self.assertEqual(response.returncode,2)
            self.assertEqual(response.stdout,b"")
            self.assertIn(error,response.stderr.decode())
            return None
        self.assertEqual(response.returncode,0,response.stderr.decode())
        return json.loads(response.stdout)

    def check_prediction(self,mode):
        args=[mode,self.bundle,self.state,self.pin,self.floor]
        if mode!="predict":
            args.append(3)
        d=self.call(*args)
        oracle=self.expected["integer_oracle"]
        self.assertEqual(d["prediction_values"],oracle)
        self.assertEqual(d["prediction_shape"],[2,2])
        self.assertEqual(d["prediction_f64_le_hex"],b"".join(struct.pack("<d",v) for v in oracle).hex())
        self.assertTrue(d["native_selected_readout_executed"])
        self.assertNotEqual(d["pid"],self.init_pid)
        self.assertGreater(d["cooperative_deadline_checks"],0)
        for key in ("final_use_verified","consensus_credit_authorized","production_activation",
                    "feature_program_executed","live_user_trajectory","runtime_closure_complete",
                    "host_authorization_verified"):
            self.assertIs(d[key],False)
        if mode=="predict-resident":
            self.assertEqual(d["resident_weight_bytes"],32)
        if mode!="predict":
            self.assertEqual(d["readout_repetitions"],3)

    def test_cold_predict(self): self.check_prediction("predict")
    def test_repeat(self): self.check_prediction("predict-repeat")
    def test_resident(self): self.check_prediction("predict-resident")
    def test_wrong_expectations_pin(self):
        self.call("predict",self.bundle,self.state,"f"*64,self.floor,error="expectations bytes changed")
    def test_wrong_floor(self):
        self.call("predict",self.bundle,self.state,self.pin,"00",error="adoption truncated encoding")
    def test_repeat_bound(self):
        self.call("predict-repeat",self.bundle,self.state,self.pin,self.floor,257,error="repetition bound")
    def test_feature_pin(self):
        bad=self.root/"bad-feature";shutil.copytree(self.bundle,bad)
        f=bad/"features.json";f.write_bytes(f.read_bytes()+b" ")
        self.call("predict",bad,self.state,self.pin,self.floor,error="Loader(Pin)")
    def test_version_pin(self):
        bad=self.root/"bad-version";shutil.copytree(self.bundle,bad)
        f=bad/"version.tcv1";f.write_bytes(f.read_bytes()+b" ")
        self.call("predict",bad,self.state,self.pin,self.floor,error="version wire changed")
    def test_executable_pin(self):
        bad=self.root/"bad-executable";shutil.copytree(self.bundle,bad)
        f=bad/"expectations.json";d=json.loads(f.read_bytes());d["execution"]["node_software"]="f"*64
        raw=json.dumps(d,sort_keys=True,separators=(",",":")).encode();f.write_bytes(raw)
        self.call("predict",bad,self.state,sha(raw),self.floor,error="observed executable bytes differ")
    def test_chunk_pin(self):
        bad=self.root/"bad-chunk";shutil.copytree(self.bundle,bad)
        f=next((bad/"chunks").iterdir());f.write_bytes(f.read_bytes()+b" ")
        self.call("init",bad,self.root/"invalid-state",self.pin,error="chunk")


if __name__=="__main__":
    unittest.main()
