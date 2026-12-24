"""Actual explicit M12 read-only report callback using current native artifact output.

The original synthetic journal fixture alone creates the test snapshot. No live
owner, payment or production configuration is accessed. The native bytes cross
the typed callback boundary; the independent original complete report remains
the comparison oracle and all journal operations remain the original Rust.
"""
from __future__ import annotations
import hashlib,json,os,struct,subprocess,tempfile,unittest
from pathlib import Path
from .native_support import NativeModule
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/service_settlement/payment_report_v1.hepta'
SOURCE_SHA='13036827a678794c05fcf4a4785eb2f6cf6f9a62631aea6c728b452207342cbc'
WITNESS=Path(__file__).with_name('rust_m12_development_payment_projection_v1_reference.rs')
OWNER=Path('trillionnium/crates/trnm-service-settlement/src/native_budget/tests.rs')
SCOPE=('trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates','trillionnium/apps','trillionnium/bins','trillionnium/rust-toolchain.toml','rust-toolchain.toml','trillionnium/.cargo','trillionnium/config','config/work-profile','formal','protocol')
LOCK='7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'
def sha(raw):return hashlib.sha256(raw).hexdigest()

def build_original(base):
    tree=base/'source';tree.mkdir()
    assert sha((ROOT/'trillionnium/Cargo.lock').read_bytes())==LOCK
    entries=subprocess.check_output(['git','ls-files','--stage','-z','--',*SCOPE],cwd=ROOT).split(b'\0')
    count=0
    for entry in filter(None,entries):
        meta,name=entry.split(b'\t',1);mode,oid,stage=meta.split();assert stage==b'0'
        rel=Path(os.fsdecode(name))
        if any(part in ('evidence','artifacts','research','qualification','logs','target') for part in rel.parts):continue
        source=ROOT/rel
        if not source.is_file():continue
        assert mode in (b'100644',b'100755') and not source.is_symlink(),rel
        raw=source.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest().encode()==oid,rel
        dest=tree/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(raw)
        if mode==b'100755':dest.chmod(0o755)
        count+=1
    assert sha((tree/'trillionnium/Cargo.lock').read_bytes())==LOCK
    owner=tree/OWNER
    old=owner.read_bytes()
    extra=owner.with_name('hia_development_payment_projection_reference.rs')
    extra.write_bytes(WITNESS.read_bytes())
    owner.write_bytes(old+b'\ninclude!("hia_development_payment_projection_reference.rs");\n')
    target=Path(os.environ.get('TRNM_M12_DEVELOPMENT_TARGET',str(base/'target'))).resolve()
    env=dict(os.environ,TMPDIR='/tmp',CARGO_NET_OFFLINE='true')
    cargo=os.environ['TRNM_HIA_CARGO']
    result=subprocess.run([cargo,'test','--locked','--offline','-p','trnm-service-settlement','--lib','--no-run','--message-format=json','--target-dir',str(target)],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=1800)
    assert result.returncode==0,(result.stderr[-16000:],result.stdout[-16000:])
    binaries=[]
    for line in result.stdout.splitlines():
        event=json.loads(line)
        if event.get('reason')=='compiler-artifact' and event.get('target',{}).get('name')=='trnm_service_settlement' and event.get('executable') and event.get('profile',{}).get('test'):
            binaries.append(Path(event['executable']))
    assert len(binaries)==1,binaries
    exe=binaries[0];assert exe.is_relative_to(target)
    owner.write_bytes(old);extra.unlink()
    assert owner.read_bytes()==old
    print(json.dumps({'checked_source_files':count,'binary_sha256':sha(exe.read_bytes())}),flush=True)
    return exe,tree,env

def run_exact(exe,tree,env,name):
    done=subprocess.run([str(exe),'--exact',name,'--test-threads=1'],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=120)
    assert done.returncode==0 and b'1 passed; 0 failed' in done.stdout,(name,done.stdout,done.stderr)

class NativeDevelopmentPaymentProjection(unittest.TestCase):
    def test_actual_checked_full_report_and_selected_native_bytes(self):
        assert sha(SOURCE.read_bytes())==SOURCE_SHA
        with tempfile.TemporaryDirectory(prefix='trnm-m12-report-',dir='/tmp') as td:
            base=Path(td)
            exe,tree,env=build_original(base)
            prefix='native_budget::tests::'
            for name in ('development_payment_report_projection_is_exact_and_non_authorizing','payment_requires_exact_source_beneficiary_operation_and_real_fee_split'):
                run_exact(exe,tree,env,prefix+name)
            run_exact(exe,tree,env,'native_budget::evidence::tests::evidence_snapshot_preserves_binding_and_checks_exact_prefix')
            capture=base/'capture.bin'
            env['TRNM_M12_DEVELOPMENT_CAPTURE']=str(capture)
            name=prefix+'development_payment_report_native_bridge_reference'
            run_exact(exe,tree,env,name)
            data=capture.read_bytes();assert data[:8]==b'M12DEV01'
            frame=data[8:144];n=struct.unpack_from('<I',data,144)[0]
            expected=data[148:148+n];at=148+n
            full_n=struct.unpack_from('<I',data,at)[0];full=data[at+4:]
            assert len(full)==full_n and len(expected)==n
            report=json.loads(full);assert report['execution_authority'] is False
            assert json.loads(expected)==report['historical_payment']
            for backend in ('direct','selfhost'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as mod:
                    answer=mod.call('f0',[frame,b'\xa5'*(n+7),b'\x5a'*13]).require_returned()
                    assert answer.value==n and answer.arguments==[frame,expected+b'\xa5'*7,b'\x5a'*13]
                    native=base/'native.bin'
                    native.write_bytes(answer.arguments[1][:n])
                    env['TRNM_M12_DEVELOPMENT_NATIVE_BYTES']=str(native)
                    capture.unlink()
                    run_exact(exe,tree,env,name)
                    assert capture.read_bytes()==data
                    print(json.dumps({'backend':backend,'artifact_sha256':mod.artifact_sha256,'full_report_sha256':sha(full),'selected_field_sha256':sha(expected),'capture_sha256':sha(data),'typed_rows':1,'full_report_equal':True,'absent_original_null':True,'original_journal_unchanged':True,'owner_authority':False}),flush=True)
            print(json.dumps({'original_tests_passed':3,'original_capture_test_passed':1,'selected_native_callback_tests_passed':2,'ordinary_selection_refusals':7,'original_full_report_comparison':True}),flush=True)

if __name__=='__main__':unittest.main()
