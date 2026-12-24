"""Actual original private Rust projection constructor + real owner, then native encoding differential.
This fixture is candidate-only: no native owner or authority and no production selection.
"""
from __future__ import annotations
import hashlib,json,os,re,struct,subprocess,tempfile,unittest
from pathlib import Path
from .native_support import NativeModule
ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'hia/src/peer_lease/recovery_projection_encoder_selfcontained_v2.hepta'
ORIGINAL=Path('trillionnium/crates/trnm-peer-lease/src/payload_recovery/part_06_projection.rs')
WITNESS=Path(__file__).with_name('rust_peer_lease_recovery_projection_encoder_current_v2_reference.rs')
ORIGINAL_SHA='9ba0fe4f0f4405d1c53f43ad5f0f6c136a084af69f80c551f05c642e39316f4b'
COPY_SCOPE=('trillionnium/Cargo.toml','trillionnium/Cargo.lock','trillionnium/crates','trillionnium/apps','trillionnium/bins','trillionnium/rust-toolchain.toml','rust-toolchain.toml','trillionnium/.cargo','trillionnium/config','config/work-profile','formal','protocol')
WORK=8192
def sha(raw):return hashlib.sha256(raw).hexdigest()
CURRENT_LOCK_SHA='7e8cca8e3ffefe3892a2e896f5d518b9fce22ecbf696e54a6ea9b757e78a03ae'
OWNED_PREFIX_SHA='39d49208d9491e90a3773aad32e2d0122c241ea49d82cb8e5dc95cb292e5a50c'
HELPERS=(
    ('hia/src/peer_lease/values.hepta','dd3ea62eaf43abd541f4592fa3d769912befa99e6a66b17e8c6c09b65ffa4766',
     ('pl_read','pl_be','pl_copy','pl_mcopy','pl_hash','pl_domain_projection','pl_zero')),
    ('hia/src/crypto/sha256_stream.hepta','a9963eb3bf233d699b8739999a8b3740e4fef755ef7e3a679ae31788987f13fe',
     ('tr_sha_init','tr_sha_compress','tr_sha_rotr','tr_get','tr_put')),
)
def own_functions(raw):
    declarations=[m.decode() for m in re.findall(rb"(?m)^fn ([A-Za-z_][A-Za-z_0-9]*)\(",raw)]
    matches=list(re.finditer(rb"(?ms)^fn ([A-Za-z_][A-Za-z_0-9]*)\([^\n]*\n.*?^end(?:\n|$)",raw))
    functions={m.group(1).decode():m.group(0) for m in matches}
    assert len(matches)==len(functions)==len(declarations) and set(functions)==set(declarations)
    return functions

def verify_selfcontained():
    """Retain exact prior owned code + verbatim ordered canonical helpers.

    No new package/global component registration, copied replacement algorithm,
    or silently accepted helper drift. The compiled self-contained program must
    match the deterministic composition of the exact canonical source.
    """
    raw=SOURCE.read_bytes()
    marker=b"\nfn pl_read("
    assert raw.count(marker)==1
    end=raw.index(marker)+1
    owned=raw[:end]
    assert sha(owned)==OWNED_PREFIX_SHA
    blocks=[owned]
    accepted=set(own_functions(owned))
    for rel,want,names in HELPERS:
        source=(ROOT/rel).read_bytes()
        assert sha(source)==want,rel
        original=own_functions(source)
        for name in names:
            assert name in original and name not in accepted,name
            accepted.add(name)
            blocks.append(original[name].rstrip()+b"\n")
    assert raw==b"".join(blocks)
    assert set(own_functions(raw))==accepted
    component=json.loads((ROOT/'hia/components.json').read_text())
    assert SOURCE.relative_to(ROOT/'hia').as_posix() not in component['includes']
    return sha(raw)

def reference(base):
    assert sha((ROOT/'trillionnium/Cargo.lock').read_bytes())==CURRENT_LOCK_SHA
    tree=base/'source'
    tree.mkdir()
    entries=subprocess.check_output(['git','ls-files','--stage','-z','--',*COPY_SCOPE],cwd=ROOT).split(b'\0')
    count=0
    for entry in filter(None,entries):
        meta,name=entry.split(b'\t',1); mode,oid,stage=meta.split()
        assert stage==b'0'
        rel=Path(os.fsdecode(name))
        # Only original build/source and fixture files; never retained evidence.
        if any(part in ('evidence','artifacts','research','qualification','logs','target') for part in rel.parts):continue
        src=ROOT/rel
        if not src.is_file():
            continue
        assert mode in (b'100644',b'100755'),rel
        raw=src.read_bytes()
        assert hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest().encode()==oid,rel
        dst=tree/rel;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(raw);count+=1
        if mode==b'100755':dst.chmod(0o755)
    assert sha((tree/"trillionnium/Cargo.lock").read_bytes())==CURRENT_LOCK_SHA
    owner=tree/ORIGINAL
    raw=owner.read_bytes()
    assert sha(raw)==ORIGINAL_SHA
    assert raw.rstrip().endswith(b'}')
    extra=owner.with_name('hia_projection_encoder_reference.rs')
    extra.write_bytes(WITNESS.read_bytes())
    owner.write_bytes(raw.rstrip()[:-1]+b'\n    include!("hia_projection_encoder_reference.rs");\n}\n')
    capture=base/'capture.bin'
    target=Path(os.environ.get('TRNM_PROJECTION_ENCODER_TARGET',str(base/'target'))).resolve()
    env=dict(os.environ,TRNM_PROJECTION_ENCODER_CAPTURE=str(capture),TMPDIR='/tmp',CARGO_NET_OFFLINE='true')
    cargo=os.environ['TRNM_HIA_CARGO']
    cmd=[cargo,'test','--locked','--offline','-p','trnm-peer-lease','--lib','--no-run','--message-format=json','--target-dir',str(target)]
    p=subprocess.run(cmd,cwd=tree/'trillionnium',capture_output=True,env=env,timeout=800)
    if p.returncode:raise AssertionError(p.stderr.decode(errors='replace')[-16000:]+p.stdout.decode(errors='replace')[-16000:])
    bins=[]
    for line in p.stdout.splitlines():
        msg=json.loads(line)
        if msg.get('reason')=='compiler-artifact' and msg.get('target',{}).get('name')=='trnm_peer_lease' and msg.get('executable') and msg.get('profile',{}).get('test'):
            bins.append(Path(msg['executable']))
    assert len(bins)==1,bins
    exe=bins[0];assert exe.is_relative_to(target) and b'PLENCREF1' in exe.read_bytes()
    prefix='payload_recovery::projection_tests::'
    retained=('projection_is_self_consistent_and_candidate_only',
        'projection_digest_binds_target_and_status',
        'owner_status_projection_reuses_endpoint_fence',
        'canonical_projection_round_trips_all_status_shapes',
        'projection_decoder_rejects_tamper_and_trailing_bytes')
    for name in retained:
        checked=subprocess.run([str(exe),'--exact',prefix+name,'--test-threads=1'],cwd=tree/'trillionnium',
                               capture_output=True,env=env,timeout=120)
        assert checked.returncode==0 and b'1 passed; 0 failed' in checked.stdout,(name,checked.returncode,checked.stdout,checked.stderr)
    test=prefix+'projection_encoder_current_reference'
    p=subprocess.run([str(exe),'--exact',test,'--test-threads=1'],cwd=tree/'trillionnium',capture_output=True,env=env,timeout=120)
    assert p.returncode==0,(p.stdout,p.stderr)
    assert b'1 passed; 0 failed' in p.stdout and capture.is_file()
    owner.write_bytes(raw);extra.unlink()
    assert sha(owner.read_bytes())==ORIGINAL_SHA
    data=capture.read_bytes();assert data[:9]==b'PLENCREF1';at=9;rows=[]
    while at<len(data):
        n=struct.unpack_from('<I',data,at)[0];at+=4;frame=data[at:at+n];at+=n
        n=struct.unpack_from('<I',data,at)[0];at+=4;expected=data[at:at+n];at+=n
        assert len(expected)==n and expected[-35:-32]==bytes([1,0,0])
        rows.append((frame,expected))
    assert at==len(data) and len(rows)==9
    print(json.dumps({'original_passed':1,'retained_original_tests':len(retained),'reference_rows':len(rows),'copied_source_files':count,'binary_sha256':sha(exe.read_bytes()),'capture_sha256':sha(data)}),flush=True)
    return rows

def observe(mod,frame,expected,code=0,capacity=None,work=WORK+13):
    if capacity is None:capacity=len(expected)+13
    out=bytes([0xA5])*capacity
    scratch=bytes([0x5A])*work
    ans=mod.call('f0',[frame,out,scratch]).require_returned()
    assert ans.value==code,(ans.value,code)
    assert ans.arguments[0]==frame
    assert ans.arguments[2][WORK:]==scratch[WORK:]
    if code!=0:assert ans.arguments[2]==scratch
    assert ans.arguments[1]==(expected+out[len(expected):] if code==0 else out)
    return ans

class ProjectionEncoder(unittest.TestCase):
    def test_exact_selfcontained_composition_without_global_registration(self):
        print(json.dumps({"selfcontained_sha256":verify_selfcontained(),"global_components_changed":False}),flush=True)

    def test_original_owner_and_typed_shapes_both_backends(self):
        verify_selfcontained()
        with tempfile.TemporaryDirectory(prefix='trnm-pr-enc-',dir='/tmp') as td:
            rows=reference(Path(td))
            for backend in ('direct','selfhost'):
                with NativeModule(SOURCE,byte_exports=('f0',),backend=backend) as mod:
                    for frame,expected in rows:
                        observe(mod,frame,expected)
                        observe(mod,frame,b'',102,len(expected)-1)
                    frame=rows[0][0]
                    def word(at,value):return frame[:at]+struct.pack('<Q',value)+frame[at+8:]
                    invalid=[(b'INVALID!'+frame[8:],100),(frame[:-1],100),(frame+b'X',100),
                             (word(216,5),100),(word(40,0),101),(word(112,3),101),
                             (word(152,0),101),(word(168,256),101),(word(176,8388609),101),
                             (word(240,1<<32),101),(frame[:48]+bytes(32)+frame[80:],101)]
                    for data,code in invalid:observe(mod,data,b'',code,400)
                    observe(mod,frame,b'',102,400,WORK-1)
                    print(json.dumps({'backend':backend,'artifact_sha256':mod.artifact_sha256,
                        'positive':len(rows),'capacity_negatives':len(rows)+1,'malformed_negatives':len(invalid),
                        'candidate_only':True,'production_activation':False,'atomic_with_core':False}),flush=True)

if __name__=='__main__':unittest.main()
