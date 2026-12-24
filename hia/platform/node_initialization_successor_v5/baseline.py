"""Exact pushed IX predecessor and immutable V4 machine/source proof."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v4 import admission as a4,baseline as b4,rebind as r4

PARENT='a148b0c21cc5433bcb06a5e684516be0747b0261'
TREE='55391edd990502b88705d61077e90422e8ec5b9a'
SOURCE_COUNT=2863
SOURCE_MAP_SHA='2f38210675e09efbac644df173d1367e5139a3d81d44c0149286aa09a5c52332'
PRIOR_ACTUAL_MODE_MAP_SHA='741ca69a2acad43dc894ab7e386e868b6180c07f52a19d5cfa97aebc011634bd'
REPORT='hia/qualification/node-init-successor-rebind-v4-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v4-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v4/scope.json'
# Exact actual Git parent source/record identities; not mutable external input.
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (523326, 'c2830d5658b05f15f43d308806562cf67252fe51c54bfcd4bfba05fb2b333c5d', '92410523620fe70a998fc18589c595ff19831eda'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (544121, 'fc0d173e90316c0c9e494ac37e5f97f2b4bf46513a0660edfd5e4b283f176f2b', 'cb7afda99f9201d81075afb3d18f98cf6d04ca37'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (523407, '0e765f41e1a2ac93800fcb0dbfe5688641865534f2d06f8679ba847bc391cb4e', '1ced76f03f7c16d2b39a8127713ca4fd805bcb39'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (3709451, '5a50b0c5927f2f9d06ecbed95998f0fe0e2ce79c23b42e5be6763c57c981b8cc', '1defd90506580ea64e263199ab82c87e1a91edef')}
V4_RECORDS={'hia/platform/node_initialization_successor_v4/README.md': (2967, '894d78a15a56200dee28946acb3332f5c6b068188b9a43ca97be421035522330', 'cd209bf94fb01a24f54d6e4bf5d97fa2ab66cc69'), 'hia/platform/node_initialization_successor_v4/admission.py': (22647, '2447baf51d048e365809b94f902d636401742cb3cc8f232e05c3260394bfc095', '0f70658bbbc0c33d011fb486f7081c2f51df45f5'), 'hia/platform/node_initialization_successor_v4/baseline.py': (8672, 'c8725a02a28c4ba78d4c13c1e2d27278f9303ea6a07c688a8e4538a633722727', 'cce489561a209c81a3d7720fac5705424a7b0f9b'), 'hia/platform/node_initialization_successor_v4/rebind.py': (12268, 'aa1e16ab32ecc87940fccc6736227a470c29a139cea98098b91c96d7fc1766b1', '1699d0c9bbb0357734a80420d4127f522817c3bf'), 'hia/platform/node_initialization_successor_v4/scope.json': (14341, '1d128ef6a10dc926259b38e9a5211b236145bb64d9db6f24ffe4e9ae210e68f5', '97cfa23518714338309924ab2a1691850f5f89c9'), 'hia/qualification/node-init-successor-rebind-v4-20261224-dot/report.json': (25643, '0ec4a431f592c5203f1bf16bfd9acfc189f8cf5f46cc0c91cc4917700ea701ce', '65dbd535d59070e341745c71bc592d5b95032e09'), 'hia/qualification/node-init-successor-rebind-v4-20261224-dot/review.json': (12720, '700de31055b9171307d5f5136c9e58e5ca712b6f8c262f4bbb0b729c36f6d5ef', '51abf54019ca4e639d1adc1c83637c377aa77182'), 'hia/tests/test_node_initialization_successor_v4.py': (7198, '2a6438723c661d412e95fd32688ec70d37f5e295204b0d2667785aeed073a296', 'a5ad9e80838271574b89130b826e0425c209e6e6')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and
              v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual v5 predecessor differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git predecessor');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v4':b3.fixed(root,V4_RECORDS,tree),**b4.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v4'][REPORT][0]);review=a.json_exact(records['v4'][REVIEW][0]);scope=a.json_exact(records['v4'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v4' and report['status']=='INSTALLED_NOT_EXECUTED'
        and report['actual_parent']=={'commit':b4.PARENT,'tree':b4.TREE}
        and report['review_sha256']==a.identity(records['v4'][REVIEW][0])['sha256']
        and report['scope_sha256']==a.identity(records['v4'][SCOPE][0])['sha256']
        and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA
        and report['prior_source_count']==2815 and report['actual_source_count']==SOURCE_COUNT
        and report['machine_archives_identical'] is True and report['both_actual_bindings_equal'] is True
        and report['actual_installed_readback_verified'] is True,'prior v4 exact observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed',
        'whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources')),
        'prior v4 static record overclaims')
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior v4 output identities differ')
    a4.validate_review(records['v4'][SCOPE][0],report['scope_sha256'],records['v4'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior init manifest');directory_manifest=prior._json(d_raw,'prior directory manifest')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and
        hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA,
        'prior v4 exact source map differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior v4 physical source bytes differ')
    for n,row in cap.items():v2.git_source(tree,n,row)
    _,historical,elf,directory=prior._modules(root)
    historical.validate_static_manifest(init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior v4 initialization machine objects differ')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior v4 directory machine objects differ')
    expected_init=historical.render_binding(init_raw,sources).replace(
        b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r4.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(
        b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r4.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],
        'prior v4 regenerated bindings differ')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,
        'prior v4 source/proof interval changed')
    return {'sources':sources,'source_modes':{n:stat.S_IMODE(v[1][2]) for n,v in cap.items()},'capture':cap,
        'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
