"""Exact 0d688 actual Git predecessor, preserving v1 and v2 publications."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v1 import rebind as v1
from hia.platform.node_initialization_successor_v2 import rebind as v2
from . import admission as a
PARENT='0d688de9eac96a1a43cc4fa487612199d4ce5d45'
TREE='2166c0caddd901d579d204031c1d0f50818bf45d'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (3279833, '25f8a751b15fdf01c1f6ac73f9a5443d492b571ee5d641652ce3ac917f6a7997', '809c37eb45a45f3ce0c3389a0f7a717a8b20be97'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (460996, '9820219b743616992251034db8d2c7c23e44ce159e6e05e2ddab69b4e6c35772', 'cbd2d268acd673f8d348aa26cb1e9bb986296f48'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (479588, '7dd852afabd50fdfc7536774655533753dea0d4feea440304ef825727ddbd47e', 'dfd4e0f12697ac146971e6afb5c7b362746e5488'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (460915, '782d3b300b03cf7a1eb28704e2d5e15f8ee367c0ec4f09f8a680e88f571e0055', '7b0cb5217bdf4666d8ad6ddb85f39bab66f10035')}
V2_ARCHIVE={'hia/qualification/node-init-successor-rebind-v2-20261224-dot/report.json': (18925, '1677cc7b6b56608fbd1e6b9729f1afede68ad358d1e32b2c6853d6210849a2b8', 'e801bd998b45fb4bbc605f3caaf7c433e184f87a'), 'hia/qualification/node-init-successor-rebind-v2-20261224-dot/review.json': (5560, '81b64993f0c3570fb2d9dcdd0194663dcd835874e8e2e34d12faf8d9c690f6a0', 'dd72deee79a9c2fc4b6e25645866b084f168b4e9'), 'hia/platform/node_initialization_successor_v2/rebind.py': (24951, 'f5d7c5a9833b69d73628b38f398d6b238cec9bd37f95f472fba815fdf0ee81d8', '3b60f13d641783faa215e83fb08d60fa20e952e9'), 'hia/platform/node_initialization_successor_v2/README.md': (2092, '28e2dbb55eb6eba9c8a9930146da821338216a05f99491f663ce2209cc1f38df', 'f209223d386c886d1ec9da74931fd652fd94710c'), 'hia/tests/test_node_initialization_successor_v2.py': (5102, 'dde52d02b19ff8f22e095bdf47c5dd0e2982724e80c48c2a6f1fe5536e6594ea', '78cddb63e7f901092b3646788f0aa6de024a291d')}
REPORT="hia/qualification/node-init-successor-rebind-v2-20261224-dot/report.json"
REVIEW="hia/qualification/node-init-successor-rebind-v2-20261224-dot/review.json"
SOURCE_COUNT=2506
SOURCE_MAP_SHA="90620f83ef573590d607ab7b42e391942875d496442791d6af9e30bbcd5f6037"

def parent(root):
    a.require(v2.git(root,"rev-parse","--verify","HEAD").decode().strip()==PARENT
        and v2.git(root,"rev-parse","HEAD^{tree}").decode().strip()==TREE,"actual v3 predecessor differs")
    return {"commit":PARENT,"tree":TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,"ls-tree","-r","-z",PARENT).split(b"\0"):
        if row:
            h,p=row.split(b"\t",1);name=p.decode();a.require(name not in result,"ambiguous Git predecessor")
            result[name]=tuple(h.decode().split())
    return result

def fixed(root,identities,tree):
    capture=prior._capture(root,identities)
    for name,(size,sha,blob) in identities.items():
        raw,frame=capture[name]
        a.require(a.identity(raw)=={"bytes":size,"sha256":sha} and a.git_blob(raw)==blob,
                  "fixed historical bytes differ: "+name)
        v2.git_source(tree,name,capture[name])
    return capture

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=fixed(root,BASE,tree);archive=fixed(root,V2_ARCHIVE,tree)
    legacy=v2.archival_v1(root)
    report=prior._json(archive[REPORT][0],"v2 report")
    review=prior._json(archive[REVIEW][0],"v2 review")
    a.require(report["schema"]=="trnm.node-initialization.successor-rebind-observation.v2"
           and report["status"]=="INSTALLED_NOT_EXECUTED"
           and report["actual_parent"]=={"commit":v2.PARENT,"tree":v2.TREE}
           and review["schema"]==v2.REVIEW_SCHEMA and review["base_commit"]==v2.PARENT
           and report["reviewed_delta"]==review and report["review_sha256"]==a.identity(archive[REVIEW][0])["sha256"]
           and report["prior_source_count"]==2485 and report["actual_source_count"]==SOURCE_COUNT
           and report["machine_archives_identical"] is True and report["both_actual_bindings_equal"] is True
           and report["actual_installed_readback_verified"] is True,"prior v2 record differs")
    a.require(all(report[k] is False for k in ("node_executed","cargo_executed","native_entry_executed",
        "whole_node_qualified","production_activation","retirement_accepted","whole_chain_native",
        "historical_bytes_are_compilation_sources")),"prior static v2 record overclaims")
    a.require(report["publication"]=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},
              "prior output identities differ")
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];dir_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,"prior init manifest");directory_manifest=prior._json(dir_raw,"prior directory manifest")
    source_map=prior._source_map(directory_manifest["sources"])
    map_sha=hashlib.sha256(json.dumps(source_map,sort_keys=True,separators=(",",":")).encode()).hexdigest()
    a.require(len(source_map)==SOURCE_COUNT and init["caller_sources"]==source_map and map_sha==SOURCE_MAP_SHA==report["candidate_source_map_sha256"],
              "prior v2 exact source map differs")
    names=tuple(sorted(source_map));cap=prior._capture(root,names)
    a.require({n:a.identity(row[0]) for n,row in cap.items()}==source_map,"prior v2 source bytes differ")
    for name,row in cap.items():v2.git_source(tree,name,row)
    _,historical,elf,directory=prior._modules(root)
    historical.validate_static_manifest(init,source_map,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,members=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==members and len(members)==9,"prior Node initialization machine archive differs")
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report["archive"]=={"initialization":a.identity(ar),"directory":a.identity(da)},"prior Node machine archive differs")
    expected_init=historical.render_binding(init_raw,source_map).replace(
        b"// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.",
        ("// Generated by "+v2.SELF+".").encode(),1)
    expected_dir=prior.render_directory_binding(dir_raw,source_map,directory).replace(
        b"// Generated by hia/platform/node_initialization_current_v1/install_publication.py.",
        ("// Generated by "+v2.SELF+".").encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and
        expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],"prior v2 Rust binding differs")
    a.require(prior._capture(root,names)==cap and fixed(root,V2_ARCHIVE,tree)==archive
                 and fixed(root,BASE,tree)==previous and v2.archival_v1(root)==legacy,"prior source/proof interval changed")
    return {"sources":source_map,"source_modes":{n:stat.S_IMODE(row[1][2]) for n,row in cap.items()},
        "capture":cap,"tree":tree,"v2_records":archive,"v1_records":legacy,"outputs":previous}
