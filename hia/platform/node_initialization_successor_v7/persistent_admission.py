"""V7 current exact reserve-only artifact/ordinary package/raw dynamic proof.
V6 original finite differential and ordinary report retained only at previous
source identities; current final-lock archive reemitted and separately tested.
"""
from __future__ import annotations
from pathlib import Path
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6
M15_ARCHIVE=m6.M15_ARCHIVE
M15_MANIFEST=m6.M15_MANIFEST
M15_SPEC=m6.M15_SPEC
M15_REPORT=m6.M15_REPORT
M15_CURRENT_REPORT='hia/qualification/sqlite-reserve-growth-wave12-combined-c6cc-dot/report.json'

def verify_persistent(root,record,expected_map,old_map,prior_record,locator,old_outputs,parent,tree):
    a.require(set(record)=={'artifact','report','prior_current_report','current_report','dynamic'},'exact persistent scope role fields differ')
    art=record['artifact'];a.require(art['path']==M15_ARCHIVE and art['receipt']['path']==M15_MANIFEST,'persistent independent archive paths differ')
    names=m6.static_manifest(root,art,M15_SPEC,expected_map)
    a.require(all(art[k]==prior_record['artifact'][k] for k in ('path','encoded','archive','members')),'retained prior V6 persistent machine archive changed')
    prior_current=record['prior_current_report'];a.require(prior_current==prior_record['current_report'] and prior_current['path']==m6.M15_CURRENT_REPORT
              and a.identity(a.read_regular(root,prior_current['path'])[0])==prior_current['identity']==old_map[prior_current['path']],'retained prior V6 reserve-only report differs')
    report=record['report'];a.require(report==prior_record['report'] and report['path']==M15_REPORT,'exact persistent independent actual report path')
    report_raw=a.read_regular(root,M15_REPORT)[0];j=a.json_exact(report_raw)
    a.require(a.identity(report_raw)==report['identity'] and j['schema']=='trnm.sqlite-reserve-growth-wave11-local-selected-qualification.v1'
              and j['status']=='PASS_LOCAL_EXPLICIT_SELECTED_GROWTH_DECISION'
              and all(j[k] is False for k in ('ordinary_node_end_to_end_qualified','whole_node_qualified','whole_chain_native','production_activation','retirement_accepted','node_integration_complete','physical_arm_qualified')),
              'persistent actual source-bound local report scope differs')
    a.require(j['ordinary_m15_default_tests']==23 and j['ordinary_m15_selected_tests']==26
              and j['strict_default_and_selected'] is True and j['selected_exact_original_full_state_cases']==384
              and j['selected_exact_receipt_failure_cases']==6 and j['actual_real_finite_original_controllers']['selected-public-api-fresh']['actual_children']==10
              and j['actual_real_finite_original_controllers']['selected-held-directory-fresh']['actual_children']==4
              and all(v['actual_original_cases']==2480 and v['malformed_controls']==8 for v in j['actual_original_both_native_backends']['backends'].values()),
              'persistent actual selected/direct original test counts differ')
    static=j['actual_static_producer']
    a.require(static['archive']==art['archive'] and set(static['sources'])==set(M15_SPEC['sources']),
              'prior actual local persistent source roster differs')
    a.require(all(old_map[n]==v for n,v in static['sources'].items()),'old actual original reserve source identities not retained as exact previous scope')
    raw_path=Path(locator['output']).absolute();raw=a.read_regular(raw_path.parent,raw_path.name)[0]
    actual=m6.resolve_m15_actual_dynamic(root,raw,locator,old_outputs)
    a.require(actual==record['dynamic'],'actual selected reserve-only raw source receipt differs')
    names.update(actual['paths'])
    for n in names:a.require(n in expected_map and a.identity(a.read_regular(root,n)[0])==expected_map[n],
                              'persistent raw current source absent or changed '+n)
    current=record['current_report']
    a.require(current['path']==M15_CURRENT_REPORT,'exact final combined persistent actual report path')
    data=a.read_regular(root,M15_CURRENT_REPORT)[0];value=a.json_exact(data)
    a.require(a.identity(data)==current['identity'] and all(value.get(k)==v for k,v in current['fields'].items()),
              'final combined persistent actual role report differs')
    a.require(value['schema']=='trnm.sqlite-reserve-growth-wave12-combined-c6cc-qualification.v1'
              and value['status']=='PASS_RESERVE_ONLY_NOT_WHOLE_NODE' and value['parent_commit']==parent and value['parent_tree']==tree
              and value['ordinary_original_default_tests']==23 and value['ordinary_selected_reserve_tests']==26
              and value['ordinary_default_strict_clippy'] is True and value['ordinary_selected_strict_clippy'] is True
              and all(value[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'final combined reserve-only actual report scope differs')
    a.require(old_map[M15_REPORT]==report['identity'],'retained historical original comparison report scope differs')
    vp=value['native_producer']
    a.require(vp['archive']==art['archive'] and vp['encoded']==art['encoded'] and vp['manifest']==art['receipt']['identity']
              and set(vp['sources'])==set(M15_SPEC['sources']),'final combined persistent producer source map differs')
    names.update(m6.verify_current_sources(root,vp['sources'],expected_map))
    report_raw=value['raw_build'];cargo=Path(locator['cargo_output']).absolute();cargo_raw=a.read_regular(cargo.parent,cargo.name)[0]
    a.require(a.identity(cargo_raw)==report_raw['raw'] and report_raw['rerun_rows']==actual['ordered_rows']
              and report_raw['rerun_row_count']==actual['rerun_line_count']
              and sorted(report_raw['cfgs'])==actual['cfgs'] and sorted(report_raw['linked_libs'])==actual['link_libs'],
              'final combined actual raw Cargo/build-script source receipt differs')
    records=[a.json_exact(line.encode()) for line in cargo_raw.decode().splitlines()]
    kinds={}
    for row in records:kinds[row['reason']]=kinds.get(row['reason'],0)+1
    executed=[x for x in records if x['reason']=='build-script-executed' and 'trnm-sqlite-io-boundary' in x['package_id']]
    a.require(len(records)==report_raw['records'] and kinds==report_raw['record_types'] and len(executed)==1
              and Path(executed[0]['out_dir']).parent/'output'==raw_path,
              'final combined actual Cargo build-executed raw output path differs')
    return names|{M15_REPORT,M15_CURRENT_REPORT,prior_current["path"]}
