"""V8 selected paired M00 exact current producer and ordinary Cargo raw evidence."""
from pathlib import Path
import re
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m
from hia.platform.node_initialization_successor_v7 import package_admission as old
REPORT='hia/qualification/chain-m00-request-status-selected-20261224/current-paired-observation.json'
REQUEST_SPEC={'package': 'trillionnium/crates/trnm-types', 'stem': 'request_status', 'schema': 'trnm-request-status-selfhost-v1', 'archive': {'bytes': 44884, 'sha256': 'a9467595c6111d74107de948dcd9e5fd7ef96b2ff12a37f1d231afb8514e4f22'}, 'members': {'request_status_step.o': {'bytes': 44632, 'sha256': 'c349102f4607ea0cfefaa4f88e0e2c046e0e74b6b245ee4bfc26782905f4b8c2'}}, 'sources': ['hia/components.json', 'hia/platform/request_status_selected_v1/CONTRACT.md', 'hia/platform/request_status_selected_v1/build_static.py', 'hia/src/types/request_status.hepta', 'hia/tests/native_support.py', 'hia/tests/rust_request_status_reference.rs', 'hia/tests/test_request_status.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'rust-toolchain.toml', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-types/Cargo.toml', 'trillionnium/crates/trnm-types/build.rs', 'trillionnium/crates/trnm-types/build_request_status.rs', 'trillionnium/crates/trnm-types/src/lib.rs', 'trillionnium/crates/trnm-types/src/request_status/mod.rs', 'trillionnium/crates/trnm-types/src/request_status/models.rs', 'trillionnium/crates/trnm-types/src/request_status/parsing.rs', 'trillionnium/crates/trnm-types/src/request_status/selected.rs', 'trillionnium/crates/trnm-types/src/request_status/transitions.rs'], 'cfg': 'request_status_hia', 'env': 'TRNM_REQUEST_STATUS_PROFILE', 'lib': 'trnm_request_status_selfhost'}
SPECS={'market':old.SPECS['m00'],'request':REQUEST_SPEC}
def verify(root,records,expected,locator,parent,report_identity):
    a.require(set(records)==set(SPECS) and set(locator)=={'producer_root','cargo_output','output','producer_receipts','producer_readback_receipts'},'exact paired M00 current role locators differ')
    j=a.json_exact(a.read_regular(root,REPORT)[0])
    a.require(a.identity(a.read_regular(root,REPORT)[0])==report_identity and j['schema']=='trnm.m00-v8-paired-current-x64-observation.v1' and j['status']=='ACTUAL_CURRENT_M00_PAIRED_X64_PACKAGE_PASS' and j['authority']=='HOLD' and j['current_root_parent']==parent and j['source_stable_before_after'] is True and j['production_authority'] is None and all(j[k] is False for k in ('physical_arm64_qualified','production_activation','security_upgrade_qualified','whole_chain_qualification')),'exact paired M00 bounded report differs')
    for kind,count in {'default':283,'market':284,'request':286,'combined':287}.items():
        row=j['actual_package_tests'][kind];a.require(row['exit_code']==0 and row['tests']==count and row['failures']==0,'actual current M00 ordinary test scope differs')
    for kind in ('strict-default','strict-combined'):a.require(j['actual_package_tests'][kind]['exit_code']==0,'actual current M00 strict scope differs')
    a.require(j['lock_sha256']==expected['trillionnium/Cargo.lock']['sha256'],'paired M00 current lock differs')
    cp=Path(locator['cargo_output']);cargo=a.read_regular(cp.parent,cp.name)[0]
    a.require(a.identity(cargo)=={'bytes':len(cargo),'sha256':'c3fd11185a294bdf7e9d5a2c8be77d2b418b77fab6383d2b19f3d3b95467fb19'},'paired current M00 actual Cargo raw differs')
    rows=[a.json_exact(l.encode()) for l in cargo.decode().splitlines()];pkg='trillionnium/crates/trnm-types'
    sel=[r for r in rows if r['reason']=='build-script-executed' and r['package_id']=='path+file://'+locator['producer_root']+'/'+pkg+'#0.1.0']
    a.require(len(sel)==1 and sum(x['reason']=='build-finished' and x['success'] is True for x in rows)==1,'actual paired current M00 normal Cargo result absent')
    out=Path(sel[0]['out_dir']);output=out.parent/'output';a.require(str(output)==locator['output'],'paired current M00 actual output differs')
    rr=a.read_regular(output.parent,output.name)[0];a.require(a.identity(rr)=={'bytes':4774,'sha256':'6232cd38723c9cd3ad40d2fb51407750436538ecee4b62f0985893dfa03099a1'},'actual paired M00 raw output differs')
    lines=[];names={REPORT};all_sources=set()
    for role,spec in SPECS.items():
        rec=records[role];prefix=pkg+'/native/'+spec['stem']+'_selfhost.'
        a.require(rec['path']==prefix+'hex' and rec['receipt']['path']==prefix+'manifest' and rec['members']==spec['members'],'paired M00 exact native path/member differs')
        names.update(m.static_manifest(root,rec,spec,expected))
        row=j['actual_paired_publication'][spec['stem']];a.require(row['generated']=={rec['path']:rec['encoded'],rec['receipt']['path']:rec['receipt']['identity']},'paired M00 actual generated IDs differ')
        for key,k in [('producer_receipts','producer_install_receipt'),('producer_readback_receipts','producer_independent_readback_receipt')]:
            p=Path(locator[key][role]);data=a.read_regular(p.parent,p.name)[0];report=a.json_exact(data)
            a.require(a.identity(data)==row[k] and report['status']=='EMITTED_NOT_RUNTIME_QUALIFIED' and report['production_activation'] is False and report['artifacts']==row['machine_artifacts'],'paired M00 actual producer receipt differs')
            for n,identity in report['sources'].items():a.require(expected[n]=={'bytes':identity[0],'sha256':identity[1]},'paired M00 producer exact source differs')
            a.require(list(report['sources'])==spec['sources'],'paired M00 producer ordered source map differs')
            for n,identity in report['artifacts'].items():a.require(a.identity(a.read_regular(p.parent,n)[0])=={'bytes':identity[0],'sha256':identity[1]},'actual M00 native producer artifact differs')
        lib='lib'+spec['lib']+'.a';a.require(a.identity(a.read_regular(out,lib)[0])==rec['archive'],'paired exact actual OUT_DIR archive differs')
        paths=[rec['receipt']['path'],*spec['sources'],rec['path']]
        for n in paths:a.require(a.identity(a.read_regular(Path(locator['producer_root']),n)[0])==expected[n]==a.identity(a.read_regular(root,n)[0]),'paired actual M00 selected source drift '+n)
        lines.extend(['cargo:rustc-check-cfg=cfg('+spec['cfg']+')','cargo:rerun-if-env-changed='+spec['env'],*['cargo:rerun-if-changed='+locator['producer_root']+'/'+n for n in paths],'cargo:rustc-link-search=native='+str(out),'cargo:rustc-link-lib=static='+spec['lib'],'cargo:rustc-cfg='+spec['cfg']])
        all_sources.update(spec['sources'])
    a.require(rr.decode().splitlines()==lines and len(lines)==47 and sel[0]['cfgs']==[x['cfg'] for x in SPECS.values()] and sel[0]['linked_libs']==['static='+x['lib'] for x in SPECS.values()],'actual paired M00 raw ordered source/link/cfg differs')
    a.require(set(j['source_identity_roster'])==all_sources and all(expected[n]==v for n,v in j['source_identity_roster'].items()),'paired M00 actual source union differs')
    return names
