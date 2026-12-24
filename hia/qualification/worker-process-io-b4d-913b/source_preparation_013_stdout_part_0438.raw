"""Exact V6 predecessor proof for future V7; remote anchor must be fixed before execution."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import admission as a6,baseline as b6,rebind as r6

# Frozen only after real Git remote verification; placeholders refuse admission.
PARENT="c6cc005c9bb30a6051c1392f9c910ea6c5ea10e5"
TREE="4ec16b1909816c1d2a7708976f5b2e63707eaa03"
V6_COMMIT="a85ac159756611bb0f5fb9fc6de288d08bdaa0b0"
ADDITIVE_RECORDS={'hia/qualification/chain-node-v6-root-combined-runtime-20261224-dot/observation.json': (5384, '7116b44675adc78cb516523a7740ad884653546bc046e96caf760eb601d447c2', 'f145541b7e795bbed47913719d850375b3d28528'), 'hia/qualification/chain-v3-append-pure-root-arithmetic-differential-20261224/observation.json': (3515, '30335ddcd69e22621d061f5897e4c2c2a5def5763d276c9c76746bb47a25ecab', 'ea9c54f84cd55cdfeefdcb0aea8274492d81e7c6'), 'hia/qualification/chain-v3-full-history-physical-volume-diagnostic-20261224/observation.json': (3222, '82959a0f4691255aa7097c8aaf9a504ffb52a3bcdd89581602dc742beb4e88c1', '446ff706f20b55e1525207dca02f41214d8c66b5'), 'hia/qualification/chain-v3-ordinary-default-complete-runtime-20261224/observation.json': (13739, '0252c00c6ac3e058ea3799d6aa8d408259aab4ece5c6186afeb304d0424f7229', 'dddde44b56e000262b65aa75c7b1d6701407a220'), 'hia/qualification/chain-v3-plain-large-parent-original-metered-stage-diagnostic-20261224/observation.json': (8692, 'cffbeb6e8f5e6e509f912240b524560c1f055c9e5124b8633067e74f5e454a49', 'cfb14f2ada57ba5648b6303d401ce4cf605555a3'), 'hia/qualification/chain-v6-auth-ready-source-bootstrap-20261224-dot/observation.json': (4821, '94da02a6e2e83625faf00a9d460537065b2261166fbf243f75d8e7563038c04a', '752e9e014f00c71d368f37e26d95f976eef35299')}
SOURCE_COUNT=3275
SOURCE_MAP_SHA='6e8dfb917cc260d582ee7d4765e0f120c4c9aa60ca54eba0486517b058653dfb'
PRIOR_ACTUAL_MODE_MAP_SHA='ed824b7aef60f510d29c44a2613b24a86c1ef5b470d147a9a7a1742258117d92'
REPORT='hia/qualification/node-init-successor-rebind-v6-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v6-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v6/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (597359, 'f7848cdb133fff8e0dd611d11452ed674ced0a528e5a8f943a0ccae86c358a69', 'a3e917f7fd5d28c2063df480b18e208cb40a963b'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (620627, 'a43baf25a8a5cc902e06324c2ce213b1e743e727b81020c09b4f8fb62b3ade7f', '72898cd728fdc775f1cf7a62395baf0bb5bdac59'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (597440, 'cb64e7e8d21a82b7cb509fb164f46a469ad54462432bb7ec1708949decc4e654', '80006fc95b8bdeb9ffb03eb4bf3a01b85e309891'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (4217948, '3f8ced85931ac30f94522548c80d974f2e5d9a36897a02b19d439b3be12b16d2', '71475b2c12c84bac695fd22d3a3237f2cac43318')}
V6_RECORDS={'hia/platform/node_initialization_successor_v6/README.md': (3614, '3c31087acd8b52e950f940fe0550cd79f36740f69b3544d34963d691b1850518', '06896713974554fd8cac731ab9e34030cbb4814a'), 'hia/platform/node_initialization_successor_v6/admission.py': (29641, '7b893b1f0f163e30d1221bcce43f5818fa1f8afeda15c835fa1296c5e95aaefb', '2c4f62e3a2149b179e1162542608353e08dbeb92'), 'hia/platform/node_initialization_successor_v6/baseline.py': (10034, '956318c947f4046e0b23cb7ec42c86e21be2724609b58bfedfe6d0bded616b3d', 'a2dd6c011620040543d39501e6d9131dfe313ff4'), 'hia/platform/node_initialization_successor_v6/machine_admission.py': (69743, 'bfc349e585d34c71e828fffce6415c61a657b86e52fbf66ef12e85117fb48e27', 'bee671682ce1c4d083e8701dfe6ef820dc8eda59'), 'hia/platform/node_initialization_successor_v6/rebind.py': (21430, '8438ba9d065be7c1b6891b9f3583e5fea38e3814c4697726f509a9a3fb83f38a', '5a324852a1537d49f8cbb609cdfbcdbdffcb979e'), 'hia/platform/node_initialization_successor_v6/scope.json': (147547, '9bc760edc80d08c460401478460eaed6a794b504ccd78cdf99c86fb00f6ed939', '2c27a8c0a26bff199577a204fd37d1cef1e0315e'), 'hia/tests/test_node_initialization_successor_v6.py': (8937, 'b7933e8dc71ffb66dff61ed2d5c64e3672a2082aa1cbd8b4b5870feb1cbb2948', '9317d499a8fcaed3c265beacaa3849c15bb83dc5'), 'hia/qualification/node-init-successor-rebind-v6-20261224-dot/report.json': (150485, 'f600dbc33f45ffe7550f95fe6b1794ed22e4277a00b7cc8148f7d3da97e33b64', '5d3a7b169504a6bc572122afe01c00759f7b21cf'), 'hia/qualification/node-init-successor-rebind-v6-20261224-dot/review.json': (64483, '5a65be120fe8af28092475a21118b3efdbd2bff12eac428253ce84e731ecf7fd', 'e66ebd48e81c26340eeb27f91f1ca8ff406427c2')}

def parent(root):
    a.require(PARENT is not None and TREE is not None and V6_COMMIT is not None,
             'exact actual verified V6 remote commit/tree must be frozen before V7 proof')
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and
              v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V7 predecessor differs')
    if PARENT==V6_COMMIT:
        a.require(not ADDITIVE_RECORDS,'unexpected additive records on direct V6 parent')
        a.require(v2.git(root,'rev-parse','HEAD^').decode().strip()==b6.PARENT,'V6 published parent lineage differs')
    else:
        a.require(v2.git(root,'rev-parse','HEAD^').decode().strip()==V6_COMMIT,'post-V6 additive lineage differs')
        rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',PARENT).decode().splitlines()
        a.require(set(rows)=={'A\t'+n for n in ADDITIVE_RECORDS},'post-V6 exact additive Git paths differ')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git predecessor');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'post_v6_additive':b3.fixed(root,ADDITIVE_RECORDS,tree),'v6':b3.fixed(root,V6_RECORDS,tree),**b6.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v6'][REPORT][0]);review=a.json_exact(records['v6'][REVIEW][0]);scope=a.json_exact(records['v6'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v6' and report['status']=='INSTALLED_NOT_EXECUTED'
        and report['actual_parent']=={'commit':b6.PARENT,'tree':b6.TREE}
        and report['review_sha256']==a.identity(records['v6'][REVIEW][0])['sha256']
        and report['scope_sha256']==a.identity(records['v6'][SCOPE][0])['sha256']
        and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA
        and report['prior_source_count']==3073 and report['actual_source_count']==SOURCE_COUNT
        and report['machine_archives_identical'] is True and report['both_actual_bindings_equal'] is True
        and report['actual_installed_readback_verified'] is True
        and report['exact_independent_m15_native_source_extension']==sorted((r6.m.M15_ARCHIVE,r6.m.M15_MANIFEST))
        and report['historical_validation_view_preserves_actual_manifest_bytes'] is True
        and report['historical_source_validation_view_only'] is True,'prior v6 exact observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed',
        'whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources')),
        'prior v6 static record overclaims')
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior v6 output identities differ')
    a6.validate_review(records['v6'][SCOPE][0],report['scope_sha256'],records['v6'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior init manifest');directory_manifest=prior._json(d_raw,'prior directory manifest')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and
        hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA,
        'prior v6 exact source map differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior v6 physical source bytes differ')
    for n,row in cap.items():v2.git_source(tree,n,row)
    a.require(hashlib.sha256(json.dumps({n:stat.S_IMODE(row[1][2]) for n,row in cap.items()},sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V6 actual published physical source mode map differs')
    _,historical,elf,directory=prior._modules(root)
    r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior v6 initialization machine objects differ')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior v6 directory machine objects differ')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(
        b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r6.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(
        b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r6.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],
        'prior v6 regenerated bindings differ')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,
        'prior v6 source/proof interval changed')
    return {'sources':sources,'source_modes':{n:stat.S_IMODE(v[1][2]) for n,v in cap.items()},'capture':cap,
        'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
