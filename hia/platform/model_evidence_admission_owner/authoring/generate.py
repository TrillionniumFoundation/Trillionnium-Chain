"""Source-only four-image composition; actual artifacts come from pinned HIA."""
from __future__ import annotations
import hashlib
from pathlib import Path
from hia.platform.execution_state.build import declarations, identity
from hia.platform.model_candidate_owner.authoring.generate import rename_entry
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source, signatures
from hia.platform.model_evidence_owner.authoring.block_liveness import transform
from .layouts import layout
from .static_policy import literals
from .compress_fallback import compact_compressor

DISPATCH = """def f0(r: readbuf, o: mutbuf, w: mutbuf) -> u32:
    if length(o) == 256:
        return mek_policy(r, o, w)
    if length(o) == 16:
        return mek_correct(r, o, w)
    if length(o) == 12288:
        return mek_record(r, o, w)
    return mek_original(r, o, w)
"""


def template_source(policy):
    lines=['def mek_template(r: readbuf, w: mutbuf, kind: u64) -> u64:']
    for index,(name,row) in enumerate(policy['templates'].items()):
        lines += [f'    if kind == {index}:',
          f'        mek_move(w, 81920, {24576+row["offset"]}, {row["bytes"]})',
          f'        mek_patch(r, w, {row["instructions"]}, {row["dynamic_count"]})',
          f'        return {row["bytes"]}']
    lines.append('    return 0\n')
    lines.append('def mek_prefix(w: mutbuf, kind: u64) -> u64:')
    for index,tag in enumerate((b'integer-linear-model-artifact-v3',b'native-model-empirical-record-v5',b'native-model-source-root-work-v5')):
        raw=b'TRNM-PON1\0'+len(tag).to_bytes(2,'little')+tag
        lines.append(f'    if kind == {index}:')
        for offset in range(0,len(raw),8):
            part=raw[offset:offset+8]
            lines.append(f'        mek_put(w, {120256+offset}, {int.from_bytes(part,"little")}, {len(part)})')
        lines.append(f'        return {len(raw)}')
    lines.append('    return 0\n')
    return '\n'.join(lines)


def kernel(original: bytes, repository: Path) -> tuple[bytes,dict]:
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    p=layout(repository)
    owned=Path(__file__).parent
    source=(owned/'kernel_source.py').read_text()
    for token,value in {'COMPRESSED':len(p['compressed']),'RAW':len(p['raw']),
        'SOURCES':p['sources'],'TASKS':p['tasks'],'SOURCE_AT':p['offsets']['sources'],
        'FEATURE_AT':p['offsets']['features'],'LABEL_AT':p['offsets']['labels'],
        'JSON_AT':p['canonical_schedule']['offset'],'JSON_COUNT':p['canonical_schedule']['count']}.items():
        source=source.replace('__'+token+'__',str(value))
    if '__' in source:raise ValueError('Unresolved private policy macro')
    source=DISPATCH+source+'\n'+template_source(p)
    functions=declarations(original);entry=functions.pop('f0')
    functions['mek_original']=rename_entry(entry,'mek_original')
    original_functions={name:identity(body) for name,body in sorted(functions.items())}
    functions['tr_sha_compress'],compressor=compact_compressor(functions['tr_sha_compress'])
    api=signatures(b''.join(functions.values()).decode())
    own=compile_source(source,api,'trnm_model_evidence_private_kernel_v1').encode()
    names=set(declarations(own))
    if names.intersection(functions):raise ValueError('Private kernel shadows original helper')
    merged=own+b''.join(functions[name] for name in sorted(functions))
    before=render_assembly(assemble_program(merged).as_dict()).encode()
    projected,proof=transform(before)
    receipt={'original_functions':original_functions,
      'exact_retained_functions':{name:identity(body) for name,body in sorted(functions.items()) if name!='tr_sha_compress'},
      'substituted_helpers':[compressor],
      'original_entry':identity(entry),'entry_rename_only':True,'private_output_spans':{'policy':256,'correct':16,'record':12288},
      'static_policy':{k:v for k,v in p.items() if k not in ('raw','compressed')},
      'table':identity(p['raw']),'compressed_table':identity(p['compressed']),
      'unprojected_source':identity(before),'projection':proof,
      'functions':len(assemble_program(projected).as_dict()['functions']),
      'source_generation_only':True,'runtime_host_data_or_scores':False,
      'checked_dot_domain':{'weights_abs_max':32767,'features_abs_max':8,'columns':257,
        'dot_abs_max':32767*8*257,'logit_abs_max':2*32767*8*257}}
    return projected,{'receipt':receipt,'unprojected':before,'source':source.encode(),
                       'raw_table':p['raw'],'compressed_table':p['compressed']}


def controller(original: bytes, repository: Path) -> tuple[bytes,dict]:
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    functions=declarations(original)
    replaced={name:functions.pop(name) for name in ('f0','mc_frame','ma_finish_admit')}
    authored=(Path(__file__).parent/'controller_source.py').read_text()
    evidence=b'model-evidence-v5:';source=b'model-source-v5:'
    replacements={'INTAKES':int.from_bytes(b'intakes','little'),
      'EVIDENCE0':int.from_bytes(evidence[:8],'little'),
      'EVIDENCE1':int.from_bytes(evidence[8:16],'little'),
      'EVIDENCE2':int.from_bytes(evidence[16:],'little'),
      'SOURCE0':int.from_bytes(source[:8],'little'),
      'SOURCE1':int.from_bytes(source[8:],'little'),
      'TASKS':layout(repository)['tasks']}
    for name,value in replacements.items():authored=authored.replace('__'+name+'__',str(value))
    if '__' in authored:raise ValueError('Unresolved private controller macro')
    api=signatures(b''.join(functions.values()).decode())
    own=compile_source(authored,api,'trnm_model_evidence_admission_owner_v1').encode()
    if set(declarations(own)).intersection(functions):raise ValueError('New controller shadows retained original')
    merged=own+b''.join(functions[name] for name in sorted(functions))
    before=render_assembly(assemble_program(merged).as_dict()).encode()
    projected,proof=transform(before)
    return projected,{'receipt':{'exact_retained_functions':{name:identity(body) for name,body in sorted(functions.items())},
       'replaced_functions':{name:{'original':identity(body),'new':identity(declarations(own)[name])}
                             for name,body in replaced.items()},
       'replacement_scope':['private opcode 32 dispatch','candidate frame opcode extension','continue after actual model admission writes'],
       'unprojected_source':identity(before),'projection':proof,
       'functions':len(assemble_program(projected).as_dict()['functions']),
       'private_stage_header_word':512,'same_state_heap':True,'final_contribution_inserted':False},
       'unprojected':before,'source':authored.encode()}
