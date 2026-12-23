"""Fresh caller binding for unchanged Node initialization machine objects.
The frozen predecessor publisher is validated against its exact original tree.
The new source route preserves its objects and records its own actual emission.
"""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import static_build
import store_original
import active_read_epoch_original
BASE_COMMIT="cdd51efb50d261195ba36755d28acd9bb4045483"
NATIVE="trillionnium/crates/trnm-sqlite-io-boundary/native/"
PUBLISHER="hia/platform/node_init_cleanup_v1/install_publication.py"
MANIFEST=NATIVE+"node_init_io_selfhost.manifest.json"
BINDING=NATIVE+"node_init_io_binding.rs"
HEX=NATIVE+"node_init_io_selfhost.hex"
NODE="trillionnium/crates/trnm-pon-node/src/store.rs"
ACCOUNT_TESTS="trillionnium/crates/trnm-pon-node/src/native_account_query_tests.rs"
ACCOUNT_TESTS_CURRENT={"bytes":28237,"sha256":"aeb461799e6595963e772dca9b7fb89a8d65e2cb0e63ccad856cb5b78b204079"}
ACCOUNT_TESTS_PARENT={"bytes":19189,"sha256":"95b60a3fdc3992a6efc03b01a1882088b0ef1c828c0ed22d88fd0d76c6cb9ddf"}
LIB="trillionnium/crates/trnm-sqlite-io-boundary/src/lib.rs"
BUILD="trillionnium/crates/trnm-sqlite-io-boundary/build_node_init_io.rs"
REGISTRY="hia/components.json"
MIGRATION="config/hia-migration-additions-v2.json"
CHANGED={NODE,ACCOUNT_TESTS,LIB,BUILD,REGISTRY,MIGRATION}
LIB_ADD=b'#[cfg(all(feature = "hia-node-init-io-native", node_init_io_hia))]\npub mod node_directory_sync;\n'
BUILD_ADD=b'mod directory_sync {\n    include!("build_node_directory_sync.rs");\n}\n'
BUILD_CALL=b'    directory_sync::configure(root, &directory, &output);\n'
def git_bytes(root,path):
    return subprocess.run(["git","--no-replace-objects","show",BASE_COMMIT+":"+path],
                          cwd=root,capture_output=True,check=True).stdout
def load(root):
    path=root/PUBLISHER
    if path.read_bytes()!=git_bytes(root,PUBLISHER):raise ValueError("frozen publisher changed")
    spec=importlib.util.spec_from_file_location("_directory_sync_parent",path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module
def inverse(raw,region):
    if raw.count(region)!=1:raise ValueError("versioned caller region differs")
    return raw.replace(region,b"",1)
def recover_predecessor_store(root,raw):
    # Historical source comparison only. Fresh Cargo builds always consume the
    # actual epoch-protected store, never these recovered predecessor bytes.
    active_read_epoch_original.verify_historical_sources(root)
    return store_original.recover_store(active_read_epoch_original.recover_store(raw))
def recover_account_tests(raw):
    # The reviewed addition retains all eleven original tests byte-for-byte.
    # Pin the complete fifteen-test source too; arbitrary appends are refused.
    if static_build.identity(raw)!=ACCOUNT_TESTS_CURRENT:
        raise ValueError("current account-query test source identity differs")
    original=raw[:ACCOUNT_TESTS_PARENT["bytes"]]
    if static_build.identity(original)!=ACCOUNT_TESTS_PARENT:
        raise ValueError("original account-query test prefix identity differs")
    return original
def merged(manifest):
    result={}
    for group in ("source_files","support_files","tooling_files","caller_sources"):
        for name,pin in manifest[group].items():
            if name in result and result[name]!=pin:raise ValueError("conflicting source pins")
            result[name]=pin
    return result
def verify(root,parent,old):
    pins=merged(parent);prior={};current={}
    for name,pin in pins.items():
        prior[name]=git_bytes(root,name) if name in CHANGED else old.read_regular(root,name)
        if old.identity(prior[name])!=pin:raise ValueError("predecessor source differs: "+name)
        current[name]=old.read_regular(root,name)
        if name not in CHANGED and current[name]!=prior[name]:
            raise ValueError("unreviewed source changed: "+name)
    old.validate_registration(prior)
    if recover_predecessor_store(root,current[NODE])!=prior[NODE]:raise ValueError("Node inverse differs")
    if recover_account_tests(current[ACCOUNT_TESTS])!=prior[ACCOUNT_TESTS]:
        raise ValueError("account-query test inverse differs")
    if inverse(current[LIB],LIB_ADD)!=prior[LIB]:raise ValueError("module inverse differs")
    if inverse(inverse(current[BUILD],BUILD_ADD),BUILD_CALL)!=prior[BUILD]:
        raise ValueError("build selection inverse differs")
    now=json.loads(current[REGISTRY]);before=json.loads(prior[REGISTRY])
    if set(now)!=set(before) or now["schema"]!=before["schema"]:raise ValueError("component schema differs")
    for key,value in before["includes"].items():
        if now["includes"].get(key)!=value:raise ValueError("existing component changed: "+key)
    helpers=["nc_decide","nc_after_unlink","nc_after_open","nc_after_sync","nc_open",
             "nc_sync","nc_done","nc_errno","nc_has_nul","nc_publish","nc_read","nc_state_read","nc_write"]
    if now["includes"].get("platform/node_directory_sync_v1/step.hepta")!=[
        {"source":"platform/node_init_cleanup_v1/step.hepta","functions":helpers}]:
        raise ValueError("directory-sync canonical closure differs")
    migration=json.loads(current[MIGRATION]);original=json.loads(prior[MIGRATION])
    for key,value in original.items():
        if key not in ("native_foundations","caller_extensions") and migration.get(key)!=value:
            raise ValueError("migration authority changed: "+key)
    before_rows=original["native_foundations"];after_rows=migration["native_foundations"]
    if len(after_rows)<len(before_rows):raise ValueError("migration foundations removed")
    for before_row,after_row in zip(before_rows,after_rows):
        for key,value in before_row.items():
            if key=="tests":
                if after_row.get(key,[])[:len(value)]!=value:raise ValueError("original tests removed or changed")
            elif after_row.get(key)!=value:raise ValueError("original foundation changed")
    relocated=[]
    for key,value in original["caller_extensions"].items():
        current_extension=migration["caller_extensions"].get(key)
        if current_extension is not None and current_extension[:len(value)]==value:
            continue
        # The frozen additive manifest misplaced this one foundation's callers
        # in a map reserved by the gate for the separate frozen-base namespace.
        # Accept only the exact same paths appended to that existing foundation.
        before_matches=[row for row in before_rows if row["id"]==key]
        after_matches=[row for row in after_rows if row["id"]==key]
        if (key!="platform/node-init-io-v1" or current_extension is not None
            or len(before_matches)!=1 or len(after_matches)!=1
            or after_matches[0]["tests"]!=before_matches[0]["tests"]+value):
            raise ValueError("original caller extension changed")
        relocated.append({"foundation":key,"paths":value})
    additions=after_rows[len(before_rows):]
    if sum(row["id"]=="platform/node-directory-sync-v1" for row in additions)!=1:
        raise ValueError("directory-sync foundation missing or repeated")
    return {"predecessor_source_count":len(pins),
            "changed_sources":{n:{"previous":old.identity(prior[n]),"current":old.identity(current[n])}
                               for n in sorted(CHANGED)},
            "active_read_epoch_source_recovery":{
                "current_store":active_read_epoch_original.CURRENT,
                "directory_sync_store":active_read_epoch_original.PARENT,
                "node15_store":store_original.PARENT,
                "current_account_tests":ACCOUNT_TESTS_CURRENT,
                "original_account_tests":ACCOUNT_TESTS_PARENT,
                "source_recovery_only":True,"native_executed":False},
            "additional_components":sorted(set(now["includes"])-set(before["includes"])),
            "additional_foundations":[row["id"] for row in additions],
            "original_registration_accepted":True,"exact_extension_relocations":relocated}
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root",type=Path,default=static_build.ROOT)
    parser.add_argument("--output-dir",type=Path,required=True)
    parser.add_argument("--compiler",type=Path,required=True)
    args=parser.parse_args();root=args.source_root.absolute();out=args.output_dir.absolute()
    if out.exists() or root in out.parents:raise ValueError("fresh external output required")
    out.mkdir(mode=0o700);old=load(root)
    baseline=git_bytes(root,MANIFEST);parent=json.loads(baseline)
    old.validate_archive(bytes.fromhex(git_bytes(root,HEX).decode()),git_bytes(root,HEX))
    registration=verify(root,parent,old)
    additions=set(static_build.REQUIRED_CALLERS)|set(static_build.SOURCES)|{
        "hia/platform/node_directory_sync_v1/refresh_predecessor.py",
        "hia/platform/node_directory_sync_v1/qualify.py",
        "hia/tests/node_directory_sync_vectors.py","hia/tests/test_node_directory_sync_step.py",
        "hia/tests/test_node_directory_sync_original.py","hia/tests/rust_node_directory_sync_boundary.rs",
    }
    callers=tuple(sorted(set(parent["caller_sources"])|additions))
    argv=old.build_command(root,out/"static",args.compiler,callers)
    completed=subprocess.run(argv,cwd=root,capture_output=True,timeout=600)
    (out/"build.stdout").write_bytes(completed.stdout);(out/"build.stderr").write_bytes(completed.stderr)
    (out/"build.json").write_bytes(old.canonical_json({
        "argv":argv,"returncode":completed.returncode,
        "stdout":old.identity(completed.stdout),"stderr":old.identity(completed.stderr)}))
    if completed.returncode:raise ValueError("unchanged archive fresh emission failed")
    emitted_raw=(out/"static/node_init_io_selfhost.manifest.json").read_bytes()
    emitted=json.loads(emitted_raw)
    archive=(out/"static/libtrnm_node_init_io_hia.a").read_bytes()
    encoded=(out/"static/node_init_io_selfhost.hex").read_bytes()
    old.validate_archive(archive,encoded)
    if emitted["archive_members"]!=parent["archive_members"] or emitted["archive"]!=parent["archive"]:
        raise ValueError("predecessor machine objects changed")
    if emitted["source_files"]!=parent["source_files"] or emitted["tooling_files"]!=parent["tooling_files"]:
        raise ValueError("predecessor native sources changed")
    source_map=merged(emitted)
    for name,pin in source_map.items():
        if old.identity(old.read_regular(root,name))!=pin:raise ValueError("source interval changed: "+name)
    if verify(root,parent,old)!=registration:raise ValueError("reviewed outer source changed")
    binding=old.render_binding(emitted_raw,source_map)
    paths={MANIFEST:emitted_raw,BINDING:binding,HEX:encoded}
    expected={name:old.identity(old.read_regular(root,name)) for name in paths}
    if (root/HEX).read_bytes()!=encoded:raise ValueError("installed predecessor archive differs")
    prepared=out/"prepared";prepared.mkdir()
    for name,raw in paths.items():(prepared/Path(name).name).write_bytes(raw)
    if {name:old.identity(old.read_regular(root,name)) for name in paths}!=expected:
        raise ValueError("publication changed before installation")
    import install_publication as current
    for name,raw in paths.items():
        if name!=HEX:current.atomic(root/name,raw)
    result={"schema":"trnm.node-directory-sync.predecessor-rebinding.v1",
        "status":"INSTALLED_NOT_EXECUTED","predecessor_commit":BASE_COMMIT,
        "predecessor_manifest":old.identity(baseline),"current_manifest":old.identity(emitted_raw),
        "predecessor_archive_unchanged":True,"archive":emitted["archive"],
        "registration":registration,"source_map":source_map,"source_interval_unchanged":True,
        "publication":{name:old.identity(raw) for name,raw in paths.items()},
        "native_io_executed":False,"whole_node_qualified":False,"production_activation":False}
    (out/"result.json").write_bytes(old.canonical_json(result))
    print(json.dumps({"status":result["status"],"sources":len(source_map),"archive":result["archive"]},sort_keys=True))
if __name__=="__main__":main()
