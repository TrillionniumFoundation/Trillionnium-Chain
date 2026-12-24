"""Validate native packets, private states, SQLite lifetimes and real service exchanges."""
import json
from pathlib import Path
from hia.platform.generation_sqlite_readback_owned_witness_v18.binding import need,identity,read
from hia.platform.generation_sqlite_readback_current_v11 import qualify as original
from hia.platform.generation_sqlite_readback_v8.wire import publication as admit_publication
def load(path):return json.loads(read(Path(path)))
def u64(raw,at=0):return int.from_bytes(raw[at:at+8],'little')
def capture(directory,name):
    need(type(name) is str and Path(name).name==name,'Actual bare audit filename required')
    return read(directory/name)
def witness(directory,observed,transcripts,used,operation,*,implicit=False,previous=None,next_point=None):
    audit=load(directory/('witness-audit.json' if implicit else 'audit.json'))
    effects=load(directory/('witness-effects.json' if implicit else 'effects.json'))
    wanted=[1,1,2,1,4,1] if operation==1 else [1,1,2,1,4]
    need([r['action'] for r in effects]==wanted,'Only real clock/entropy/transport effects are admitted')
    for effect in effects:
        need(effect['real_instant_epoch'] is True and 'error' not in effect
             and type(effect['start_ns']) is int and type(effect['end_ns']) is int
             and 0<=effect['start_ns']<=effect['end_ns']
             and effect['elapsed_ns']==effect['end_ns']-effect['start_ns'],
             'Actual physical effect timing differs')
    transport=bytes.fromhex(effects[4]['request']);request=transport[8:]
    need(request.hex() in transcripts and request.hex() not in used,'Actual native service request is missing or reused')
    exchange=transcripts[request.hex()];reply=bytes.fromhex(exchange['reply']);used.add(request.hex())
    need(exchange['client'] in ('native-owned-hot','native-owned-cold') and request[4]==operation
         and bytes.fromhex(effects[4]['response'])==reply
         and bytes.fromhex(effects[2]['response'])==request[213:245],
         'Actual native entropy/transport bytes differ from real service')
    if operation==1:need(request[69:213]==bytes(144),'Current carried CAS points')
    else:
        need(previous is not None and next_point is not None
             and request[69:141]==previous and request[141:213]==next_point
             and reply[68:140]==next_point and exchange['client']=='native-owned-hot',
             'Actual live authenticated matching CAS points differ')
    offsets={'phase':0,'action':8,'request_bytes':16,'publication_bytes':24,
        'status':32,'unavailable':40,'initialized':48,'has_last_verified':56,
        'until_ns':64,'actual_clock_ns':72,'transport_entered':80}
    for row in audit:
        raw=capture(directory,row['raw_file']);state=capture(directory,row['state_file'])
        need(identity(raw)==row['raw'] and identity(state)==row['state'] and len(state)==16384
             and all(row[k]==u64(state,at) for k,at in offsets.items())
             and row['last_verified']==state[256:328].hex() and row['candidate']==state[328:400].hex(),
             'Actual native private state differs from retained bytes')
    stages=[r for r in audit if r['event']==11]
    phases=[1,2,3,4,5,6,7,8,0] if operation==1 else [1,2,3,4,5,6,7,0]
    need([r['phase'] for r in stages]==phases and len(audit)==(35 if operation==1 else 31)
         and stages[5]['transport_entered']==0 and stages[6]['transport_entered']==1,
         'Complete actual request continuation or transport latch differs')
    native_crypto=[r['action'] for r in audit if r['event']==20 and r['action'] in (3,5)]
    need(native_crypto==[3,5] and observed['native_crypto_actions']==[3,5]
         and observed['host_signing_or_verification_callbacks']==0,'Actual native crypto was delegated')
    for action,wanted_in,wanted_out in (
        (3,b'TRNM/PNQ2/external-owner-witness/request/v1\0'+request[:245],request[245:]),
        (5,b'TRNM/PNQ2/external-owner-witness/reply/v1\0'+reply,bytes(8))):
        before=[r for r in audit if r['event']==20 and r['action']==action]
        after=[r for r in audit if r['event']==21 and r['action']==action]
        need(len(before)==len(after)==1 and capture(directory,before[0]['raw_file'])==wanted_in
             and capture(directory,after[0]['raw_file'])==wanted_out,
             'Actual native cryptographic input/output differs')
    clocks=[int.from_bytes(bytes.fromhex(r['response']),'little') for r in effects if r['action']==1]
    deadline=clocks[0]+250000000
    need(clocks==sorted(clocks) and len(clocks)==(4 if operation==1 else 3)
         and all(now<deadline for now in clocks[1:]) and u64(transport)==deadline
         and observed['real_clock_readings']==clocks and observed['deadline_ns']==deadline
         and observed['unavailable']==0 and observed['hia_calls']==len(phases)
         and observed['physical_effects']==len(effects),'Original fixed common-epoch deadline or census changed')
    point=reply[68:140]
    need(stages[-1]['phase']==0 and stages[-1]['unavailable']==0
         and stages[-1]['has_last_verified']==1 and stages[-1]['publication_bytes']==72
         and stages[-1]['last_verified']==point.hex(),'Complete authenticated point was not retained')
    if implicit:
        packet=bytes.fromhex(observed['wire'])
        need(observed['result']=='native_authenticated_current' and packet==bytes(8)+point,
             'HIA Current framing replaced the actual full native receipt')
    else:
        packet=capture(directory,'input.bin');output=capture(directory,'output.bin')
        outcome=load(directory/'call-outcome.json')
        need(outcome=={'code':0,'unavailable':0,'input':identity(packet),'output':identity(output),
             'request_unchanged':True,'output_guard_unchanged':True,'elapsed_ns':observed['elapsed_ns']},
             'Actual pre-assertion public request outcome differs')
        need(len(packet)==168 and packet[:4]==b'WRQ1' and int.from_bytes(packet[4:8],'little')==operation
             and packet[8:24]==bytes(16) and packet[24:96]==(previous or bytes(72))
             and packet[96:168]==(next_point or bytes(72))
             and output==point+bytes([0xa5])*17 and observed['checkpoint']==point.hex()
             and observed['code']==0 and observed['operation']==operation and observed['output_guard_unchanged'],
             'Actual guarded public request/point packet differs')
    return {'point':point,'hia_calls':len(stages),'crypto':2,'physical':len(effects),'clocks':len(clocks)}

def validate(directory,value):
    directory=Path(directory)
    need(value['schema']=='trnm.owned-witness-readback-normal.v18'
         and value['status']=='NORMAL_SCENARIO_PASS' and value['candidate'] is True
         and tuple(r['case'] for r in value['cases'])==original.CASE_NAMES
         and tuple(r['case'] for r in value['request_pairs'])==('append','cancel','prestop'),
         'Complete actual normal readback/request roster differs')
    for name in ('actual_mldsa65_signing_and_verification','actual_unix_stream','actual_durable_witness',
                 'actual_cold_service_reopen_with_retained_authenticated_head','native_owned_constructor_in_readback',
                 'native_current_protocol_in_readback','rust_v3_mutation_fixture_retained','current_original_none_only'):
        need(value[name] is True,'Actual composition boundary missing: '+name)
    for name in ('authenticated_client_retained','canonical_auth_constructor_retained',
                 'retained_rust_current_in_native_readback','external_authenticated_current_provider',
                 'inherited_deadline_migrated','full_constructor_error_domain_qualified',
                 'new_durable_successor_created_by_native_composition','external_independent_administration_qualified',
                 'cold_historical_cas_retry_accepted','current_is_a_lease'):
        need(value[name] is False,'Unqualified scope was promoted: '+name)
    counts={'native_readback_current_calls':7,'native_explicit_current_calls':3,
        'native_matching_advance_calls':3,'original_public_readback_current_calls':0,
        'original_public_witness_current_comparison_calls':6,'original_public_witness_advance_comparison_calls':3,
        'actual_owned_context_closes':2,'actual_service_exchanges':31,
        'host_signing_or_verification_callbacks':0,'proof_callbacks_executed':0}
    need(all(value[k]==v for k,v in counts.items()),'Actual normal request/owner census differs')
    transcript=load(directory/'actual-witness-transcript.json');transcripts={}
    need(len(transcript)==31,'Complete actual service transcript missing')
    for exchange in transcript:
        request=bytes.fromhex(exchange['request']);reply=bytes.fromhex(exchange['reply'])
        need(exchange['actual_unix_stream'] is True and 'error' not in exchange
             and len(request)==3554 and len(reply)==3481 and request[:4]==b'PWR1' and reply[:4]==b'PWS1'
             and request[4] in (1,2) and request[5:69]==reply[4:68]
             and request[213:245]==reply[140:172] and any(request[213:245])
             and request.hex() not in transcripts,'Actual signed challenge/binding transcript differs')
        transcripts[request.hex()]=exchange
    selected=[r for r in transcript if r['client'] in ('native-owned-hot','native-owned-cold')]
    need([bytes.fromhex(r['request'])[4] for r in selected]==[1,1,1,2,1,1,2,1,2,1,1,1,1]
         and [r['client'] for r in selected]==['native-owned-hot']*10+['native-owned-cold']*3,
         'Actual persistent-owner request order differs')
    used=set();observations=[];sequences=[]
    need(tuple(r['status'] for r in value['cases'])==(0,0,0,0,0,108,0),'Original ordinary/unknown outcomes differ')
    for index,row in enumerate(value['cases']):
        case=directory/(str(index).zfill(2)+'-'+row['case'])
        child=load(case/'result.json')
        need({**child,'case':row['case']}==row,'Actual readback child result differs from aggregate')
        need(row['fenced']==0 and row['input_and_output_guards'] and row['native_step_calls']==4
             and row['native_witness_step_calls']==9 and row['native_physical_effect_calls']==6
             and len(row['actual_witness_calls'])==1 and row['fixture_fds_before']==row['fixture_fds_after'],
             'Actual composed readback/lifetime census differs')
        one=witness(case,row['actual_witness_calls'][0],transcripts,used,1,implicit=True)
        observations.append(one);point=one['point'];sequences.append(int.from_bytes(point[:8],'big'))
        callback=bytes(8)+point
        need(identity(callback)==row['native_current_bridge_packet'],'Actual HIA callback identity differs')
        snapshots=[];snapshot_payloads=[];bridges=[];telemetry=[];stages=[]
        for entry in row['audit']:
            raw=capture(case,entry['raw_file']);state=capture(case,entry['state_file'])
            need(identity(raw)==entry['raw'] and identity(state)==entry['state'] and len(state)==65536
                 and entry['phase']==u64(state) and entry['action']==u64(state,8)
                 and entry['status']==u64(state,32) and entry['fenced']==u64(state,40)
                 and entry['checkpoint_first']==state[64:136].hex()
                 and entry['checkpoint_second']==state[136:208].hex()
                 and entry['context']==state[208:272].hex(),'Actual SQLite readback state differs')
            if entry['event']==20:
                extent=u64(raw,24)
                need(len(raw)==1048576 and u64(raw)==23 and u64(raw,8)==3 and u64(raw,248)==0
                     and 172<=extent<=1044480,
                     'Actual physical readonly snapshot did not close')
                snapshots.append(entry)
                snapshot_payloads.append(raw[4096:4096+extent])
            if entry['event']==10 and len(raw)==80:bridges.append(raw)
            if entry['event']==21:
                actual=[u64(raw,i*8) for i in range(4)]
                need(len(raw)==32 and actual==entry['telemetry'] and actual[0]==1 and actual[2:]==[0,1]
                     and 1<=actual[1]<=196640,'Actual provider reset/free or budget differs')
                telemetry.append(actual)
            if entry['event']==11:stages.append(entry)
        need([r['phase'] for r in snapshots]==[1,3] and bridges==[callback]
             and len(telemetry)==2 and len(stages)==4 and stages[-1]['phase']==0
             and stages[-1]['checkpoint_first']==stages[-1]['checkpoint_second']==point.hex()
             and stages[-1]['fenced']==0 and sum(t[1] for t in telemetry)==row['native_leaf_calls'],
             'V17 authenticated receipt did not continue through both V11 snapshots')
        query=capture(case,'query.raw');publication=capture(case,'publication.raw')
        need(query==bytes.fromhex(row['query'])+bytes([0xa5])*17
             and len(publication)==6238 and identity(publication)==row['publication'],
             'Actual guarded readback query/output differs')
        if row['status']==0:
            length=112+int.from_bytes(publication[4:8],'little')
            need(720<=length<=6221 and row['publication_bytes']==length
                 and publication[112:length].hex()==row['body']
                 and publication[length:]==bytes([0xa5])*(len(publication)-length),
                 'Complete native GRB8 publication differs')
            need(snapshot_payloads[0][:32]==snapshot_payloads[1][:32],
                 'Actual captured journal identity changed between readonly snapshots')
            fields=admit_publication(publication[:length],expected_journal=snapshot_payloads[0][:32],
                expected_query=bytes.fromhex(row['query']),expected_snapshot=snapshot_payloads[1])
            need(b''.join(fields.values()).hex()==row['body'],
                 'Unchanged original GRB8 field admission differs from the actual publication')
        else:
            need(row['publication_bytes']==0 and row['body']==''
                 and publication==bytes([0xa5])*len(publication),'Unknown readback published output')
    need(sequences==[2,2,3,4,4,4,4],'Actual original journal/checkpoint sequence differs')
    for pair in value['request_pairs']:
        case=directory/('request-'+pair['case']);need(load(case/'result.json')==pair,'Actual request pair aggregate differs')
        previous=bytes.fromhex(pair['previous']);next_point=bytes.fromhex(pair['next'])
        need(len(previous)==len(next_point)==72 and int.from_bytes(previous[:8],'big')+1==int.from_bytes(next_point[:8],'big'),
             'Actual adjacent retry point extent differs')
        for name,operation,prev,nxt in (('advance',2,previous,next_point),('current',1,None,None)):
            entry=pair[name];need(load(case/name/'result.json')==entry,'Actual request child result differs')
            one=witness(case/name,entry,transcripts,used,operation,previous=prev,next_point=nxt)
            need(one['point']==next_point,'Same native owner did not retain the matching CAS point')
            observations.append(one)
        need(pair['same_native_owner'] is True and pair['matching_retry_of_existing_successor'] is True
             and pair['service_lifetime']=='original-live-before-reopen'
             and pair['new_durable_successor_created'] is False and pair['durable_bytes_unchanged'] is True
             and pair['actual_original_public_advance_calls']==1 and pair['actual_original_public_current_calls']==2
             and pair['original_before']==pair['original_after']==next_point.hex()
             and pair['durable_before']==pair['durable_after']
             and pair['durable_before']['sequence']==int.from_bytes(next_point[:8],'big')
             and pair['durable_before']['root']==next_point[8:].hex(),
             'Complete actual independent public CAS/Current comparison differs')
        original_calls=[r for r in transcript if r['client']=='original-cas-comparison-'+pair['case']]
        need([bytes.fromhex(r['request'])[4] for r in original_calls]==[1,2,1]
             and all(bytes.fromhex(r['reply'])[68:140]==next_point for r in original_calls)
             and bytes.fromhex(original_calls[1]['request'])[69:213]==previous+next_point,
             'Actual independent original public comparison did not execute all three exchanges')
    need(used=={r['request'] for r in selected},'An actual native service exchange was omitted')
    census={k:sum(r[k] for r in observations) for k in ('hia_calls','crypto','physical','clocks')}
    need(census=={'hia_calls':114,'crypto':26,'physical':75,'clocks':49},'Complete actual native protocol census differs')
    closes={p.name:load(p) for p in directory.glob('owner-*.close.json')}
    need(set(closes)=={'owner-native-owned-hot.close.json','owner-native-owned-cold.close.json'},
         'Both actual owned context close receipts are required')
    need(all(r['close_status']==0 and r['physical_context_destructors']==1
             and r['reentrant_close_results']==[107,107,107,107,107]
             and r['reentrant_input_output_guards_unchanged'] is True
             and r['actual_native_key_and_verifier_owners'] is True
             and r['readback_then_witness_then_physical_context'] is True for r in closes.values())
         and closes['owner-native-owned-hot.close.json']['physical_calls']==57
         and closes['owner-native-owned-cold.close.json']['physical_calls']==18,
         'Actual close ownership sequence differs')
    return {'native_current_calls':10,'native_advance_calls':3,'native_readback_calls':7,
        'native_readback_hia_calls':28,'native_witness_hia_calls':114,'native_crypto_effects':26,
        'native_physical_callback_calls':75,'native_clock_calls':49,'native_context_closes':2,
        'actual_service_exchanges':31,'transcript':identity(read(directory/'actual-witness-transcript.json'))}
