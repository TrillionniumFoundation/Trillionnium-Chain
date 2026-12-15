"""Bind fresh V18 source to actual repository V11/V14 and owned V17 inputs."""
from pathlib import Path
import hashlib,json
from hia.tools.toolchain import HIA_ROOT
from hia.platform.generation_witness_constructor_v17.binding import bind_sources as witness_sources
from hia.platform.generation_sqlite_readback_native_current_v14.binding import bind_sources as readback_sources
HERE=Path(__file__).resolve().parent
ROOT=HIA_ROOT.parent
REFERENCE=ROOT/'hia/tests/rust_generation_sqlite_readback_owned_witness_v18_reference.rs'
TEST=ROOT/'hia/tests/test_settlement_generation_sqlite_readback_owned_witness_v18.py'
CI=ROOT/'scripts/ci/run_generation_sqlite_readback_owned_witness_v18.py'
WORKFLOW=ROOT/'.github/workflows/generation-sqlite-readback-owned-witness-v18.yml'
COMPILER_SHA256='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'
def need(ok,why):
    if not ok:raise ValueError(why)
def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}
def read(path):
    need(path.resolve(strict=True)==path and path.is_file() and not path.is_symlink(),
         'Actual canonical regular V18 input required: '+str(path))
    return path.read_bytes()
def frozen_inputs():return json.loads(read(HERE/'source-inputs.json'))
def bind_sources():
    inputs=witness_sources()
    for path,raw in readback_sources().items():
        need(path not in inputs or inputs[path]==raw,'Predecessor source binding changed')
        inputs[path]=raw
    components=HIA_ROOT/'components.json';raw=read(components)
    declared=json.loads(read(HERE/'component-fragment.json'))
    manifest=json.loads(raw)
    need(manifest['schema']=='trnm.hia.component-includes.v1'
         and all(manifest['includes'].get(k)==v for k,v in declared.items()),
         'Actual V18 HIA include registration differs')
    inputs[components]=raw
    additions=ROOT/'config/hia-migration-additions-v2.json';raw=read(additions)
    manifest=json.loads(raw);foundation=json.loads(read(HERE/'foundation-fragment.json'))
    need([r for r in manifest['native_foundations'] if r['id']==foundation['id']]==[foundation]
         and manifest['whole_chain_native'] is False and manifest['production_activation'] is False,
         'Actual V18 foundation or retained production boundary differs')
    inputs[additions]=raw
    paths=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths+=[REFERENCE,TEST,CI,WORKFLOW,ROOT/'scripts/ci/hia_exact_ci_inputs.py',
            ROOT/'scripts/ci/run_generation_witness_request_v16.py',ROOT/'hia/platform/generation_witness_constructor_v17/link_readback.py',
            ROOT/'hia/platform/generation_sqlite_owner_v2/link_readback.py',
            ROOT/'hia/platform/generation_sqlite_readback_v8/wire.py',
            ROOT/'hia/platform/task_kernel/readback_provider.py',
            ROOT/'hia/tests/test_settlement_generation_sqlite_observation_v2.py',
            ROOT/'hia/tools/generation_original_reference.py']
    for path in paths:inputs[path]=read(path)
    return inputs
