"""Immutable actual V12 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v12 import admission as a12,baseline as b12,rebind as r12

PARENT='aad0d042dec3724c43328b0dd19a7022dfad42a1'
TREE='157ac5e43f4763f316f6f05be2e30092df1ea180'
V12_COMMIT='24e83faea5a9e1de20e1fd7b8bdae31d284ec06a'
V12_TREE='c45608b941e31f2cce87b08cc96a135898841f5d'
V12_PUBLICATION_PARENT='75f68e23b5498967f0cbe393a76d32d8a42b0009'
ADDITIVE_GIT_RECORDS={'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/README.md': ('100644', 'blob', '22f6b00d9d6464fa7586fc58692c69a29edd48d5'), 'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/artifacts.tar.xz': ('100644', 'blob', '1a55d713577f86349ff2786225f00e5163d90bb0'), 'hia/qualification/cell-integer-training-backward-historical-cross-target-20261224/observation.json': ('100644', 'blob', 'c3de4705348b575d5d1334a651d09ed4bedbe733'), 'hia/qualification/chain-v10-model-evidence-admission-owner-serde157-20261224/CONTRACT.md': ('100644', 'blob', '3973903699863c6002bf878d0a184e1341d0096c'), 'hia/qualification/chain-v10-model-evidence-admission-owner-serde157-20261224/observation.json': ('100644', 'blob', '9c8bfa6bc4998b36b6684089debb16c940638bae'), 'hia/qualification/hia-generic-public-le64-f33d8da-20261224/observation.json': ('100644', 'blob', '17517a4d7b11a403996e0a78e36dd5ad9a348ff6'), 'hia/qualification/hia-reviewed-mixed-export-cross-target-hold-20261224/observation.json': ('100644', 'blob', '9c7910e52dd9aa64f38af4f4cdc4d169f9e83c1a'), 'hia/qualification/m17-r3-stateless-fixedpoint-component-cost-dot/observation.json': ('100644', 'blob', '681583d9f728d9bb2b22978885c878a38136e766'), 'hia/qualification/node-init-successor-rebind-v12-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', 'cc7b355de23f1f0fef01886fe9ba6c790a767f7d')}
SOURCE_COUNT=3891
SOURCE_MAP_SHA='112ece597302d9e95f05616270628b5d451d91e4f07c894902fd37ee6baa6fcf'
PRIOR_ACTUAL_MODE_MAP_SHA='6f2b8d5a749f741d9ee17a5331c2e827779497767af6188e194ef0e834f9301e'
REPORT='hia/qualification/node-init-successor-rebind-v12-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v12-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v12/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (707877, '4f8716f512bdd2f02816dfbc17689bf9a3eca3999b9be052405037060ef1645e', 'fa34144f7711300b621adafca8c052701ced5228'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (734780, '8c4c7cf956d85d76cd30b7b5e75a3f02f148781a8582a195b30296bf3c43bd83', 'd2b303b30f3237f278cbf054828dd67c83a7d3cc'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (707958, 'e636688f3138605c1aad4b862a24792e8bc6a150f97ecf3dc0dfb26ab653efc8', '69fdf43aecb8d8ea37575783c0fbc37baa99d237'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (4975391, 'f77c1086646b22a7f940a48a9edb6974bdc0468fc65ff11ca01ac1344fafa34d', 'ffb99be3b43b9d5517bb4f75db0914533301177d')}
V12_RECORDS={'hia/platform/node_initialization_successor_v12/README.md': (741, '7116300d2c15c7ff2604b099e5b9ce8596c712a59d865e4d27b3e6fe3e729c0e', 'd8cb485ea29cded5423058c42426309a9604d31b'), 'hia/platform/node_initialization_successor_v12/admission.py': (15204, 'fe0b1b280344962af856627be0e36619ef9dcfda82bdae06e699bd0f37958c6b', '5e30c9d15f22a44841687a8e2713efe886d66a55'), 'hia/platform/node_initialization_successor_v12/baseline.py': (13886, '992799ddf86669fc20edce618b7e28b34f5b9c0afba6a2d990324bb6c2de712d', 'be5e5cfd7d8e64ea0a2728512b8b78ce668a1b3e'), 'hia/platform/node_initialization_successor_v12/new_roles.py': (14287, '9ece7fa656e3a39b7e84504a9290c991a6273c897acdd20141330e91f798bb55', '09814cde711e5e8394dced0d639f54f30b8c2096'), 'hia/platform/node_initialization_successor_v12/rebind.py': (14904, 'c8cb6ee758a4e1d04ffad5c70a9f7cd4f4afc87ca43e92890dfe01e7aa7cb6ee', 'ec62f03f15e60a1662f5ebc438e6be17e494259f'), 'hia/platform/node_initialization_successor_v12/retained_roles.py': (3016, '6d05dbbf9a6313935a2401fa500b6510462ae0f0d08f370dc689b34e04a72024', 'e4270d840b4893684ef9f7620c8932a97b98d4b1'), 'hia/platform/node_initialization_successor_v12/scope.json': (155687, '0ba9c260d3fefcf140202621cb3fe195bc915046109c6cea9294cf75dab77607', '62c221d830e53fdacb28834ed46b92370eb9635c'), 'hia/qualification/node-init-successor-rebind-v12-20261224-dot/report.json': (19913, '5677b21074c44a42adfbc9e9396bc6645013d73a56a6f67aac5e0aa754b70088', '0f5660ba7b1671b1636f1dab87c65888fb024f87'), 'hia/qualification/node-init-successor-rebind-v12-20261224-dot/review.json': (14736, '788a917ef1d627f0f4c810fd660379452a2e637ea626d8ca196e0e223d5c4252', '0150bffbdcfbf352de1c993ed7c3da006b33fddb'), 'hia/tests/test_node_initialization_successor_v12.py': (812, 'bd54630b3b0e9381d6a27ef8ed7e71085acdecab31c5da194eb35350a3f6061a', '8059c489622e5ecf76a66172b7a8106ccb90783d')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V13 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V12_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V12_COMMIT+'^').decode().strip()==V12_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b12.PARENT,V12_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V12_COMMIT+'^{tree}').decode().strip()==V12_TREE,'actual V12 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V12_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V12 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v12':b3.fixed(root,V12_RECORDS,tree),**b12.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v12'][REPORT][0]);scope=a.json_exact(records['v12'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v12' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b12.PARENT,'tree':b12.TREE} and report['review_sha256']==a.identity(records['v12'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v12'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==3834 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V12 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V12 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b12.PARENT,"tree":b12.TREE}
      and inert["proposed_publication_parent"]=={"commit":V12_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V12_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V12 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b12.PARENT,V12_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V12 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V12_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V12 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V12 output identities differ')
    a12.validate_review(records['v12'][SCOPE][0],report['scope_sha256'],records['v12'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V12 init manifest');directory_manifest=prior._json(d_raw,'prior V12 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V12 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V12 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V12 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V12 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V12 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V12 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r12.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r12.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V12 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V12 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
