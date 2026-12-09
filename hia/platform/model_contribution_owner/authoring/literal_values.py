"""Replace exact fixed Value literals with a private immutable-template copy.

The adapter materializes this source-defined table at header bytes 1024..3672.
This header interval is outside the allocator (which begins at 4096), object
payloads and all existing header fields. Public callers do not provide the table.
The private helper domain requires target >= 4096; invalid targets refuse before
any write. The complete original fill still runs before template reads, and the
original dynamic input operations remain byte-for-byte and in their old order.
"""
from __future__ import annotations
import ast
from hia.platform.execution_state.build import declarations,identity
from hia.platform.model_state_owner.authoring.admission_templates import source as original_source
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source,signatures
from hia.platform.model_evidence_owner.authoring.block_liveness import transform
from .flat_values import compact,compact_template,NAMES

HEADER_BASE=1024
HEADER_END=3672

def templates():
    text=original_source();table=bytearray();rows=[];authored=[]
    for name in NAMES:
        _,row=compact_template(text,name)
        template=bytes.fromhex(row["template_hex"])
        if identity(template)!=row["constant_template"]:raise ValueError("Exact original template differs")
        node=next(n for n in ast.parse(text).body if isinstance(n,ast.FunctionDef) and n.name==name)
        lines=[ast.get_source_segment(text,node).splitlines()[0],
               "    if target < 4096:","        return 103",
               "    "+row["original_fill"],
               f"    ev_move(heap, target, {HEADER_BASE+len(table)}, {len(template)})"]
        lines += ["    "+line for line in row["exact_dynamic_operations"]]
        lines += ["    return 0\n"]
        authored.append("\n".join(lines))
        row={k:v for k,v in row.items() if k!="template_hex"}
        row["immutable_header_offset"]=HEADER_BASE+len(table);rows.append(row);table.extend(template)
    if HEADER_BASE+len(table)!=HEADER_END:raise ValueError("Fixed header template coverage differs")
    return bytes(table),"\n".join(authored),rows

def compose(original):
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    baseline,flat_proof=compact(original)
    functions=declarations(baseline)
    old={name:functions.pop(name) for name in NAMES}
    table,source,rows=templates()
    api=signatures(b"".join(functions.values()).decode())
    own=compile_source(source,api,"trnm_model_contribution_private_literals_v1").encode()
    header,body=own.split(b"\n",1)
    combined=header+b"\n"+functions.pop("f0")+body+b"".join(functions[n] for n in sorted(functions))
    before=render_assembly(assemble_program(combined).as_dict()).encode()
    projected,projection=transform(before)
    # Only remove the now unreachable descriptor builder; no instruction is
    # removed from a reachable function, including possible traps or reads.
    declarations_before=declarations(projected)
    helper=declarations_before.pop("mco_flat_descriptors")
    if any(b'"function":"mco_flat_descriptors"' in body for body in declarations_before.values()):
        raise ValueError("Descriptor helper is still reachable")
    header=projected.split(b"\n",1)[0]+b"\n"
    result=header+declarations_before.pop("f0")+b"".join(declarations_before[n] for n in sorted(declarations_before))
    assemble_program(result)
    return result,{"flat_value_proof":flat_proof,"source":source,"table":table,
        "templates":rows,"table_identity":identity(table),
        "replaced_exact_functions":{n:identity(v) for n,v in old.items()},
        "unreachable_descriptor_function":identity(helper),"projection":projection,
        "private_target_minimum":4096,"immutable_header_range":[HEADER_BASE,HEADER_END],
        "complete_target_fill_before_read":True,"dynamic_input_order_unchanged":True,
        "native_qualified":False}
