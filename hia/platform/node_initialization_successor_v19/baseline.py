"""Immutable actual V18 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v18 import admission as a18,baseline as b18,rebind as r18

PARENT='5d530cc70033f44efb466136793ab0522a017e4a'
TREE='952951bd85e8086736362a3fce935fdd668a01e8'
V18_COMMIT='1b95a08fbf10134af7358c19409734aa052885ac'
V18_TREE='ae9ad99a1694ac5ab6294784dcdc199ae95a9535'
V18_PUBLICATION_PARENT='0a9f2ec09b2d5b43afc2a5f955fe6176bcf84078'
ADDITIVE_GIT_RECORDS={'hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/report.json': ('100644', 'blob', 'eab98dff10bedc769d5b5a208f5425a04b880e6e'), 'hia/qualification/hosted-physical-arm64-tile-requeststatus-exact-archive-content-dot/source-continuity.json': ('100644', 'blob', '1ba6f0bccbf11f025b7807d0f5bd31067e5f1b57'), 'hia/qualification/hosted-physical-arm64-v13-host-status-reconciliation-dot/report.json': ('100644', 'blob', '49bf08cc15f31dc87525acae9ca36bf0e362f12d'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', '61a8f22be6a174debefd88cecf9fee509099bab3'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-high-level-blocker-matrix.json': ('100644', 'blob', '7179b3ed6b68e1f308b781ec2a9746e70c5f2b89'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-m09-ordinary-leaf-census.json': ('100644', 'blob', 'c0ceaca411b39a311f82ce46a61c949390536515'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/parent100-ordinary-nonbenchmark-pure-leaf-census.json': ('100644', 'blob', '57d37c45b991b6a555dfcb670ab58781e6b74b60')}
SOURCE_COUNT=4333
SOURCE_MAP_SHA='3560d9383328b3eba3ba3c5d9a6584b70ad176c9ee88812690ec70e06d7b2035'
PRIOR_ACTUAL_MODE_MAP_SHA='b0d8eac232e2c0cef1362d2d5dc94e71df71143d355099649f519c56e7345e73'
REPORT='hia/qualification/node-init-successor-rebind-v18-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v18-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v18/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (788812, '1665af6207e77548907ec48f674146e27f4b33aff675d536f162168142167b15', 'c5b4eb2870ec9603da7a6075020091be60581424'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (818367, '48288420595e043c473daedc6a17b918ca026874225dd1fd75c2bd84d5322965', 'cd215768749bad9bbf28358fc94f1acb627bd977'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (788893, '84fa1cd30bd4b1f135f5eaf4123cd7a036e606a9b1d7256b4816b26ce92881af', '325fd3bcc5e6862e9dc6e2f930e9ffdb81e9e999'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (5529953, 'fffcaef8ec774bdc6794f361b14036b83d92c20b3ad751258c294c08b6bd3358', '5794becb71130c9e71a7e86f2217b4a775a68fc1')}
V18_RECORDS={'hia/platform/node_initialization_successor_v18/README.md': (602, '0758503de1014e6974f1058916f42520fa80ec5eac8fee3ad9c578b4e7598f4d', '8dae3b15b08d2979872662e2f597a9dcb5ec6bb8'), 'hia/platform/node_initialization_successor_v18/admission.py': (14565, 'feea3e02fcec4bb8bc1d047399eb59fe4855d0ac050a36bf749f64c08e318550', 'ce03f4eadbc477dbfacfef7d03c50cd0a46ff062'), 'hia/platform/node_initialization_successor_v18/baseline.py': (20350, '1b5bfa183ea14114d5411f9baab75846c6add1da22466a4849716e3d211fa92b', '110bd67af80724729a957945699ddf5b24d5da70'), 'hia/platform/node_initialization_successor_v18/new_roles.py': (10592, '09828a8c2fc35444342b6741f22550117a2134b2a13aff9f39d915a74463b4f7', 'f7171d59ad91f83ded3dd3812b83713c5e1bc03c'), 'hia/platform/node_initialization_successor_v18/rebind.py': (14175, '8839e78316bf623cd746a2f0fb9714f70258bcc6eb3613c78cfe48bfd5ff0184', 'a18865c6e576146c3ad312b4fd2cace1fa5eb8cd'), 'hia/platform/node_initialization_successor_v18/retained_roles.py': (1826, 'b6a600529becd76c84a21231c597b665e098b47a03a15310fc883d241e1c4a25', 'dd73956c7f92f8c3619a8ff2641ab4afa37eb0ca'), 'hia/platform/node_initialization_successor_v18/scope.json': (512124, '5e76d22125b13c31999d9bcd5df3d379ef6f0d25d47f93fc3865e9555c662361', '0ad725e6a542ace9445de25e914ed40cb26fc768'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/report.json': (33257, 'd0563e87d147a730a4eee4e9b335889c4a240df105a405136e45fbd71b003df8', 'd2205fd1c36b02bb8b4f13a6dbde320090920f78'), 'hia/qualification/node-init-successor-rebind-v18-20261224-dot/review.json': (16174, '9427cc9c64c72efbae416923dd28f53e2095e54f9732f3aeb407cf40da8e1240', '0297d3b708dcf3593305810303e99e49a74fcb96'), 'hia/tests/test_node_initialization_successor_v18.py': (598, 'd89a932ba10d391e560601d4c82907eb1b6ee2786c29a2d97ca79abea798ce01', '5239849d4732355fb81d334cb952eca245c551eb')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V19 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V18_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V18_COMMIT+'^').decode().strip()==V18_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b18.PARENT,V18_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V18_COMMIT+'^{tree}').decode().strip()==V18_TREE,'actual V18 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V18_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V18 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v18':b3.fixed(root,V18_RECORDS,tree),**b18.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v18'][REPORT][0]);scope=a.json_exact(records['v18'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v18' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b18.PARENT,'tree':b18.TREE} and report['review_sha256']==a.identity(records['v18'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v18'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==4258 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V18 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V18 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b18.PARENT,"tree":b18.TREE}
      and inert["proposed_publication_parent"]=={"commit":V18_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V18_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V18 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b18.PARENT,V18_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V18 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V18_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V18 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V18 output identities differ')
    a18.validate_review(records['v18'][SCOPE][0],report['scope_sha256'],records['v18'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V18 init manifest');directory_manifest=prior._json(d_raw,'prior V18 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V18 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V18 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V18 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V18 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V18 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V18 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r18.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r18.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V18 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V18 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
