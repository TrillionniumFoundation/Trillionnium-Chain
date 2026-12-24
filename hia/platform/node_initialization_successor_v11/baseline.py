"""Immutable actual V10 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v10 import admission as a10,baseline as b10,rebind as r10

PARENT='484ebfcd1767c15a9bea4c03603d589003f7e8c9'
TREE='f127866f1bf1ba236ac04c83089098200d3d0770'
V10_COMMIT='2065232e068a9c1ac1383486e1e500b2f4c3d48f'
V10_TREE='63a5a277bf20483204275f55b4bf0463593bad3e'
V10_PUBLICATION_PARENT='eedfe86a7b49eccf80db12ed1f0cbb2dcfa6ed70'
ADDITIVE_GIT_RECORDS={'hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/README.md': ('100644', 'blob', 'd879ce00a4db6af040c58e599772736a8669f275'), 'hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/artifacts.tar.xz': ('100644', 'blob', '0ecd3e7f475c08c711db0418d2ffe101144c2971'), 'hia/qualification/chain-m00-request-status-scalar-cross-target-20261224/observation.json': ('100644', 'blob', '4803a5c9e9ac54fd196a8a0d46ba3c286a9b5aa4'), 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/README.md': ('100644', 'blob', 'a1c9282759703ebc39a4189e9a06e684eab3ed9d'), 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/artifacts.tar.xz': ('100644', 'blob', '6e1b50eedf61bf2739caf1794b90e2ab284583b2'), 'hia/qualification/checkpoint-tile-quantize-cross-target-20261224/observation.json': ('100644', 'blob', '0fd39419216fd39915d6d3d20559d53792b6ea93'), 'hia/qualification/m05-lane-configuration-projection-current-20261224-dot/observation.json': ('100644', 'blob', '7c94f4eebd5d44aed37efb704c466faefea23a83'), 'hia/qualification/m12-native-budget-payment-report-current-v1-20261224/observation.json': ('100644', 'blob', '2935c0b348b0b22485d834561cab3e7e24a3b899'), 'hia/qualification/node-init-successor-rebind-v10-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', '3c90d387f864e6de13b7724621e6690eda61e2ae'), 'hia/qualification/node-v9-current-selected-full-original-roster-refusal-dot/report.json': ('100644', 'blob', '2473fc926d2f72dbb83f31fe346b61a437ad11d1'), 'hia/src/mempool/lane_configuration_projection.hepta': ('100644', 'blob', '4d5c9015dbea93b1db7a7343bcabb78f15364ca6'), 'hia/src/mempool/lane_configuration_projection.md': ('100644', 'blob', '7a977279a04448772b79c0165f231f6545a03276'), 'hia/src/service_settlement/payment_report_v1.hepta': ('100644', 'blob', 'bc0da6cc4937efe3af3ea323498958d8195254c9'), 'hia/tests/rust_native_budget_payment_report_v1_reference.rs': ('100644', 'blob', 'e20d5cb3c459dcfa1179839a8295e905f907ef53'), 'hia/tests/test_mempool_lane_configuration_projection.py': ('100644', 'blob', 'd7a07ac3796d6cc19d82cccd002cabd1bd7f6c42'), 'hia/tests/test_native_budget_payment_report_v1.py': ('100644', 'blob', '317dccec3ca2566eb089c2acaf37435d126b7771')}
SOURCE_COUNT=3798
SOURCE_MAP_SHA='d75776c896a9f9310e6f4be5da028f51923dd4381c5af0aad4da1532e9a893bb'
PRIOR_ACTUAL_MODE_MAP_SHA='3d85b2019ca902afcc4c37654544771a9ac7d29720d7719e1e971ace90f19e2b'
REPORT='hia/qualification/node-init-successor-rebind-v10-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v10-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v10/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (691811, '597af580f2acac6e0d3a9e23cee70bd6f8b1831bcc7334706c746b29d510a616', '97d0648ab24763c37f54fbf636ec1217de972fba'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (718156, '0d55605427fc2c88db018b4c486597d27cd9bab5480af0caf33ba2dc875f016c', '9783a9994032d5d8ed4a55b2e29c594d4e3b3f72'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (691892, '3cc378f0ccd71160dc26a10157da7a5a787a5d44ff86e36850b1dbb46be3bf1b', '241ccbb84c44bf0dd3e9ad1a5aa1adfad94e1931'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (4864487, '74254a640f7342dd481ff2b68bea15ebf2c7a3f9d67915fa400c2f55934b0d78', '83bcfd8f4417bf9e6317b6e9ff7a5b5a57262038')}
V10_RECORDS={'hia/platform/node_initialization_successor_v10/README.md': (709, 'f8a0c2af38b78a1f9706319fc59d82ab89fb323d8fc2280bec36b9f42c88c9ab', '90eaf34e5bc6849e2ee4cc75884414d8fbceeaea'), 'hia/platform/node_initialization_successor_v10/admission.py': (17130, '1d1d740e81acdc616fad89f0a7700bdc49b70429573a423e001851c186da1e2f', 'ba8a24b3381bc9d912d989cc854377743af3010c'), 'hia/platform/node_initialization_successor_v10/baseline.py': (14905, '61e8e15b438f7c20f89bd5d7b5a5572f6908b1f47b6acbcf467b5d69defc04c6', 'd43d629c96b22df5d106105e10318c7b009c6101'), 'hia/platform/node_initialization_successor_v10/new_roles.py': (4979, '0bd6af2a8a206bc930a09a0dcb72ddf435f3617827cfcfba726f385a2950cf22', 'ad4e06055648f6d2b5b77067c6d8fb432b2bdbc5'), 'hia/platform/node_initialization_successor_v10/rebind.py': (14318, '27430c70369d34f80b7c8ceb26b7efc36ff5fcd0a21d240083f34a3f76bee7d1', 'b67d620ad8bc0eae4570c48f39b1bc7c7cd4d67d'), 'hia/platform/node_initialization_successor_v10/retained_roles.py': (5211, '3cb3c4b33da28d5f86335428a89a4d1b1180f36fb0a2ead7c8ed8dad63566ef5', 'c25d3a2709ab4884cde4e99a69c31322aac1ad9a'), 'hia/platform/node_initialization_successor_v10/scope.json': (137907, '79836b2c543c65105b7da580d3ef141479cbd0a28869779fad27a678f5043a57', '257f41ca0a5f686dfc53553ed1562f8e91ba121c'), 'hia/platform/node_initialization_successor_v10/source_census.py': (4380, 'b63a9f216a4e0ea12f482a09be3bf33e5941796d05ec9728781fbaabd72a3677', '0a7e054ff4184032024898d7cca8ebc154c40640'), 'hia/qualification/node-init-successor-rebind-v10-20261224-dot/report.json': (12438, 'fb537cee1f8766d312824b656eb319bce75832879d03e56a19cee5962668ed41', '4efd22c33b776f771c28b2e760a8ad1e7b1108aa'), 'hia/qualification/node-init-successor-rebind-v10-20261224-dot/review.json': (17066, 'e49bc0b7b7970ff9fde4a1c91c13b9a5e208ab26da29f27671ec6f927c9fd974', '5393d310b37817d658c0dd46e6b6664ecf07b437'), 'hia/tests/test_node_initialization_successor_v10.py': (826, 'd4096541bab9daec4a28bbd064d615b65c05e747b0755283b1a1466c0dc34b64', '89674978adaa352d9568c037ad423b617686cb92')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V11 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V10_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V10_COMMIT+'^').decode().strip()==V10_PUBLICATION_PARENT and v2.git(root,'rev-parse',V10_PUBLICATION_PARENT+'^').decode().strip()==b10.PARENT and v2.git(root,'rev-parse',V10_COMMIT+'^{tree}').decode().strip()==V10_TREE,'actual V9 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V10_COMMIT,PARENT).decode().splitlines()
    a.require(set(rows)=={'A\t'+n for n in ADDITIVE_GIT_RECORDS},'exact V9 additive successor Git path set differs')
    for n,row in ADDITIVE_GIT_RECORDS.items():a.require(tuple(v2.git(root,'ls-tree',PARENT,'--',n).decode().split()[:3])==row,'exact additive Git identity differs')
    return {'commit':PARENT,'tree':TREE}

def tree_index(root):
    result={}
    for row in v2.git(root,'ls-tree','-r','-z',PARENT).split(b'\0'):
        if row:
            h,p=row.split(b'\t',1);n=p.decode();a.require(n not in result,'ambiguous Git path');result[n]=tuple(h.decode().split())
    return result

def history_records(root,tree):
    return {'v10':b3.fixed(root,V10_RECORDS,tree),**b10.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v10'][REPORT][0]);scope=a.json_exact(records['v10'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v10' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b10.PARENT,'tree':b10.TREE} and report['review_sha256']==a.identity(records['v10'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v10'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==3720 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V10 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V10 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b10.PARENT,"tree":b10.TREE}
      and inert["proposed_publication_parent"]=={"commit":V10_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V10_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["direct_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V10 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b10.PARENT,V10_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V10 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V10_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V10 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V10 output identities differ')
    a10.validate_review(records['v10'][SCOPE][0],report['scope_sha256'],records['v10'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V10 init manifest');directory_manifest=prior._json(d_raw,'prior V10 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V10 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V10 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V10 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V10 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V10 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V10 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r10.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r10.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V10 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V10 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
