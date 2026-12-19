"""Build exact flat Value descriptors after the original checked full fill.

All fixed wire writes and dynamic input reads retain their original order.
Only the already initialized descriptor table uses one bounded HIA loop.
The source parser refuses any shape outside the three existing flat templates.
"""
from __future__ import annotations
import ast
import hashlib
import struct
from pathlib import Path
from hia.platform.execution_state.build import declarations,identity
from hia.platform.model_evidence_owner.authoring.block_liveness import transform
from hia.platform.model_state_owner.authoring.structured_ssa import compile_source,signatures
from hia.platform.model_state_owner.authoring.admission_templates import source as original_source

CONTROLLER_SHA="e7db55835ba5c6f6700707ed92080a3534fcfa0f8a01e215fe985c9b6834b272"
NAMES=("ma_receipt_value","ma_update_value","ma_model_value")
HELPER="""def mco_flat_descriptors(heap: mutbuf, target: u64, table: u64, count: u64) -> u64:
    ev_p(heap, target + table, 4)
    cursor = target + 45
    index = 0
    while index < count:
        key_size = ev_g32(heap, cursor)
        atom = cursor + 4 + key_size
        descriptor = target + table + 40 + index * 40
        ev_p(heap, descriptor, atom - target - 32)
        ev_p(heap, descriptor + 8, 1)
        ev_p(heap, descriptor + 16, cursor + 4 - target - 32)
        ev_p(heap, descriptor + 24, key_size)
        cursor = atom + 5 + ev_g32(heap, atom + 1)
        index = index + 1
    return 0
"""


def target_offset(node):
    if not isinstance(node,ast.BinOp) or not isinstance(node.op,ast.Add):
        raise ValueError("Unknown fixed Value target")
    if not isinstance(node.left,ast.Name) or node.left.id!="target":
        raise ValueError("Fixed Value target variable differs")
    offset=ast.literal_eval(node.right)
    if type(offset) is not int or offset<0:raise ValueError("Invalid fixed Value offset")
    return offset


def compact_template(text,name):
    function=next(node for node in ast.parse(text).body if isinstance(node,ast.FunctionDef) and node.name==name)
    source=ast.get_source_segment(text,function)
    if [p.arg for p in function.args.args]!=["wire","heap","target"]:
        raise ValueError("Original Value input ABI differs")
    first=function.body[0]
    if not isinstance(first,ast.Expr) or not isinstance(first.value,ast.Call) or first.value.func.id!="fill":
        raise ValueError("Original Value must check and zero the complete target first")
    call=first.value
    if len(call.args)!=4 or [ast.unparse(x) for x in call.args[:2]]!=["heap","target"] or ast.literal_eval(call.args[3])!=0:
        raise ValueError("Original complete Value fill differs")
    extent=ast.literal_eval(call.args[2]);raw=bytearray(extent);writes=[];dynamic=[];seen_dynamic=False
    for statement in function.body[1:-1]:
        if not isinstance(statement,ast.Expr) or not isinstance(statement.value,ast.Call):
            raise ValueError("Unknown original Value construction operation")
        call=statement.value;operation=call.func.id
        line=ast.get_source_segment(text,statement)
        if operation=="ms_putn":
            if seen_dynamic or len(call.args)!=4 or ast.unparse(call.args[0])!="heap":
                raise ValueError("Original constant-write order differs")
            offset=target_offset(call.args[1]);value=ast.literal_eval(call.args[2]);width=ast.literal_eval(call.args[3])
            if not 0<width<=8 or not 0<=offset<=extent-width or type(value) is not int or not 0<=value<1<<64:
                raise ValueError("Invalid original Value literal")
            if any(max(offset,a)<min(offset+width,a+n) for a,n,_,_ in writes):
                raise ValueError("Overlapping original Value literals")
            raw[offset:offset+width]=value.to_bytes(8,"little")[:width]
            writes.append((offset,width,value,line))
        elif operation in ("ma_hash_input","ev_p"):
            seen_dynamic=True;dynamic.append(line)
        else:raise ValueError("Unknown dynamic Value writer: "+operation)
    if ast.unparse(function.body[-1])!="return 0":raise ValueError("Original Value result differs")
    refs,wire_size,nodes,table=struct.unpack_from("<4Q",raw)
    if refs!=1 or table%8 or table+nodes*40!=extent or not 32+wire_size<=table<=39+wire_size:
        raise ValueError("Original Value representation differs")
    if raw[32:36]!=b"JVT1" or raw[36]!=8:raise ValueError("Original flat object wire differs")
    count=struct.unpack_from("<I",raw,41)[0]
    if count+1!=nodes:raise ValueError("Original Value is not a flat object")
    cursor=45;expected=[(4,0,0,0,0)]
    for _ in range(count):
        key_size=struct.unpack_from("<I",raw,cursor)[0];key_at=cursor+4;atom=key_at+key_size
        if atom+5>32+wire_size:raise ValueError("Original field extent invalid")
        tag=raw[atom];payload=struct.unpack_from("<I",raw,atom+1)[0]
        if tag not in (3,6,8) or tag==8 and (payload!=4 or raw[atom+5:atom+9]!=bytes(4)):
            raise ValueError("Nonflat original field is not supported")
        expected.append((atom-32,1,key_at-32,key_size,0));cursor=atom+5+payload
    if cursor!=32+wire_size or b"".join(struct.pack("<5Q",*row) for row in expected)!=raw[table:]:
        raise ValueError("Exact original descriptors do not match the fixed wire")
    prefix=[line for offset,width,_,line in writes if offset+width<=table]
    if any(offset<table<offset+width for offset,width,_,_ in writes):
        raise ValueError("Literal crosses the descriptor boundary")
    result=[source.splitlines()[0],"    "+ast.get_source_segment(text,first)]
    result+=["    "+line for line in prefix]
    result.append(f"    mco_flat_descriptors(heap, target, {table}, {count})")
    result+=["    "+line for line in dynamic]+["    return 0\n"]
    return "\n".join(result),{
        "function":name,"original_authoring":identity(source.encode()),
        "constant_template":identity(bytes(raw)),"extent":extent,"wire_bytes":wire_size,
        "nodes":nodes,"table_offset":table,"root_fields":count,
        "original_fill":ast.get_source_segment(text,first),
        "exact_dynamic_operations":dynamic,"constant_wire_writes_retained":len(prefix),
        "constant_descriptor_writes_replaced":len(writes)-len(prefix),
        "exact_original_descriptor_rows":[list(row) for row in expected],
        "template_hex":bytes(raw).hex()}


def compact(controller_source:bytes):
    from hepta.hia_agent_assembly import assemble_program,render_assembly
    if hashlib.sha256(controller_source).hexdigest()!=CONTROLLER_SHA:
        raise ValueError("Prior controller SHA differs")
    functions=declarations(controller_source)
    template_path=Path(__file__).resolve().parents[2]/"model_state_owner/authoring/admission_templates.py"
    if template_path.is_symlink() or hashlib.sha256(template_path.read_bytes()).hexdigest()!="4294816dfc89ed61840e116b50538ca916a7141306627295c43e42260abcf728":
        raise ValueError("Exact original Value authoring differs")
    text=original_source()
    # Re-admit the original authoring functions and bind their complete bytes to
    # the previously qualified controller before using any fixed layout.
    old_api=signatures(controller_source.decode())
    for name in NAMES:old_api.pop(name)
    old_text="\n".join(ast.get_source_segment(text,n) for n in ast.parse(text).body
                       if isinstance(n,ast.FunctionDef) and n.name in NAMES)
    regenerated=compile_source(old_text,old_api,"trnm_original_value_templates_v1").encode()
    header,body=regenerated.split(b"\n",1)
    original_program=header+b"\n"+functions["f0"]+body+b"".join(
        functions[name] for name in sorted(functions) if name not in (*NAMES,"f0"))
    old_projected,_=transform(original_program)
    old_functions=declarations(old_projected)
    for name in NAMES:
        if old_functions[name]!=functions[name]:
            raise ValueError("Original Value authoring is not the exact admitted function: "+name)
    authored=[];templates=[]
    for name in NAMES:
        body,row=compact_template(text,name);authored.append(body);templates.append(row)
    old={name:functions.pop(name) for name in NAMES}
    api=signatures(b"".join(functions.values()).decode())
    source="\n".join(authored+[HELPER])
    own=compile_source(source,api,"trnm_model_contribution_compact_values_v1").encode()
    if set(declarations(own)).intersection(functions):raise ValueError("Flat Value writer shadows another function")
    header,body=own.split(b"\n",1)
    combined=header+b"\n"+functions.pop("f0")+body+b"".join(functions[name] for name in sorted(functions))
    before=render_assembly(assemble_program(combined).as_dict()).encode()
    result,projection=transform(before)
    program=assemble_program(result).as_dict()
    counts={"functions":len(program["functions"]),"operations":sum(len(b["ops"]) for f in program["functions"] for b in f["blocks"])}
    if counts["functions"]>128 or counts["operations"]>8192:raise ValueError("Original native graph limits exceeded")
    return result,{"schema":"trnm.model-contribution-flat-values.v1",
       "source_before":identity(controller_source),"source_after":identity(result),
       "exact_original_functions":{name:identity(body) for name,body in old.items()},
       "original_templates_regenerated_byte_identical":True,
       "templates":templates,"projection":projection,"counts":counts,
       "authored_source":source,"native_qualified":False,
       "dynamic_input_read_and_write_order_retained":True,
       "full_target_fill_before_descriptor_access":True}
