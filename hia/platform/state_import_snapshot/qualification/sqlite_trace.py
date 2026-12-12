"""Read complete SQLite call/return records without admitting strict closure."""
from __future__ import annotations
import struct
from pathlib import Path
from hia.platform.task_kernel.build_provider import identity, need

MODES=('passive','commit-interrupt','commit-authorization-denied')
FIELDS=('sequence','event','phase','mode','statement','database','code','system_errno','sql_bytes',
        'live_statements','autocommit','progress_calls','faults','auxiliary')
HEADER=struct.Struct('<8s14Q')
UNKNOWN=(1<<64)-1

def sql(row):
    return bytes.fromhex(row['sql_hex']).rstrip(b'\0; \r\n\t').lstrip(b' \r\n\t')

def decode_events(path,mode):
    raw=Path(path).read_bytes();at=0;rows=[]
    need(mode in MODES,'Unknown SQLite observation mode')
    while at<len(raw):
        start=at
        need(at+HEADER.size<=len(raw),'Truncated actual SQLite record')
        value=HEADER.unpack_from(raw,at);at+=HEADER.size
        need(value[0]==b'SQLQ0002','Wrong SQLite trace ABI')
        row=dict(zip(FIELDS,value[1:]));n=row['sql_bytes']
        need(n<8192 and at+n<=len(raw),'Truncated actual SQL')
        text=raw[at:at+n];at+=n;row['sql_hex']=text.hex()
        row['sql_utf8']=text.decode('utf-8','backslashreplace');row.update(file_offset=start,file_end=at);rows.append(row)
        need(row['sequence']==len(rows) and row['mode']==MODES.index(mode)
             and row['event'] in range(1,14) and row['phase'] in (0,1),
             'SQLite trace sequence, mode or event drift')
    need(rows and rows[0]['event']==11 and rows[-1]['event']==12
         and sum(row['event']==11 for row in rows)==sum(row['event']==12 for row in rows)==1,
         'Missing or repeated actual SQLite start/finish')
    need(rows[-1]['code']==0 and rows[-1]['auxiliary']==0,
         'Observer error or live/zombie SQLite connection')
    return rows

def audit_events(path,mode,lane):
    """Verify observed call pairs, external owners, error and cleanup prefixes.

    This deliberately accepts only the successful-open, closed-schema cases
    executed here. It makes no claim about failed-open non-null handles.
    """
    need(lane in ('original','native'),'Unknown SQLite observation lane')
    rows=decode_events(path,mode);stack=[];databases={};statements={};pairs=[]
    internal_observations=[]
    for row in rows:
        event=row['event']
        if event>7:
            if event in (8,9,10,13):
                need(stack,'Fixture callback outside an actual SQLite call')
                active=stack[-1]
                need(active['event']==(3 if mode=='commit-interrupt' else 2),
                     'Fixture ran at an unexpected actual SQL boundary')
                if event in (8,9):need(row['database']==active['database'],'Fixture connection changed')
            else:need(not stack,'SQLite start/finish inside an unfinished call')
            continue
        if row['phase']==0:
            depth=len(stack);stack.append(row);db,stmt=row['database'],row['statement']
            if event==7:
                need(depth==0 and db==stmt==0,'Open entry already owns a SQLite handle')
            elif event==4 and stmt==0:
                need(db==0 and row['live_statements']==UNKNOWN,'Null finalize changed a connection')
            else:
                need(db in databases,'SQLite call uses an unowned or closed connection')
                need(row['live_statements']!=UNKNOWN and row['autocommit'] in (0,1),
                     'Invalid live connection observation')
                if depth==0:
                    count=sum(value['db']==db for value in statements.values())
                    need(row['live_statements']>=count,'SQLite lost an externally owned statement')
                    if event in (3,4):
                        need(stmt in statements and statements[stmt]['db']==db
                             and statements[stmt]['sql']==sql(row),'External statement identity or SQL changed')
                    if event in (5,6):
                        need(row['live_statements']==count==0,'Selected late case closed an unfinished statement')
            continue
        need(stack and stack[-1]['event']==event,'Missing SQLite call entry')
        before=stack.pop();depth=len(stack)
        need(before['sql_hex']==row['sql_hex'] and before['auxiliary']==row['auxiliary'],
             'SQLite call arguments changed in the actual return record')
        need(event==7 or before['database']==row['database'],'SQLite database argument changed')
        db,stmt=row['database'],row['statement'];code=row['code']
        if event in (3,4):need(stmt==before['statement'],'SQLite statement argument changed')
        # SQLite may invoke wrapped APIs internally while preparing a schema.
        # The amalgamation also has inlined/internal calls with no external
        # wrapper boundary. Retain those nested observations; do not invent a
        # complete private SQLite ownership graph from an external ABI trace.
        if depth:
            need(db==0 or db in databases,'Nested SQLite call lost its live connection')
            internal_observations.append({'before':before['sequence'],'after':row['sequence'],
                                          'event':event,'depth':depth,'code':code})
        elif event==7:
            need(code==0 and db and db not in databases and stmt==0,
                 'Selected late case did not open a new valid SQLite connection')
            databases[db]={'opened_at':row['sequence']}
        elif event in (1,2):
            if code==0 and stmt:
                need(stmt not in statements,'Prepared statement address still externally owned')
                statements[stmt]={'db':db,'sql':sql(row),'last_step':None}
            else:need(stmt==0 and code in (0,23),'Unexpected actual preparation outcome')
        elif event in (3,4):
            if stmt:
                need(stmt in statements,'External return uses a destroyed statement')
                if event==3:
                    need(code in (100,101,9),'Unexpected actual step result')
                    statements[stmt]['last_step']=code
                else:
                    need(code==(9 if statements[stmt]['last_step']==9 else 0),
                         'Finalize did not preserve the real latest step error')
                    del statements[stmt]
            else:need(event==4 and code==0,'Invalid null finalize return')
        elif event in (5,6):
            need(code==0,'Selected cases require real successful cleanup, not a claimed CLOSE failure')
            need(db in databases and not any(value['db']==db for value in statements.values()),
                 'Connection cleanup left an externally owned statement')
            del databases[db]
        if db in databases:
            count=sum(value['db']==db for value in statements.values())
            need(row['live_statements']!=UNKNOWN and row['autocommit'] in (0,1)
                 and (depth>0 or row['live_statements']>=count),
                 'Actual SQLite return lost an externally owned resource')
        else:
            need(row['live_statements']==row['autocommit']==UNKNOWN,
                 'Observer inspected an absent or successfully closed connection')
        pairs.append({'event':event,'depth':depth,'before':before,'after':row})
    need(not stack and not databases and not statements,'Incomplete external SQLite cleanup prefix')
    armed=[r for r in rows if r['event']==8];disarmed=[r for r in rows if r['event']==9]
    progress=[r for r in rows if r['event']==10];authorizations=[r for r in rows if r['event']==13]
    commits=[p for p in pairs if p['depth']==0 and sql(p['after'])==b'COMMIT']
    actual=[(p['event'],p['after']['code']) for p in commits]
    if mode=='passive':
        required=[(2,0),(3,101),(4,0)]*(2 if lane=='original' else 1)
        need(not armed and not disarmed and not progress and not authorizations
             and rows[-1]['faults']==0,'Passive observation activated a fixture')
    else:
        need(len(armed)==len(disarmed)==rows[-1]['faults']==1,
             'The actual permitted fixture was not reached and removed exactly once')
        need(armed[0]['sequence']<disarmed[0]['sequence'],'Fixture removal preceded registration')
        if mode=='commit-interrupt':
            required=[(2,0),(3,9),(4,9)]
            need(len(progress)==rows[-1]['progress_calls']==1 and progress[0]['code']==1
                 and not authorizations,'Actual progress callback did not cancel exactly once')
        else:
            required=[(2,23)]
            need(not progress and rows[-1]['progress_calls']==0 and len(authorizations)==1
                 and authorizations[0]['code']==1 and authorizations[0]['auxiliary']==22
                 and sql(authorizations[0])==b'COMMIT','Actual SQLite authorization denial missing')
    need(actual==required,'Real COMMIT/FINALIZE error or success chain differs')
    closes=[p for p in pairs if p['depth']==0 and p['event'] in (5,6)]
    need(len(closes)==(2 if mode=='passive' and lane=='original' else 1),
         'Wrong number of actual connection close operations')
    need(all(p['event']==(6 if lane=='native' and mode!='passive' else 5)
             and p['before']['live_statements']==0 for p in closes),'Wrong real cleanup API or cursor state')
    rollbacks=[p for p in pairs if p['depth']==0 and sql(p['after'])==b'ROLLBACK']
    if lane=='original' and mode!='passive':
        need([(p['event'],p['after']['code']) for p in rollbacks]==[(2,0),(3,101),(4,0)],
             'Unchanged original transaction destructor did not really roll back')
        need(rollbacks[0]['before']['sequence']>commits[-1]['after']['sequence']
             and rollbacks[-1]['after']['sequence']<closes[0]['before']['sequence'],
             'Original rollback/connection-close order differs')
    else:need(not rollbacks,'Unexpected explicit rollback in selected actual trace')
    expected_auto=0 if lane=='native' and mode!='passive' else 1
    need(all(p['before']['autocommit']==expected_auto for p in closes),'Real close transaction state differs')
    if lane=='original':
        selected=[p for p in pairs if p['depth']==0 and b'FROM migration_delta_rows_v0 ORDER BY' in sql(p['after'])]
        need(selected,'No unchanged original full-row SELECT')
        steps=[p for p in selected if p['event']==3]
        scans=2 if mode=='passive' else 1
        need([p['after']['code'] for p in steps]==([100]*6+[101])*scans,
             'Original COMMIT case did not finish every one of the six complete rows')
        need(sum(p['event']==4 and p['after']['code']==0 for p in selected)==scans,
             'Original full-row cursor did not finalize before COMMIT')
    return {'records':rows,'pairs':pairs,'nested_observations':internal_observations,'commit_results':actual,
            'close_results':[{'api':'sqlite3_close_v2' if p['event']==6 else 'sqlite3_close',
                 'return_code':p['after']['code'],'live_statements_before':p['before']['live_statements'],
                 'autocommit_before':p['before']['autocommit'],
                 'before_sequence':p['before']['sequence'],'after_sequence':p['after']['sequence']} for p in closes],
            'original_explicit_rollback':bool(rollbacks),'live_external_handles_after':0,'complete_internal_sqlite_call_graph_claimed':False,
            'independent_close_failure_observed':False,'raw':identity(path)}
