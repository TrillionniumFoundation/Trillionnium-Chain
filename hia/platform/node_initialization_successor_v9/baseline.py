"""Immutable actual V8 predecessor and exact new additive evidence child."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v8 import admission as a8,baseline as b8,rebind as r8

PARENT='838730c7859569cd116378aeee9060f521efb1ac'
TREE='23d62ca166649b2f8dcf620f60e2a98d3eeafc0f'
V8_COMMIT='b11af5de1032a6aa6f5b3e8ff42b56c5e4ef4c41'
V8_TREE='7bc59a40f2f1050151d8a63fcc126d4117b2406f'
ADDITIVE_GIT_RECORDS={'hia/artifacts/bench-profile-epoch-text-v1/current-fixed-point.json': ('100644', 'blob', 'b19c88671f1075f6a662c5b2f9a06610fec6a41a'), 'hia/artifacts/bench-profile-epoch-text-v1/differential.json': ('100644', 'blob', 'bbcdc19e8209a0b42b53bebbb9df91c2b4c8c970'), 'hia/artifacts/bench-profile-epoch-text-v1/ordinary-caller.json': ('100644', 'blob', 'f162d729221a303dfb509fc5ef8b7ad69339915b'), 'hia/artifacts/bench-profile-epoch-text-v1/static-emission.json': ('100644', 'blob', 'e6778127e7fa509eaf6597e76de78cd05a54ca51'), 'hia/artifacts/bench-profile-report-v1/cost.json': ('100644', 'blob', '3d2b0a26ee38328794b73c17c641bf6134c11325'), 'hia/artifacts/bench-profile-report-v1/current-fixed-point.json': ('100644', 'blob', '2607aeb9545c0028b091de41a7f4492d4aab951f'), 'hia/artifacts/bench-profile-report-v1/ordinary-consumer.json': ('100644', 'blob', 'afd24aeb7ff4b72ee20ee8f8de9a431b2f0b8e82'), 'hia/artifacts/bench-profile-report-v1/static-emission.json': ('100644', 'blob', 'df4f71a70d2ab967f580b20f502e6b5c6f022821'), 'hia/artifacts/sha256-batched-update-v1/README.md': ('100644', 'blob', '5df78561c4d81f5f7b679082b155ebdb626e594b'), 'hia/artifacts/sha256-batched-update-v1/boundary-entry.hepta.txt': ('100644', 'blob', '3c3ce4e59d4fa008903cecd8940d677aeb4ebe75'), 'hia/artifacts/sha256-batched-update-v1/compression-cost.json': ('100644', 'blob', '4dd61cce54624ea1b250f0f45da5c8698e8d1296'), 'hia/artifacts/sha256-batched-update-v1/compression-only-entry.hepta.txt': ('100644', 'blob', 'afaa06ad572cf7f16d00705ce805405c85f59758'), 'hia/artifacts/sha256-batched-update-v1/differential-result.json': ('100644', 'blob', 'b625cd2ad75206218fc10b90e56f8f37651ff267'), 'hia/artifacts/sha256-batched-update-v1/emissions.json': ('100644', 'blob', '351402423ea91ec3e1ed5ffec1dab0286f90a46c'), 'hia/artifacts/sha256-batched-update-v1/measure_sha256_compression.py': ('100644', 'blob', 'baf329282c25ff35712b74504e406fc8b4f39c11'), 'hia/artifacts/sha256-batched-update-v1/rust-reference-identity.json': ('100644', 'blob', '5515090666b0872d5acdc0a600567d935e8d6865'), 'hia/artifacts/sha256-batched-update-v1/rust_sha2_reference.rs': ('100644', 'blob', 'd7ecece4ba0b3772eb470e4b4de24f56a20c5e8f'), 'hia/artifacts/sha256-batched-update-v1/sha256_batched_differential.py': ('100644', 'blob', 'b913d51bba13cfdba7e99eb307a0a17a82c1f9c9'), 'hia/artifacts/sha256-batched-update-v1/source-candidate.patch': ('100644', 'blob', 'ab32d4a046589c8a33bdbe10e3c1c80628ad1cd5'), 'hia/artifacts/sha256-batched-update-v1/source-observation.json': ('100644', 'blob', '61c81798cbd1010c2a7162223d84f9fd0de1624f'), 'hia/artifacts/sha256-batched-update-v1/word-primitive-proposal.json': ('100644', 'blob', 'd72f52a88698c1a3cd22bb150d791b7c4ad161a8'), 'hia/qualification/chain-v3-r3-selected-auth-supplementary-failed-actual-20261224/observation.json': ('100644', 'blob', '2b88e4e9239eed64d5fe01584487900111f0ddfe'), 'hia/qualification/chain-v8-pq-provider-preparation-actual-20261224/observation.json': ('100644', 'blob', '8036f7aa2dc128755a2d3b66d9d171f5850fdcf7')}
SOURCE_COUNT=3600
SOURCE_MAP_SHA='44b3bc32af5988b17691b8af24a2613f9154760addc9fb2d235237485ea1e678'
PRIOR_ACTUAL_MODE_MAP_SHA='f2e172b674b05065fe63d553a321054933e5888ff5a6eead045abb0f93d47767'
REPORT='hia/qualification/node-init-successor-rebind-v8-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v8-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v8/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (657334, '9dffae24051be44dcc8d55dcbdb97c096245ccb966e0cfa87354310ca730c2dd', '6f863d47505777af818ce3ed24033b21090a51a8'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (682492, 'e2a54145221fc3b69fd6a9b425181088dce8b93fcfda9a89673698ea3cef016c', 'b4d67eb5514d2e8db4ce316580652fae2bfbb409'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (657415, '5211aa4e374736e6cadc3e7e0ca77e803160aa21488a7cd11d39488888dfaca9', '993db9162d86bd84ca1a029885f1c97d8a075f11'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (4626743, '2aa7e219c89c62a1f952a0cb133fb17a5f4f7feef6110753a0f6caeb8c77b492', '56693f01f729d7dde26aa9231ce6fbd4294a8294')}
V8_RECORDS={'hia/platform/node_initialization_successor_v8/README.md': (896, '93d8f95d92f6df8e79c370e1e653339fee212adef5e089b46ca098102f53fc1a', '0d5d1866b4a74bdf3a09f92948adf221adbb32b7'), 'hia/platform/node_initialization_successor_v8/admission.py': (34699, '503abb75b2fbae98e8f8bf01be9225deabe19df6051bc2617a4e0381f41ae131', '6cb89be37f7a25b6c4e72b1e8295fc2bf89e0b1d'), 'hia/platform/node_initialization_successor_v8/baseline.py': (18392, '47a2f7669a71db53f699702624c9fc7f94b9d280340247d0fb24ef367bb0ab69', '95cd55740333e6bf9313eea86414381ea30549dc'), 'hia/platform/node_initialization_successor_v8/m00_admission.py': (7074, '7bd0ed49b054e02f83acf440c0d0f225a5e0c58a3b3fe686e410f1bc658eff55', '8593b54d9969e7bbb9abb4d086632c69a48fd4e8'), 'hia/platform/node_initialization_successor_v8/rebind.py': (13636, 'd2a30143454731a34256ef1332dea97b2725f2ad129b8721fb99ace340d1dc0a', '7e811dfb59bb288c9f8ff05a94c6a62d31c044cf'), 'hia/platform/node_initialization_successor_v8/scope.json': (144855, '1a33b86861f39b43aa36c06a4f4f7df561007f406613703c10457e9c8660c832', '35c85bf9e3bf657b358ffee652f6c2a0a342a494'), 'hia/platform/node_initialization_successor_v8/worker_admission.py': (28933, '4302a2e804720681660ba3829363e41472073b1502e7b2021cf59d9363b7970d', '513984871630cf5af6f704a1bcb935452d737ba4'), 'hia/tests/test_node_initialization_successor_v8.py': (3778, '3d56527d97e8c38ae48c53b58a9a0bc6e2ebc9b8fa7e686e74797fa51f355ca7', 'ce9a9f4098126d73085cec0a76c00abca410d050'), 'hia/qualification/node-init-successor-rebind-v8-20261224-dot/report.json': (16372, 'ea79a1dcbefb37dcb9e2bc255cecb1cf5a3f0af6b0f60b748abdfc0e59787a66', '5dd2d00714ea0fe755fbd7bca952e13367a60a6b'), 'hia/qualification/node-init-successor-rebind-v8-20261224-dot/review.json': (41469, '657ce3cd9087a18ed421cf83797cd2939540a3740ce12674c18ac00195a1da20', '14075470e4eaa39e0ca0abaf0d0f40a51292a53e')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V9 parent differs')
    a.require(v2.git(root,'rev-parse',PARENT+'^').decode().strip()==V8_COMMIT and v2.git(root,'rev-parse',V8_COMMIT+'^').decode().strip()==b8.PARENT and v2.git(root,'rev-parse',V8_COMMIT+'^{tree}').decode().strip()==V8_TREE,'actual V8 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V8 additive evidence Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v8':b3.fixed(root,V8_RECORDS,tree),**b8.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v8'][REPORT][0]);scope=a.json_exact(records['v8'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v8' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b8.PARENT,'tree':b8.TREE} and report['review_sha256']==a.identity(records['v8'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v8'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==3488 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['both_actual_bindings_equal'] is True and report['actual_installed_readback_verified'] is True,'prior V8 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','historical_v7_schedule_binaries_reexecuted_or_rehashed')) and report['known_serde_security_advisory_fix_pending_separate'] is True,'prior V8 bounded static authority differs')
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V8 output identities differ')
    a8.validate_review(records['v8'][SCOPE][0],report['scope_sha256'],records['v8'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V8 init manifest');directory_manifest=prior._json(d_raw,'prior V8 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V8 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V8 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V8 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V8 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V8 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V8 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r8.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r8.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V8 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V8 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
