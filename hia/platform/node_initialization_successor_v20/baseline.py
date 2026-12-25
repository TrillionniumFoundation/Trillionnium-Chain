"""Immutable actual V19 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v19 import admission as a19,baseline as b19,rebind as r19

PARENT='dcf115e3635672b5241d755637ea3bfc12136a3d'
TREE='4ef0e1e46b4890acf32e4bd6d6e9cc23387a3eab'
V19_COMMIT='f28425fea66cf8a5c1ea1b0b58c134ebebdeb0c9'
V19_TREE='aba78dba5358f9333cfee4bea542847096b19f15'
V19_PUBLICATION_PARENT='5d530cc70033f44efb466136793ab0522a017e4a'
ADDITIVE_GIT_RECORDS={'.github/workflows/hia-m00-market-reputation-archived-object-physical-arm64-push-v1.yml': ('100644', 'blob', '5c136e336cfe2d462f1bf5c487bfd1b124eef52e'), 'hia/qualification/hosted-m00-market-reputation-archived-object-physical-arm64-exact-archive-content-dot/report.json': ('100644', 'blob', 'f05f25c277d561f5c3eeb640cc15b965373b6090'), 'hia/qualification/hosted-m00-market-reputation-archived-object-physical-arm64-exact-archive-content-dot/source-continuity.json': ('100644', 'blob', '557717fb2fbf76020e5b7046be42cad81ea9c60b'), 'hia/qualification/market-reputation-archived-object-physical-arm64-push-dot/source-admission.json': ('100644', 'blob', '22a34af0b9a7a565888300af76a27e0c6cffeea6'), 'hia/qualification/node-init-successor-rebind-v19-20261224-dot/independent-source-freeze-observation.json': ('100644', 'blob', '32795ace8485ae823177c0a715e006fc10b750b4'), 'hia/qualification/node-init-successor-rebind-v19-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', '18e7e2ef4bbf6365baa8d2dc9adc68ede89ce402'), 'scripts/ci/hia_m00_market_reputation_archived_object_physical_arm64_push_v1.py': ('100644', 'blob', 'de6aacef1219b1313c91823f075640444550c46c'), 'scripts/ci/test_hia_m00_market_reputation_archived_object_physical_arm64_push_v1.py': ('100644', 'blob', 'e16fd10acc0bc820df74c293536a9696d7488223')}
SOURCE_COUNT=4347
SOURCE_MAP_SHA='3df321fec2fffeb5781decb32d6002e0713a7179f4e99110275f4e46e15b4efc'
PRIOR_ACTUAL_MODE_MAP_SHA='5d782ffcd41610e1a5448d88dadca3f17b047caf8c238ecd612a7cc302bcd542'
REPORT='hia/qualification/node-init-successor-rebind-v19-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v19-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v19/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (791508, '01c13a44dcdd394226e90a6b37dea541f7c141d1c1f4bf2cd7b8cdd79a3f0c02', '61cf9a43090990b1a8533f69914d68a948e5cda8'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (821147, 'ffaed698c1d3d7f6618160fa361b1518f55eb83487ba8c89bf36d21d31b0f79a', '7d4940b46650640fd582f8e2dadeea90e8dd3a96'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (791589, '38e0826c605aa208999a0d429f354b4fc746dc917f75bac36a4d9ce10348a704', '9911ec886ae627992fd2b2816361a2340cf79b7d'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (5548313, '20581eb62831a852c2f54651ba8cdc08e45b63067836368628b1a89f23f655c1', 'e3a31e1fa8f27902d6d1dcfb173c21811e59bd43')}
V19_RECORDS={'hia/platform/node_initialization_successor_v19/README.md': (554, 'a872a50b9d625a917148c934c50e6e4c42e687c0acd84636b035db842dceb139', '5812f96d4452bd45836239096d85d4bdc15c0d45'), 'hia/platform/node_initialization_successor_v19/admission.py': (10384, '9a043a83d9945b53693c5a2c95e54077b77ec002c1f22dada522fd52f71e46c9', '96b477f121f8d49df3a1c0fc18b47aca071b4e5d'), 'hia/platform/node_initialization_successor_v19/baseline.py': (12820, '4e2d0a34a6b144aef80237bffa020c2fd7a08825a38edd8b8c0228b02d024d8e', '42d0c92f3cfd126249baaf2597dcedb3291023b4'), 'hia/platform/node_initialization_successor_v19/new_roles.py': (8419, '750a26546d8eae88c3c84a41acd32931ce0d1cf1c25a91a928366e7e7fb6cc94', '40772f4b9163453d9b4ed70d75a3042f09630dbc'), 'hia/platform/node_initialization_successor_v19/rebind.py': (14175, '1cea131ecbb8af758ca4fa82524d563e4f1cc491d6f2c06df4952751bb33ed36', '1ca721ac931fa064ba24c8b2853f6fd96a116631'), 'hia/platform/node_initialization_successor_v19/retained_roles.py': (1826, 'd4445d32fc292a606a2140a7e24a6ed59dfd24a5df8166709cf55bf0e110e21e', '00f8f26ad7e863c8d004970ff01e9ab08427dd40'), 'hia/platform/node_initialization_successor_v19/scope.json': (468627, '29c61e151e40562ed17157a918941c95f705a81494d762f6a755ccb5bb797446', '09f4b6c2fe8f8febd28bb51063432e0945b7f038'), 'hia/qualification/node-init-successor-rebind-v19-20261224-dot/report.json': (21370, '8c26fd21406628cd511aacbdf188830f88c011685309effb165879fa1b063b34', '84c4eadd508f8b84ad7b65557741ff507c25b440'), 'hia/qualification/node-init-successor-rebind-v19-20261224-dot/review.json': (4077, 'e05851310a4efbdf72b65c5271c8ac164abdab9f24abdb1771064904209e160a', 'e4f2fbb3e2fdce4e6b86b3bf86786566a7744a4b'), 'hia/tests/test_node_initialization_successor_v19.py': (607, '0f20ec9e4e86543048244ddd1b418228986d8544e905c44888a7054e241f25d3', '672dd0a89d700099a2e2e2f350a5448f70958894')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V20 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V19_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V19_COMMIT+'^').decode().strip()==V19_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b19.PARENT,V19_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V19_COMMIT+'^{tree}').decode().strip()==V19_TREE,'actual V19 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V19_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V19 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v19':b3.fixed(root,V19_RECORDS,tree),**b19.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v19'][REPORT][0]);scope=a.json_exact(records['v19'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v19' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b19.PARENT,'tree':b19.TREE} and report['review_sha256']==a.identity(records['v19'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v19'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==4333 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V19 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V19 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b19.PARENT,"tree":b19.TREE}
      and inert["proposed_publication_parent"]=={"commit":V19_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V19_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V19 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b19.PARENT,V19_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V19 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V19_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V19 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V19 output identities differ')
    a19.validate_review(records['v19'][SCOPE][0],report['scope_sha256'],records['v19'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V19 init manifest');directory_manifest=prior._json(d_raw,'prior V19 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V19 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V19 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V19 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V19 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V19 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V19 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r19.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r19.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V19 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V19 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
