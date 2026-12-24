"""Exact immutable 231b Git parent and predecessor v3 machine/source proof."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3,rebind as r3

PARENT='231b894dd400b9af36d91995f0051f07fb228567'
TREE='2bf0c9ab2ecbacea0f580aeea3147a594759c88c'
SOURCE_COUNT=2815
SOURCE_MAP_SHA='b4746a911f9d0a674a5755788eebc01414d70a0a635b850f821fb83b6325905f'
PRIOR_ACTUAL_MODE_MAP_SHA='8b5873ca5b3c45ee2f17e2bf5dfaab9d2dbf7efa33705573102229692d1c634c'
REPORT='hia/qualification/node-init-successor-rebind-v3-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v3-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v3/scope.json'
# Exact actual Git parent source/record identities; not mutable external input.
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (514881, '60619cc75e3f3696ec24746ca9107262dd7a5b914260e214b2228093cd462726', '298299ae359109a17cb60743ed33d27e2952dd11'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (535389, '316d1cb7ac03f986f0d676df035c0d48df3b61e570bd72ed649491618e28993d', '0bf8c3140c2eba5b510cdd33c8955edadb057d53'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (514962, '507c63ccf2e591fdb60425237961a7f50451c8115bd8b00707d6d7e5e2679d4c', '1a126ef87758c7943c055d72bbc59759d10fe1f6'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (3651320, 'ad141c0279af3dc9311be44e560bf06ae8a1c89c5df5b593378f74ebd5f74276', '581e302bf50e3f2ac149935652533c240d14854f')}
V3_RECORDS={'hia/platform/node_initialization_successor_v3/README.md': (4106, '55722dabfceced84d4e285f90bafb2ca047b6f2763000a8c3e558bd251ed82c8', 'f5b86838f5a133048ddc9f853c86400d6b2d67d8'), 'hia/platform/node_initialization_successor_v3/admission.py': (34485, '47c8f6b64a0ee42d6c3830bb73ac34b4b13e07efe14d35877976fb9a2fac7766', 'a6e1981b15fe0f5942ec6d70377ee253942b7194'), 'hia/platform/node_initialization_successor_v3/baseline.py': (7898, '6dd637ded8776716eb2d2242b441c12fa02557c84524cbf3ab4bf177dc6e9123', '9149fc965e4c2d6e597c70b6a8a737150ec1d708'), 'hia/platform/node_initialization_successor_v3/rebind.py': (11201, '452547268bd825b526c885c5e8bcf4ff86cc3d05f02caf469417c16dd771dc9d', '2dde4c90f805b6bb49f52748df00fec62aca84f1'), 'hia/platform/node_initialization_successor_v3/scope.json': (83442, 'fafa86326bc1ccb6c8f8e48132ac2a63514cbb646045d4a28167890103f9ef93', 'c490fa00a7cfbdd0b520c9d25adb84869bf05389'), 'hia/platform/node_initialization_successor_v3/source_census.py': (10167, 'e82723382c9624917d9ad0f9ea6c7e884943247879c1df1b00160a73b4606861', '1aee45a16b3006fa1cdb75641d9e54838bfbb989'), 'hia/qualification/node-init-successor-rebind-v3-20261224-dot/report.json': (33670, 'f5ed88bd5d44e1339a96eb1afbdf7a0d0dedb91fb423c82cc8a308fb18b7a469', '446143de022f47ff65428bb71d65ace3c7ed3338'), 'hia/qualification/node-init-successor-rebind-v3-20261224-dot/review.json': (68960, '7b46d8d70a195c822a7cd272e4ea1a77f1248f98eab16f5a04ad2704247676be', '1a3ca60209b31a83fedf717754b8cc088d8ddc14'), 'hia/tests/test_node_initialization_successor_v3.py': (15992, 'ea839ed0194c5f215f232d163ec87830698484ee488f959875ecb3a3223a3463', '949285daf1dd05840c00573265a1e1d2aed58f16')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and
              v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual v4 predecessor differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git predecessor');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v3':b3.fixed(root,V3_RECORDS,tree),'v2':b3.fixed(root,b3.V2_ARCHIVE,tree),'v1':v2.archival_v1(root)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v3'][REPORT][0]);review=a.json_exact(records['v3'][REVIEW][0]);scope=a.json_exact(records['v3'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v3' and report['status']=='INSTALLED_NOT_EXECUTED'
        and report['actual_parent']=={'commit':b3.PARENT,'tree':b3.TREE}
        and report['review_sha256']==a.identity(records['v3'][REVIEW][0])['sha256']
        and report['scope_sha256']==a.identity(records['v3'][SCOPE][0])['sha256']
        and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA
        and report['prior_source_count']==2506 and report['actual_source_count']==SOURCE_COUNT
        and report['machine_archives_identical'] is True and report['both_actual_bindings_equal'] is True
        and report['actual_installed_readback_verified'] is True,'prior v3 exact observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed',
        'whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources')),
        'prior v3 static record overclaims')
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior v3 output identities differ')
    a.validate_review(records['v3'][SCOPE][0],report['scope_sha256'],records['v3'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior init manifest');directory_manifest=prior._json(d_raw,'prior directory manifest')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and
        hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA,
        'prior v3 exact source map differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior v3 physical source bytes differ')
    for n,row in cap.items():v2.git_source(tree,n,row)
    _,historical,elf,directory=prior._modules(root)
    historical.validate_static_manifest(init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior v3 initialization machine objects differ')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior v3 directory machine objects differ')
    expected_init=historical.render_binding(init_raw,sources).replace(
        b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r3.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(
        b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r3.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],
        'prior v3 regenerated bindings differ')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,
        'prior v3 source/proof interval changed')
    return {'sources':sources,'source_modes':{n:stat.S_IMODE(v[1][2]) for n,v in cap.items()},'capture':cap,
        'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
