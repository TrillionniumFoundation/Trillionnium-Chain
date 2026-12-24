"""Immutable actual V11 predecessor and exact additive source/evidence successors."""
from __future__ import annotations
import hashlib,json,stat
from pathlib import Path
from hia.platform.node_initialization_current_v1 import install_publication as prior
from hia.platform.node_initialization_successor_v2 import rebind as v2
from hia.platform.node_initialization_successor_v3 import admission as a,baseline as b3
from hia.platform.node_initialization_successor_v6 import rebind as r6
from hia.platform.node_initialization_successor_v7 import publication_receipts as pr
from hia.platform.node_initialization_successor_v11 import admission as a11,baseline as b11,rebind as r11

PARENT='a08b82b2cd78fb24d382dafec9b5a8ca51afb580'
TREE='35ff95cba11b17287df4a299d2d9729a6aea2944'
V11_COMMIT='64f1a6d3b616bd25bec043dabdae5546556009b5'
V11_TREE='e1cebe61ea5b5a74b887b02a5fe701177011c49a'
V11_PUBLICATION_PARENT='c5ec6f6c0885c7924d53d924e19e831bfbd5b8a2'
ADDITIVE_GIT_RECORDS={'.github/workflows/hia-checkpoint-tile-quantize-native-arm-replay.yml': ('100644', 'blob', 'a3e829c77ca4bbb10066787ff89fd1c16e089e11'), '.github/workflows/hia-request-status-scalar-native-arm-replay.yml': ('100644', 'blob', 'f21800870539ca66e6567dd327c771c62897ba03'), 'hia/qualification/chain-m09-tensor-stream-batched-v1-484ebf/observation.json': ('100644', 'blob', 'b5fd2ac5299951ddc63fc00b13226c65f03c433a'), 'hia/qualification/growth-mandatory-capacity-report-current-v1-20261224/observation.json': ('100644', 'blob', 'ac9a82c085368274d2bb77782eff2053c9c41749'), 'hia/qualification/node-init-successor-rebind-v11-20261224-dot/original-ci-contract-observation.json': ('100644', 'blob', '37178b4119ca191d53e616c9b724fb0d4edfa8da'), 'hia/src/consensus/growth_mandatory_capacity_report_v1.hepta': ('100644', 'blob', '58b0d47d859e3f463698519f31aad2b101a0e237'), 'hia/src/data_availability/cell_tensor_stream_readback_batched_v1.hepta': ('100644', 'blob', '4c70f6f9bc683a6618795116c3e57886464cf214'), 'hia/tests/benchmark_da_cell_tensor_stream_batched_v1.py': ('100644', 'blob', 'fdd85a37233bb9c177a4bc304797a3a667fd5da2'), 'hia/tests/fixtures/cell_tensor_stream_readback_batched_v1_tail.hepta.txt': ('100644', 'blob', 'f2718500d2fb15de7dfa6a22d4150a5cfa1c35aa'), 'hia/tests/rust_growth_mandatory_capacity_report_v1_reference.rs': ('100644', 'blob', '8aace6e88e7ae40eeda65f6f854ed535de498261'), 'hia/tests/tensor_stream_readback_batched_v1.py': ('100644', 'blob', '8b63a77201205cea02f5872f68c07ff0f5b75832'), 'hia/tests/test_da_cell_tensor_stream_readback_batched_v1.py': ('100644', 'blob', 'df4d7ee857364423976c2376c1e2f3f16764a1ad'), 'hia/tests/test_growth_mandatory_capacity_report_v1.py': ('100644', 'blob', '522014470fc84b89a8cdecd0c1a9b4f643a50ec6'), 'scripts/ci/hia_request_status_scalar_native_arm_replay.py': ('100644', 'blob', 'b8578b5aee3be007369378196ad6b9004c79153f'), 'scripts/ci/hia_tile_quantize_native_arm_replay.py': ('100644', 'blob', '69d226c1724af6be9b62a944fe4e1c7131279fc5'), 'scripts/ci/test_hia_request_status_scalar_native_arm_replay.py': ('100644', 'blob', 'cbda1228133861c8e0752887107b37a1f23fabff'), 'scripts/ci/test_hia_tile_quantize_native_arm_replay.py': ('100644', 'blob', '1c1f287001162e55afb18c25c36e1f2b56b6d82d')}
SOURCE_COUNT=3834
SOURCE_MAP_SHA='f7999d2ab824c45f8b190707dd9dc19cf03f46d4ce8f0804f77149947b534869'
PRIOR_ACTUAL_MODE_MAP_SHA='67797d84d8fadaa554cb6babe85d9398b843c13c5c357e4842c5aaeae876cbf6'
REPORT='hia/qualification/node-init-successor-rebind-v11-20261224-dot/report.json'
REVIEW='hia/qualification/node-init-successor-rebind-v11-20261224-dot/review.json'
SCOPE='hia/platform/node_initialization_successor_v11/scope.json'
BASE={'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_binding.rs': (698174, 'de06129e3e772dd672465518aae1dbe510b8ae0a4a60bfd7981550a6dcecf734', '28e498e3c987a15c3fffc89eaea54e9cb53cc5b1'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.hex': (55697, '1b1b65eaf5433eb12bc1065d7e64c72137fa47f72c73867ee78d12c87ff1acfa', '4c2e0f401070b84751364cc191b9ee62a96f16f0'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_directory_sync_selfhost.manifest.json': (724735, '52aa7f349cf03ff78d74411f35a71b256d1cc1cdc80e7a385291a675b1f96b09', '1ce4d03a621d5aa3c68c9e3c79599e28769f8025'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_binding.rs': (698255, 'bd916c52757a981b89d73852300540aeff19a7c7991219dfa11f9f17779fa264', '3544fc480720645789f98ba615a4d404b2648225'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.hex': (193809, 'bd244df5ac7223c0012bec556a50fcab43e8744465b70657ef125ac0debe2e5b', 'f24d8a509f8d760c43d220f2dee072b8c7b5c47e'), 'trillionnium/crates/trnm-sqlite-io-boundary/native/node_init_io_selfhost.manifest.json': (4908281, '66427c47ec52708f0579cbac2ae24b3b7cccd4243bfa9023581a660a3cf67e7a', 'cd002cdf589e5d3687e591bce50ac83819563a14')}
V11_RECORDS={'hia/platform/node_initialization_successor_v11/README.md': (778, 'a4e975986a6697ddc395f2c6984217a8b2c7d7681e1004b409a68f51fcc7879c', '04d135ac695ef8769c6f34d9c3698fffa5b0c414'), 'hia/platform/node_initialization_successor_v11/admission.py': (14145, '8b265ffce86dc8a70efa046c3870c3c0b6c2f417e7e60bbd7956beecd7a45d2e', '65b16f69599b324b174472fd9d1bd6eb2a68e271'), 'hia/platform/node_initialization_successor_v11/baseline.py': (14075, '972da1c2289f5ab47b49a050111299f4c2f4be4a0efb6095d6be9336168591f6', 'd99d2214051abd3a69bf3aee1b543b7dd98ec3a1'), 'hia/platform/node_initialization_successor_v11/new_roles.py': (10907, '9ae2b859ddb1fd0f946367dd8487ee457fa742a3dde72c0e1957ce313cec1972', 'd2cba0ad592563f54e811ca7af3319fb552be5c4'), 'hia/platform/node_initialization_successor_v11/rebind.py': (14745, '5a4db27d7d608e9a584ec487ee54b392823b05467e47da2346938b01777614e4', 'e16518eb15dd2dda33175782fbe57fac4fab4d5a'), 'hia/platform/node_initialization_successor_v11/retained_roles.py': (2574, 'ea471f4e4b4e100ca42777da64b4e417e794d96f5ff7ec2e9e15832e8974c910', 'e2788fdf13a84f7e4edc60d5ff5fcef60d7bf80d'), 'hia/platform/node_initialization_successor_v11/scope.json': (139929, '10391d7b716e897e5811b3ee32523dd0c5ab5e02d5a9f461e49f667942ec9bf0', '79ec2856589975049f7a980d6443b40fd963f76b'), 'hia/qualification/node-init-successor-rebind-v11-20261224-dot/report.json': (16891, 'f806df94508297b9f2d4532037bc21aa26c7f8ba77579a1bb94d806f11a9433b', '90b1cd2d1ed5fd23e94154f18c88d50eed613dfe'), 'hia/qualification/node-init-successor-rebind-v11-20261224-dot/review.json': (10815, '0d6538b0795dbffd77fe0152e99f96f3e16422d0fdd67f3ef2904345d773ae8f', '23d2b953e4dacf7d48d9078fa5b4d96917937a36'), 'hia/tests/test_node_initialization_successor_v11.py': (762, 'e55709fdfdf3e1a59fb0171b852619c3545f13c0eaf2e4449fa2fcb7b3e697f6', '02906842dedd2f9f5d9c3866fc2caecee9251b39')}

def parent(root):
    a.require(v2.git(root,'rev-parse','--verify','HEAD').decode().strip()==PARENT and v2.git(root,'rev-parse','HEAD^{tree}').decode().strip()==TREE,'actual V12 parent differs')
    a.require(v2.git(root,'merge-base','--is-ancestor',V11_COMMIT,PARENT)==b'' and v2.git(root,'rev-parse',V11_COMMIT+'^').decode().strip()==V11_PUBLICATION_PARENT and v2.git(root,'merge-base','--is-ancestor',b11.PARENT,V11_PUBLICATION_PARENT)==b'' and v2.git(root,'rev-parse',V11_COMMIT+'^{tree}').decode().strip()==V11_TREE,'actual V9 published predecessor lineage differs')
    rows=v2.git(root,'diff-tree','--no-commit-id','--name-status','-r',V11_COMMIT,PARENT).decode().splitlines()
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
    return {'v11':b3.fixed(root,V11_RECORDS,tree),**b11.history_records(root,tree)}

def proof(root):
    root=Path(root).absolute();parent(root);tree=tree_index(root)
    previous=b3.fixed(root,BASE,tree);records=history_records(root,tree)
    report=a.json_exact(records['v11'][REPORT][0]);scope=a.json_exact(records['v11'][SCOPE][0])
    a.require(report['schema']=='trnm.node-initialization.successor-rebind-observation.v11' and report['status']=='INSTALLED_NOT_EXECUTED' and report['actual_parent']=={'commit':b11.PARENT,'tree':b11.TREE} and report['review_sha256']==a.identity(records['v11'][REVIEW][0])['sha256'] and report['scope_sha256']==a.identity(records['v11'][SCOPE][0])['sha256'] and report['candidate_source_map_sha256']==SOURCE_MAP_SHA and report['candidate_source_modes_sha256']==PRIOR_ACTUAL_MODE_MAP_SHA and report['prior_source_count']==3798 and report['actual_source_count']==SOURCE_COUNT and report['machine_archives_identical'] is True and report['source_and_publication_actual_readback'] is True,'prior V11 exact static observation differs')
    a.require(all(report[k] is False for k in ('node_executed','cargo_executed','native_entry_executed','whole_node_qualified','production_activation','retirement_accepted','whole_chain_native','historical_bytes_are_compilation_sources','main_merge_performed','current_full_ordinary_node_qualification','current_selected_worker_cli_qualified','current_selected_worker_owner_qualified','historical_worker_source_map_current','whole_security_qualified')),'prior V11 bounded static authority differs')
    inert=report["actual_static_source_binding_and_inert_publication_parent"]
    a.require(inert["actual_static_source_parent"]=={"commit":b11.PARENT,"tree":b11.TREE}
      and inert["proposed_publication_parent"]=={"commit":V11_PUBLICATION_PARENT,"tree":v2.git(root,"rev-parse",V11_PUBLICATION_PARENT+"^{tree}").decode().strip()}
      and inert["ancestor_additive_only"] is True and all(inert[k]==0 for k in ("actual_source_map_intersection","current_pq_pin_intersection","reviewed_source_intersection")) and inert["runtime_relabel"] is False,
      "prior V11 inert publication-parent proof differs")
    rows=v2.git(root,"diff-tree","--no-commit-id","--name-status","-r",b11.PARENT,V11_PUBLICATION_PARENT).decode().splitlines()
    a.require(set(rows)=={"A\t"+n for n in inert["additive_git_records"]},"prior V11 inert publication-parent path set differs")
    for n,row in inert["additive_git_records"].items():a.require(list(v2.git(root,"ls-tree",V11_PUBLICATION_PARENT,"--",n).decode().split()[:3])==row,"prior V11 inert publication-parent exact Git identity differs")
    a.require(report['publication']=={n.removeprefix(prior.NATIVE):a.identity(raw) for n,(raw,_) in previous.items()},'prior V11 output identities differ')
    a11.validate_review(records['v11'][SCOPE][0],report['scope_sha256'],records['v11'][REVIEW][0],report['review_sha256'])
    init_raw=previous[prior.NATIVE+prior.INIT_NAMES[1]][0];d_raw=previous[prior.NATIVE+prior.DIRECTORY_NAMES[1]][0]
    init=prior._json(init_raw,'prior V11 init manifest');directory_manifest=prior._json(d_raw,'prior V11 directory manifest')
    a.require(not any(pr._absolute_string(x) for _,x in pr._strings(init)) and not any(pr._absolute_string(x) for _,x in pr._strings(directory_manifest)),'prior V11 public manifest contains private output locator')
    sources=prior._source_map(directory_manifest['sources'])
    a.require(len(sources)==SOURCE_COUNT and init['caller_sources']==sources and hashlib.sha256(json.dumps(sources,sort_keys=True,separators=(',',':')).encode()).hexdigest()==SOURCE_MAP_SHA and not set(sources)&set(ADDITIVE_GIT_RECORDS),'prior V11 actual source map or additive evidence intersection differs')
    names=tuple(sorted(sources));cap=prior._capture(root,names)
    a.require({n:a.identity(v[0]) for n,v in cap.items()}==sources,'prior V11 physical source differs')
    for n,row in cap.items():v2.git_source(tree,n,row)
    modes={n:stat.S_IMODE(row[1][2]) for n,row in cap.items()};a.require(hashlib.sha256(json.dumps(modes,sort_keys=True,separators=(',',':')).encode()).hexdigest()==PRIOR_ACTUAL_MODE_MAP_SHA,'prior V11 exact physical mode map differs')
    _,historical,elf,directory=prior._modules(root);r6.validate_current_initialization_manifest(root,historical,init,sources,names)
    ih=previous[prior.NATIVE+prior.INIT_NAMES[0]][0];ar,m=elf.validate_archive(ih,init)
    a.require(historical.validate_archive(ar,ih)==m and len(m)==9,'prior V11 initialization native machine identity differs')
    dh=previous[prior.NATIVE+prior.DIRECTORY_NAMES[0]][0];da,dm=directory.validate_directory_archive(dh,directory_manifest)
    a.require(len(dm)==2 and report['archive']=={'initialization':a.identity(ar),'directory':a.identity(da)},'prior V11 directory native machine identity differs')
    expected_init=r6.render_current_initialization_binding(root,historical,init_raw,sources).replace(b'// Generated by hia/platform/node_init_schema_validation_v1/install_publication.py.',('// Generated by '+r11.SELF+'.').encode(),1)
    expected_dir=prior.render_directory_binding(d_raw,sources,directory).replace(b'// Generated by hia/platform/node_initialization_current_v1/install_publication.py.',('// Generated by '+r11.SELF+'.').encode(),1)
    a.require(expected_init==previous[prior.NATIVE+prior.INIT_NAMES[2]][0] and expected_dir==previous[prior.NATIVE+prior.DIRECTORY_NAMES[2]][0],'prior V11 regenerated privacy-safe binding differs')
    a.require(prior._capture(root,names)==cap and b3.fixed(root,BASE,tree)==previous and history_records(root,tree)==records,'prior V11 exact source/proof interval changed')
    return {'sources':sources,'source_modes':modes,'capture':cap,'tree':tree,'records':records,'outputs':previous,'scope':scope,'report':report}
