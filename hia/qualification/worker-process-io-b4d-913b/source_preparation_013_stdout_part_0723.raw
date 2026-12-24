"""V7 current five transport native profiles with independently actual final-lock
ordinary tests and raw output, retaining all five earlier machine archives."""
from __future__ import annotations
from pathlib import Path
import re
from hia.platform.node_initialization_successor_v3 import admission as a
from hia.platform.node_initialization_successor_v6 import machine_admission as m6
M04_CURRENT_REPORT='hia/qualification/socket-platform-wave12-combined-c6cc-dot/report.json'
M04_CURRENT_PROFILE_COUNTS=m6.M04_CURRENT_PROFILE_COUNTS
M04_CURRENT_DYNAMIC_COUNTS=m6.M04_CURRENT_DYNAMIC_COUNTS
M04_PROFILES=m6.M04_PROFILES

def verify_m04_current_report(root,scope,prior_scope,expected_map,old_map,locators,parent,parent_tree,parallel_locator):
    from collections import Counter
    raw=a.read_regular(root,M04_CURRENT_REPORT)[0];j=a.json_exact(raw)
    a.require(j['schema']=='trnm.socket-platform-wave12-combined-c6cc-qualification.v1'
              and j['status']=='PASS_CURRENT_M04_SCOPED' and j['parent_commit']==parent
              and j['parent_tree']==parent_tree and j['ordinary_profile_passes']==M04_CURRENT_PROFILE_COUNTS
              and j['strict_all_five'] is True and j['strict_default'] is True
              and all(j[k] is False for k in ('production_activation','retirement_accepted','whole_node_qualified')),
              'M04 exact current ordinary qualification scope differs')
    old=j['prior_v6_actual'];a.require(old['path']==m6.M04_CURRENT_REPORT
              and {k:old[k] for k in ('bytes','sha256')}==old_map[old['path']]
              and a.identity(a.read_regular(root,old['path'])[0])==old_map[old['path']],
              'retained prior V6 actual socket scope differs')
    v=j['parallel_peer_and_all_five'];a.require(v['actual_runs']==20 and v['all_tests_passed']==480 and v['failed_runs']==0,
              'current actual M04 peer/all-five parallel counts differ')
    p=Path(parallel_locator['output']);parallel=a.read_regular(p.parent,p.name)[0]
    a.require(a.identity(parallel)==v['raw'] and a.json_exact(parallel)==v['rows']
              and len(v['rows'])==20 and {(x['profile'],x['iteration']) for x in v['rows']}=={(mode,i) for mode in ('peer','all-five') for i in range(1,11)}
              and all(x['returncode']==0 and x['passed']==(19 if x['profile']=='peer' else 29) for x in v['rows']),
              'actual current raw 20 parallel peer/all-five process proof differs')
    names={M04_CURRENT_REPORT,old['path']}
    for role,record in scope['transport'].items():
        a.require(all(record[k]==prior_scope['transport'][role][k] for k in ('path','encoded','archive','members')),
                  'retained all five prior M04 machine archive identities differ '+role)
    names.update(m6.verify_transport(root,scope['transport'],prior_scope['transport'],expected_map))
    a.require(set(j['archives'])=={x['stem'] for x in M04_PROFILES.values()},'M04 current report exact archive role count differs')
    for role,spec in M04_PROFILES.items():
        rec=scope['transport'][role];observed=j['archives'][spec['stem']]
        a.require(observed['archive']==rec['archive'] and observed['encoded']==rec['encoded']
                  and observed['manifest']==rec['receipt']['identity'] and list(observed['source_pins'])==spec['sources'],
                  'M04 current report native archive/manifest/source identities differ '+role)
        names.update(m6.verify_current_sources(root,observed['source_pins'],expected_map))
    a.require(set(j['raw_roles'])==set(M04_CURRENT_DYNAMIC_COUNTS),'M04 current actual raw profile roster differs')
    for label,count in M04_CURRENT_DYNAMIC_COUNTS.items():
        role='transport-'+('combined' if label=='all-five' else label);row=scope['dynamic_inputs'][role];loc=locators[role]
        report=j['raw_roles'][label]
        a.require(set(loc)=={'producer_root','output','cargo_output'},'M04 current actual Cargo producer locator fields differ')
        cargo_p=Path(loc['cargo_output']);cargo=a.read_regular(cargo_p.parent,cargo_p.name)[0]
        a.require(a.identity(cargo)==report['raw'],'M04 actual Cargo JSON stream differs '+role)
        records=[a.json_exact(line.encode()) for line in cargo.decode('utf-8').splitlines()]
        kinds=dict(Counter(x['reason'] for x in records));package=loc['producer_root']+'/trillionnium/crates/trnm-transport'
        actual=[x for x in records if x['reason']=='build-script-executed' and x['package_id']=='path+file://'+package+'#0.1.0']
        a.require(len(records)==report['records'] and kinds==report['record_types'] and len(actual)==1
                  and sum(x['reason']=='build-finished' and x['success'] is True for x in records)==1,
                  'M04 raw actual Cargo selected build records differ '+role)
        record=actual[0];out=Path(record['out_dir']).parent/'output'
        a.require(out==Path(loc['output']) and sorted(record['cfgs'])==row['cfgs']==sorted(report['cfgs'])
                  and sorted(record['linked_libs'])==row['link_libs']==sorted(report['linked_libs']),
                  'M04 current raw Cargo build-script output identity/selected cfg differs '+role)
        output=a.read_regular(out.parent,out.name)[0]
        a.require(a.identity(output)==row['raw']==report['build_output'],'M04 current actual build output commitment differs '+role)
        observed=[]
        for line in output.decode('utf-8').splitlines():
            match=re.fullmatch(r'cargo::?rerun-if-changed=(.*)',line)
            if not match:continue
            n=a.resolve_rerun(loc['producer_root'],'trillionnium/crates/trnm-transport',match[1])
            current=a.identity(a.read_regular(root,n)[0]);producer=a.identity(a.read_regular(Path(loc['producer_root']),n)[0])
            a.require(n in expected_map and current==expected_map[n]==producer,'M04 actual current dynamic source mismatch '+n)
            observed.append({'path':n,**current});names.add(n)
        a.require(len(observed)==count==row['rerun_line_count'] and observed==report['rerun_rows'],
                  'M04 exact ordered actual dynamic source rows differ '+role)
    return names
