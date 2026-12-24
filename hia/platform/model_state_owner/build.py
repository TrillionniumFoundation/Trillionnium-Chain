"""Source-bound composition of the real private owner, loader and model binding."""
from __future__ import annotations
import json, os, struct, sys, time
from pathlib import Path
from hia.platform.build import Build as PinnedBuild, inspect_executable
from hia.platform.execution_state.build import compose as old_compose, declarations, identity, regular, unique, digest
from hia.platform.execution_state.rust_oracle import original_manifest

REPOSITORY=Path(__file__).resolve().parents[3]
OWNED='hia/platform/model_state_owner/'
REQUIRED=frozenset({'README.md','includes.json','controller.hepta','emitter.hepta','build.py','native_io.py','cases.py','admission_cases.py','rust_reference.rs','derive_observer.rs','rust_oracle.py','qualify.py','test_integrity.py',
 'authoring/structured_ssa.py','authoring/controller_source.py','authoring/admission_templates.py','authoring/generate_controller.py','authoring/generate_emitter.py','authoring/read_adapter.py'})
SCHEMA='trnm.model-state-owner-build.v1'
IMAGE_ORDER=('owner','root','controller','loader','binding')


def owned_paths(repository:Path=REPOSITORY)->list[str]:
    root=regular(repository,OWNED+'build.py').parent
    names=[]
    for path in sorted(root.rglob('*')):
        if path.is_symlink():raise ValueError('Symbolic owned source')
        if path.is_dir():
            if path.name=='__pycache__':raise ValueError('Bytecode cache is not a source')
            continue
        name=path.relative_to(root).as_posix()
        regular(repository,OWNED+name);names.append(name)
    if set(names)!=REQUIRED:raise ValueError('Owned source set differs: '+repr(sorted(set(names)^REQUIRED)))
    return [OWNED+name for name in names]


def compose(repository:Path=REPOSITORY)->tuple[dict[str,bytes],dict[str,dict],dict[str,dict]]:
    if repository.absolute()!=REPOSITORY or repository.resolve()!=repository:raise ValueError('Import the exact real repository')
    from hia.tools.toolchain import compose_source,pinned_toolchain
    pinned_toolchain()
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    original,captured=old_compose(repository)
    def capture(name):
        raw=regular(repository,name).read_bytes();row=identity(raw)
        if name in captured and captured[name]!=row:raise ValueError('Source changed during capture: '+name)
        captured[name]=row;return raw
    for name in owned_paths(repository)+['rust-toolchain.toml']:capture(name)
    includes=json.loads(capture(OWNED+'includes.json'),object_pairs_hook=unique)
    keys={'platform/model_state_owner/controller.hepta','platform/model_state_owner/emitter.hepta'}
    if set(includes)!={'schema','includes'} or includes['schema']!='trnm.hia.model-state-owner-includes.v1' or set(includes['includes'])!=keys:raise ValueError('Model include inventory differs')
    if includes['includes']['platform/model_state_owner/emitter.hepta']!=[]:raise ValueError('Emitter must be standalone')
    global_includes=json.loads(capture('hia/components.json'),object_pairs_hook=unique)['includes']
    if any(global_includes.get(name)!=rows for name,rows in includes['includes'].items()):raise ValueError('Shared and local explicit includes differ')
    sources={'owner':original['owner'],'root':original['root'],'old_emitter':original['linux_emitter']}
    own=capture(OWNED+'controller.hepta');names=set(declarations(own));pieces=[own]
    available=declarations(original['owner'])
    seen=set()
    for row in includes['includes']['platform/model_state_owner/controller.hepta']:
        if not isinstance(row,dict) or set(row)!={'source','functions'} or not isinstance(row['functions'],list) or not row['functions']:raise ValueError('Malformed selected helpers')
        source='hia/'+row['source']
        if source not in captured:raise ValueError('Helper was not in the original owner capture')
        functions=declarations(capture(source))
        if source in seen:raise ValueError('Duplicate helper source')
        seen.add(source)
        for name in row['functions']:
            if not isinstance(name,str) or name in names or name not in functions or name not in available or functions[name]!=available[name]:raise ValueError('Missing, duplicate or changed original helper')
            names.add(name);pieces.append(functions[name])
    sources['controller']=b''.join(pieces)
    assemble_program(sources['controller'])
    for name,path in (('loader','hia/src/state/integer_model_load.hepta'),('binding','hia/src/state/integer_evolution_binding.hepta')):
        combined,dependencies=compose_source(regular(repository,path))
        for source,content in dependencies:
            relative=source.relative_to(repository).as_posix()
            if capture(relative)!=content:raise ValueError('Canonical native dependency changed')
        sources[name]=combined
    sources['emitter']=capture(OWNED+'emitter.hepta')
    raw_identities={name:identity(raw) for name,raw in sources.items()}
    sources={name:render_assembly(assemble_program(raw).as_dict()).encode() for name,raw in sources.items()}
    return sources,dict(sorted(captured.items())),raw_identities


def check_sources(inputs:dict,original:dict)->None:
    _,current,_=compose()
    if current!=inputs or original_manifest(REPOSITORY)!=original:raise ValueError('Exact source closure changed')


def bind_images(elf:bytes,images:dict,old_elf:bytes)->None:
    inspect_executable(elf)
    body=b''.join(images[name] for name in IMAGE_ORDER)
    sizes=tuple(len(images[name]) for name in IMAGE_ORDER)
    if len(elf)!=4096+len(body) or elf[4096:]!=body or struct.unpack_from('<5Q',elf,1552)!=sizes:raise ValueError('Native emitted image identities/extents differ')
    if old_elf[1560:]!=images['owner']+images['root'] or len(old_elf)!=1560+len(images['owner'])+len(images['root']):raise ValueError('Actual original emitter did not bind both original images')
    prefix=bytearray(elf[:1560])
    for start,end in ((96,112),(1552,1560),(0x2ea,0x2f1),(0x3b8,0x3c6)):prefix[start:end]=old_elf[start:end]
    if bytes(prefix)!=old_elf[:1560]:raise ValueError('Original syscall body changed beyond explicit selectors and sizes')


class Build:
    def __init__(self,output:Path):
        if not __debug__:raise ValueError('Optimized Python is not admitted')
        self.output=output.absolute()
        if self.output.resolve()!=self.output or self.output==REPOSITORY or REPOSITORY in self.output.parents:raise ValueError('Real external output is required')
        self.output.mkdir(mode=0o700)
        sys.path.insert(0,os.environ['HIA_TOOLCHAIN_ROOT'])
        self.sources,self.inputs,self.raw_inputs=compose()
        self.original=original_manifest(REPOSITORY)
        self.pinned=PinnedBuild(self.output/'pinned-native')
        self.images={};self.executable=None;self.report=None
    def build(self)->dict:
        start=time.monotonic_ns();error=None;source_errors=[];old_elf=None
        try:
            for name in (*IMAGE_ORDER,'old_emitter','emitter'):
                source=self.sources[name]
                (self.output/(name+'.hepta')).write_bytes(source)
                image=self.pinned.stage(self.pinned.compiler,source,'compile-'+name)
                self.images[name]=image
                (self.output/(name+('.elf' if name.endswith('emitter') else '.flat'))).write_bytes(image)
            original_input=struct.pack('<QQ',len(self.images['owner']),len(self.images['root']))+self.images['owner']+self.images['root']
            old_elf=self.pinned.stage(self.images['old_emitter'],original_input,'emit-original-owner')
            (self.output/'original-owner.elf').write_bytes(old_elf)
            payload=struct.pack('<5Q',*(len(self.images[name]) for name in IMAGE_ORDER))+b''.join(self.images[name] for name in IMAGE_ORDER)
            elf=self.pinned.stage(self.images['emitter'],payload,'emit-model-owner')
            (self.output/'owner.elf').write_bytes(elf)
            bind_images(elf,self.images,old_elf)
            self.executable=elf
        except BaseException as failure:error=repr(failure)
        finally:
            for label,check in (('pinned_compiler',self.pinned.check_pin),('sources',lambda:check_sources(self.inputs,self.original))):
                try:check()
                except BaseException as failure:source_errors.append({'stage':label,'error':repr(failure)})
            self.report={'schema':SCHEMA,'status':'PASS' if error is None and not source_errors and self.executable is not None else 'FAIL',
                'source_inputs':self.inputs,'source_set_sha256':digest(self.inputs),
                'original_sources':self.original,'original_source_set_sha256':digest(self.original),
                'unnormalized_compositions':self.raw_inputs,'composed_inputs':{name:identity(raw) for name,raw in self.sources.items()},
                'compiler_sha256':identity(self.pinned.compiler)['sha256'],'compiler_qualification_binding':self.pinned.binding,
                'toolchain':self.pinned.lock,'stages':self.pinned.stages,'images':{name:identity(raw) for name,raw in self.images.items()},
                'executable':None if self.executable is None else identity(self.executable),
                'original_executable':None if old_elf is None else identity(old_elf),'old_syscall_body_preserved':self.executable is not None,
                'source_after':{'status':'PASS' if not source_errors else 'FAIL','errors':source_errors},'failure':error,
                'runtime_host_proxy':False,'original_rust_executed':False,'elapsed_ns':time.monotonic_ns()-start}
            (self.output/'build.json').write_text(json.dumps(self.report,sort_keys=True,indent=2)+'\n')
        if self.report['status']!='PASS':raise RuntimeError('Actual model owner build failed: '+repr(self.report['failure']))
        return self.report
