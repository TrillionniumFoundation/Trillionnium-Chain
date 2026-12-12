"""Original RootV3 test adapter with the existing exact prepared PQ provider."""
from __future__ import annotations
import hashlib,json,os,subprocess,time,tomllib
from pathlib import Path
from hia.tests.test_slh_dsa_sha2_256s import (
    pinned_provider,require_original_static_links,require_static_crypto,PINS,ORIGINAL)
from hia.tools.ml_dsa_original import boundary_inputs
from hia.tests.test_root_recovery_checkpoint import PINS as STATE_PINS
from .build import REPOSITORY,EXPLICIT,identity,regular

HERE=Path(__file__).resolve().parent
BASE=REPOSITORY/'trillionnium'

def original_sources():
    roots=['trillionnium/crates/trnm-crypto-primitives','trillionnium/crates/trnm-protocol',
        'trillionnium/Cargo.toml','trillionnium/Cargo.lock','rust-toolchain.toml',
        'scripts/project-preflight.sh','scripts/ci/prepare_pq_provider.sh','AGENTS.md',
        'config/pon/work-profile-v1.json',
        'trillionnium/crates/trnm-pon-node/examples/support/w1_from_zero.rs',
        'tests/fixtures/cpq1-content-v1/vectors.json',*boundary_inputs(REPOSITORY)]
    result=subprocess.run(['git','ls-tree','-rz','HEAD','--',*roots],cwd=REPOSITORY,
                          capture_output=True,check=True,timeout=15)
    if result.stderr:raise ValueError('Unexpected original source inventory stderr')
    sources={}
    for row in result.stdout.split(b'\0'):
        if not row:continue
        meta,name=row.split(b'\t',1);mode,kind,blob=meta.decode().split();name=name.decode()
        if mode not in ('100644','100755') or kind!='blob':raise ValueError('Unsupported original source mode')
        raw=regular(REPOSITORY,name).read_bytes()
        if hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()!=blob:
            raise ValueError('Original source differs from exact commit: '+name)
        sources[name]=identity(raw)
    if not sources:raise ValueError('Missing original source closure')
    for name in ('hia/tests/test_slh_dsa_sha2_256s.py','hia/tests/test_root_recovery_checkpoint.py',
                 'hia/tests/test_settlement_schema_read.py','hia/tests/native_support.py',
                 'hia/tools/ml_dsa_original.py','hia/tools/qualify_ml_dsa.py',*EXPLICIT):
        sources[name]=identity(regular(REPOSITORY,name).read_bytes())
    return dict(sorted(sources.items()))

class Original:
    def __init__(self,output,ambient):
        self.output=Path(output);self.output.mkdir(mode=0o700)
        self.env,self.provider,self.provider_before=pinned_provider(dict(ambient))
        self.inputs=original_sources();self.stages=[]
        self.report={'schema':'trnm.hia.root-v3-original.v1','status':'RUNNING',
                     'source_inputs':self.inputs,'provider':self.provider_before,'stages':self.stages}
        self.save()
    def save(self):
        (self.output/'report.json').write_text(json.dumps(self.report,sort_keys=True,indent=2)+'\n')
    def run(self,label,argv,*,input=None,timeout=180,env=None):
        start=time.monotonic_ns();args=list(map(str,argv))
        try:
            result=subprocess.run(args,cwd=REPOSITORY,env=env or self.env,input=input,
                                  capture_output=True,timeout=timeout,check=False)
            stdout,stderr,code=result.stdout,result.stderr,result.returncode;expired=False
        except subprocess.TimeoutExpired as error:
            stdout,stderr,code=error.stdout or b'',error.stderr or b'',None;expired=True
        stage={'label':label,'argv':args,'exit_code':code,'timed_out':expired,
               'wall_limit_seconds':timeout,'elapsed_ns':time.monotonic_ns()-start}
        if input is not None:
            path=self.output/(label+'.stdin.raw');path.write_bytes(input)
            stage['stdin']={'path':path.name,**identity(input)}
        for stream,raw in (('stdout',stdout),('stderr',stderr)):
            path=self.output/(label+'.'+stream+'.raw');path.write_bytes(raw)
            stage[stream]={'path':path.name,**identity(raw)}
        self.stages.append(stage);self.save()
        if code!=0:raise RuntimeError('Original stage refused: '+label+'; '+stderr[-3000:].decode(errors='replace'))
        return stdout
    def build(self):
        before={name:(BASE/name).read_bytes() for name in PINS}
        for name,raw in before.items():
            if identity(raw)['sha256']!=PINS[name]:raise ValueError('Original root pin differs: '+name)
        requested=os.environ.get('TRNM_HIA_RUSTC','rustc')
        channel=tomllib.loads((REPOSITORY/'rust-toolchain.toml').read_text())['toolchain']['channel']
        version=self.run('rust-version',[requested,'--version'])
        sysroot=Path(self.run('rust-sysroot',[requested,'--print','sysroot']).decode().strip()).resolve(strict=True)
        rustc,cargo=sysroot/'bin/rustc',sysroot/'bin/cargo'
        if version.decode().split()[1]!=channel or self.run('rust-exact-version',[rustc,'--version'])!=version:
            raise ValueError('Pinned Rust toolchain required')
        self.tool_inputs={str(path):identity(path.read_bytes()) for path in (rustc,cargo)}
        self.target=self.output/'target';env={**self.env,'RUSTC':str(rustc),'CARGO_BUILD_JOBS':'2'}
        raw=self.run('cargo-build',[cargo,'build','--locked','--offline','--manifest-path',BASE/'Cargo.toml',
            '--target-dir',self.target,'-p','trnm-crypto-primitives','--features','pq-native-openssl','--message-format=json'],env=env)
        events=[json.loads(line) for line in raw.splitlines()]
        links=require_original_static_links(events,self.env['OPENSSL_DIR'])
        extern=[];artifacts=[]
        for name in ('trnm_crypto_primitives','sha2','openssl'):
            [row]=[event for event in events if event.get('reason')=='compiler-artifact'
                   and event['target']['name']==name and 'lib' in event['target']['kind']
                   and (name!='sha2' or event['package_id'].endswith('#sha2@0.10.9'))]
            if name=='trnm_crypto_primitives' and Path(row['manifest_path'])!=BASE/'crates/trnm-crypto-primitives/Cargo.toml':
                raise ValueError('Wrong original cryptography crate')
            [rlib]=[path for path in row['filenames'] if path.endswith('.rlib')]
            alias='original_crypto' if name=='trnm_crypto_primitives' else name
            extern.extend(['--extern',alias+'='+rlib]);artifacts.append({'package_id':row['package_id'],
                'features':row['features'],'path':rlib,**identity(Path(rlib).read_bytes())})
        original=before[ORIGINAL];fixture=(HERE/'rust_reference.rs').read_bytes()
        module=self.output/'original_pq_root.rs';module.write_bytes(original+b'\n'+fixture)
        if module.read_bytes()[:len(original)]!=original:raise ValueError('Original Rust module prefix changed')
        state_path='crates/trnm-release-bundle/src/root_recovery_v3.rs'
        state=(BASE/state_path).read_bytes()
        if identity(state)['sha256']!=STATE_PINS[state_path]:raise ValueError('Original RootState module pin differs')
        (self.output/'original_root_state.rs').write_bytes(state)
        driver=self.output/'driver.rs';driver.write_text('#![allow(dead_code)]\n'
            'extern crate self as trnm_crypto_primitives;\npub use original_crypto::pq_candidate;\n'
            '#[path="original_pq_root.rs"] pub mod pq_root_v3;\n'
            '#[path="original_root_state.rs"] pub mod root_recovery_v3;\n'
            'fn main() { pq_root_v3::root_v3_original_owner(); }\n')
        self.executable=self.output/'original-root-v3'
        self.run('rust-adapter',[rustc,'--edition=2021','--cfg','feature="pq-native-openssl"',driver,
            '-L','dependency='+str(self.target/'debug/deps'),'-L','native='+str(Path(self.env['OPENSSL_DIR'])/'lib'),
            *extern,'-o',self.executable],env=env,timeout=60)
        self.report.update(status='BUILT_NOT_EXECUTED',openssl_sys=links,linked_rlibs=artifacts,
            tools=self.tool_inputs,executable={'path':str(self.executable),**identity(self.executable.read_bytes())},
            original_module=identity(original),appended_fixture=identity(fixture),combined_module=identity(module.read_bytes()),
            original_state_module=identity(state),
            dynamic_section_sha256=require_static_crypto(self.executable,self.env))
        self.check();self.save();return self.executable
    def check(self):
        if original_sources()!=self.inputs:raise ValueError('Original source fence changed')
        if pinned_provider({**os.environ})[2]!=self.provider_before:raise ValueError('Prepared provider fence changed')
        for path,expected in getattr(self,'tool_inputs',{}).items():
            if identity(Path(path).read_bytes())!=expected:raise ValueError('Rust tool changed')
        if hasattr(self,'executable') and self.report.get('executable'):
            if identity(self.executable.read_bytes())!={key:self.report['executable'][key] for key in ('bytes','sha256')}:
                raise ValueError('Original executable changed')
