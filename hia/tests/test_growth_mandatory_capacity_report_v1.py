"""Exact original growth-status pure mandatory capacity report body differential.

The unchanged original Node checked active snapshot and original mandatory-owner
guard are deliberately outside this typed report-only candidate. The reference
body is copied byte-exact from current growth_cli.rs into an isolated locked
trnm-mvcc-fee test, with projected height/State fields and original actual
mandatory_owners; this is not a full Node or CLI qualification.
"""
from __future__ import annotations
import hashlib,json,os,struct,subprocess,tempfile,unittest
from pathlib import Path
from .native_support import NativeModule
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/consensus/growth_mandatory_capacity_report_v1.hepta'
WITNESS=Path(__file__).with_name('rust_growth_mandatory_capacity_report_v1_reference.rs')
CLI=Path('trillionnium/crates/trnm-pon-node/src/growth_cli.rs')
LIB=Path('trillionnium/crates/trnm-mvcc-fee/src/lib.rs')
BODY_SHA='1f36f751a6f8274d1af522221b26a828de93eb61d3db7efdb6d63a1b42d63b1a'
CLI_SHA='d443217428ab6fc0d07c2f170a41f912eedd3ddff1cc1320eea01fb4872a1023'
LIB_SHA='4a679f79eaa3ac10a1e6731e3cd2a4709422cc10db9d6572e389d01feef61ec0'
GUARD_SHA='c2e2059fa93fbfa8f5acd3edf856812137a928d3975c50b6d6860e9dc3b8925f'
SNAPSHOT_SHA='79d4048bf04061cb839bb3c23f19ef1c63b0bdabb77aa68dc981abc152131ea2'
LOCK='7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'
SCOPE=('trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates','trillionnium/apps','trillionnium/bins','trillionnium/rust-toolchain.toml','rust-toolchain.toml','trillionnium/.cargo','trillionnium/config','config/work-profile','formal','protocol')
SCOPE += (
    'config/pon/checkpoint-tile-task-v1.json',
    'config/pon/continuity-v1.json',
    'config/pon/devnet-v1.json',
    'config/pon/evaluation-round-v1.json',
    'config/pon/growth-reference-v2.json',
    'config/pon/integer-factor-candidate-v2.json',
    'config/pon/ledger-v1.json',
    'config/pon/model-composition-v4.json',
    'config/pon/model-composition-v6.json',
    'config/pon/model-evidence-v3.json',
    'config/pon/model-evolution-v5.json',
    'config/pon/model-family-evolution-v3.json',
    'config/pon/model-family-integer-factor-v2.json',
    'config/pon/model-family-smollm2-135m-v1.json',
    'config/pon/model-family-v1.json',
    'config/pon/model-source-composition-v6.json',
    'config/pon/operator-actors-dev-v1.json',
    'config/pon/operator-checkpoint-tile-v1.json',
    'config/pon/public-evaluation-model-evolution-v5.json',
    'config/pon/public-evaluation-model-source-composition-v6.json',
    'config/pon/public-evaluation-native-v1.json',
    'config/pon/public-evaluation-quorum-v2.json',
    'config/pon/public-evaluation-source-composition-v6.json',
    'config/pon/qualified-task-lifecycle-v2.json',
    'config/pon/qualified-task-lifecycle-v3.json',
    'config/pon/qualified-task-lifecycle-v4.json',
    'config/pon/qualified-work-task-v1.json',
    'config/pon/work-profile-v1.json',
)
SCOPE += (
    'tests/vectors/pon/native-growth-reference-v2.json',
)
def sha(raw):return hashlib.sha256(raw).hexdigest()

def reference(base):
    tree=base/'source';tree.mkdir()
    assert sha((ROOT/'trillionnium/Cargo.lock').read_bytes())==LOCK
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
    cli=(tree/CLI).read_bytes();assert sha(cli)==CLI_SHA
    start=cli.index(b'fn mandatory_capacity(');end=cli.index(b'\nfn status(',start)
    body=cli[start:end];assert sha(body)==BODY_SHA
    assert sha((tree/'trillionnium/crates/trnm-mvcc-fee/src/pon_executor/growth.rs').read_bytes())==GUARD_SHA
    assert sha((tree/'trillionnium/crates/trnm-pon-node/src/store/growth.rs').read_bytes())==SNAPSHOT_SHA
    owner=tree/LIB;raw=owner.read_bytes();assert sha(raw)==LIB_SHA
    extracted=owner.with_name('hia_growth_capacity_original_body.rs')
    extracted.write_bytes(body)
    extra=owner.with_name('hia_growth_capacity_reference.rs')
    extra.write_bytes(WITNESS.read_bytes())
    owner.write_bytes(raw+b'\n#[cfg(test)]\nmod hia_growth_report_reference { include!("hia_growth_capacity_reference.rs"); }\n')
    capture=base/'capture.bin'
    target=Path(os.environ.get('TRNM_GROWTH_CAPACITY_TARGET',str(base/'target'))).resolve()
    env=dict(os.environ,TRNM_GROWTH_CAPACITY_CAPTURE=str(capture),TMPDIR='/tmp',CARGO_NET_OFFLINE='true')
    cargo=os.environ['TRNM_HIA_CARGO']
    result=subprocess.run([cargo,'test','--locked','--offline','-p','trnm-mvcc-fee','--lib','--no-run','--message-format=json','--target-dir',str(target)],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=1800)
    assert result.returncode==0,(result.stderr[-16000:],result.stdout[-16000:])
    binaries=[]
    for line in result.stdout.splitlines():
        event=json.loads(line)
        if event.get('reason')=='compiler-artifact' and event.get('target',{}).get('name')=='trnm_mvcc_fee' and event.get('executable') and event.get('profile',{}).get('test'):
            binaries.append(Path(event['executable']))
    assert len(binaries)==1,binaries
    exe=binaries[0];assert exe.is_relative_to(target)
    listing=subprocess.check_output([str(exe),'--list'],text=True)
    for leaf in ('mandatory_owner_ranges_keep_shared_future_zero_and_lexical_capacity_errors','original_growth_capacity_report_reference'):
        names=[line.removesuffix(': test') for line in listing.splitlines() if line.endswith('::'+leaf+': test')]
        assert len(names)==1,(leaf,names)
        done=subprocess.run([str(exe),'--exact',names[0],'--test-threads=1'],cwd=tree/'trillionnium',env=env,capture_output=True,timeout=120)
        assert done.returncode==0 and b'1 passed; 0 failed' in done.stdout,(names,done.stdout,done.stderr)
    owner.write_bytes(raw);extra.unlink();extracted.unlink()
    assert owner.read_bytes()==raw and (tree/CLI).read_bytes()==cli
    data=capture.read_bytes();assert data[:8]==b'GMREFV01'
    at=8;rows=[]
    while at<len(data):
        n=struct.unpack_from('<I',data,at)[0];at+=4
        frame=data[at:at+n];at+=n
        out=data[at:at+93];at+=93
        assert len(frame)==n and len(out)==93
        rows.append((frame,out))
    assert at==len(data) and len(rows)==65
    assert len(rows[-1][0])==32+65_536*10
    print(json.dumps({'source_files':count,'exact_original_body_sha256':sha(body),'reference_rows':len(rows),'original_refusals':5,'retained_original_test_passed':1,'binary_sha256':sha(exe.read_bytes()),'capture_sha256':sha(data),'max_typed_row_count':65536,'full_node_cli_qualification':False}),flush=True)
    return rows

class GrowthMandatoryCapacityReport(unittest.TestCase):
    def test_exact_original_pure_body_both_backends(self):
        assert SOURCE.relative_to(ROOT/'hia').as_posix() not in json.loads((ROOT/'hia/components.json').read_text())['includes']
        with tempfile.TemporaryDirectory(prefix='trnm-growthcap-',dir='/tmp') as td:
            rows=reference(Path(td))
            for backend in ('direct','selfhost'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as mod:
                    totals={'positive':0,'capacity':0,'malformed':0,'overflow':0}
                    def verify(batch):
                        calls=[('f0',[f,b'\xa5'*cap,b'\x5a'*13]) for f,cap,code,want,kind in batch]
                        answers=mod.call_many(calls,timeout=60)
                        for entry,call,answer in zip(batch,calls,answers,strict=True):
                            f,cap,code,want,kind=entry
                            answer.require_returned()
                            self.assertEqual(answer.value,code)
                            self.assertEqual(answer.arguments,[f,want,call[1][2]])
                            totals[kind]+=1
                    for at in range(0,len(rows)-1,16):
                        batch=[]
                        for frame,want in rows[at:min(at+16,len(rows)-1)]:
                            batch.extend([(frame,93,0,want,'positive'),(frame,101,0,want+b'\xa5'*8,'positive'),(frame,92,102,b'\xa5'*92,'capacity')])
                        verify(batch)
                    big,want=rows[-1]
                    for entry in [(big,93,0,want,'positive'),(big,101,0,want+b'\xa5'*8,'positive'),(big,92,102,b'\xa5'*92,'capacity')]:verify([entry])
                    def frame(height,owners,n,body=b''):
                        return b'GMCRPT01'+struct.pack('<3Q',height,owners,n)+body
                    one=bytes([0,0])+struct.pack('<Q',1)
                    base=frame(0,0,0)
                    invalid=[b'',base[:-1],base+b'X',b'INVALID!'+base[8:],
                        frame(0,33,0),frame(0,0,65537),frame(0,1,1),
                        frame(0,1,1,bytes([2,0])+struct.pack('<Q',1)),
                        frame(0,1,1,bytes([0,1])+struct.pack('<Q',1)),
                        frame(0,0,1,one),frame(0,2,1,one),frame(0,1,0)]
                    verify([(f,101,100,b'\xa5'*101,'malformed') for f in invalid])
                    verify([(frame(2**64-1,0,0),101,101,b'\xa5'*101,'overflow'),(base,0,102,b'','capacity')])
                    print(json.dumps(dict(totals,backend=backend,artifact_sha256=mod.artifact_sha256,source_sha256=sha(SOURCE.read_bytes()),admission_authority=False,default_selected=False)),flush=True)
if __name__=='__main__':unittest.main()
