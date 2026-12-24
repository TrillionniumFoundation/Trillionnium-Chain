"""Derive a new local-mutation coordinator from immutable V32 transaction mechanics."""
from __future__ import annotations
import argparse
import ast
import hashlib
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent.parent
V32 = 'hia/platform/generation_streaming_prepare_v32/'
PREFIX = 'platform/generation_streaming_local_mutation_v33/'
AUTHOR = 'hia/platform/model_state_owner/authoring/structured_ssa.py'
AUTHOR_SHA = '5cb44fcfe32421d6e1946bdd8938c71d0fb265e4f2d70df8e9b30c411160194e'

PHASES = {
    1:'after_begin',20:'after_lookup',30:'after_apply',31:'after_append_finish',
    40:'committed',41:'read_started',42:'read_committed',43:'commit_observed',44:'codec_factory',45:'after_record',
    100:'query_prepared',101:'query_bound',102:'query_started',103:'query_stepped',104:'query_dropped',
    110:'scan_initialized',111:'scan_prepared',112:'scan_started',113:'scan_stepped',114:'scan_applied',
    115:'scan_dropped',116:'scan_finished',117:'state_current',118:'state_original',
    201:'column_meta',202:'column_bytes',300:'write_prepared',301:'write_bound',302:'write_executed',303:'write_dropped'}
ACKS = {1,40,41,42,43,100,101,102,104,111,112,115,300,301,303}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def one(text, before, after):
    if text.count(before) != 1:
        raise ValueError('V32 derivation anchor changed: '+before)
    return text.replace(before, after, 1)


def module(name, path):
    spec=importlib.util.spec_from_file_location(name,path)
    loaded=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


def entry():
    lines = ['def f0(r: readbuf, c: mutbuf, s: mutbuf) -> u32:',
        '    if length(c) != 1048576:', '        return 199',
        '    if length(s) != 1048576:', '        return 199',
        '    phase = cp_get(c, 0)', '    if phase == 0:', '        return g33m_start(r, c, s)']
    for pc,name in ((899,'cleanup_started'),(900,'cleanup_dropped'),(901,'cleanup_state'),(902,'cleanup_rolled_back')):
        lines += [f'    if phase == {pc}:',f'        return g33m_{name}(r, c, s)']
    lines += ['    if length(r) < 8:', '        return g33m_fault(c, 50)',
        '    if cp_get(c, 8) != 32:', '        token = tr_read(r, 0)',
        '        if token != 0:', '            if length(r) != 16:', '                return g33m_fault(c, 51)',
        '            kind = tr_read(r, 8)', '            if any_bits(kind < 2, kind > 4):',
        '                return g33m_fault(c, 52)', '            return g33m_fail(c, kind, 0, token)',
        '    else:', '        if length(r) != 8:', '            return g33m_fault(c, 53)']
    for pc,name in PHASES.items():
        lines += [f'    if phase == {pc}:']
        if pc in ACKS:lines += ['        if length(r) != 8:', '            return g33m_fault(c, 54)']
        lines += [f'        return g33m_{name}(r, c, s)']
    return '\n'.join(lines+['    return g33m_fault(c, 55)',''])


def function(raw, name):
    start=raw.index('fn '+name+'(')
    end=raw.index('\nend\n',start)+5
    return raw[start:end]


def derive(v32_root, reference_root):
    current=Path(v32_root).resolve(strict=True)
    reference=Path(reference_root).resolve(strict=True)
    pins=json.loads((HERE/'v32-inputs.json').read_bytes())['source_sha256']
    for relative,expected in pins.items():
        if digest((current/relative).read_bytes()) != expected:
            raise ValueError('V32 input changed: '+relative)
    if digest((reference/AUTHOR).read_bytes()) != AUTHOR_SHA:
        raise ValueError('Pinned structured authoring translator changed')
    author=module('v33_structured_author',reference/AUTHOR)
    sys.path.insert(0,str(current/V32/'authoring'))
    shared=module('v33_v32_sql_author',current/V32/'authoring/generate_prepare.py')
    unique=module('v33_unique_ssa',current/V32/'authoring/unique_ssa.py')
    rows=json.loads((current/V32/'prepare-component-fragment.json').read_bytes())['platform/generation_streaming_prepare_v32/prepare.hepta']
    api={}
    for row in rows:
        path=current/'hia'/row['source']
        if not path.is_file():path=reference/'hia'/row['source']
        signatures=author.signatures(path.read_text())
        api.update({name:signatures[name] for name in row['functions']})
    prepare=(current/V32/'authoring/prepare.dsl.py').read_text()
    keep={'g32p_nonzero','g32p_equal','g32p_self_equal','g32p_issue','g32p_fault'}
    common='\n\n'.join(ast.get_source_segment(prepare,node) for node in ast.parse(prepare).body
                       if isinstance(node,ast.FunctionDef) and node.name in keep)
    transaction=(current/V32/'authoring/transaction.dsl.py').read_text()
    transaction=one(transaction,'cp_wcopy(c, 2048, 8216, 866)','cp_wcopy(c, 2048, 8216, cp_get(c, 376))')
    transaction=one(transaction,'return g32p_issue(c, 301, 2, 890)','return g32p_issue(c, 301, 2, 24 + cp_get(c, 376))')
    transaction=one(transaction,'fill(frame, 0, 986, 0)','fill(frame, 0, 120 + cp_get(c, 376), 0)')
    transaction=one(transaction,'cp_wout(c, 2048, frame, 120, 866)','cp_wout(c, 2048, frame, 120, cp_get(c, 376))')
    original_owned=(current/V32/'authoring/prepare_owned.hepta.inc').read_text()
    owned=function(original_owned,'g32p_fence_owned')+'\n'+function(original_owned,'g32p_root_owned')
    owned=one(owned,'  size:usize = const() {"value":986}',
        '  payload_at:u64 = const() {"value":376}\n'
        '  payload:u64 = call(c,payload_at) {"function":"cp_get"}\n'
        '  header:u64 = const() {"value":120}\n'
        '  extent:u64 = int.add.wrap(header,payload)\n'
        '  size:usize = int.cast(extent) {"mode":"wrap"}')
    owned=owned.replace('g32p_','g33m_').replace('"function":"g33m_hash_row"','"function":"g32p_hash_row"')
    owned=unique.unique_blocks(owned)
    api.update(author.signatures(owned))
    definitions='\n\n'.join((entry(),shared.literal_dsl(shared.literals(reference)),common,
          (HERE/'authoring/mutate.dsl.py').read_text(),
          (current/V32/'authoring/sql.dsl.py').read_text(),transaction,
          (current/V32/'authoring/state_equal.dsl.py').read_text()))
    definitions=definitions.replace('g32p_','g33m_')
    code=author.compile_source(definitions,api,program='trnm_generation_streaming_local_mutation_v33')
    code=code.replace('effects(read,write,trap)','effects(alloc,read,write,trap)')+'\n'+owned
    return {'mutate.hepta':code,'component-fragment.json':json.dumps({PREFIX+'mutate.hepta':rows},indent=2)+'\n'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--v32-root',type=Path,required=True)
    parser.add_argument('--reference-root',type=Path,required=True)
    parser.add_argument('--check',action='store_true')
    args=parser.parse_args()
    results=derive(args.v32_root,args.reference_root)
    for name,raw in results.items():
        path=HERE/name
        if args.check:
            if path.read_text()!=raw:raise ValueError('Derived V33 source differs: '+name)
        else:path.write_text(raw)
    print(json.dumps({'files':{name:{'bytes':len(raw.encode()),'sha256':digest(raw.encode())}
            for name,raw in results.items()},'native_execution_qualified':False,'node_integrated':False}))


if __name__=='__main__':main()
