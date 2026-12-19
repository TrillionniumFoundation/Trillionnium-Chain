"""Native private kernel controls against fresh complete-original observations.

All score/model/record expectations originate in the retained Rust lib-test.
The fixture preloads only the source-defined table used by the native adapter.
It grants no installed configuration authority.
"""
from __future__ import annotations
import base64,json,struct,sys,time
from pathlib import Path
from unittest.mock import patch
from hia.platform.execution_state.rust_oracle import need,write_json,canonical_json,load_json
from hia.platform.execution_state.build import identity
from hia.platform.pq_auth.qualification import supervision
from hia.tests.native_support import NativeModule
from .build import REPOSITORY,check_sources

TEST_OWNER=REPOSITORY/'hia/tests/test_model_evidence_admission_owner.py'

def cases(builder,materials):
    table=builder.table;raw_size=len((builder.output/'policy-table.raw').read_bytes());rows=[]
    def work(size=131072):
        result=bytearray(b'\xa5'*size)
        if size>=4096+len(table):result[4096:4096+len(table)]=table
        return bytes(result)
    def add(name,data,capacity,*,status=0,expected=None,kind='shape',material=None,workspace=None):
        rows.append({'name':name,'args':(data,b'Q'*capacity,work() if workspace is None else workspace),
            'status':status,'expected':expected,'kind':kind,'material':material})
    for row in materials:
        context=bytes.fromhex(row['context_hex']);witness=bytes.fromhex(row['witness_hex'])
        policy_output=bytes.fromhex(row['source'])+b''.join(bytes.fromhex(c['artifact']) for c in row['controls'])+b'Q'*96
        add('policy-'+row['name'],context[64:128],256,expected=policy_output,kind='policy')
        models=[('candidate',row['candidate_hex'],row['candidate_evaluation']),
                ('parent',row['parent_hex'],row['parent_evaluation'])]
        models += [(c['role'],c['bytes_hex'],[c['rows'],c['correct']]) for c in row['controls']]
        for label,model,evaluation in models:
            add('correct-'+row['name']+'-'+label,bytes.fromhex(model),16,
                expected=struct.pack('<2Q',*evaluation),kind='correct')
        data=context+witness
        wire=b'MCP00001'+struct.pack('<7Q',32,1,16,row['height'],16,len(data),64)+data
        record=bytearray(1024);record[:min(512,len(wire))]=wire[:512];record[512:672]=policy_output[:160]
        struct.pack_into('<6Q',record,672,row['candidate_evaluation'][1],row['parent_evaluation'][1],
                         *(c['correct'] for c in row['controls']))
        add('record-'+row['name'],bytes(record),12288,kind='record',material=row)
    sample=materials[0];context=bytes.fromhex(sample['context_hex']);policy_input=context[64:128]
    for size in (0,63,65):add('policy-input-'+str(size),bytes(size),256,status=103)
    add('policy-short-work',policy_input,256,status=102,workspace=work(131071))
    add('policy-unknown-author',policy_input[:32]+bytes(32),256,status=1202,kind='decoded-refusal')
    for size in (0,7757,7759):add('correct-input-'+str(size),bytes(size),16,status=103)
    add('correct-short-work',bytes.fromhex(sample['candidate_hex']),16,status=102,workspace=work(131071))
    for size in (0,1023,1025):add('record-input-'+str(size),bytes(size),12288,status=103)
    add('record-short-work',bytes(1024),12288,status=102,workspace=work(131071))
    invalid=bytearray(1024);struct.pack_into('<Q',invalid,672,33)
    add('record-invalid-count',bytes(invalid),12288,status=103,kind='decoded-refusal')
    bad=bytearray(work());bad[4096:4099]=b'\xff\0\0'
    add('policy-invalid-copy-distance',policy_input,256,status=103,kind='decoded-refusal',workspace=bytes(bad))
    for size in (0,1,32,255,257,7789,7791,7885,7887):
        add('unknown-output-span-'+str(size),b'no-authority',size,status=103)
    return rows,raw_size

def run_batch(native,rows,directory):
    directory.mkdir(mode=0o700)
    request={'library':str(native.library),'sha256':native.artifact_sha256,'cpu_seconds':60,
      'cases':[{'function':'f0','returns':['u32'],'byte_abi':True,
          'arguments':[{'type':kind,'bytes':base64.b64encode(raw).decode()}
                       for kind,raw in zip(('readbuf','mutbuf','mutbuf'),row['args'],strict=True)]} for row in rows]}
    raw=canonical_json(request);(directory/'stdin.raw').write_bytes(raw)
    completed=supervision.run([sys.executable,'-I','-S','-B',str(REPOSITORY/'hia/tests/native_support.py'),'--worker'],
       cwd=directory,data=raw,execution_seconds=60)
    for name in ('stdout','stderr'):(directory/(name+'.raw')).write_bytes(completed[name])
    write_json(directory/'receipt.json',completed['receipt']);receipt=completed['receipt']
    need(receipt['outcome']=='success' and receipt['exit_code']==0 and completed['stderr']==b'','Private kernel worker failed')
    need(receipt['cleanup_complete'] and not receipt['killpg_attempts'],'Private kernel worker cleanup failed')
    result=load_json(completed['stdout'])
    need(result['artifact_sha256']==native.artifact_sha256 and result['host_compiler_modules_loaded']==[],'Private kernel artifact/process differs')
    need(len(result['cases'])==len(rows),'Private kernel observation count differs')
    answers=[]
    for row,got in zip(rows,result['cases'],strict=True):
        need(got['function']=='f0' and got['abi_status']==0,'Private kernel ABI refused')
        buffers=[base64.b64decode(x['bytes'],validate=True) for x in got['arguments']]
        need(len(buffers)==3 and [len(x) for x in buffers]==[len(x) for x in row['args']],'Private buffer extents changed')
        need(buffers[0]==row['args'][0],'Private kernel mutated read-only input')
        need(got['value']==row['status'],'Private kernel status differs: '+row['name'])
        answers.append({'name':row['name'],'status':got['value'],'buffers':buffers})
    return answers

def check_answer(row,answer,raw_size):
    before=row['args'];after=answer['buffers'];out=after[1];work=after[2]
    if row['status']:
        need(out==before[1],'Refused private kernel published bytes: '+row['name'])
        if row['kind']=='shape':need(work==before[2],'Invalid span mutated scratch: '+row['name'])
    elif row['expected'] is not None:
        need(out==row['expected'],'Fresh original model/policy output differs: '+row['name'])
    elif row['kind']=='record':
        value=row['material'];spans=[]
        for at,capacity,key in [(0,4096,'evidence_hex'),(4096,4096,'contribution_hex'),(8192,2048,'quota_hex')]:
            ref,size,count,table=struct.unpack_from('<4Q',out,at);extent=table+40*count
            need(ref==1 and count>0 and table%8==0 and 32+size<=table<=39+size and extent<=capacity,
                 'Private complete Value layout differs: '+row['name'])
            need(out[at+32:at+32+size]==bytes.fromhex(value[key]),'Complete original Value bytes differ: '+row['name']+'/'+key)
            spans.append((at,at+extent))
        unchanged=bytearray(before[1])
        for first,last in spans:unchanged[first:last]=out[first:last]
        need(bytes(unchanged)==out,'Private record wrote outside its three Value results')
        canonical=bytes.fromhex(value['evidence_unsigned_canonical_hex'])
        need(work[98304:98304+len(canonical)]==canonical,'Actual original unsigned canonical JSON differs')
    if row['kind']!='shape':
        allowed=[(0,1208),(24576,24576+raw_size),(81920,81920+7758),(98304,106496),
                 (120000,120080),(120256,120532)]
        expected=bytearray(before[2])
        for first,last in allowed:expected[first:last]=work[first:last]
        need(bytes(expected)==work,'Private kernel wrote outside proved scratch regions: '+row['name'])

def qualify_kernel(builder,materials,output:Path)->dict:
    from hia.tools import toolchain
    from hia.tools.qualify import build_provenance
    output.mkdir(mode=0o700);started=time.monotonic_ns();check_sources(builder.all_inputs,builder.original)
    rows,raw_size=cases(builder,materials);source=(builder.output/'kernel-admission.hepta').read_bytes()
    results={};records=[]
    for backend in ('direct','selfhost'):
        root=output/backend;root.mkdir();fixture=root/'source';entry=fixture/'src/evidence_private_fixture.hepta'
        entry.parent.mkdir(parents=True);entry.write_bytes(source)
        (fixture/'components.json').write_text(json.dumps({'schema':'trnm.hia.component-includes.v1','includes':{}},sort_keys=True))
        with patch.object(toolchain,'HIA_ROOT',fixture):
            native=NativeModule(entry,byte_exports=('f0',),backend=backend,fixture_owner=TEST_OWNER)
        with native:
            write_json(root/'build.json',native.receipt)
            write_json(root/'provenance.json',build_provenance(native,{name:row['sha256'] for name,row in builder.all_inputs.items()}))
            (root/'module.so').write_bytes(native.library.read_bytes());answers=[]
            for at in range(0,len(rows),8):
                batch=run_batch(native,rows[at:at+8],root/('batch-%03d'%(at//8)))
                for sent,answer in zip(rows[at:at+8],batch,strict=True):check_answer(sent,answer,raw_size)
                answers.extend(batch)
            results[backend]=answers
            records.append({'backend':backend,'cases':len(rows),'status':'PASS','artifact':identity((root/'module.so').read_bytes())})
    need(results['direct']==results['selfhost'],'Direct and Selfhost complete private observations differ')
    check_sources(builder.all_inputs,builder.original)
    report={'schema':'trnm.model-evidence-private-kernel-control.v1','status':'PASS','source':identity(source),
      'source_after':'PASS','backends':records,'cases_per_backend':len(rows),
      'actual_original_materials':len(materials),'actual_original_score_model_pairs':6*len(materials),
      'actual_original_complete_values':3*len(materials),'shape_or_refusal_cases':len(rows)-8*len(materials),
      'complete_unsigned_canonical_json_compared':True,'all_nonresult_bytes_retained':True,
      'private_scratch_regions_checked':True,'source_table_unchanged':True,
      'caller_material_grants_installed_authority':False,'elapsed_ns':time.monotonic_ns()-started}
    write_json(output/'report.json',report);return report
