"""M12 historical-payment read-only report native candidate, no owner selection."""
from __future__ import annotations
import hashlib,json,os,struct,subprocess,tempfile,unittest
from pathlib import Path
from .native_support import NativeModule

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/service_settlement/payment_report_v1.hepta'
ORIGINAL=Path('trillionnium/crates/trnm-service-settlement/src/native_budget/evidence.rs')
WITNESS=Path(__file__).with_name('rust_native_budget_payment_report_v1_reference.rs')
ORIGINAL_SHA='70f4e6622d2e1d1277f1adf7a09009a032060078831edd315d21c04b2fa94d78'
LOCK='7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'
SCOPE=('trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates','trillionnium/apps','trillionnium/bins','trillionnium/rust-toolchain.toml','rust-toolchain.toml','trillionnium/.cargo','trillionnium/config','config/work-profile','formal','protocol')
def sha(raw):return hashlib.sha256(raw).hexdigest()

def reference(base):
    assert sha((ROOT/'trillionnium/Cargo.lock').read_bytes())==LOCK
    tree=base/'source'
    tree.mkdir()
    entries=subprocess.check_output(['git','ls-files','--stage','-z','--',*SCOPE],cwd=ROOT).split(b'\0')
    count=0
    for entry in filter(None,entries):
        meta,name=entry.split(b'\t',1);mode,oid,stage=meta.split()
        assert stage==b'0'
        rel=Path(os.fsdecode(name))
        if any(part in ('evidence','artifacts','research','qualification','logs','target') for part in rel.parts):continue
        src=ROOT/rel
        if not src.is_file():continue
        assert mode in (b'100644',b'100755') and not src.is_symlink(),rel
        raw=src.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest().encode()==oid,rel
        target=tree/rel;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(raw)
        if mode==b'100755':target.chmod(0o755)
        count+=1
    assert sha((tree/'trillionnium/Cargo.lock').read_bytes())==LOCK
    owner=tree/ORIGINAL
    raw=owner.read_bytes()
    assert sha(raw)==ORIGINAL_SHA
    assert raw.rstrip().endswith(b'}')
    extra=owner.with_name('hia_payment_report_reference.rs')
    extra.write_bytes(WITNESS.read_bytes())
    owner.write_bytes(raw.rstrip()[:-1]+b'\n    include!("hia_payment_report_reference.rs");\n}\n')
    capture=base/'capture.bin'
    target=Path(os.environ.get('TRNM_PAYMENT_REPORT_TARGET',str(base/'target'))).resolve()
    env=dict(os.environ,TRNM_PAYMENT_REPORT_CAPTURE=str(capture),TMPDIR='/tmp',CARGO_NET_OFFLINE='true')
    cargo=os.environ['TRNM_HIA_CARGO']
    cmd=[cargo,'test','--locked','--offline','-p','trnm-service-settlement','--lib','--no-run','--message-format=json','--target-dir',str(target)]
    p=subprocess.run(cmd,cwd=tree/'trillionnium',capture_output=True,env=env,timeout=1800)
    assert p.returncode==0,(p.stderr[-16000:],p.stdout[-16000:])
    binaries=[]
    for line in p.stdout.splitlines():
        msg=json.loads(line)
        if msg.get('reason')=='compiler-artifact' and msg.get('target',{}).get('name')=='trnm_service_settlement' and msg.get('executable') and msg.get('profile',{}).get('test'):
            binaries.append(Path(msg['executable']))
    assert len(binaries)==1,binaries
    exe=binaries[0]
    assert exe.is_relative_to(target) and b'PRREFV01' in exe.read_bytes()
    listing=subprocess.check_output([str(exe),'--list'],text=True)
    prefix='native_budget::evidence::tests::'
    names=('current_payment_report_reference','evidence_snapshot_preserves_binding_and_checks_exact_prefix','evidence_export_rechecks_live_journal_instead_of_trusting_a_cached_report')
    for name in names:
        assert prefix+name+': test' in listing
        p=subprocess.run([str(exe),'--exact',prefix+name,'--test-threads=1'],cwd=tree/'trillionnium',capture_output=True,env=env,timeout=120)
        assert p.returncode==0 and b'1 passed; 0 failed' in p.stdout,(name,p.stdout,p.stderr)
    owner.write_bytes(raw);extra.unlink()
    assert owner.read_bytes()==raw
    data=capture.read_bytes()
    assert data[:8]==b'PRREFV01'
    at=8;rows=[]
    while at<len(data):
        frame=data[at:at+136];at+=136
        length=struct.unpack_from('<I',data,at)[0];at+=4
        expected=data[at:at+length];at+=length
        assert len(frame)==136 and len(expected)==length
        rows.append((frame,expected))
    assert at==len(data) and len(rows)==15
    print(json.dumps({'reference_rows':len(rows),'original_tests_passed':len(names),'source_files':count,'original_sha256':sha(raw),'binary_sha256':sha(exe.read_bytes()),'capture_sha256':sha(data)}),flush=True)
    return rows

class NativePaymentReport(unittest.TestCase):
    def test_exact_original_report_both_backends(self):
        registry=json.loads((ROOT/'hia/components.json').read_text())
        assert SOURCE.relative_to(ROOT/'hia').as_posix() not in registry['includes']
        with tempfile.TemporaryDirectory(prefix='trnm-payrpt-',dir='/tmp') as td:
            rows=reference(Path(td))
            for backend in ('direct','selfhost'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as mod:
                    cases=[];expect=[]
                    for frame,encoded in rows:
                        for n in (len(encoded),len(encoded)+11):
                            cases.append(('f0',[frame,b'\xa5'*n]));expect.append((len(encoded),encoded+b'\xa5'*(n-len(encoded))))
                        cases.append(('f0',[frame,b'\xa5'*(len(encoded)-1)]));expect.append((102,b'\xa5'*(len(encoded)-1)))
                    for frame in (b'',rows[0][0][:-1],rows[0][0]+b'X',b'INVALID!'+rows[0][0][8:]):
                        cases.append(('f0',[frame,b'\xa5'*400]));expect.append((100,b'\xa5'*400))
                    cases.append(('f0',[rows[0][0],b'']));expect.append((102,b''))
                    cases=[(fn,args+[b'\x5a'*13]) for fn,args in cases]
                    results=mod.call_many(cases,timeout=60)
                    for case,answer,want in zip(cases,results,expect,strict=True):
                        answer.require_returned()
                        self.assertEqual(answer.value,want[0])
                        self.assertEqual(answer.arguments,[case[1][0],want[1],case[1][2]])
                    print(json.dumps({'backend':backend,'artifact_sha256':mod.artifact_sha256,'source_sha256':sha(SOURCE.read_bytes()),'exact_positive':30,'capacity_refusals':16,'frame_refusals':4,'owner_authority':False,'default_selected':False}),flush=True)
if __name__=='__main__':unittest.main()
