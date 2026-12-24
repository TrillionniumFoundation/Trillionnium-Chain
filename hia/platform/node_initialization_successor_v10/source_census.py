"""V10 exact additional M17 bench build-entry source census.
The retained V3 discovery helpers are immutable. Only three explicitly
reviewed new build entries are admitted; all source closure controls remain.
"""
from __future__ import annotations
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a,source_census as prior
from hia.platform.node_initialization_successor_v3.source_census import (
    retained,package_graph,tree_files,WORKSPACE,OLD_PLATFORMS
)
BRIDGE_MANIFEST='trillionnium/crates/trnm-pq-public-verify-bridge/Cargo.toml'
BRIDGE_BUILD='trillionnium/crates/trnm-pq-public-verify-bridge/build.rs'
BENCH_BUILD="trillionnium/crates/trnm-bench/build.rs"
NEW_BUILD_ENTRIES=frozenset((BRIDGE_BUILD,"trillionnium/crates/trnm-types/build.rs","trillionnium/crates/trnm-mempool/build.rs",BENCH_BUILD))
BUILD_ENTRIES=frozenset(a.BUILD_ENTRIES)|NEW_BUILD_ENTRIES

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
            a.require(path in BUILD_ENTRIES,"unknown Cargo build script: "+path)
            found[path]=a.identity(a.read_regular(root,path)[0])
    a.require(NEW_BUILD_ENTRIES<=set(found),"exact four reviewed M00/M05/public verifier bridge/M17 build entries absent")
    return found

def discover(root,old_map,parent_tree):
    """Enumerate actual package roots, build scripts, physical and Git source closure.
    No discovered name is approved by discovery alone."""
    root=Path(root).absolute();scope,reader,frame=retained(root,old_map)
    packages,workspace=package_graph(root)
    a.require(BRIDGE_MANIFEST in workspace and BRIDGE_MANIFEST in packages,"new exact bridge package not present in actual workspace/local dependency graph")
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

expected_map=prior.expected_map
