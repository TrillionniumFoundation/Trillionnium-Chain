"""Actual Direct/Selfhost comparison of the complete prior SHA compressor."""
from __future__ import annotations
import base64,copy,hashlib,json,os,struct,sys,time
from pathlib import Path
from unittest.mock import patch
from hia.platform.execution_state.build import declarations,identity,regular
from hia.platform.execution_state.rust_oracle import need,write_json
from hia.platform.pq_auth.qualification import supervision
from hia.tests.native_support import NativeModule
from hia.tests.test_sha256_schedule import compression_cases,streaming_alias_cases,ENTRY,WORKER
from hia.tests.test_sha256_words import progress
from hia.platform.model_evidence_admission_owner.authoring.compress_fallback import compact_compressor
from hia.platform.model_evidence_admission_owner.build import REPOSITORY

TEST_OWNER=REPOSITORY/'hia/tests/test_model_evidence_admission_owner.py'
DEPENDENCIES=('hia/tests/test_model_evidence_admission_owner.py',
 'hia/platform/model_evidence_admission_owner/authoring/compress_fallback.py','hia/src/crypto/sha256_stream.hepta','hia/tests/test_sha256_schedule.py',
 'hia/tests/test_sha256_words.py','hia/tests/native_support.py',
 'hia/platform/pq_auth/qualification/supervision.py','hia/tools/toolchain.py','hia/tools/qualify.py')
# Record the full ABI result as well as every byte of the shared backing store.
NATIVE_WORKER=WORKER.replace('fn.restype=ctypes.c_uint32','fn.restype=ctypes.c_uint64').replace(
 "'code':struct.unpack('<Q',result[:])[0]",
 "'code':struct.unpack('<Q',result[:])[0] & 0xffffffff,'abi_status':struct.unpack('<Q',result[:])[0] >> 32")

NATIVE_WORKER=NATIVE_WORKER.replace("'after_sha256':hashlib.sha256(body).hexdigest(),",
    "'after_sha256':hashlib.sha256(body).hexdigest(),'after_hex':body.hex(),")
if "'after_hex':body.hex()" not in NATIVE_WORKER:raise ValueError('Complete scratch observer binding changed')

def borrowed_ranges_overlap(row):
    views=row['views']
    return any(n and m and max(at,bt)<min(at+n,bt+m)
        for index,(at,n) in enumerate(views) for bt,m in views[index+1:])

def qualify_compressor(output:Path)->dict:
    from hia.tools import toolchain
    from hia.tools.qualify import build_provenance
    output.mkdir(mode=0o700);started=time.monotonic_ns()
    before={name:identity(regular(REPOSITORY,name).read_bytes()) for name in DEPENDENCIES}
    before[Path(__file__).resolve().relative_to(REPOSITORY).as_posix()]=identity(Path(__file__).read_bytes())
    current=regular(REPOSITORY,'hia/src/crypto/sha256_stream.hepta').read_bytes();functions=declarations(current)
    compact,selection=compact_compressor(functions['tr_sha_compress'])
    prior=current.replace(functions['tr_sha_compress'],compact)
    need(current.count(functions['tr_sha_compress'])==1,'SHA source replacement ambiguous')
    records=[];observations={}
    for label,rows,compress in [('compress',compression_cases(),True),('alias',streaming_alias_cases(),False)]:
        for backend in ('direct','selfhost'):
            for variant,source in [('production',current),('complete-prior',prior)]:
                destination=output/label/backend/variant;destination.mkdir(parents=True)
                root=destination/'source';entry=root/'src/fixture.hepta';entry.parent.mkdir(parents=True)
                if compress:
                    parts=declarations(source)
                    entry.write_bytes(ENTRY.encode()+b''.join(parts[name] for name in ('tr_sha_init','tr_sha_compress','tr_get','tr_put')))
                else:entry.write_bytes(source)
                (root/'components.json').write_text(json.dumps({'schema':'trnm.hia.component-includes.v1','includes':{}},sort_keys=True))
                source_before=identity(entry.read_bytes())
                with patch.object(toolchain,'HIA_ROOT',root):
                    native=NativeModule(entry,byte_exports=('f0',),backend=backend,fixture_owner=TEST_OWNER)
                with native:
                    request={'library':str(native.library),'sha256':native.artifact_sha256,'cases':rows}
                    provenance=build_provenance(native,{name:row['sha256'] for name,row in before.items()})
                    (destination/'module.so').write_bytes(native.library.read_bytes())
                    write_json(destination/'build.json',native.receipt);write_json(destination/'provenance.json',provenance)
                    write_json(destination/'request.json',request);(destination/'worker.py').write_text(NATIVE_WORKER)
                    completed=supervision.run([sys.executable,'-I','-S','-B','-c',NATIVE_WORKER],
                        cwd=destination,data=json.dumps(request).encode(),execution_seconds=60)
                    (destination/'stdout.raw').write_bytes(completed['stdout']);(destination/'stderr.raw').write_bytes(completed['stderr'])
                    write_json(destination/'supervision.json',completed['receipt'])
                    observed=progress(completed['stdout'],rows);write_json(destination/'observations.json',observed)
                    receipt=completed['receipt']
                    need(receipt['outcome']=='success' and receipt['exit_code']==0 and completed['stderr']==b'','Native SHA observation failed')
                    need(receipt['cleanup_complete'] and not receipt['killpg_attempts'],'Native SHA worker cleanup failed')
                    need(not observed['parse_errors'] and observed['finished']['completed']==len(rows),'Native SHA observations incomplete')
                    need(observed['ready']['artifact_sha256']==native.artifact_sha256 and observed['finished']['artifact_sha256']==native.artifact_sha256,'SHA artifact changed')
                    need(observed['finished']['host_compiler_modules_loaded']==[],'Native SHA worker used compiler modules')
                    need(identity(entry.read_bytes())==source_before,'Native SHA fixture source changed')
                    answers=observed['cases'];need(len(answers)==len(rows),'SHA case count differs')
                    for sent,got in zip(rows,answers,strict=True):
                        need({key:got[key] for key in sent}==sent and got['guards_unchanged'],'SHA input or guards changed')
                        if got['status']=='trapped':need(got['signal']=={'direct':6,'selfhost':4}[backend],'Unexpected backend SHA trap')
                        else:
                            # Direct's pinned borrowed-byte wrapper refuses every
                            # overlapping mutable range before entering Core.
                            # Stock Selfhost f0 is a raw caller-owned span boundary.
                            expected_abi=4 if backend=='direct' and borrowed_ranges_overlap(sent) else 0
                            need(got['exit_code']==0 and got['abi_status']==expected_abi,'SHA native ABI contract differs')
                            if expected_abi:
                                need(got['code']==0 and got['after_hex']==base64.b64decode(sent['backing']).hex(),
                                     'Direct alias refusal entered Core or changed caller bytes')
                        if sent['digest'] is not None and got.get('abi_status',0)==0:
                            need(got['status']=='returned' and got['code']==0,'Known SHA computation failed')
                            if compress:
                                words=struct.unpack('<8Q',bytes.fromhex(got['state_hex']))
                                digest=b''.join(word.to_bytes(4,'big') for word in words).hex()
                            else:digest=got['output_hex'][:64]
                            need(digest==sent['digest'],'Known SHA digest differs')
                    observations[label,backend,variant]=answers
                    records.append({'label':label,'backend':backend,'variant':variant,'cases':len(rows),
                        'artifact':identity((destination/'module.so').read_bytes()),'status':'PASS'})
        for backend in ('direct','selfhost'):
            need(observations[label,backend,'production']==observations[label,backend,'complete-prior'],
                 'Complete SHA side effects/traps differ: '+label+'/'+backend)
        # The pinned Direct emitter calls libc abort (SIGABRT); Selfhost emits
        # ud2 (SIGILL). Each exact backend signal was checked above and retained.
        # Compare every remaining observation, including the complete backing
        # bytes and the common nonreturning trap status, across the two backends.
        semantic=lambda answers:[{key:value for key,value in row.items() if key!='signal'}
            for row in answers if not borrowed_ranges_overlap(row)]
        need(semantic(observations[label,'direct','production'])==semantic(observations[label,'selfhost','production']),
             'Direct/Selfhost common-domain SHA memory/return/trap-status observations differ: '+label)
    after={name:identity(regular(REPOSITORY,name).read_bytes()) for name in DEPENDENCIES}
    after[Path(__file__).resolve().relative_to(REPOSITORY).as_posix()]=identity(Path(__file__).read_bytes())
    need(before==after,'SHA control sources changed')
    direct_alias=sum(row.get('abi_status')==4 for (label,backend,variant),rows in observations.items()
                     if backend=='direct' for row in rows)
    selfhost_overlap=sum(borrowed_ranges_overlap(row) and row.get('abi_status')==0
        for (label,backend,variant),rows in observations.items() if backend=='selfhost' for row in rows)
    common_domain=sum(not borrowed_ranges_overlap(row) for (label,backend,variant),rows in observations.items()
                      if backend=='direct' and variant=='production' for row in rows)
    need((direct_alias,selfhost_overlap,common_domain)==(56,56,204),'SHA actual alias/common-domain inventory differs')
    report={'schema':'trnm.model-evidence-compressor-control.v1','status':'PASS','source_before':before,'source_after':'PASS',
      'selection':selection,'controls':records,'native_cases':sum(row['cases'] for row in records),
      'per_backend_cases':sum(row['cases'] for row in records if row['backend']=='selfhost'),
      'full_backing_bytes_observed':True,'short_buffer_partial_writes_and_traps':True,
      'arbitrary_u64_keys_and_states':True,'stream_alias_cases':True,'direct_selfhost_common_domain_complete_memory_and_status_equal':True,
      'cross_backend_compared_cases_per_variant':common_domain,'direct_alias_refusal_calls':direct_alias,
      'selfhost_overlap_core_calls':selfhost_overlap,'selfhost_overlap_is_public_borrowed_authority':False,
      'within_backend_original_complete_observations_equal':True,'backend_trap_signals':{'direct':6,'selfhost':4},
      'elapsed_ns':time.monotonic_ns()-started}
    write_json(output/'report.json',report);return report
