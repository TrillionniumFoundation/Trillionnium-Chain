"""Exact pushed wave10 predecessor and immutable V5 machine/source proof."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v5 import admission as a5,baseline as b5,rebind as r5

PARENT='3c6d6da586a1bad0d72612fc9495b2b8ea934548'
TREE='9aa96d5d7575ac029ba9f8744b9bf9090a01b99c'
V5_COMMIT='37a69c71be77a5c253ab2247f7b4fa1f84b97aab'
ADDITIVE_RECORDS={'hia/qualification/pq-v5-full-semantic-postpublication-20261224-dot/observation.json': (19850, '81064f42574eb0175d09583cac91a1d9e3dc24f020e89894dd1934b3e60ed8e2', '4610d43cd4a1f43640cae3772e497673ac42147e'), 'hia/qualification/service-budget-fixed-parent-v5-readback-20261224-dot/observation.json': (1575, '83e1aea9ae8cb4ac2b9154ecbf810497987cd50f3fef41355e311843e7554952', 'd19d259f6048b77fbec022384f2dda42a011b6bc')}
SOURCE_COUNT=3073
SOURCE_MAP_SHA='221481517af906b9cd6785f5e8200a3beed91bc62a30383f9db0659fe2bff2aa'
PRIOR_ACTUAL_MODE_MAP_SHA='a3b3fb6ef50dd5791543bbaf802c233c6da1372cfbb5596677adc20727467d41'
REPORT='hia/qualification/node-init-successor-rebind-v5-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v5-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v5/scope.json'
# Exact actual Git parent source/record identities; not mutable external input.
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (561154, '2e25856ac898c6b831afd2b48f582397b81a580fda24fb1608687d296e43458d', '8c0270f64cd3694edf714d23d7de650e051c94e5'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (583210, '4e4d54ffd6db742efd96499b0351749a80f828048e82e278c0550cf1fd8ba479', '5234922b1679cefd548ea53fa49e56f092860b7f'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (561235, '0464f59d74e01752ca3e931ca071356df1916a0eb74ff204c67575b135a96bbd', '1c3741d7bcb9bb1eea0131dd82090cd632daa42b'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (3969206, 'a02bf0004009f9f1005f269710f3bba8e8e72a302733bd359d41ef6b0e54bc06', 'e13fb8f5249ad3e3610fb2e406e6f54de1248ea4')}
V5_RECORDS={'hia/platform/node_initialization_successor_v5/README.md': (1260, '398d3690e3d06cee5cd00bd6f106bce428ff16e08902de22168344078832f0dd', 'fc707d90f5004f01b894698f08f0d233dff11829'), 'hia/platform/node_initialization_successor_v5/admission.py': (30682, '797ee8b47e068a928171ca68a07b055c2c3749a8c1f36bae9600db4498b6db0b', '19b7692f085ce553004fd065adac0496d65a6c33'), 'hia/platform/node_initialization_successor_v5/baseline.py': (8535, '28e5a94a8d4a50d963d233234a339ee51801bf0926e8edf1c0ff60b82c4b61c2', 'e090e2d5969a040a96b04c5762a2301a374c1b61'), 'hia/platform/node_initialization_successor_v5/machine_admission.py': (27009, 'bb3ec20057b3f9852c335850b5583eef79b825a0c10cd5b1ae7dd862b05726a8', '1dd40a211f5bab14310e7a28754a86fec95ab7f8'), 'hia/platform/node_initialization_successor_v5/rebind.py': (12732, '757fca0373dc2803855a401731b08823e9633df059c63b26d5ea1ccee06c73ea', 'b62ac901821b432de9acb46041bc13b74c36f985'), 'hia/platform/node_initialization_successor_v5/scope.json': (103649, 'ac2fbbdf43304d4eeacb0030fab0dfe366757cbcf6b71a32093a11c5f240d494', 'cce30b0a826d0b0a5c8091d8d5e2bd1a61c1875c'), 'hia/qualification/node-init-successor-rebind-v5-20261224-dot/report.json': (99093, '68441f94ae724fd029bc33a72e4d78cb453dab064f828849410347044b2cf3f4', '412a12b30d18b96c8e3c9353c608ac45708b743b'), 'hia/qualification/node-init-successor-rebind-v5-20261224-dot/review.json': (55267, 'eb8d9466bbb2dec6c2614e8d35888a5eedcb6b03fa43852cdf5b53f1bc612d38', '638eaeba40b1223b4596a05c8b439b4f5d4a19fe'), 'hia/tests/test_node_initialization_successor_v5_machine_admission.py': (3780, 'f096f66ccba8de768aa8627af841ac00d85d09d42521ea945cdd6db0cec39786', '34e3e8e84ab9dfa19c660ee8b983e25bf616d22d'), 'hia/tests/test_node_initialization_successor_v5_review.py': (6850, 'd937739780764bc31e43aaef8e6adb668a7385db00adb0e8292c0e7d30b548ec', '4d1e26dcc6cd3960289939f15dcaceed789a1f29')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and
              v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual v6 predecessor differs')
    a.require(v2.git(root,'rev-parse','HEAD^').decode().strip()==V5_COMMIT,'post-V5 additive parent lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_RECORDS},'post-V5 additive Git paths differ')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git predecessor');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'post_v5_additive':b3.fixed(root,ADDITIVE_RECORDS,tree),'v5':b3.fixed(root,V5_RECORDS,tree),**b5.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v5'][REPORT][0]);review=a.json_exact(records['v5'][REVIEW][0]);scope=a.json_exact(records['v5'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v5' and report['status']=='INSTALLED_NOT_EXECUTED'
        and report['actual_parent']=={'commit':b5.PARENT,'tree':b5.TREE}
        and report['review_sha256']==a.identity(records['v5'][REVIEW][0])['sha256']
        and report['scope_sha256']==a.identity(records['v5'][SCOPE][0])['sha256']
        and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA
        and report['prior_source_count']==2863 and report['actual_source_count']==SOURCE_COUNT
        and report['machine_archives_identical'] is True and report['both_actual_bindings_equal'] is True
        and report['actual_installed_readback_verified'] is True,'prior v5 exact observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed',
        'whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources')),
        'prior v5 static record overclaims')
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior v5 output identities differ')
    a5.validate_review(records['v5'][SCOPE][0],report['scope_sha256'],records['v5'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior init manifest');directory_manifest=prior._json(d_raw,'prior directory manifest')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and
        hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA,
        'prior v5 exact source map differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior v5 physical source bytes differ')
    for n,row in cap.items():v2.git_source(tree,n,row)
    a.require(hashlib.sha256(json.dumps({n:stat.S_IMODE(row[1][2]) for n,row in cap.items()},sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V5 actual published physical source mode map differs')
    _,historical,elf,directory=prior._modules(root)
    historical.validate_static_manifest(init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior v5 initialization machine objects differ')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior v5 directory machine objects differ')
    expected_init=historical.render_binding(init_raw,sources).replace(
        b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r5.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(
        b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r5.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],
        'prior v5 regenerated bindings differ')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,
        'prior v5 source/proof interval changed')
    return {'sources':sources,'source_modes':{n:stat.S_IMODE(v[1][2]) for n,v in cap.items()},'capture':cap,
        'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
