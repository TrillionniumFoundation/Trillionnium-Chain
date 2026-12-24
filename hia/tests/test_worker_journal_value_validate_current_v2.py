"""Current patched serde_json Value oracle; historical 1.0.149 source/receipt retained.

Run the complete existing finite grammar/UTF-8/number/depth/private/large corpus
against the independently pinned current Rust parser and actual unchanged HIA
machine code. Error reason, category, byte offset, line and column stay exact.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib

from hia.tests import test_worker_journal_value_validate as retained
from hia.tests.native_support import NativeModule
from hia.platform.worker_journal_value_validate_current_v2.compose import verified_source

ROOT=Path(__file__).resolve().parents[2]
HISTORICAL_TEST="hia/tests/test_worker_journal_value_validate.py"
HISTORICAL_TEST_SHA="5f84722637d7ac0ea3c1057bbb5c04dffecb84e0e3a2d1d37069473dd247336d"
RUST_ORACLE_SHA="bbf8b21581dda0c614ca4a31268b0f996e9d836cc98bbce481848e54ed497e8d"
CURRENT_LOCK_SHA="7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae"
SERDE_VERSION="1.0.157"
SERDE_CHECKSUM="debc07d7854b58dfc9e9b75c1ed833dbc8fa7e5a1458fc0c7e33d217567eb9cc"

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}

def require(ok,why):
    if not ok:raise AssertionError(why)

def current_projection(directory):
    old=(ROOT/HISTORICAL_TEST).read_bytes()
    require(Path(retained.__file__).resolve()==ROOT/HISTORICAL_TEST
            and identity(old)["sha256"]==HISTORICAL_TEST_SHA,
            "Historical journal Value oracle source differs")
    oracle=retained.RUST_ORACLE.encode()
    require(identity(oracle)["sha256"]==RUST_ORACLE_SHA,
            "Retained exact Rust error mapping/source differs")
    current=retained.ORIGINAL.read_bytes()
    require(current.count(b"let _: serde_json::Value = serde_json::from_str(line)?;")==1
            and b"pub(crate) fn append(" in current,"Original append Value admission changed")
    lock=(ROOT/"trillionnium/Cargo.lock").read_bytes()
    require(identity(lock)["sha256"]==CURRENT_LOCK_SHA,"Exact reviewed current workspace lock differs")
    parsed=tomllib.loads(lock.decode())
    serde=[row for row in parsed["package"] if row["name"]=="serde_json"]
    require(len(serde)==1 and serde[0]["version"]==SERDE_VERSION
            and serde[0]["checksum"]==SERDE_CHECKSUM
            and serde[0]["source"]=="registry+https://github.com/rust-lang/crates.io-index",
            "Current patched serde_json identity differs")
    known={(row["name"],row["version"],row.get("source"),row.get("checksum")) for row in parsed["package"]}
    rustc=Path(os.environ["RUSTC"]).resolve()
    version=subprocess.check_output([str(rustc),"--version"],timeout=15).decode().strip()
    pin=tomllib.loads((ROOT/"rust-toolchain.toml").read_text())["toolchain"]["channel"]
    require(version.split()[:2]==["rustc",pin] and pin=="1.95.0","Pinned Rust 1.95.0 required")
    cargo=rustc.with_name("cargo")
    reference=directory/"current"
    (reference/"src").mkdir(parents=True)
    (reference/"src/main.rs").write_bytes(oracle)
    (reference/"Cargo.toml").write_text(
        '[package]\nname="trnm-journal-value-reference-current"\nversion="0.0.0"\nedition="2021"\n'
        '[workspace]\n[dependencies]\nserde_json="=1.0.157"\n')
    (reference/"Cargo.lock").write_bytes(lock)
    env=dict(os.environ,CARGO_NET_OFFLINE="true",RUSTC=str(rustc))
    env.pop("CARGO_TARGET_DIR",None)
    metadata=subprocess.run([str(cargo),"metadata","--offline","--format-version","1","--manifest-path",str(reference/"Cargo.toml")],
                            capture_output=True,timeout=60,env=env)
    (directory/"current-metadata.stdout").write_bytes(metadata.stdout)
    (directory/"current-metadata.stderr").write_bytes(metadata.stderr)
    require(metadata.returncode==0,"Current exact Rust reference graph failed: "+metadata.stderr.decode(errors="replace"))
    resolved=(reference/"Cargo.lock").read_bytes()
    rows=tomllib.loads(resolved.decode())["package"]
    external=[row for row in rows if "source" in row]
    require(external and all((row["name"],row["version"],row["source"],row.get("checksum")) in known for row in external),
            "Current reference dependency differs from exact reviewed workspace")
    require([row["version"] for row in external if row["name"]=="serde_json"]==[SERDE_VERSION],
            "Current reference resolved another serde_json")
    command=[str(cargo),"build","--locked","--offline","--release","--manifest-path",str(reference/"Cargo.toml")]
    compiled=subprocess.run(command,capture_output=True,timeout=180,env=env)
    (directory/"current-build.stdout").write_bytes(compiled.stdout)
    (directory/"current-build.stderr").write_bytes(compiled.stderr)
    require(compiled.returncode==0,"Current patched exact Rust reference build failed: "+compiled.stderr.decode(errors="replace"))
    require((reference/"Cargo.lock").read_bytes()==resolved and (ROOT/"trillionnium/Cargo.lock").read_bytes()==lock
            and (ROOT/HISTORICAL_TEST).read_bytes()==old and retained.ORIGINAL.read_bytes()==current,
            "Current reference or retained source interval changed")
    receipt={"schema":"trnm.worker-journal-value-current-rust-oracle.v2","rustc":version,
             "serde_json":SERDE_VERSION,"serde_json_checksum":SERDE_CHECKSUM,"features":["default","std"],
             "current_workspace_lock":identity(lock),"reference_cargo_lock":identity(resolved),
             "retained_historical_test":identity(old),"exact_rust_error_oracle":identity(oracle),
             "ordinary_append_source":identity(current),"historical_1_0_149_receipt_relabelled":False,
             "actual_reference_dependency_count":len(external)}
    (directory/"current-receipt.json").write_text(json.dumps(receipt,sort_keys=True,indent=2)+"\n")
    return reference/"target/release/trnm-journal-value-reference-current"

class WorkerJournalValueValidateCurrentV2(retained.WorkerJournalValueValidate):
    @classmethod
    def setUpClass(cls):
        retained_evidence=os.environ.get("TRNM_JOURNAL_VALUE_CURRENT_EVIDENCE")
        if retained_evidence:
            cls.directory=Path(retained_evidence).absolute()
            cls.directory.mkdir(parents=True,exist_ok=False)
        else:
            cls.temporary=tempfile.TemporaryDirectory(prefix="trnm-journal-value-current-")
            cls.addClassCleanup(cls.temporary.cleanup)
            cls.directory=Path(cls.temporary.name)
        cls.original=current_projection(cls.directory)
        cls.modules={}
        cls.observations=[]
        for backend in ("direct","selfhost"):
            module=NativeModule(verified_source(),backend=backend,byte_exports=("f0",))
            cls.modules[backend]=module
            cls.addClassCleanup(module.close)
            shutil.copy2(module.library,cls.directory/(backend+".so"))
            (cls.directory/(backend+"-build.json")).write_text(json.dumps(module.receipt,indent=2)+"\n")

    def test_current_invalid_utf8_completed_string_and_escape_position_order(self):
        # Existing reason/category/position oracle is unchanged. Rust validates
        # the decoded string at completion and computes the suffix extent in
        # decoded bytes (including escaped scalar widths), not raw JSON width.
        cases=[b'"\\n\xffz\\u0041"',b'"\xff\\u00e9"',b'"\\uD834\\uDD1E\xff\\u4e2d"',
               b'"\xff\\x"',b'"\xff',b'"\xff\x01"',b'"\xff\\uD800"',b'["\\n\xff\\t"]',
               b'{"\\u0041\xff\\u00e9":0}',b'\n[\n"\\t\xff\\uD834\\uDD1E"]',
               b'"\xc2\\u0080"',b'"\\u0080\x80"',b'"\xe0\x80\\u0041"',b'"\xf0\x90\x80\\u4e2d"']
        self.compare(cases)
