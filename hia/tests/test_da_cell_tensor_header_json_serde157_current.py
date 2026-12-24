"""Versioned current DA TensorHeader comparison with patched Serde JSON.
Historical 1.0.149 visitor fixture and receipt remain unchanged. This
compares ordinary small synthetic values and routine schema failures only;
no network, owner admission, exploit reproduction or production authority.
"""
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import tomllib
import unittest
from hia.tests import test_da_cell_tensor_header_json as historical
from hia.tests.native_support import NativeModule, unlinked_path

ROOT = Path(os.environ.get("TRNM_DA_SERDE157_ROOT", historical.ROOT))
LOCK = {"serde": "1.0.229", "serde_json": "1.0.157"}
WORK = historical.WORK


def sha(data):
    return hashlib.sha256(data).hexdigest()


def rows():
    entry=historical.ENTRY
    field=historical.field
    return [
        (b"{}",0),
        (field(b"weight"),0),
        (field(b"matrix",b'{"dtype":"F32","shape":[3,5],"data_offsets":[0,60]}'),0),
        (b'{"z":'+entry+b',"a":'+entry+b'}',0),
        (rb'{"e\u0301":'+entry+rb',"\u00e9":'+entry+b'}',0),
        (field(b"__metadata__",b'{"description":"synthetic"}'),0),
        (b' {"weight":'+entry+b'} ',0),
        (b'{"weight":{}}',historical.JSON),
        (b'{"weight":{"dtype":"F32","shape":[]}}',historical.JSON),
        (field(b"weight",b'{"dtype":"F32","shape":"scalar","data_offsets":[0,4]}'),historical.JSON),
        (field(b"weight",b'{"dtype":"F32","dtype":"F16","shape":[],"data_offsets":[0,4]}'),historical.JSON),
        (field(b"weight")+b" {}",historical.JSON),
    ]


def current_reference(directory, inputs, target):
    original=ROOT/"trillionnium/crates/trnm-data-availability/src/cell/tensor.rs"
    manifest=ROOT/"trillionnium/Cargo.toml"
    current_lock=manifest.with_name("Cargo.lock")
    lock=tomllib.loads(current_lock.read_text())
    for name,version in LOCK.items():
        if not any(p["name"]==name and p["version"]==version for p in lock["package"]):
            raise ValueError("Current patched dependency graph differs")
    files=[original,manifest,current_lock,ROOT/"rust-toolchain.toml",historical.CALLER]
    before=[sha(x.read_bytes()) for x in files]
    if before[0]!=historical.SHA:
        raise ValueError("Original Rust TensorHeader changed")
    source=original.read_bytes()
    parts=[]
    for begin,end,pin in historical.PARTS:
        start=source.index(begin.encode())
        part=source[start:None if end is None else source.index(end.encode(),start)]
        if sha(part)!=pin:
            raise ValueError("Original private visitor differs")
        parts.append(part)
    (directory/"original_tensor_header.rs").write_bytes(b"".join(parts))
    adapter=directory/"observe.rs"
    adapter.write_bytes(historical.CALLER.read_bytes())
    cargo=os.environ.get("TRNM_HIA_CARGO","cargo")
    rustc=os.environ.get("TRNM_HIA_RUSTC","rustc")
    expected=tomllib.loads(files[3].read_text())["toolchain"]["channel"]
    run=subprocess.run([rustc,"--version"],check=True,capture_output=True,text=True)
    if run.stdout.split()[1]!=expected:
        raise ValueError("Wrong pinned Rust")
    env={**os.environ,"RUSTC":rustc,"CARGO_INCREMENTAL":"0","CARGO_PROFILE_DEV_DEBUG":"0",
         "CARGO_NET_OFFLINE":"true","CARGO_BUILD_JOBS":"2","RUST_TEST_THREADS":"1"}
    build=subprocess.run([cargo,"test","--manifest-path",str(manifest),"--locked","--offline",
        "--package","trnm-data-availability","--lib","--no-run","--target-dir",str(target),
        "--message-format=json"],env=env,check=True,capture_output=True,timeout=500)
    events=[json.loads(line) for line in build.stdout.splitlines()]
    if not events or events[-1]!={"reason":"build-finished","success":True}:
        raise ValueError("No actual locked DA dev profile artifact")
    args=[]
    identities={}
    for name,version in LOCK.items():
        matches=[r for r in events if r.get("reason")=="compiler-artifact"
          and r["target"]["name"]==name and r["package_id"].endswith("#"+name+"@"+version)
          and not r["profile"]["test"]]
        if name=="serde_json":
            matches=[r for r in matches if "arbitrary_precision" in r["features"]]
        else:
            matches=[r for r in matches if "derive" in r["features"]]
        [row]=matches
        [lib]=[unlinked_path(p) for p in row["filenames"] if p.endswith(".rlib")]
        if not lib.is_relative_to(target) or lib.parent.name!="deps":
            raise ValueError("Unexpected current native dependency artifact")
        args.extend(("--extern",name+"="+str(lib)))
        identities[name]={"version":version,"features":sorted(row["features"]),
                          "artifact_sha256":sha(lib.read_bytes())}
    binary=directory/"probe"
    subprocess.run([rustc,"--edition=2021",*args,"-L",f"dependency={target/'debug/deps'}",
                    str(adapter),"-o",str(binary)],check=True,capture_output=True,timeout=60)
    observed=subprocess.run([str(binary)],input=historical.packet(inputs),check=True,
                            capture_output=True,timeout=30)
    if observed.stderr or before!=[sha(p.read_bytes()) for p in files]:
        raise ValueError("Original current visitor reference changed")
    return observed.stdout,{"lock_sha256":before[2],"original_tensor_sha256":before[0],
                            "original_caller_sha256":before[4],"current_artifacts":identities}


class CellTensorHeaderSerde157(unittest.TestCase):
    def test_current_patched_actual_visitor_matches_native_ordinary_values(self):
        cases=rows()
        with tempfile.TemporaryDirectory(prefix="trnm-tensor-header-current-serde157-") as name:
            directory=Path(name)
            target=Path(os.environ.get("TRNM_DA_SERDE157_TARGET",str(directory/"target")))
            fresh,identity=current_reference(directory,[b for b,_ in cases],target)
        obs=[]
        at=0
        for data,expected in cases:
            code,n=struct.unpack_from("<BI",fresh,at);at+=5
            result=fresh[at:at+n];at+=n
            self.assertEqual(code,expected)
            self.assertEqual(len(result),n)
            self.assertEqual(not result,code!=0)
            obs.append((data,code,result))
        self.assertEqual(at,len(fresh))
        backends={}
        for backend in ("direct","selfhost"):
            with NativeModule(historical.SOURCE,backend=backend,byte_exports=("f0",)) as module:
                backends[backend]=module.artifact_sha256
                for data,code,result in obs:
                    out=historical.MARK*(len(result)+7)
                    work=historical.SCRATCH*(WORK+9)
                    native=module.call("f0",[data,out,work],timeout=35).require_returned()
                    self.assertEqual(native.value,code)
                    self.assertEqual(native.arguments[0],data)
                    self.assertEqual(native.arguments[1],result+out[len(result):])
                    self.assertEqual(native.arguments[2][WORK:],work[WORK:])
        self.assertEqual(len(set(backends.values())),2)
        print(json.dumps({"serde157_current_da_benign_cases":len(obs),
             "native_observations":2*len(obs),"current_reference":identity,
             "native_artifacts":backends},sort_keys=True,indent=None))


if __name__=="__main__":
    unittest.main()
