"""Immutable actual V13 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v13 import admission as a13,baseline as b13,rebind as r13

PARENT='46aa5dd51919a19669b0761db13c13f46d0df7ca'
TREE='d95ee294e6ad6efa2ecb9ae419fa622b8d389cfd'
V13_COMMIT='31dc61364dcbf3e3be37467e4e0b9f43f72e21f9'
V13_TREE='c2a658fde94263ba4b4362885e87d8a7949f6b75'
V13_PUBLICATION_PARENT='acf87ec625e236f697be2aeeeefc10ade9fc9148'
ADDITIVE_GIT_RECORDS={'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/README.md': ('100644', 'blob', '68ca845359608992d37bfbbb4ad723717e305ca8'), 'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/artifacts.tar.xz': ('100644', 'blob', 'f24cf9e4ec9c7563a2599d22860ae7d30bd220ad'), 'hia/qualification/chain-m00-request-status-experimental-mixed-cross-target-20261224/observation.json': ('100644', 'blob', 'bd8be79e05a89da5c46ec2440bb0ffebdac58b56'), 'hia/qualification/chain-v10-m06-named-model-readback-serde157-20261224/CONTRACT.md': ('100644', 'blob', '0bb137ee21ee8c373ca163e923f435520d409f63'), 'hia/qualification/chain-v10-m06-named-model-readback-serde157-20261224/observation.json': ('100644', 'blob', 'a3a6d504592f212b282cc725a4b2a8df45796c48'), 'hia/qualification/chain-v10-m06-named-model-readback-serde157-20261224/sealed-hold.json': ('100644', 'blob', 'a73e88f7b56c8d10d16446e7f86097411e5e1b1a'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/README.md': ('100644', 'blob', '0e848477a4f60099df4ec77342c005e8e73d55fe'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/artifacts.tar.xz': ('100644', 'blob', 'da00c4515783cba1a10ad794321044f4060f7e78'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/observation.json': ('100644', 'blob', '6881be0eafb80bf262ab7295664583cc6c7b8aca'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/fixture.rs': ('100644', 'blob', 'd1d2cd4ec01c05b36c504001001ac0f11af2d208'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/generic.hepta': ('100644', 'blob', 'cc0d9b7bb2015112b5be47f0b5e8945226b7fe6b'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/hia_program_llvm_mixed_probe.py': ('100644', 'blob', 'c62c7023b9c72e926e49e6cef35b71371abe798e'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/oracle.rs': ('100644', 'blob', '10cfc3e4ba34287e3d373f12db2d608204dea4c2'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/replay.rs': ('100644', 'blob', 'e5b3c6da65b41a3df64a3cdc1faa2c5bdedabfc8'), 'hia/qualification/experimental-generic-single-result-mixed-abi-20261224/source/test_mixed_probe.py': ('100644', 'blob', '5a9c3a4b0f0ab93721cbb25bba550a297af9a6fa'), 'hia/qualification/hia-generic-public-le64-f33d8da-20261224/future-typed-le64-capability-blocker.json': ('100644', 'blob', '8998e39c8572f1c4e46e5a9d51715da771b13971'), 'hia/qualification/m12-node-development-payment-report-facade-current-v1-20261224/observation.json': ('100644', 'blob', 'dba62faec28676ab2d784d874d783dc5c5e046d5'), 'hia/qualification/node-init-successor-rebind-v13-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', 'ff7934ead76978d63af16590c9056bebe55d4a34'), 'hia/qualification/node-v12-original-host-prerequisite-current-ci-metadata-dot/report.json': ('100644', 'blob', 'af216f686bb6545707b613a2f985953e97d50025'), 'hia/qualification/node-v13-official-host-required-baseline-dispatch-dot/report.json': ('100644', 'blob', 'a3540d5105b507c836539cd72a3a22a2678a915a')}
SOURCE_COUNT=4019
SOURCE_MAP_SHA='01814c0c6a3a44b13e0232d7a1a0eb253a09180e6fbc0a328859afbcf575475d'
PRIOR_ACTUAL_MODE_MAP_SHA='6ee39761efbc6fea8c8ab4b29e889e0d92700aefa54c7bd91b2f4f16de67a733'
REPORT='hia/qualification/node-init-successor-rebind-v13-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v13-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v13/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (729577, '3c828e26e90871e9e77abae5c4a8e6afb889b3405bcc1a5f912ff3e54bcf76a6', '195dc19ff3aa5e513ebf2b3d9f69942fe3603e0c'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (757248, 'dc4366a541d3f42726a203ac03fcdfb3da1581790e5d89b244697a25392a35bd', 'fa3b3e8302053bd251dec9e9c8c2bf104855e24c'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (729658, '59b814bc71d2f0996ffebf7599fe783047a5a551f0a8e4cc24dbb99c85000943', '429979f1a4eec023886febf2c871751f928327d3'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (5125559, '38a2b38810d07c1b3f8d69f2a84341f9e266de2552d108cad9e9ce6e18262a34', '565df651a0891f0734f82fd1db51c3ad992cd5fa')}
V13_RECORDS={'hia/platform/node_initialization_successor_v13/README.md': (639, 'f4860cbca55e002aeadc21d718e8989f25d4d74feb595b2aba7c200be943998a', '8da5561d07ff0f9c5b51cd0851b9a6ef4cfd7011'), 'hia/platform/node_initialization_successor_v13/admission.py': (16837, '7dcc07f04e213d3897ec372fec7b89501e9afc7be631b5a95432bba8e9af04f4', '5c75e187f5ae83d0933b426140db232a22e96b45'), 'hia/platform/node_initialization_successor_v13/baseline.py': (13060, '8fbbb6d83bf989709f3eb2cbed9a04069ed52785791852deb0c1c9d96f688e26', '03d2a6adea2ded79e28423d885d658ce3d0e4016'), 'hia/platform/node_initialization_successor_v13/new_roles.py': (8780, '6c06f3e018cf629436cb7af5c29f01034ffea2773db23c66f982353ba9a4f863', '68f641826d983015eaea72ed7e7d878e48f4fd47'), 'hia/platform/node_initialization_successor_v13/rebind.py': (14573, '6eb7522c94a54760d89a5021f278b697fbd722b72b52596881b74abfa8a8e8cb', '95e9b5d3144485a7cec1ebd53e9dacb57eb5d431'), 'hia/platform/node_initialization_successor_v13/retained_roles.py': (1826, 'a3ca5f08aaa3ca066482d576a42ebba9648a80a6352b637fdef4ecb23d701ce8', '162c84a85833a314cea94dca8ec9eb16f5ce7f1d'), 'hia/platform/node_initialization_successor_v13/scope.json': (180931, '4910fc54c331eee012c7dd069c11c3e4ca55e46b08c0aa0f80c6da9a55d99a85', '094e141b61ee6714390a5e53b24f84df0096e748'), 'hia/qualification/node-init-successor-rebind-v13-20261224-dot/report.json': (20578, '0c0b4b6422211330c2bf90c2c6fe09eff279d10d68b7e92c83d33d7df893a7ac', '3b5331ca722f1dd0a0b5cba127414abb83ab5fc3'), 'hia/qualification/node-init-successor-rebind-v13-20261224-dot/review.json': (23765, '5c4797a4b8e5ebf2aeba5614eca5f3eaa5931e048bbfb7a8e8d920b09955b5fe', '1118bafa24ce0f52627f368a1800b4fc4e74ba92'), 'hia/tests/test_node_initialization_successor_v13.py': (692, '6c9371c94f32efd6ee2d2a3ae225aeac1605707711659d8bbd01e8e41897587c', '9d444fb8e1497354375ebfcc6566c15fff287e68')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V14 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V13_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V13_COMMIT+'^').decode().strip()==V13_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b13.PARENT,V13_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V13_COMMIT+'^{tree}').decode().strip()==V13_TREE,'actual V13 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V13_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V13 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v13':b3.fixed(root,V13_RECORDS,tree),**b13.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v13'][REPORT][0]);scope=a.json_exact(records['v13'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v13' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b13.PARENT,'tree':b13.TREE} and report['review_sha256']==a.identity(records['v13'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v13'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==3891 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V13 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V13 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b13.PARENT,"tree":b13.TREE}
      and inert["proposed_publication_parent"]=={"commit":V13_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V13_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V13 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b13.PARENT,V13_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V13 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V13_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V13 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V13 output identities differ')
    a13.validate_review(records['v13'][SCOPE][0],report['scope_sha256'],records['v13'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V13 init manifest');directory_manifest=prior._json(d_raw,'prior V13 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V13 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V13 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V13 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V13 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V13 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V13 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r13.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r13.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V13 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V13 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
