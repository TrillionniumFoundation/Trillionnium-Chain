"""Actual source census for explicit Node + M04/M09/M10 machine consumers."""
from __future__ import annotations
import os, stat, tomllib, types
from pathlib import Path
from . import admission as a

RETAINED="hia/platform/node_initialization_current_v1/source_census.py"
NODE="trillionnium/crates/trnm-pon-node"
ROOT_PACKAGES={NODE,*[p for roots in a.PACKAGE_ROOTS.values() for p in roots]}
OLD_PLATFORMS=(
 "hia/platform/node_initialization_current_v1","hia/platform/node_init_schema_validation_v1",
 "hia/platform/node_directory_sync_v1","hia/platform/node_init_guard_validation_v1",
 "hia/platform/node_init_path_validation_v1","hia/platform/node_init_marker_validation_v1",
 "hia/platform/node_init_cleanup_v1","hia/platform/node_init_io_v1","hia/platform/sqlite_node_init_marker_encode")
WORKSPACE="trillionnium/Cargo.toml"

def manifest(root,path):
    data=tomllib.loads(a.read_regular(root,path)[0].decode("utf-8"))
    a.require(type(data.get("package")) is dict and type(data["package"].get("name")) is str,"local Cargo package missing")
    return data

def local_dependency(root,base,relative):
    a.require(type(relative) is str and relative and not Path(relative).is_absolute()
              and not any(c in relative for c in '\r\n\x00\\'),"external or malformed local Cargo dependency")
    cursor=root/base
    for part in relative.split("/"):
        a.require(part not in ("","."),"noncanonical dependency component")
        if part=="..":
            cursor=cursor.parent
        else:
            cursor=cursor/part
            a.require(not cursor.is_symlink(),"symlink local Cargo dependency")
        a.require(cursor.is_relative_to(root),"local Cargo dependency leaves checkout")
    a.require(cursor.is_relative_to(root/"trillionnium/crates"),"dependency leaves reviewed workspace crates")
    path=(cursor/"Cargo.toml").relative_to(root).as_posix()
    a.read_regular(root,path)
    return path

def workspace_manifests(root):
    root=Path(root).absolute()
    w=tomllib.loads(a.read_regular(root,WORKSPACE)[0].decode())
    members=w["workspace"]["members"]
    a.require(type(members) is list and len(members)==len(set(members)) and all(
        a.safe_path(n)==n and n.startswith("crates/") and not any(c in n for c in "*?[]") for n in members),
        "workspace members not explicit canonical paths")
    data={"trillionnium/"+n+"/Cargo.toml":manifest(root,"trillionnium/"+n+"/Cargo.toml") for n in members}
    return w["workspace"].get("dependencies",{}),data

def package_graph(root):
    root=Path(root).absolute();shared,workspace=workspace_manifests(root)
    pending=[x+"/Cargo.toml" for x in ROOT_PACKAGES];found={}
    while pending:
        name=pending.pop()
        if name in found:continue
        a.require(name in workspace,"dependency not declared in exact workspace")
        data=workspace[name];found[name]=data
        crate=name.rsplit("/",1)[0]
        keys=("dependencies","build-dependencies","dev-dependencies") if crate in ROOT_PACKAGES else ("dependencies","build-dependencies")
        tables=[data.get(k,{}) for k in keys]
        for target in data.get("target",{}).values():
            tables.extend(target.get(k,{}) for k in keys)
        for table in tables:
            for dep,value in table.items():
                if not isinstance(value,dict):continue
                base=crate
                if value.get("workspace") is True:
                    a.require(dep in shared,"unknown inherited Cargo dependency")
                    value=shared[dep];base="trillionnium"
                if isinstance(value,dict) and "path" in value:
                    pending.append(local_dependency(root,base,value["path"]))
    return found,workspace

def active_builds(root,workspace):
    found={}
    for name,data in workspace.items():
        crate=name.rsplit("/",1)[0]
        declared=data["package"].get("build")
        a.require(declared is None or type(declared) in (bool,str),"invalid Cargo build declaration")
        if declared is False:continue
        path=crate+"/"+(declared if isinstance(declared,str) else "build.rs")
        a.safe_path(path)
        p=root/path
        if isinstance(declared,str) or p.exists() or p.is_symlink():
            a.require(path in a.BUILD_ENTRIES,"unknown Cargo build script: "+path)
            found[path]=a.identity(a.read_regular(root,path)[0])
    return found

def tree_files(root,relative):
    p=root/relative
    if not p.exists() and not p.is_symlink():return set()
    a.require(p.is_dir() and not p.is_symlink() and p.resolve()==p,"aliased source directory")
    found=set();pending=[p]
    while pending:
        current=pending.pop()
        for item in current.iterdir():
            a.require(not item.is_symlink(),"symlink in dynamic source tree: "+str(item.relative_to(root)))
            if item.is_dir():
                if item.name!="__pycache__":pending.append(item)
            else:
                a.require(item.is_file(),"nonregular dynamic source entry")
                name=item.relative_to(root).as_posix()
                if not item.name.endswith(".hepta-lock"):
                    a.read_regular(root,name);found.add(name)
    return found

def retained(root,old_map):
    raw,_=a.read_regular(root,RETAINED)
    a.require(a.identity(raw)==old_map[RETAINED],"retained Node census source changed")
    m=types.ModuleType("_node_v3_retained_census");m.__file__=str(root/RETAINED)
    exec(compile(raw,m.__file__,"exec"),m.__dict__)
    scope,frame=m.retained_functions(root);m.witness_binding(root)
    return scope,m,frame

def discover(root,old_map,parent_tree):
    """Enumerate actual package roots, build scripts, physical and Git source closure.
    No discovered name is approved by discovery alone."""
    root=Path(root).absolute();scope,reader,frame=retained(root,old_map)
    packages,workspace=package_graph(root)
    builds=active_builds(root,workspace)
    names=set(workspace)|{WORKSPACE,*builds}
    tracked_expected=set()
    for name in packages:
        crate=name.rsplit("/",1)[0]
        for directory in (crate+"/src",crate+"/native"):
            names.update(tree_files(root,directory))
            tracked_expected.update(p for p in parent_tree if p.startswith(directory+"/")
                                    and not p.endswith(".hepta-lock") and "__pycache__" not in p.split("/"))
        # Build.rs can use #[path] and mod without include!; bind all root Rust
        # helpers rather than assuming a build*.rs prefix is complete.
        for p in (root/crate).glob("*.rs"):
            name=p.relative_to(root).as_posix();a.read_regular(root,name);names.add(name)
        tracked_expected.update(p for p in parent_tree if p.startswith(crate+"/")
            and p.endswith(".rs") and "/" not in p[len(crate)+1:])
    for directory in OLD_PLATFORMS:
        names.update(tree_files(root,directory))
        tracked_expected.update(p for p in parent_tree if p.startswith(directory+"/")
                                and not p.endswith(".hepta-lock") and "__pycache__" not in p.split("/"))
    # Fail closed if sparse checkout hides any actual tracked source from the census.
    hidden=tracked_expected-names-a.GENERATED
    a.require(not hidden,"missing tracked source census paths: "+str(sorted(hidden)[:20]))
    for filename in (".cargo/config",".cargo/config.toml","trillionnium/.cargo/config","trillionnium/.cargo/config.toml"):
        if (root/filename).exists() or (root/filename).is_symlink():
            a.read_regular(root,filename);names.add(filename)
    # Generated Node outputs are not code roots or source pins. Independent
    # non-Node outputs are retained as normal machine source inputs.
    names.difference_update(a.GENERATED)
    closure=scope["_rust_include_closure"](root,names,(root/p.rsplit("/",1)[0] for p in packages))
    names=set(closure)-a.GENERATED
    for name in sorted(names):a.read_regular(root,name)
    a.require(reader.read(root,reader.COMMON)==frame,"retained parser interval changed")
    return names,tuple(sorted(packages)),builds

def expected_map(old_map,review):
    result=dict(old_map)
    for name,row in review["modified"].items():
        if name in old_map:a.require(old_map[name]==row["before"],"old bound before pin differs")
        result[name]=row["after"]
    for mode in ("added","admitted"):
        for name,pin in review[mode].items():
            a.require(name not in old_map and name not in result,"already-bound source admitted twice")
            result[name]=pin
    a.require(not set(result)&a.GENERATED,"generated Node output entered source map")
    return result

def capture_candidate(root,old_map,review,scope,parent_tree,dynamic_evidence):
    root=Path(root).absolute();expected=expected_map(old_map,review)
    names,packages,builds=discover(root,old_map,parent_tree)
    a.require(list(packages)==scope["packages"],"actual package graph differs from reviewed roster")
    a.require(builds==scope["build_scripts"],"actual Cargo build entry identities differ")
    dynamic=a.verify_dynamic(root,scope,dynamic_evidence)
    machine=a.verify_machine_sources(root,scope,expected)
    a.require(set(review["admitted"])<=names|dynamic|machine,"unchanged admission is not a discovered dependency")
    actual_names=set(old_map)|set(review["modified"])|set(review["added"])|set(review["admitted"])|names|dynamic|machine
    missing=actual_names-set(expected)
    a.require(not missing,"unreviewed discovered source paths: "+str(sorted(missing)[:20]))
    a.require(actual_names==set(expected),"source union differs")
    capture={name:a.read_regular(root,name) for name in sorted(expected)}
    a.require({n:a.identity(row[0]) for n,row in capture.items()}==expected,"actual source identity differs")
    for name in review["admitted"]:
        mode,kind,blob=parent_tree.get(name,(None,None,None))
        a.require(kind=="blob" and mode in ("100644","100755") and
                  a.git_blob(capture[name][0])==blob,"admitted source is not exact prior Git byte")
    for name in review["added"]:
        a.require(name not in parent_tree,"new source already tracked at parent")
    return expected,capture
