"""Validate complete real-service captures and independent original results."""
import json
from pathlib import Path
from hia.platform.generation_witness_constructor_v17.binding import need,identity,read

def file_identity(path):return identity(read(path))
def read_json(path):return json.loads(read(path))

def validate(directory,row,native):
    need(row['schema']=='trnm.witness-constructor-normal.v17' and row['status']=='NORMAL_SCENARIO_PASS'
         and row['candidate'] is native and row['actual_service_exchanges']==11
         and len(row['cases'])==7 and len(row['advances'])==3,'Actual normal scenario census differs')
    need(row['actual_mldsa65_signing_selfverify_and_verification'] and row['actual_unix_stream']
         and row['actual_durable_witness'] and row['actual_cold_reopen_with_authenticated_retained_point']
         and row['original_deadline_ns']==250000000 and row['matching_cas_path_executed']
         and not row['full_original_constructor_retired'] and not row['external_independent_administration_qualified'],
         'Actual authority or retained boundary differs')
    transcript=read_json(directory/'actual-witness-transcript.json');current=[];advances=[]
    need(len(transcript)==11,'Complete actual service transcript missing')
    for exchange in transcript:
        request=bytes.fromhex(exchange['request']);reply=bytes.fromhex(exchange['reply'])
        need(exchange['actual_unix_stream'] and 'error' not in exchange and len(request)==3554 and len(reply)==3481
             and request[:4]==b'PWR1' and reply[:4]==b'PWS1' and request[4] in (1,2)
             and request[5:69]==reply[4:68] and request[213:245]==reply[140:172] and any(request[213:245]),
             'Actual signed witness transcript differs')
        if exchange['client'] in ('current-hot','current-cold'):
            need(request[4]==1 and request[69:213]==bytes(144),'Actual Current request body differs')
            current.append((request,reply))
        elif exchange['client']=='state-advancer':
            need(request[4]==2,'Actual CAS operation differs');advances.append((request,reply))
    need(len(current)==7 and len(advances)==3,'Actual Current/CAS transcript roster differs')
    exchanges=dict(zip([r['case'] for r in row['cases']+row['advances']],current+advances))
    for entry in row['cases']+row['advances']:
        need(bytes.fromhex(entry['checkpoint'])==exchanges[entry['case']][1][68:140],
             'Actual authenticated receipt checkpoint differs')
    for entry in row['cases']:
        need(entry['durable_before']==entry['durable_after'] and entry['durable_bytes_unchanged'],
             'Current changed actual durable state')
    if not native:
        need(row['original_public_current_comparison_calls']==7 and row['original_public_advance_comparison_calls']==3
             and all(r['actual_original_public_current'] for r in row['cases'])
             and all(r['actual_original_public_advance'] for r in row['advances']),'Actual public original methods missing')
        return
    need(row['native_current_calls']==7 and row['native_advance_calls']==3 and row['native_hia_calls']==87
         and row['native_physical_callback_calls']==57 and row['native_crypto_effects']==20
         and row['native_effects_total']==77 and row['actual_native_owner_context_closes']==3,
         'Actual native owner/effect census differs')
    calls=crypto=physical=0
    for entry in row['cases']+row['advances']:
        label=entry['case'];case_dir=directory/label
        if entry['operation']==1:
            paths=list(directory.glob('[0-9][0-9]-'+label));need(len(paths)==1,'Actual Current evidence path differs');case_dir=paths[0]
        audit=read_json(case_dir/'audit.json');effects=read_json(case_dir/'effects.json')
        for capture in audit:
            need(file_identity(case_dir/capture['raw_file'])==capture['raw']
                 and file_identity(case_dir/capture['state_file'])==capture['state'],'Actual raw native audit capture changed')
            state=(case_dir/capture['state_file']).read_bytes()
            need(len(state)==16384 and capture['phase']==int.from_bytes(state[:8],'little')
                 and capture['last_verified']==state[256:328].hex(),'Actual private state telemetry differs')
        need(entry['code']==0 and entry['unavailable']==0 and entry['output_guard_unchanged']
             and entry['host_signing_or_verification_callbacks']==0 and entry['native_crypto_actions']==[3,5],
             'Actual native owned request failed or delegated crypto')
        need([r['action'] for r in effects]==([1,1,2,1,4,1] if entry['operation']==1 else [1,1,2,1,4]),
             'Actual physical provider accepted a crypto action')
        for effect in effects:
            need(effect['real_instant_epoch'] and 'error' not in effect and effect['elapsed_ns']==effect['end_ns']-effect['start_ns'],
                 'Actual physical timing or effect failed')
        need([r['action'] for r in audit if r['event']==20 and r['action'] in (3,5)]==[3,5],
             'Both private native crypto branches were not observed')
        request,reply=exchanges[label]
        need(bytes.fromhex(effects[2]['response'])==request[213:245]
             and bytes.fromhex(effects[4]['request'])[8:]==request
             and bytes.fromhex(effects[4]['response'])==reply,'Actual entropy/transport bytes were replaced')
        for action,wanted_in,wanted_out in (
            (3,b'TRNM/PNQ2/external-owner-witness/request/v1\0'+request[:245],request[245:]),
            (5,b'TRNM/PNQ2/external-owner-witness/reply/v1\0'+reply,bytes(8))):
            before=[r for r in audit if r['event']==20 and r['action']==action]
            after=[r for r in audit if r['event']==21 and r['action']==action]
            need(len(before)==len(after)==1 and (case_dir/before[0]['raw_file']).read_bytes()==wanted_in
                 and (case_dir/after[0]['raw_file']).read_bytes()==wanted_out,
                 'Actual internal native cryptographic input/output differs')
        actual=(case_dir/'output.bin').read_bytes()
        need(actual[:72].hex()==entry['checkpoint'] and actual[72:]==bytes([0xa5])*17,
             'Actual guarded native checkpoint publication differs')
        calls+=sum(r['event']==11 for r in audit);crypto+=2;physical+=len(effects)
    need((calls,crypto,physical)==(87,20,57),'Complete raw native protocol census differs')
    closes=list(directory.glob('owner-*.close.json'));need(len(closes)==3,'Actual owned context closes missing')
    need(all(read_json(p)['close_status']==0 and read_json(p)['physical_context_destructors']==1 for p in closes),
         'Actual transport context destructor count differs')

def compare(candidate,original):
    comparisons=[]
    for name in ('cases','advances'):
        need(len(candidate[name])==len(original[name]),'Actual independent oracle roster differs')
        for left,right in zip(candidate[name],original[name]):
            need(all(left[k]==right[k] for k in ('case','checkpoint','durable_before','durable_after')),
                 'Actual independent original result differs: '+left['case'])
            comparisons.append({'case':left['case'],'operation':'Current' if name=='cases' else 'advance',
                                'complete_checkpoint_equal':True,'complete_durable_state_equal':True})
    need(candidate['final_durable_state']==original['final_durable_state'],'Actual final SQLite authority differs')
    return comparisons
