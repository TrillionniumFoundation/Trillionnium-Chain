"""Immutable actual V14 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v14 import admission as a14,baseline as b14,rebind as r14

PARENT='dfd8865efda5812b4cb7e1f2bdc9f65bb0176a49'
TREE='696316831b0342d46699c7cf6b09d834fb1fca54'
V14_COMMIT='1586a820728ddeacc5af3e741130c4a64e7a9593'
V14_TREE='d638a87e4a6e3d317a65dc6e50788e8d9c3068ef'
V14_PUBLICATION_PARENT='a26dbe90ba1bf66981ee55ab2b64eaa07cb587c2'
ADDITIVE_GIT_RECORDS={'hia/qualification/experimental-typed-le64-matched-x64-v1/README.md': ('100644', 'blob', 'b64bb3cef85f373bb2bbdb1e1b67608b524664e2'), 'hia/qualification/experimental-typed-le64-matched-x64-v1/benchmark_matched.py': ('100644', 'blob', '62e0929f6db943f56b7795bd47307d044761f146'), 'hia/qualification/experimental-typed-le64-matched-x64-v1/matched_fixture.c': ('100644', 'blob', '6725e71932b588b0dabb6742dd10fd903d8902b8'), 'hia/qualification/experimental-typed-le64-matched-x64-v1/matched_rust.rs': ('100644', 'blob', 'fbf8eeb51b5611b63e3bbc13a7f913cb3459cdb1'), 'hia/qualification/experimental-typed-le64-matched-x64-v1/observation.json': ('100644', 'blob', 'd50d91c209abc3a53a202bf6e0798187993185c2'), 'hia/qualification/experimental-typed-le64-matched-x64-v1/paired-ratio-clarification.json': ('100644', 'blob', '8a5b78e1b0c216b1e6add49aa578cc4888aaafdd'), 'hia/qualification/growth-mandatory-capacity-development-status-current-v1-20261224/observation.json': ('100644', 'blob', 'faf16509fcb5e38852d85b7245d90add845a145d'), 'hia/qualification/m05-lane-qos-current-identity-census-20261224/observation.json': ('100644', 'blob', '5c4ef6e071a428ef6b828cec0faa7c20b1e4e2c9'), 'hia/qualification/m12-node-development-payment-report-facade-current-v14-20261224/observation.json': ('100644', 'blob', 'be3b41dcff7dc840f11c59f42b3da7de2ff38975'), 'hia/qualification/m17-report-balanced-dispatch-r5-diagnostic-hold-dot/observation.json': ('100644', 'blob', 'be0e9675ee381b3a71d4978b5c3a387e0860712c'), 'hia/qualification/m17-report-balanced-dispatch-r5-diagnostic-hold-dot/source-candidate.patch': ('100644', 'blob', '8e876a185adb942715c5f617cbf81c9c95cc1f4a'), 'hia/qualification/node-init-successor-rebind-v14-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', '62a80d4977e0b05a67ed5a0043781487aec6f7e9')}
SOURCE_COUNT=4089
SOURCE_MAP_SHA='8d5446c9f1a3963ef5c5c30d7ce81a1f645df5eedf7f75f336568cae6656e5d3'
PRIOR_ACTUAL_MODE_MAP_SHA='cc4a5545e48dc35d20be546511f03695f33c3278ef3bba063046d03b95ed24a1'
REPORT='hia/qualification/node-init-successor-rebind-v14-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v14-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v14/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (742065, '0fb87ad30f4d76ec31fd514b09090c2f10bed0bdff556e552a84f3491c80dd84', '3f03b6fa7af72bb734482c194b70c3b8d6262361'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (770156, 'cec2d544717dcb8a43c3174c70727f183b07cb5fcfc3f9bb867d0b10ca6d6d65', 'd3539c5cf32954387287debfbbdaab7c9280ed6d'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (742146, 'bca6dfd5cf823255629974a0da9d98c4b2c302dc19aad5903b47cfb1307e01f7', 'b07b4607a9377600db8accddb4ba6bf586793782'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (5211407, '4ade60397072aafb120b9146ace90eb4f27ff8684dfeb7d8184e63fdd7569f3c', 'c80e28f7fd0b50c9cab7cfc82de44d71078116c4')}
V14_RECORDS={'hia/platform/node_initialization_successor_v14/README.md': (625, '945501c89f33b4e514d837b93b0a1f87add1ef64387037b4f9e1e0145f46ae82', 'f6bc54c77601e17f950f2756336f4380270cda3e'), 'hia/platform/node_initialization_successor_v14/admission.py': (16217, '5d67d6f846bd491d6efe93120957bd2a8c83438949d89335a0f92e85441b370e', '9ec75fd6017bd432d87dd1ce94bbb103c1951bd9'), 'hia/platform/node_initialization_successor_v14/baseline.py': (14836, '3eb17dae16f72b7f15f1fa577ae26718713f376f8878c25f0e14b7cab9f98f79', '4c2d83acfad3c7530348fda18444c9976868578d'), 'hia/platform/node_initialization_successor_v14/new_roles.py': (16585, 'be26587f7cad980f37bbe4c499b5c2fc87d7cf0100494951fe198b7739f82d3c', '153dbf46d3a6eafb7146338d2cae2cfaf5239699'), 'hia/platform/node_initialization_successor_v14/rebind.py': (14911, 'bc167c7e115456fb8f1e2888a020381e9b7a32e3a4e76a0f7bea4ebd09d55b14', '40db846514ae223a6ba61baac0dcc33c3d51dbff'), 'hia/platform/node_initialization_successor_v14/retained_roles.py': (2188, 'e94b857127b7258751c8bbc5d0631740c6c68804ebf3b45b39acbeae81ecdd3a', '33a4452c950fffe74a65dc10dbeb9e1b58a49173'), 'hia/platform/node_initialization_successor_v14/scope.json': (542825, 'e37277bab8b4b81375d37a5de39d831e9895f9ba8f4f25aca94b32c005e44427', '686a2743221155bd92e0d63430d80fb3c39fb03a'), 'hia/qualification/node-init-successor-rebind-v14-20261224-dot/report.json': (24361, '5ae71cd43a73f6d629ab4ad8d1285a0195ce75488234893dce23bf6ac3d69b07', '8228c9c4cb984544c14c461b371a460cf1ee06a2'), 'hia/qualification/node-init-successor-rebind-v14-20261224-dot/review.json': (15792, '9550aa54fa4b5fcd405975b3e2eae8f53317f5eb980961da89c9e9b2fcdb2907', '15b4a778da0180be7aad3cc03d76dc4d9f638a6b'), 'hia/tests/test_node_initialization_successor_v14.py': (776, 'b70d03f8429fc0276e9b2803cf6de180e8f79f0acec72e249c9939eaa61773d3', '6181ff7750e985bc793aa0b7b496b7c241d735ab')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V15 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V14_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V14_COMMIT+'^').decode().strip()==V14_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b14.PARENT,V14_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V14_COMMIT+'^{tree}').decode().strip()==V14_TREE,'actual V14 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V14_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V14 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v14':b3.fixed(root,V14_RECORDS,tree),**b14.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v14'][REPORT][0]);scope=a.json_exact(records['v14'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v14' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b14.PARENT,'tree':b14.TREE} and report['review_sha256']==a.identity(records['v14'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v14'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==4019 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V14 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V14 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b14.PARENT,"tree":b14.TREE}
      and inert["proposed_publication_parent"]=={"commit":V14_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V14_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V14 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b14.PARENT,V14_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V14 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V14_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V14 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V14 output identities differ')
    a14.validate_review(records['v14'][SCOPE][0],report['scope_sha256'],records['v14'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V14 init manifest');directory_manifest=prior._json(d_raw,'prior V14 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V14 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V14 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V14 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V14 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V14 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V14 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r14.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r14.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V14 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V14 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
