"""Pinned HIA RootV3 private verifier ELF; no host runtime crypto or clock proxy."""
from __future__ import annotations
import argparse,json,os,struct,sys
from pathlib import Path
from hia.platform.build import Build as PinnedBuild,INPUTS as PINNED_INPUTS,inspect_executable
from hia.platform.execution_state.build import declarations,digest,identity,regular,unique

HERE=Path(__file__).resolve().parent
REPOSITORY=HERE.parents[2]
PREFIX='hia/platform/root_v3/'
EXPLICIT=(
 'hia/platform/build.py','hia/platform/execution_state/build.py',
 'hia/platform/execution_state/native_io.py',
 'hia/platform/execution_state/physical.py',
 'hia/tools/toolchain.py','hia/components.json','hia/toolchain.lock.json',
 'hia/qualification/compiler-binding.json','hia/qualification/compiler-cold.json',
 'hia/qualification/compiler-cold-full.json.xz','rust-toolchain.toml',
 'trillionnium/Cargo.toml','trillionnium/Cargo.lock',
 'trillionnium/crates/trnm-crypto-primitives/Cargo.toml',
 'trillionnium/crates/trnm-crypto-primitives/src/pq_root_v3.rs',
 'trillionnium/crates/trnm-crypto-primitives/src/pq_candidate.rs',
 'trillionnium/crates/trnm-release-bundle/src/root_recovery_v3.rs')

def owned_paths():
    names=[]
    for path in sorted(HERE.rglob('*')):
        if path.is_symlink():raise ValueError('Symlinked owned source')
        if path.is_dir():
            if path.name=='__pycache__':raise ValueError('Bytecode cache is not an admitted source')
            continue
        if path.suffix not in {'.py','.rs','.hepta','.json','.md','.S'}:
            raise ValueError('Unexpected owned artifact: '+str(path))
        name=path.relative_to(REPOSITORY).as_posix();regular(REPOSITORY,name);names.append(name)
    return names

def compose():
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    from hia.tools.toolchain import compose_source
    captured={}
    def capture(name):
        raw=regular(REPOSITORY,name).read_bytes();mark=identity(raw)
        if name in captured and captured[name]!=mark:raise ValueError('Source changed during composition')
        captured[name]=mark;return raw
    for name in owned_paths()+list(EXPLICIT)+['hia/'+name for name in PINNED_INPUTS]:capture(name)
    manifest=json.loads(capture(PREFIX+'includes.json'),object_pairs_hook=unique)
    if set(manifest)!={'schema','includes'} or manifest['schema']!='trnm.hia.root-v3-includes.v1':
        raise ValueError('Unsupported RootV3 import manifest')
    expected={'owner':'platform/root_v3/owner.hepta','ml':'platform/root_v3/ml_verify.hepta'}
    if set(manifest['includes'])!=set(expected.values()):raise ValueError('Unexpected owned component roster')
    programs={}
    for label,source in expected.items():
        raw=capture('hia/'+source);names=set(declarations(raw));pieces=[raw.rstrip()+b'\n']
        for row in manifest['includes'][source]:
            if not isinstance(row,dict) or set(row)!={'source','functions'} or not row['functions']:
                raise ValueError('Malformed explicit import')
            if not row['source'].startswith(('src/','platform/')) or not row['source'].endswith('.hepta'):
                raise ValueError('Noncanonical imported source')
            available=declarations(capture('hia/'+row['source']))
            for name in row['functions']:
                if name not in available or name in names:raise ValueError('Unknown or duplicate imported function')
                names.add(name);pieces.append(available[name].rstrip()+b'\n')
        programs[label]=b''.join(pieces);assemble_program(programs[label])
    slh,inputs=compose_source(regular(REPOSITORY,'hia/src/crypto/slh_dsa_sha2_256s.hepta'))
    for path,raw in inputs:
        if capture(path.relative_to(REPOSITORY).as_posix())!=raw:raise ValueError('SLH source changed')
    assemble_program(slh);programs['slh']=slh
    emitter=capture(PREFIX+'linux_emitter.hepta');assemble_program(emitter)
    programs['emitter']=emitter
    # The pinned stock compiler accepts canonical compact assembly. This
    # checked round trip changes neither the Core program nor its profile.
    programs={name:render_assembly(assemble_program(raw).as_dict()).encode()
              for name,raw in programs.items()}
    return programs,dict(sorted(captured.items()))

class Build:
    def __init__(self,output):
        self.output=output.absolute()
        if self.output.resolve()==REPOSITORY or REPOSITORY in self.output.resolve().parents:
            raise ValueError('Build output must be outside the repository')
        self.output.mkdir(mode=0o700)
        sys.path.insert(0,os.environ['HIA_TOOLCHAIN_ROOT'])
        self.sources,self.inputs=compose();self.pinned=PinnedBuild(self.output/'pinned-native');self.images={}
    def check(self):
        self.pinned.check_pin();_,after=compose()
        if after!=self.inputs:raise ValueError('Exact source input fence changed')
    def build(self):
        failure=None
        try:
            for name in ('owner','ml','slh','emitter'):
                source=self.sources[name];(self.output/(name+'.hepta')).write_bytes(source)
                self.images[name]=self.pinned.stage(self.pinned.compiler,source,'compile-'+name)
                (self.output/(name+'.image')).write_bytes(self.images[name])
            if any(self.images[name].startswith(b'\x7fELF') for name in ('owner','ml','slh')):
                raise ValueError('Owner and arithmetic must be exact callable native images')
            inspect_executable(self.images['emitter'])
            images=b''.join(self.images[name] for name in ('owner','ml','slh'))
            frame=struct.pack('<3Q',*(len(self.images[name]) for name in ('owner','ml','slh')))+images
            self.executable=self.pinned.stage(self.images['emitter'],frame,'emit-private-owner')
            profile=inspect_executable(self.executable)
            if len(self.executable)!=4272+len(images) or not self.executable.endswith(images):
                raise ValueError('Emitted ELF changed an exact owner/arithmetic image')
            (self.output/'owner.elf').write_bytes(self.executable)
        except BaseException as error:
            failure=repr(error);raise
        finally:
            errors=[]
            try:self.check()
            except BaseException as error:errors.append(repr(error))
            self.report={'schema':'trnm.hia.root-v3-owner-build.v1',
             'status':'PASS' if failure is None and not errors else 'FAIL',
             'source_inputs':self.inputs,'source_set_sha256':digest(self.inputs),
             'toolchain':self.pinned.lock,'compiler_sha256':identity(self.pinned.compiler)['sha256'],
             'compiler_qualification_binding':self.pinned.binding,'stages':self.pinned.stages,
             'images':{name:identity(raw) for name,raw in self.images.items()},
             'executable':identity(self.executable) if hasattr(self,'executable') else None,
             'source_after':{'status':'PASS' if not errors else 'FAIL','errors':errors},
             'failure':failure,'runtime_host_proxy':False,'external_monotonic_clock_or_success_input':False,
             'state_unix_now_is_caller_argument':True,
             'trusted_current_root_authority':False,'original_rust_executed':False}
            (self.output/'build.json').write_text(json.dumps(self.report,sort_keys=True,indent=2)+'\n')
        if self.report['status']!='PASS':raise RuntimeError('Build fence failed; evidence retained')
        return self.report

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--output',type=Path,required=True);args=parser.parse_args()
    report=Build(args.output).build()
    print(json.dumps({key:report[key] for key in ('status','source_set_sha256','executable')},sort_keys=True))

if __name__=='__main__':main()
