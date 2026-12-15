"""Bind repository owners, independent authority admission and native carrier sources."""
from __future__ import annotations
import hashlib
import json
from pathlib import Path
from hia.tools.toolchain import HIA_ROOT
from hia.platform.generation_witness_binding_v15.binding import bind_sources as binding_sources
from hia.platform.generation_witness_request_v16.binding import bind_sources as request_sources

HERE=Path(__file__).resolve().parent
ROOT=HIA_ROOT.parent
REFERENCE=ROOT/'hia/tests/rust_generation_witness_constructor_v17_reference.rs'
TEST=ROOT/'hia/tests/test_settlement_generation_witness_constructor_v17.py'
CI=ROOT/'scripts/ci/run_generation_witness_constructor_v17.py'
WORKFLOW=ROOT/'.github/workflows/generation-witness-constructor-v17.yml'
COMPILER_SHA256='87c247e4d1c3c9a449d2947fd4227fdc186d519bffd203a04cafce7861a4ed54'

def need(ok,why):
    if not ok:raise ValueError(why)

def identity(raw):return {'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest()}

def read(path):
    path=Path(path)
    need(path.is_absolute() and path.resolve(strict=True)==path and path.is_file() and not path.is_symlink(),
         'Actual canonical regular repository input required: '+str(path))
    return path.read_bytes()

def frozen_inputs():
    row=json.loads(read(HERE/'frozen-inputs.json'))
    need(row['schema']=='trnm.generation-witness-constructor-frozen-inputs.v17','Wrong owned-constructor frozen schema')
    return row

def bind_sources():
    inputs=binding_sources()
    for path,raw in request_sources().items():
        need(path not in inputs or inputs[path]==raw,'Actual predecessor source changed while binding')
        inputs[path]=raw
    frozen=frozen_inputs()
    for group in ('original_sources','qualified_draft_sources','qualified_native_dependency_sources'):
        for name,expected in frozen[group].items():
            path=ROOT/name;raw=read(path)
            need(identity(raw)==expected,'Changed qualified owned-constructor input: '+name)
            need(path not in inputs or inputs[path]==raw,'Actual predecessor byte binding differs')
            inputs[path]=raw
    components=HIA_ROOT/'components.json';component_bytes=read(components);manifest=json.loads(component_bytes)
    fragment=json.loads(read(HERE/'component-fragment.json'))
    need(manifest['schema']=='trnm.hia.component-includes.v1'
         and all(manifest['includes'].get(name)==value for name,value in fragment.items()),
         'Owned-constructor HIA include closure is not registered')
    additions_path=ROOT/'config/hia-migration-additions-v2.json';additions_raw=read(additions_path)
    additions=json.loads(additions_raw);foundation=json.loads(read(HERE/'foundation-fragment.json'))
    need([r for r in additions['native_foundations'] if r['id']==foundation['id']]==[foundation]
         and additions['whole_chain_native'] is False and additions['production_activation'] is False,
         'Owned-constructor foundation or retained boundary differs')
    inputs[components]=component_bytes;inputs[additions_path]=additions_raw
    paths=[p for p in HERE.rglob('*') if p.is_file() and '__pycache__' not in p.parts]
    paths += [REFERENCE,TEST,CI,WORKFLOW,ROOT/'scripts/ci/hia_exact_ci_inputs.py',
              ROOT/'hia/tools/generation_original_reference.py',
              ROOT/'scripts/ci/run_generation_witness_request_v16.py',
              ROOT/'hia/platform/generation_witness_current_v13/qualify.py',
              ROOT/'hia/tests/rust_generation_witness_current_v13_reference.rs']
    for path in paths:inputs[path]=read(path)
    return inputs
