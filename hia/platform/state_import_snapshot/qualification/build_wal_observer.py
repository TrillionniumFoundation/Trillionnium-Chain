"""Link only a test observer around the exact captured production objects."""
from __future__ import annotations
import hashlib
import json
import os
from pathlib import Path
import re
import shutil

from ..build import HERE, ROOT
from hia.platform.task_kernel.build_boundary import SourceBuild
from hia.platform.task_kernel.build_provider import environment_fence, identity, need

QUALIFICATION = Path(__file__).resolve().parent
INPUT_OBJECTS = ('snapshot-driver-public.o', 'coordinator-named.o', 'rows-named.o')
PUBLIC = {'trnm_state_import_snapshot_v1_'+name for name in ('new','invoke','result_free','free')}

def captured_queries():
    """Read exact literal SQL emitted by the admitted original HIA functions."""
    queries={}
    for key,name,file in (
        ('begin','sr_begin','cold_read.hepta'), ('metadata','sr_meta','cold_read.hepta'),
        ('rows','ds_rows','digest_scan.hepta'), ('commit','sr_commit','cold_read.hepta'),
    ):
        path=ROOT/'hia/platform/state_import_sqlite'/file
        source=path.read_bytes()
        matches=list(re.finditer(rb'(?ms)^fn '+name.encode()+rb'\([^\n]*\n.*?^end(?:\n|$)',source))
        need(len(matches)==1,'Unique original SQL function required')
        body=matches[0].group()
        words=[(int(offset),int(value)) for offset,value in
            re.findall(rb'(?m)^  word(\d+):u64 = const\(\) \{"value":(\d+)\}$',body)]
        widths=re.findall(rb'(?m)^  (?:n|sql_len):u64 = const\(\) \{"value":(\d+)\}$',body)
        need(len(widths)==1 and words and [p for p,_ in words]==list(range(0,len(words)*8,8)),
             'Original SQL literal layout changed')
        size=int(widths[0]);raw=b''.join(value.to_bytes(8,'little') for _,value in words)
        need(size<=len(raw)<size+8 and raw[size:]==bytes(len(raw)-size),'Original SQL literal extent')
        queries[key]={'source':str(path),'function':name,'function_sha256':hashlib.sha256(body).hexdigest(),
                      'sql_hex':raw[:size].hex(),'sql_bytes':size}
    return queries

class ObserverBuild(SourceBuild):
    def __init__(self,production,output):
        super().__init__(Path(output));self.production=Path(production).absolute()
        self.report.update(schema='trnm.hia.snapshot-held-wal-observer-build.v1',
            scope='Qualification-only observation of exact production objects',
            status='FAIL',finalized=False,runtime_executed=False,full_snapshot_qualification=False)
        self.write()

    def fence(self):
        need({p:identity(p) for p in self.sources}==self.sources,'Observer source/artifact changed')
        if hasattr(self,'loaded_artifacts'):
            need({p:identity(p) for p in self.loaded_artifacts}==self.loaded_artifacts,'Actual observer artifact changed')
        environment_fence(os.environ)
        if hasattr(self,'names'):
            need(self.names==sorted(str(p) for p in HERE.rglob('*') if p.is_file()),'Observer source inventory changed')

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
                need(name in production['source_before'],'Observer source was not captured in the fresh production build')
                self.capture(Path(name))
            for name,expected in production['source_before'].items():
                self.capture(Path(name));need(self.sources[name]==expected,'Production captured source changed')
            for name,expected in production['artifacts'].items():
                path=self.production/name;self.capture(path)
                need(self.sources[str(path)]==expected,'Actual production artifact changed')
            provider_dir=Path(production['provider_build']).parent
            self.verify_provider(provider_dir)
            provider=json.loads((provider_dir/'build.json').read_text())
            cc=Path(provider['compiler']['path']).resolve(strict=True);self.capture(cc)
            need(identity(cc)=={n:provider['compiler'][n] for n in ('bytes','sha256')},'Provider compiler changed')
            queries=captured_queries()
            for row in queries.values():
                expected=production['function_sources']['coordinator'][row['function']]
                need(expected['sha256']==row['function_sha256'] and expected['source']==row['source'],
                     'Observed SQL differs from the captured native business function')
            (self.output/'queries.json').write_text(json.dumps(queries,indent=2,sort_keys=True)+'\n')
            wrapper=self.output/'wal-observer.o'
            self.stage('assemble-observer',[cc,'-c','-x','assembler','-fPIC','-Wa,--fatal-warnings',
                       QUALIFICATION/'wal_observer.S','-o',wrapper])
            shutil.copyfile(self.production/'provider.so',self.output/'provider.so')
            need(identity(self.output/'provider.so')==production['artifacts']['provider.so'],'Actual provider copy changed')
            library=self.output/'state-import-snapshot.so'
            self.stage('link-observer',[cc,'-shared',
                '-Wl,-z,defs,-z,relro,-z,now,-z,noexecstack,--build-id=none,--gc-sections',
                '-Wl,--wrap=trnm_task_provider',
                '-Wl,--version-script='+str(QUALIFICATION/'wal_exports.map'),
                *(self.production/name for name in INPUT_OBJECTS),wrapper,
                '-L'+str(self.output),'-Wl,-rpath,$ORIGIN','-l:provider.so','-lm','-ldl','-lpthread','-o',library])
            symbols=self.stage('observer-exports',['nm','-D','--defined-only',library]).decode().splitlines()
            actual={line.split()[-1] for line in symbols if line.strip()}
            need(actual==PUBLIC|{'trnm_snapshot_wal_observer_set'},'Unexpected observer/private export')
            original_symbols=self.stage('production-exports',['nm','-D','--defined-only',self.production/'state-import-snapshot.so']).decode().splitlines()
            need({line.split()[-1] for line in original_symbols if line.strip()}==PUBLIC,'Production gained an observer entry')
            self.stage('observer-dependencies',['readelf','-d',library])
            self.fence()
            self.report.update(status='PASS',finalized=True,source_location=production['source_location'],
                production_receipt={'path':str(receipt),**identity(receipt)},
                production_library=production['artifacts']['state-import-snapshot.so'],
                exact_production_objects={name:production['artifacts'][name] for name in INPUT_OBJECTS},
                queries=queries,public_symbols=sorted(actual),
                source_before=self.sources,source_after={p:identity(p) for p in self.sources},
                artifacts={p.name:identity(p) for p in self.output.iterdir() if p.is_file() and p.suffix in {'.o','.so','.json'} and p.name!='build.json'})
            self.loaded_artifacts={str(self.output/name):value for name,value in self.report['artifacts'].items()}
            self.fence()
            self.write();return self.report
        except BaseException as error:
            self.report.update(status='FAIL',finalized=False,failure=repr(error),source_before=self.sources)
            self.write();raise
