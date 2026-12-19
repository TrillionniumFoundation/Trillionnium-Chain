"""Qualification-only SQLite observation around captured production objects."""
from __future__ import annotations
import json
from pathlib import Path
import os
from ..build import HERE, ROOT
from .build_arena_observer import ArenaObserverBuild, WRAPPED as ARENA_WRAPPED
from .build_wal_observer import INPUT_OBJECTS, PUBLIC
from hia.platform.task_kernel.build_boundary import SourceBuild
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

QUALIFICATION=Path(__file__).resolve().parent
TEST_OBSERVER=ROOT/'hia/tests/snapshot_sqlite_observer.c'
CLOSE_CONTRACT=ROOT/'hia/tests/snapshot_sqlite_close_return_contract.json'
WRAPPED=('sqlite3_open_v2','sqlite3_prepare_v2','sqlite3_prepare_v3','sqlite3_step',
         'sqlite3_finalize','sqlite3_close','sqlite3_close_v2')
SQLITE_OBJECTS=('sqlite.o','witness.o','provider.o')
EXTRA_EXPORT='trnm_snapshot_sql_observer_finish'

class SqliteObserverBuild(SourceBuild):
    def __init__(self,production,output):
        super().__init__(Path(output));self.production=Path(production).absolute()
        self.report.update(schema='trnm.hia.snapshot-sqlite-observer-build.v2',
            scope='Qualification-only real SQLite observation; exact captured production objects',
            status='FAIL',finalized=False,runtime_executed=False,full_snapshot_qualification=False)
        self.write()

    def fence(self):
        environment_fence(os.environ)
        need({p:identity(p) for p in self.sources}==self.sources,'SQLite observer source/artifact changed')
        if hasattr(self,'names'):
            need(self.names==sorted(str(p) for p in HERE.rglob('*') if p.is_file()),'SQLite observer inventory changed')
        if hasattr(self,'loaded_artifacts'):
            need({p:identity(p) for p in self.loaded_artifacts}==self.loaded_artifacts,'SQLite observer image changed')

    def run(self):
        try:
            environment_fence(os.environ);self.stage('preflight',['bash','scripts/project-preflight.sh','--audit'])
            receipt=self.production/'build.json';self.capture(receipt);production=json.loads(receipt.read_text())
            need(production['schema']=='trnm.hia.state-import-native-snapshot-build.v1'
                 and production['status']=='PASS' and production['finalized']
                 and production['source_before']==production['source_after'],'Completed production build required')
            self.names=sorted(str(p) for p in HERE.rglob('*') if p.is_file())
            for name in self.names:
                need(name in production['source_before'],'SQLite observer input not captured by fresh production build')
            for name,expected in production['source_before'].items():
                self.capture(Path(name));need(self.sources[name]==expected,'Production source changed')
            for name,expected in production['artifacts'].items():
                path=self.production/name;self.capture(path);need(self.sources[str(path)]==expected,'Production artifact changed')
            provider_dir=Path(production['provider_build']).parent;self.verify_provider(provider_dir)
            provider=json.loads((provider_dir/'build.json').read_text())
            need(provider['claims']['project_provider_runtime_hia'] and not provider['claims']['original_project_c_linked'],
                 'Original C provider cannot replace the production HIA provider')
            for name,expected in provider['artifacts'].items():
                path=provider_dir/name;self.capture(path);need(self.sources[str(path)]==expected,'Production provider artifact changed')
            headers=[Path(name) for name in provider['source_before'] if Path(name).name=='sqlite3.h']
            need(len(headers)==1,'One exact bundled SQLite header required');header=headers[0];self.capture(header)
            cc=Path(provider['compiler']['path']).resolve(strict=True);self.capture(cc)
            need(identity(cc)=={name:provider['compiler'][name] for name in ('bytes','sha256')},'Actual provider compiler changed')
            contract=json.loads((QUALIFICATION/'sqlite/abi.json').read_text())
            need(contract['schema']=='trnm.snapshot-sqlite-observer-abi.v2'
                 and tuple(contract['wrapped_symbols'])==WRAPPED and contract['qualification_only']
                 and contract['test_fixture_source']==str(TEST_OBSERVER.relative_to(ROOT))
                 and contract['test_close_return_contract']==str(CLOSE_CONTRACT.relative_to(ROOT)),
                 'Wrong SQLite observer ABI')
            self.capture(TEST_OBSERVER);self.capture(CLOSE_CONTRACT)
            wrapper=self.output/'sqlite-observer.o'
            self.stage('compile-sqlite-observer',[cc,'-std=c11','-O2','-fPIC','-fvisibility=hidden',
                '-Wall','-Wextra','-Werror','-I'+str(header.parent),'-c',TEST_OBSERVER,'-o',wrapper])
            imports=self.stage('observer-undefined',['nm','--undefined-only',wrapper]).decode().splitlines()
            imports={line.split()[-1] for line in imports if line.strip()}
            expected_real={'__real_'+name for name in WRAPPED}
            allowed=expected_real|set(('__errno_location __stack_chk_fail _Exit atexit __cxa_atexit __dso_handle getenv '
                'memcmp memcpy strcmp strlen strnlen strtol write sqlite3_db_handle sqlite3_sql '
                'sqlite3_sourceid sqlite3_libversion_number sqlite3_set_authorizer '
                'sqlite3_next_stmt sqlite3_get_autocommit sqlite3_progress_handler').split())
            need(expected_real<=imports and imports<=allowed,'Unexpected SQLite observer dependency')
            self.stage('observer-disassembly',['objdump','-dr',wrapper])
            library=self.output/'provider.so'
            self.stage('link-observed-provider',[cc,'-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections',
                *('-Wl,--wrap='+name for name in WRAPPED),
                *(provider_dir/name for name in SQLITE_OBJECTS),wrapper,
                '-lm','-ldl','-lpthread','-o',library])
            def exports(label,path):
                raw=self.stage(label,['nm','-D','--defined-only',path]).decode().splitlines()
                return {line.split()[-1] for line in raw if line.strip()}
            original_exports=exports('production-provider-exports',provider_dir/'provider.so')
            actual_exports=exports('observed-provider-exports',library)
            need(actual_exports==original_exports|{EXTRA_EXPORT},'Observed provider changed the original export surface')
            arena=ArenaObserverBuild(self.production,self.output/'snapshot-observer-base');arena.run()
            self.capture(arena.output/'build.json');self.capture(arena.output/'arena-observer.o')
            for name,expected in arena.report['source_before'].items():
                self.capture(Path(name));need(self.sources[name]==expected,'Snapshot observer source changed')
            snapshot=self.output/'state-import-snapshot.so'
            self.stage('link-observed-snapshot',[cc,'-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections',
                *('-Wl,--wrap='+name for name in ARENA_WRAPPED),
                '-Wl,--version-script='+str(QUALIFICATION/'arena/exports.map'),
                *(self.production/name for name in INPUT_OBJECTS),arena.output/'arena-observer.o',
                '-L'+str(self.output),'-Wl,-rpath,$ORIGIN','-l:provider.so','-lm','-ldl','-lpthread','-o',snapshot])
            need(exports('observed-snapshot-exports',snapshot)==PUBLIC|{'trnm_snapshot_arena_observer_set'},
                 'Unexpected Snapshot observer export')
            self.stage('observed-provider-dependencies',['readelf','-d',library])
            self.stage('observed-snapshot-dependencies',['readelf','-d',snapshot])
            (self.output/'observer-contract.json').write_text(json.dumps(contract,indent=2,sort_keys=True)+'\n')
            (self.output/'snapshot-observer-contract.json').write_text(
                json.dumps(arena.report['observer_contract'],indent=2,sort_keys=True)+'\n')
            self.fence()
            self.report.update(status='PASS',finalized=True,
                production_receipt={'path':str(receipt),**identity(receipt)},
                exact_snapshot_objects={name:production['artifacts'][name] for name in INPUT_OBJECTS},
                exact_provider_objects={name:provider['artifacts'][name] for name in SQLITE_OBJECTS},
                original_provider_library=provider['artifacts']['provider.so'],
                original_snapshot_library=production['artifacts']['state-import-snapshot.so'],
                provider_fence=provider.get('fence'),provider_build=str(provider_dir/'build.json'),
                wrapper_imports=sorted(imports),observer_contract=contract,
                source_before=self.sources,source_after={p:identity(p) for p in self.sources},
                artifacts={p.name:identity(p) for p in self.output.iterdir() if p.is_file()
                    and p.suffix in {'.o','.so','.json'} and p.name!='build.json'},
                production_provider_bytes_modified=False,original_provider_objects_modified=False,
                wrapper_replaces_return_values=False,strict_control_admitted=False)
            self.loaded_artifacts={str(self.output/name):value for name,value in self.report['artifacts'].items()}
            self.fence();self.write();return self.report
        except BaseException as error:
            self.report.update(status='FAIL',finalized=False,failure=repr(error),source_before=self.sources)
            self.write();raise
