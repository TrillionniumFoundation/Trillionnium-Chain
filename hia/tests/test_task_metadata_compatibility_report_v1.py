"""Exact current trnm-types original metadata compatibility report differential.

The original typed atom predicate and string parser remain authoritative.
Native code computes report classification, completeness, source and findings
from the original per-atom shape states; no governance or execution authority.
"""
from __future__ import annotations
import hashlib,json,os,subprocess,tempfile,unittest
from pathlib import Path
from .native_support import NativeModule
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/types/task_metadata_compatibility_report_v1.hepta'
ORIGINAL=Path('trillionnium/crates/trnm-types/src/lib.rs')
WITNESS=Path(__file__).with_name('rust_task_metadata_compatibility_report_v1_reference.rs')
ORIGINAL_SHA='02a267a189cec97bf421c2841368281d0491a246fccfb4df2c083c4edb7e7cc6'
LOCK='7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'
SCOPE=('trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates','trillionnium/apps','trillionnium/bins','trillionnium/rust-toolchain.toml','rust-toolchain.toml','trillionnium/.cargo','trillionnium/config','config/work-profile','formal','protocol')
def sha(raw):return hashlib.sha256(raw).hexdigest()

def reference(base):
    assert sha((ROOT/'trillionnium/Cargo.lock').read_bytes())==LOCK
    tree=base/'source';tree.mkdir()
    count=0
    for entry in filter(None,subprocess.check_output(['git','ls-files','--stage','-z','--',*SCOPE],cwd=ROOT).split(b'\0')):
        meta,name=entry.split(b'\t',1);mode,oid,stage=meta.split();assert stage==b'0'
        rel=Path(os.fsdecode(name))
        if any(part in ('evidence','artifacts','research','qualification','logs','target') for part in rel.parts):continue
        src=ROOT/rel
        if not src.is_file():continue
        assert mode in (b'100644',b'100755') and not src.is_symlink(),rel
        raw=src.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest().encode()==oid,rel
        dest=tree/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        if mode==b'100755':dest.chmod(0o755)
        count+=1
    owner=tree/ORIGINAL
    raw=owner.read_bytes();assert sha(raw)==ORIGINAL_SHA
    extra=owner.with_name('hia_task_metadata_compatibility_report_reference.rs')
    extra.write_bytes(WITNESS.read_bytes())
    owner.write_bytes(raw+b'\n#[cfg(test)]\nmod hia_metadata_reference { include!("hia_task_metadata_compatibility_report_reference.rs"); }\n')
    capture=base/'capture.bin'
    target=Path(os.environ.get('TRNM_METADATA_COMPAT_TARGET',str(base/'target'))).resolve()
    env=dict(os.environ,TRNM_METADATA_COMPAT_CAPTURE=str(capture),TMPDIR='/tmp',CARGO_NET_OFFLINE='true')
    cargo=os.environ['TRNM_HIA_CARGO']
    result=subprocess.run([cargo,'test','--locked','--offline','-p','trnm-types','--lib','--no-run','--message-format=json','--target-dir',str(target)],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=1000)
    assert result.returncode==0,(result.stderr[-16000:],result.stdout[-16000:])
    binaries=[]
    for line in result.stdout.splitlines():
        event=json.loads(line)
        if event.get('reason')=='compiler-artifact' and event.get('target',{}).get('name')=='trnm_types' and event.get('executable') and event.get('profile',{}).get('test'):
            binaries.append(Path(event['executable']))
    assert len(binaries)==1,binaries
    exe=binaries[0];assert exe.is_relative_to(target)
    retained=('task_metadata_compatibility_report_stays_consistent_with_helper_accessors','task_metadata_compatibility_profile_marks_legacy_note_only_payload','task_metadata_compatibility_helpers_preserve_typed_finding_order','task_metadata_compatibility_report_serializes_with_stable_query_facing_shape','task_metadata_compatibility_report_keeps_legacy_note_only_with_fallback_settlement','task_metadata_compatibility_report_prefers_threaded_settlement_snapshot')
    listing=subprocess.check_output([str(exe),'--list'],text=True)
    for leaf in (*retained,'exact_task_metadata_compatibility_report_reference'):
        names=[line.removesuffix(': test') for line in listing.splitlines() if line.endswith('::'+leaf+': test')]
        assert len(names)==1,(leaf,names)
        done=subprocess.run([str(exe),'--exact',names[0],'--test-threads=1'],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=120)
        assert done.returncode==0 and b'1 passed; 0 failed' in done.stdout,(names,done.stdout,done.stderr)
    owner.write_bytes(raw);extra.unlink()
    assert owner.read_bytes()==raw
    data=capture.read_bytes();assert data[:8]==b'TMREFV01'
    assert (len(data)-8)%49==0
    rows=[(data[at:at+37],data[at+37:at+49]) for at in range(8,len(data),49)]
    assert len(rows)==326
    print(json.dumps({'source_files':count,'reference_rows':len(rows),'distinct_typed_frames':len(set(f for f,_ in rows)),'retained_original_tests':len(retained),'binary_sha256':sha(exe.read_bytes()),'capture_sha256':sha(data),'original_sha256':ORIGINAL_SHA}),flush=True)
    return rows

class TaskMetadataCompatibilityReport(unittest.TestCase):
    def test_original_typed_report_both_backends(self):
        assert SOURCE.relative_to(ROOT/'hia').as_posix() not in json.loads((ROOT/'hia/components.json').read_text())['includes']
        with tempfile.TemporaryDirectory(prefix='trnm-mdreport-',dir='/tmp') as td:
            rows=reference(Path(td))
            for backend in ('direct','selfhost'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as mod:
                    cases=[];expected=[]
                    def append(frame,out,code,want):
                        cases.append(('f0',[frame,out,b'\x5a'*13]))
                        expected.append((code,want))
                    for frame,answer in rows:
                        append(frame,b'\xa5'*12,0,answer)
                        append(frame,b'\xa5'*21,0,answer+b'\xa5'*9)
                        append(frame,b'\xa5'*11,102,b'\xa5'*11)
                    base=b'TMCRPT01'+bytes(29)
                    malformed=[b'',base[:-1],base+b'X',b'INVALID!'+base[8:]]
                    def change(source,**values):
                        buf=bytearray(source)
                        for k,v in values.items():buf[int(k[1:])]=v
                        return bytes(buf)
                    malformed.extend(change(base,**{'p'+str(i):3}) for i in range(8,37))
                    malformed.extend(change(base,**{'p'+str(i):2}) for i in (11,15,19,23,30))
                    malformed.extend(change(base,**{'p'+str(i):1}) for i in (12,16,20,24,28,31,35))
                    malformed.extend(change(base,**{'p'+str(i):1}) for i in (19,23,30))
                    for f in malformed:append(f,b'\xa5'*21,100,b'\xa5'*21)
                    append(base,b'',102,b'')
                    for at in range(0,len(cases),64):
                        batch=cases[at:at+64];wants=expected[at:at+64]
                        answers=mod.call_many(batch,timeout=60)
                        for case,answer,want in zip(batch,answers,wants,strict=True):
                            answer.require_returned()
                            self.assertEqual(answer.value,want[0])
                            self.assertEqual(answer.arguments,[case[1][0],want[1],case[1][2]])
                    print(json.dumps({'backend':backend,'artifact_sha256':mod.artifact_sha256,'source_sha256':sha(SOURCE.read_bytes()),'exact_positive':len(rows)*2,'capacity_refusals':len(rows)+1,'malformed_refusals':len(malformed),'report_only':True,'authority':False,'default_selected':False}),flush=True)
if __name__=='__main__':unittest.main()
