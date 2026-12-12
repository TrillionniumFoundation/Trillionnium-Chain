"""Qualification-only mapping observer around exact Snapshot production objects."""
from __future__ import annotations
import json
import os
import re
from pathlib import Path
import shutil

from ..build import HERE, ROOT
from .build_wal_observer import INPUT_OBJECTS, PUBLIC
from hia.platform.task_kernel.build_boundary import SourceBuild
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

QUALIFICATION=Path(__file__).resolve().parent
WRAPPED=('trnm_snapshot_coordinator_step','trnm_task_provider','trnm_snapshot_rows_step','mremap','malloc','trnm_task_provider_reset')

class ArenaObserverBuild(SourceBuild):
    def __init__(self,production,output):
        super().__init__(Path(output));self.production=Path(production).absolute()
        self.report.update(schema='trnm.hia.snapshot-arena-observer-build.v2',
            scope='Qualification-only real mapping observation of exact production objects',
            status='FAIL',finalized=False,runtime_executed=False,full_snapshot_qualification=False)
        self.write()

    def fence(self):
        need({p:identity(p) for p in self.sources}==self.sources,'Arena observer source/artifact changed')
        if hasattr(self,'loaded_artifacts'):
            need({p:identity(p) for p in self.loaded_artifacts}==self.loaded_artifacts,'Actual arena observer artifact changed')
        environment_fence(os.environ)
        if hasattr(self,'names'):
            need(self.names==sorted(str(p) for p in HERE.rglob('*') if p.is_file()),'Arena observer inventory changed')

    def run(self):
        try:
            environment_fence(os.environ)
            self.stage('preflight',['bash','scripts/project-preflight.sh','--audit'])
            receipt=self.production/'build.json';self.capture(receipt)
            production=json.loads(receipt.read_text())
            need(production['schema']=='trnm.hia.state-import-native-snapshot-build.v1'
                 and production['status']=='PASS' and production['finalized']
                 and production['source_before']==production['source_after'],
                 'Actual completed production native build required')
            self.names=sorted(str(p) for p in HERE.rglob('*') if p.is_file())
            for name in self.names:
                need(name in production['source_before'],'Arena observer source not captured by fresh production build')
                self.capture(Path(name))
            for name,expected in production['source_before'].items():
                self.capture(Path(name));need(self.sources[name]==expected,'Production captured source changed')
            for name,expected in production['artifacts'].items():
                path=self.production/name;self.capture(path)
                need(self.sources[str(path)]==expected,'Actual production artifact changed')
            provider_dir=Path(production['provider_build']).parent;self.verify_provider(provider_dir)
            provider=json.loads((provider_dir/'build.json').read_text())
            cc=Path(provider['compiler']['path']).resolve(strict=True);self.capture(cc)
            need(identity(cc)=={n:provider['compiler'][n] for n in ('bytes','sha256')},'Provider compiler changed')
            contract=json.loads((QUALIFICATION/'arena/abi.json').read_text())
            driver=json.loads((HERE/'driver/driver_abi.json').read_text())
            need(contract['schema']=='trnm.snapshot-arena-observer-abi.v2' and contract['qualification_only']
                 and contract['coordinator_fields']==driver['coordinator_fields']
                 and contract['sql_extent']==driver['buffers']['sql_state']==driver['buffers']['sql_work'],
                 'Arena observer differs from exact private carrier ABI')
            carrier=(HERE/'driver/adapter_linux_x64.S').read_text()
            actual_constants={name:int(value) for name,value in re.findall(r'(?m)^\.set (CONTEXT_BYTES|C_[A-Z_]+), ([0-9]+)$',carrier)}
            need(actual_constants==contract['context_constants'] and '.set OWNER_MAGIC, '+contract['owner_magic_hex'] in carrier,
                 'Observed private context differs from the exact production carrier')
            proof=contract['pending_growth_invariant']
            requirement=next(row['requirement'] for row in json.loads((HERE/'strict_qualification.json').read_text())['required_controls']
                             if row['id']=='native-arena-relocation')
            need(proof['schema']=='trnm.snapshot-reachable-growth-invariant.v1'
                 and proof['strict_requirement_unchanged']==requirement,
                 'Reachable-growth proof changed the strict obligation')
            need(proof['function_rosters']=={lane:sorted(functions) for lane,functions in production['function_sources'].items()},
                 'Native function roster differs from the reviewed growth proof')
            proof_paths={record['source'] for lane in production['function_sources'].values() for record in lane.values()}
            proof_paths|={str(HERE/'driver/adapter_linux_x64.S'),str(HERE/'includes.json'),
                          str(ROOT/'hia/platform/state_import_row_stream/includes.json')}
            need(set(proof['source_files'])=={str(Path(path).relative_to(ROOT)) for path in proof_paths},
                 'Reviewed growth proof source set differs')
            for name,expected in proof['source_files'].items():
                need(production['source_before'][str(ROOT/name)]==expected==identity(ROOT/name),
                     'Reviewed pending-growth proof source changed')
            need('.set INITIAL_OUTPUT, 4096' in carrier and contract['sql_extent']==1048576,
                 'Carrier growth precondition changed')
            (self.output/'observer-contract.json').write_text(json.dumps(contract,indent=2,sort_keys=True)+'\n')
            wrapper=self.output/'arena-observer.o'
            self.stage('assemble-observer',[cc,'-c','-x','assembler','-fPIC','-Wa,--fatal-warnings',
                       QUALIFICATION/'arena_observer.S','-o',wrapper])
            undefined=self.stage('observer-undefined',['nm','--undefined-only',wrapper]).decode().splitlines()
            need({line.split()[-1] for line in undefined if line.strip()}==
                 {'__real_'+name for name in WRAPPED}|{'__errno_location'},'Unexpected observer import')
            self.stage('observer-disassembly',['objdump','-dr',wrapper])
            shutil.copyfile(self.production/'provider.so',self.output/'provider.so')
            need(identity(self.output/'provider.so')==production['artifacts']['provider.so'],'Actual provider copy changed')
            library=self.output/'state-import-snapshot.so'
            self.stage('link-observer',[cc,'-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections',
                *('-Wl,--wrap='+name for name in WRAPPED),
                '-Wl,--version-script='+str(QUALIFICATION/'arena/exports.map'),
                *(self.production/name for name in INPUT_OBJECTS),wrapper,
                '-L'+str(self.output),'-Wl,-rpath,$ORIGIN','-l:provider.so','-lm','-ldl','-lpthread','-o',library])
            actual=self.stage('observer-exports',['nm','-D','--defined-only',library]).decode().splitlines()
            actual={line.split()[-1] for line in actual if line.strip()}
            need(actual==PUBLIC|{'trnm_snapshot_arena_observer_set'},'Unexpected arena observer/private export')
            original=self.stage('production-exports',['nm','-D','--defined-only',self.production/'state-import-snapshot.so']).decode().splitlines()
            need({line.split()[-1] for line in original if line.strip()}==PUBLIC,'Production gained an observer entry')
            self.stage('observer-dependencies',['readelf','-d',library]);self.fence()
            self.report.update(status='PASS',finalized=True,source_location=production['source_location'],
                production_receipt={'path':str(receipt),**identity(receipt)},
                production_library=production['artifacts']['state-import-snapshot.so'],
                exact_production_objects={name:production['artifacts'][name] for name in INPUT_OBJECTS},
                observer_contract=contract,public_symbols=sorted(actual),
                source_before=self.sources,source_after={p:identity(p) for p in self.sources},
                artifacts={p.name:identity(p) for p in self.output.iterdir()
                    if p.is_file() and p.suffix in {'.o','.so','.json'} and p.name!='build.json'})
            self.loaded_artifacts={str(self.output/name):value for name,value in self.report['artifacts'].items()}
            self.fence();self.write();return self.report
        except BaseException as error:
            self.report.update(status='FAIL',finalized=False,failure=repr(error),source_before=self.sources)
            self.write();raise
