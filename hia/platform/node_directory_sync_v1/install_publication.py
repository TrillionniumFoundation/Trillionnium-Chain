"""Install an emitted directory-sync archive after current-source readback."""
from __future__ import annotations
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
import subprocess
import static_build

def identity(raw):
    return {"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest()}
def atomic(path,raw):
    if path.is_symlink() or path.exists() and not path.is_file():
        raise ValueError("invalid publication destination")
    if path.exists() and path.stat().st_nlink != 1:
        raise ValueError("publication destination is aliased")
    fd,name=tempfile.mkstemp(prefix=".node-directory-sync-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as out:
            out.write(raw);out.flush();os.fsync(out.fileno())
        os.chmod(name,0o644)
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)
def install(root,build):
    root=Path(root).absolute();build=Path(build).absolute()
    base=static_build.utilities(root)
    root=base.checked_path(root,directory=True)
    build=base.checked_path(build,directory=True)
    raw=(build/"node_directory_sync_selfhost.manifest.json").read_bytes()
    manifest=json.loads(raw)
    if manifest.get("schema")!="trnm.node-directory-sync.static-publication.v1" or manifest.get("status")!="EMITTED_NOT_EXECUTED":
        raise ValueError("directory sync emission manifest differs")
    if manifest.get("minimum_caller_binding_present") is not True or manifest.get("source_interval_unchanged") is not True:
        raise ValueError("complete current caller binding required")
    if manifest.get("compiler",{}).get("sha256")!=static_build.COMPILER_SHA:
        raise ValueError("compiler pin differs")
    if manifest["sources"] != base.capture(root,manifest["sources"]):
        raise ValueError("emitted source binding differs from checkout")
    encoded=(build/"node_directory_sync_selfhost.hex").read_bytes()
    archive=(build/"libtrnm_node_directory_sync_hia.a").read_bytes()
    if encoded != (archive.hex()+"\n").encode("ascii"):
        raise ValueError("archive encoding differs")
    if identity(encoded)!=manifest["archive_hex"] or identity(archive)!=manifest["archive"]:
        raise ValueError("archive identity differs")
    if manifest.get("member_order")!=list(static_build.MEMBERS):
        raise ValueError("archive member inventory differs")
    native=root/"trillionnium/crates/trnm-sqlite-io-boundary/native"
    prior=native/"node_directory_sync_selfhost.hex"
    if prior.exists() and prior.read_bytes()!=encoded:
        raise ValueError("existing native archive differs; reviewed versioned replacement required")
    lines=[
        "// Generated from the complete emitted source interval; no execution claim.",
        'pub const COMPILER_SHA256: &str = '+json.dumps(static_build.COMPILER_SHA)+';',
    ]
    for name,value in [("MANIFEST",identity(raw)),("ARCHIVE",manifest["archive"]),("ARCHIVE_HEX",manifest["archive_hex"])]:
        lines += [f'pub const {name}_BYTES: usize = {value["bytes"]};',
                  f'pub const {name}_SHA256: &str = "{value["sha256"]}";']
    lines += ['pub const SOURCES: &[(&str, usize, &str)] = &[']
    for path,item in sorted(manifest["sources"].items()):
        lines.append(f'    ({json.dumps(path)}, {item["bytes"]}, "{item["sha256"]}"),')
    lines += ['];','']
    binding="\n".join(lines).encode()
    formatter=os.environ.get("RUSTFMT","rustfmt")
    formatted=subprocess.run([formatter,"--edition","2021","--emit","stdout"],
                             input=binding,capture_output=True,check=True)
    binding=formatted.stdout
    for path,data in [(prior,encoded),(native/"node_directory_sync_selfhost.manifest.json",raw),
                      (native/"node_directory_sync_binding.rs",binding)]:
        atomic(path,data)
    return {"archive":manifest["archive"],"sources":len(manifest["sources"]),
            "status":"INSTALLED_NOT_EXECUTED","original_node_init_archive_replaced":False}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",type=Path,default=static_build.ROOT)
    parser.add_argument("--build-dir",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(install(args.source_root,args.build_dir),sort_keys=True))
if __name__=="__main__":
    main()
