"""V7 exact independent M00/05 selected package native artifacts.
No prior runtime proof is relabelled as current. Current source graph and
actual selected Cargo raw build roles must be supplied by final producer.
"""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import re
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6

SPECS={'m00': {'package': 'trillionnium/crates/trnm-types', 'stem': 'market_reputation', 'schema': 'trnm-market-reputation-selfhost-v1', 'archive': {'bytes': 2374, 'sha256': '8edf74ed0cc76a6cc455dfe598eb7b3010140c33e1ef5b8aa007829ff4b71718'}, 'members': {'market_reputation.o': {'bytes': 2080, 'sha256': 'da4c4b8ad4f07492161d648a60518d63954326d8f22d3404001ce94937d0d29c'}}, 'sources': ['hia/components.json', 'hia/platform/market_reputation_selected_v1/CONTRACT.md', 'hia/platform/market_reputation_selected_v1/build_static.py', 'hia/src/types/market_reputation.hepta', 'hia/tests/test_market_reputation.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-types/Cargo.toml', 'trillionnium/crates/trnm-types/build.rs', 'trillionnium/crates/trnm-types/src/lib.rs', 'trillionnium/crates/trnm-types/src/market_reputation.rs', 'trillionnium/crates/trnm-types/src/market_reputation_selected.rs'], 'cfg': 'market_reputation_hia', 'env': 'TRNM_MARKET_REPUTATION_PROFILE', 'lib': 'trnm_market_reputation_selfhost'}, 'm05': {'package': 'trillionnium/crates/trnm-mempool', 'stem': 'mempool_qos', 'schema': 'trnm-mempool-qos-selfhost-v1', 'archive': {'bytes': 17390, 'sha256': 'ace3e82a8b553b340c131fdcbebed8165ec0d8730c21ede3fe46cfcf42b6a58e'}, 'members': {'mempool_qos_step.o': {'bytes': 17144, 'sha256': 'd6fc934308fc8f01f8a0c48dda688a936ea725e81e1ae38e7b43bcc9d6e41653'}}, 'sources': ['hia/components.json', 'hia/platform/mempool_qos_consumer_v1/CONTRACT.md', 'hia/platform/mempool_qos_consumer_v1/consumer_publish.py', 'hia/src/mempool/lane_quota.hepta', 'hia/tests/native_support.py', 'hia/tests/rust_mempool_pop_reference.rs', 'hia/tests/rust_mempool_quota_reference.rs', 'hia/tests/rust_mempool_snapshot_reference.rs', 'hia/tests/test_mempool_quota.py', 'hia/toolchain.lock.json', 'hia/tools/toolchain.py', 'trillionnium/Cargo.lock', 'trillionnium/crates/trnm-mempool/Cargo.toml', 'trillionnium/crates/trnm-mempool/build.rs', 'trillionnium/crates/trnm-mempool/src/lib.rs', 'trillionnium/crates/trnm-mempool/src/qos_native.rs', 'trillionnium/crates/trnm-mempool/src/qos_native_tests.rs', 'trillionnium/crates/trnm-pon-node/Cargo.toml'], 'cfg': 'mempool_qos_hia', 'env': 'TRNM_MEMPOOL_QOS_PROFILE', 'lib': 'trnm_mempool_qos_selfhost'}}

def verify_package_artifact(root,role,record,expected_map):
    a.require(role in SPECS,'unknown independent current package role')
    spec=SPECS[role];prefix=spec['package']+'/native/'+spec['stem']+'_selfhost.'
    a.require(record['path']==prefix+'hex' and record['receipt']['path']==prefix+'manifest'
              and record['members']==spec['members'],'exact M00/M05 selected archive carrier/member differs')
    return m6.static_manifest(root,record,spec,expected_map)

def verify_current_package_dynamic(root,role,record,expected_map,loc,report):
    """Check real Cargo JSON, exact selected build output, its declared paths,
    and actual OUT_DIR archive. Final combined report must match all identities.
    No package-external generated source allowance."""
    spec=SPECS[role];a.require(set(loc)=={'producer_root','output','cargo_output'},'exact current package dynamic locator fields differ')
    cp=Path(loc['cargo_output']);cargo=a.read_regular(cp.parent,cp.name)[0]
    a.require(a.identity(cargo)==report['cargo_raw'],'actual current package Cargo raw stream differs')
    rows=[a.json_exact(l.encode()) for l in cargo.decode().splitlines()]
    actual=[r for r in rows if r['reason']=='build-script-executed' and r['package_id']=='path+file://'+loc['producer_root']+'/'+spec['package']+'#0.1.0']
    a.require(len(actual)==1 and sum(r['reason']=='build-finished' and r['success'] is True for r in rows)==1
              and len(rows)==report['cargo_record_count'] and dict(Counter(r['reason'] for r in rows))==report['cargo_record_types'],
              'exact current package Cargo selected raw records differ')
    selected=actual[0];out=Path(selected['out_dir']).parent/'output'
    a.require(out==Path(loc['output']) and sorted(selected['cfgs'])==report['cfgs']==[spec['cfg']]
              and sorted(selected['linked_libs'])==report['linked_libs']==['static='+spec['lib']],
              'actual current explicit package selected cfg/link role differs')
    raw=a.read_regular(out.parent,out.name)[0];a.require(a.identity(raw)==report['build_output'],'actual current package raw build output identity differs')
    link=Path(selected['out_dir'])/('lib'+spec['lib']+'.a')
    a.require(a.identity(a.read_regular(link.parent,link.name)[0])==record['archive']==spec['archive'],
              'actual current package OUT_DIR linked archive differs')
    observed=[];env=set();names=set()
    for line in raw.decode().splitlines():
        x=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
        if x:
            n=a.resolve_rerun(loc['producer_root'],spec['package'],x[1]);actual=a.identity(a.read_regular(root,n)[0])
            a.require(n in expected_map and actual==expected_map[n]==a.identity(a.read_regular(Path(loc['producer_root']),n)[0]),
                      'current exact package dynamic source differs '+n)
            observed.append({'path':n,**actual});names.add(n)
        x=re.fullmatch(r'cargo::?rerun-if-env-changed=(.*)',line)
        if x:env.add(x[1])
    wanted=set(spec['sources'])|{record['path'],record['receipt']['path']}
    a.require(names==wanted and len(observed)==len(wanted) and observed==report['rerun_rows']
              and spec['env'] in env,'exact current selected M00/M05 raw source roster differs')
    return names

CURRENT_REPORT='hia/qualification/m05-m00-combined-c6cc-v7-dot/report.json'
def verify_current_package_report(root,records,expected_map,locators,parent,tree,report_record):
    a.require(report_record['path']==CURRENT_REPORT,'exact current M00/M05 combined report path differs')
    raw=a.read_regular(root,CURRENT_REPORT)[0];j=a.json_exact(raw)
    a.require(a.identity(raw)==report_record['identity'] and all(j.get(k)==v for k,v in report_record['fields'].items())
              and j['schema']=='trnm.m05-m00-combined-c6cc-v7-qualification.v1'
              and j['status']=='PASS_CURRENT_EXPLICIT_M00_M05' and j['parent_commit']==parent and j['parent_tree']==tree
              and j['default_original_package_tests']==703 and j['selected_package_tests']==708
              and j['default_strict'] is True and j['selected_strict'] is True
              and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'exact current M00/M05 actual original/selected scope differs')
    lock='trillionnium/Cargo.lock'
    a.require(a.identity(a.read_regular(root,lock)[0])==expected_map[lock]==j['cargo_lock'],'exact current M00/M05 final lock differs')
    a.require(set(records)==set(SPECS)==set(locators) and set(j['native_current'])=={'trnm-types','trnm-mempool'},'exact two current package artifact roles differ')
    names={CURRENT_REPORT,lock}
    for role,record in records.items():
        spec=SPECS[role];row=j['native_current'][spec['package'].rsplit('/',1)[1]]
        a.require(row['archive']==record['archive'] and row['encoded']==record['encoded'] and row['manifest']==record['receipt']['identity']
                  and list(row['source_pins'])==spec['sources'],'current actual package report native artifact/source pins differ '+role)
        names.update(verify_package_artifact(root,role,record,expected_map))
        names.update(m6.verify_current_sources(root,row['source_pins'],expected_map))
        current={'cargo_raw':j['raw_build']['raw'],'cargo_record_count':j['raw_build']['records'],'cargo_record_types':j['raw_build']['record_types'],
                 **{k:row[k] for k in ('cfgs','linked_libs','build_output','rerun_rows')}}
        names.update(verify_current_package_dynamic(root,role,record,expected_map,locators[role],current))
    return names
