"""Bind four real native graphs and immutable source policy to one State heap."""
from __future__ import annotations
import copy,json,struct,time,traceback
from pathlib import Path
from hia.platform.model_evidence_owner.projection_build import Build as ProjectedBuild,source_capture as projection_capture
from hia.platform.model_candidate_owner.build import REPOSITORY,IMAGE_ORDER,check_sources as candidate_check,identity
from hia.platform.execution_state.build import regular
from hia.platform.build import inspect_executable
from .authoring.generate import kernel,controller
from .authoring.emitter import generate

OWNED='hia/platform/model_evidence_admission_owner/'
RUNTIME_SOURCES={'owner':'owner.hepta','root':'root.hepta','controller':'controller.hepta',
                 'kernel':'kernel.hepta','emitter':'emitter.hepta'}
REQUIRED=frozenset({'build.py','native_io.py','cases.py','rust_oracle.py','rust_reference.rs',
 'authoring/static_policy.py','authoring/layouts.py','authoring/kernel_source.py',
 'authoring/controller_source.py','authoring/generate.py','authoring/emitter.py',
 'authoring/compress_fallback.py','compressor_controls.py','kernel_controls.py','qualify.py','test_integrity.py','README.md',*RUNTIME_SOURCES.values()})

def runtime_source(name,generated):
    if name not in RUNTIME_SOURCES:raise ValueError('Unknown runtime graph')
    committed=regular(REPOSITORY,OWNED+RUNTIME_SOURCES[name]).read_bytes()
    if committed!=generated:raise ValueError('Checked-in HIA differs from complete regeneration: '+name)
    return committed

def source_capture():
    directory=regular(REPOSITORY,OWNED+'build.py').parent;names=[]
    for path in sorted(directory.rglob('*')):
        if path.is_symlink() or path.name=='__pycache__':raise ValueError('Noncanonical evidence-stage source')
        if path.is_file():names.append(path.relative_to(directory).as_posix())
        elif not path.is_dir():raise ValueError('Nonregular evidence-stage source')
    if set(names)!=REQUIRED:raise ValueError('Evidence-stage source inventory differs: '+repr(sorted(set(names)^REQUIRED)))
    return {OWNED+name:identity(regular(REPOSITORY,OWNED+name).read_bytes()) for name in names}

EXTRA=('hia/platform/pq_auth/qualification/supervision.py', 'hia/tests/test_model_evidence_admission_owner.py', 'hia/tests/test_sha256_schedule.py', 'hia/tests/test_sha256_words.py', 'hia/tools/component_partition.py', 'hia/tools/ml_dsa_original.py', 'hia/tools/qualify.py')

def extra_capture():
    return {name:identity(regular(REPOSITORY,name).read_bytes()) for name in EXTRA}

def check_sources(inputs,original):
    own=source_capture();projection=projection_capture();extra=extra_capture()
    for group in (own,projection,extra):
        if {name:inputs.get(name) for name in group}!=group:raise ValueError('Complete stage source fence differs')
    candidate_check({name:row for name,row in inputs.items() if name not in own and name not in projection and name not in extra},original)

def bind_executable(elf,images,table,literal):
    inspect_executable(elf)
    sizes=[len(images[name]) for name in IMAGE_ORDER]+[len(table)]
    body=b''.join(images[name] for name in IMAGE_ORDER)+table
    if len(elf)!=4096+len(body) or len(elf)>1048576:raise ValueError('Original complete ELF cap/extent differs')
    expected=bytearray(literal)
    struct.pack_into('<2Q',expected,96,len(elf),len(elf))
    struct.pack_into('<5Q',expected,1552,*sizes)
    if elf[:4096]!=expected or elf[4096:]!=body:raise ValueError('Native graph/table/header bytes differ')
    if struct.unpack_from('<Q',elf,1592)[0]!=0:raise ValueError('Reserved read-only table header differs')
    return {'status':'PASS','bytes':len(elf),'cap_bytes':1048576,'headroom_bytes':1048576-len(elf),
            'code_graphs':4,'data_tables':1,'same_private_heap':True,'all_bytes_counted':True}

class Build(ProjectedBuild):
    def __init__(self,output:Path):
        super().__init__(output)
        self.admission_inputs=source_capture()
        self.all_inputs={**self.inputs,**self.projection_inputs,**self.admission_inputs,**extra_capture()}
        self.table=None;self.literal=None;self.generations={};self.adapter=None
    def build(self):
        started=time.monotonic_ns();baseline=copy.deepcopy(super().build())
        (self.output/'projected-build.json').write_text(json.dumps(baseline,sort_keys=True,indent=2)+'\n')
        (self.output/'projected-owner.elf').write_bytes(self.executable)
        self.executable=None;error=None;checks=[];bound=None;runtime_bindings={}
        try:
            for name in ('owner','root'):
                raw=runtime_source(name,(self.output/(name+'-projected.hepta')).read_bytes())
                runtime_bindings[name]={'path':OWNED+RUNTIME_SOURCES[name],'source':identity(raw),
                    'generated_equal':True,'actual_compiled_image':identity(self.images[name])}
            for name,generate_source in [('kernel',kernel),('controller',controller)]:
                source,generated=generate_source(self.sources[name],REPOSITORY)
                source=runtime_source(name,source)
                if generated['receipt']['functions']>128:raise ValueError('Original native function cap exceeded')
                self.generations[name]=generated['receipt']
                (self.output/(name+'-admission.hepta')).write_bytes(source)
                (self.output/(name+'-admission-unprojected.hepta')).write_bytes(generated['unprojected'])
                (self.output/(name+'-admission-source.py')).write_bytes(generated['source'])
                (self.output/(name+'-admission-generation.json')).write_text(json.dumps(generated['receipt'],sort_keys=True,indent=2)+'\n')
                self.images[name]=self.pinned.stage(self.pinned.compiler,source,'compile-admission-'+name)
                (self.output/(name+'-admission.flat')).write_bytes(self.images[name])
                runtime_bindings[name]={'path':OWNED+RUNTIME_SOURCES[name],'source':identity(source),
                    'generated_equal':True,'actual_compiled_image':identity(self.images[name])}
                if name=='kernel':
                    self.table=generated['compressed_table']
                    (self.output/'policy-table.raw').write_bytes(generated['raw_table'])
                    (self.output/'policy-table.bin').write_bytes(self.table)
            source,self.literal,self.adapter=generate(self.sources['old_emitter'],len(self.table))
            source=runtime_source('emitter',source)
            (self.output/'data-emitter.hepta').write_bytes(source)
            (self.output/'adapter.bin').write_bytes(self.literal)
            self.images['emitter']=self.pinned.stage(self.pinned.compiler,source,'compile-data-emitter')
            (self.output/'data-emitter.elf').write_bytes(self.images['emitter'])
            runtime_bindings['emitter']={'path':OWNED+RUNTIME_SOURCES['emitter'],'source':identity(source),
                'generated_equal':True,'actual_compiled_image':identity(self.images['emitter'])}
            sizes=[len(self.images[name]) for name in IMAGE_ORDER]+[len(self.table)]
            payload=struct.pack('<5Q',*sizes)+b''.join(self.images[name] for name in IMAGE_ORDER)+self.table
            elf=self.pinned.stage(self.images['emitter'],payload,'emit-evidence-admission-owner')
            bound=bind_executable(elf,self.images,self.table,self.literal)
            (self.output/'owner.elf').write_bytes(elf);self.executable=elf
        except BaseException as failure:error={'error':repr(failure),'traceback':traceback.format_exc()}
        finally:
            for name,check in [('compiler',self.pinned.check_pin),('complete-source',lambda:check_sources(self.all_inputs,self.original))]:
                try:check()
                except BaseException as failure:checks.append({'stage':name,'error':repr(failure)})
            self.report={'schema':'trnm.model-evidence-admission-build.v1',
              'status':'PASS' if error is None and not checks and self.executable else 'FAIL',
              'failure':error,'source_inputs':self.all_inputs,'original_sources':self.original,
              'baseline_build':baseline,'generations':self.generations,'adapter':self.adapter,'binding':bound,
              'runtime_sources':runtime_bindings,'all_runtime_sources_checked_in_and_regenerated':len(runtime_bindings)==5,
              'images':{name:identity(raw) for name,raw in self.images.items()},
              'immutable_policy_table':None if self.table is None else identity(self.table),
              'executable':None if self.executable is None else identity(self.executable),
              'stages':copy.deepcopy(self.pinned.stages),'source_after':{'status':'PASS' if not checks else 'FAIL','errors':checks},
              'original_cap_bytes':1048576,'original_function_cap':128,'same_private_heap':True,
              'source_defined_policy':True,'runtime_host_proxy':False,'stage_qualified':False,'full_tag24_accepted':False,
              'elapsed_ns':time.monotonic_ns()-started}
            (self.output/'build.json').write_text(json.dumps(self.report,sort_keys=True,indent=2)+'\n')
        if self.report['status']!='PASS':raise RuntimeError('Actual evidence-stage build failed: '+repr(error))
        return self.report
