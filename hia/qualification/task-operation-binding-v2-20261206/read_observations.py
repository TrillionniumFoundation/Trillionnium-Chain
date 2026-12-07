from pathlib import Path
import argparse,base64,hashlib,json,lzma
parser=argparse.ArgumentParser(description="Read complete retained BindingV2 observations without executing native code")
parser.add_argument("--observations",required=True,type=Path)
parser.add_argument("--output",required=True,type=Path)
parser.add_argument("--path-map",type=Path,help="Explicit original absolute path to restored file mapping; all hashes still required")
args=parser.parse_args()
root=args.observations
path_map={} if args.path_map is None else json.loads(args.path_map.read_bytes())
def object_hook(value):
    if set(value)=={'base64'}:return base64.b64decode(value['base64'],validate=True)
    return value
def error_code(text):
    exact={'Invalid("TASK_OPERATION_BINDING_V2")':1,
           'Io(Custom { kind: InvalidData, error: "Unexpected length of input" })':2,
           'Io(Custom { kind: InvalidData, error: "Not all bytes read" })':3}
    if text in exact:return exact[text]
    prefix='Io(Custom { kind: InvalidData, error: "Unexpected variant tag: '
    suffix='" })'
    assert text.startswith(prefix) and text.endswith(suffix),text
    number=int(text[len(prefix):-len(suffix)])
    assert 6<=number<=255
    return 1000+number
def output_for(wire_hex,id_hex):
    wire=bytes.fromhex(wire_hex);identity=bytes.fromhex(id_hex)
    assert len(wire)==209 and len(identity)==32
    framed=b'pon-native-task-operation-v2'+(7).to_bytes(8,'little')+b'binding'+(209).to_bytes(8,'little')+wire
    assert hashlib.sha256(framed).digest()==identity
    return (209).to_bytes(8,'little')+identity+wire
report=json.loads((root/'report.json').read_bytes())
assert report['status']=='PASS' and report['profile'] in {'FOCUSED_BINDING_VALUE_DIFFERENTIAL','CANONICAL_GRAPH_VALUE_DIFFERENTIAL_WITH_RETAINED_ORIGINAL'} and report['full_service_qualification'] is False
before=json.loads((root/'source-and-artifacts.before.json').read_bytes())
after=json.loads((root/'source-and-artifacts.after.json').read_bytes())
assert before==after
for name,wanted in before.items():
    path=Path(path_map.get(name,name))
    assert path.stat().st_size==wanted['bytes'] and hashlib.file_digest(path.open('rb'),'sha256').hexdigest()==wanted['sha256']
counts={}
for backend in ('direct','selfhost'):
    observed_path=root/(backend+'.observations.jsonl.xz')
    assert hashlib.file_digest(observed_path.open('rb'),'sha256').hexdigest()==report['backends'][backend]['observations_sha256']
    known={};native_count=0;original_count=0;seen_labels=set();last=0
    with lzma.open(observed_path,'rt') as stream:
        for line in stream:
            row=json.loads(line,object_hook=object_hook)
            last+=1;assert row['index']==last
            if row['kind']=='original':
                assert row['returncode']==0 and row['stderr']==b''
                sent=row['stdin'].decode('ascii').splitlines();returned=row['stdout'].decode('ascii').splitlines()
                assert len(sent)==len(returned)==len(row['labels'])
                for request,response in zip(sent,returned,strict=True):
                    mode,raw=request.split(' ',1);wire=bytes.fromhex(raw);parts=response.split('\t')
                    if mode=='decode':
                        if parts[0]=='ERR':assert len(parts)==2;expected=(error_code(parts[1]),None)
                        else:assert len(parts)==3 and parts[0]=='OK';expected=(0,output_for(parts[1],parts[2]))
                    else:
                        assert mode=='value' and len(parts)==4 and parts[0]=='VALUE'
                        if parts[1]=='OK':
                            assert parts[2].startswith('OK:') and parts[3].startswith('OK:')
                            expected=(0,output_for(parts[2][3:],parts[3][3:]))
                        else:
                            assert parts[1:]==['ERR:Invalid("TASK_OPERATION_BINDING_V2")']*3
                            expected=(1,None)
                    if wire in known:assert known[wire]==expected
                    known[wire]=expected;original_count+=1
            else:
                assert row['kind']=='native' and len(row['labels'])==len(row['inputs'])==len(row['calls'])
                for label,inputs,call in zip(row['labels'],row['inputs'],row['calls'],strict=True):
                    assert label not in seen_labels;seen_labels.add(label)
                    wire,out_before,scratch_before=inputs;status,payload=known[wire]
                    if status==0:
                        if len(out_before)<249:status=100
                        elif len(scratch_before)<4096:status=101
                    expected=out_before if status else payload+out_before[len(payload):]
                    assert call['status']=='returned' and call['returncode']==0 and call['abi_status'] in (None,0)
                    assert call['value']==status
                    assert len(call['arguments'])==3 and call['arguments'][0]==wire and call['arguments'][1]==expected
                    assert len(call['arguments'][2])==len(scratch_before)
                    if status:assert call['arguments'][2]==scratch_before
                    native_count+=1
    assert native_count==3314 and original_count==2764 and last==109
    counts[backend]={'actual_native_calls':native_count,'actual_original_commands':original_count,'complete_records':last}
out={'schema':'trnm.task-binding-v2.independent-observation-readback.v1','status':'PASS',
     'profile':report['profile'],'full_service_qualification':False,'counts':counts,
     'source_artifacts_rehashed':len(before),'reader_sha256':hashlib.file_digest(Path(__file__).open('rb'),'sha256').hexdigest()}
args.output.write_text(json.dumps(out,indent=2)+'\n')
print(json.dumps(out))
